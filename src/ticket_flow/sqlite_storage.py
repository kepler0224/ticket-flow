
from pathlib import Path
import sqlite3
from collections.abc import Generator, Iterator
from contextlib import contextmanager
from types import TracebackType
from typing import Literal

from .models import Priority, Status, Ticket
from .storage import StorageError, TicketNotFoundError, TicketStateError
from .base import Storage

DB_FILE = Path(__file__).resolve().parents[2] / "tickets.db"


_ALLOWED_TRANSITIONS = {
    Status.OPEN: {Status.IN_PROGRESS},
    Status.IN_PROGRESS: {Status.DONE},
}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS tickets (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'open',
    priority    TEXT NOT NULL DEFAULT 'medium',
    assignee    TEXT NOT NULL DEFAULT '',
    creator     TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_tickets_status ON tickets(status);
"""

@contextmanager
def transaction(conn: sqlite3.Connection) -> Generator[sqlite3.Connection, None, None]:
    """事务上下文管理器：正常退出commit，抛异常rollback后继续抛。"""
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise


class Transaction:
    """事务上下文管理器的类写法"""
    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def __enter__(self) -> sqlite3.Connection:
        return self.conn

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> Literal[False]:
        if exc_type is None:
            self.conn.commit()
        else:
            self.conn.rollback()
        return False




class SqliteTicketStorage(Storage):

    def __init__(self, path: Path = DB_FILE) -> None:
        self.path = path
        self.conn = sqlite3.connect(str(self.path))
        # 让查询结果可以按列名访问（row["title"]），而不是只能按下标 row[1]
        self.conn.row_factory = sqlite3.Row
        self._create_table()

    def _row_to_ticket(self, row: sqlite3.Row) -> Ticket:
        """把数据库查询结果的行转换成 Ticket 对象"""
        return Ticket(
            id=row["id"],
            title=row["title"],
            status=Status(row["status"]),
            priority=Priority(row["priority"]),
            assignee=row["assignee"],
            creator=row["creator"],
            created_at=row["created_at"]
        )

    def _create_table(self) -> None:
        """创建表格，如果已经存在则忽略。"""
        try:
            with transaction(self.conn):
                self.conn.executescript(_SCHEMA)
        except sqlite3.Error as e:
            raise StorageError(f"创建tickets表失败：{e}") from e


    def load_all(self) -> list[Ticket]:
        """从SQLite数据库加载全部工单，还原成Ticket对象；文件不存在视为空库。"""
        try:
            rows = self.conn.execute("SELECT * FROM tickets ORDER BY id ASC").fetchall()
            return [self._row_to_ticket(r) for r in rows]
        except sqlite3.Error as e:
            raise StorageError(f"加载工单失败：{e}") from e

    def iter_tickets(self) -> Iterator[Ticket]:
        """返回一个迭代器，按id升序遍历所有工单"""
        try:
            cursor = self.conn.execute("SELECT * FROM tickets ORDER BY id ASC")
            while True:
                row = cursor.fetchone()
                if row is None:
                    break
                yield self._row_to_ticket(row)
        except sqlite3.Error as e:
            raise StorageError(f"加载工单失败：{e}") from e

    def add(self, title: str, priority: Priority = Priority.MEDIUM, creator: str = "",
            assignee: str = "") -> Ticket:
        """添加一个新的工单到SQLite数据库。"""
        # 先构造ticket对象，确保数据合法性，再插入数据库
        ticket = Ticket(id=0, title=title, priority=Priority(priority), assignee=assignee, creator=creator)
        try:
            with transaction(self.conn):
                cursor = self.conn.execute(
                    "INSERT INTO tickets(title, status, priority, assignee, creator, created_at) VALUES(?, ?, ?, ?, ?, ?)",
                    (ticket.title, ticket.status.value, ticket.priority.value, ticket.assignee, ticket.creator, ticket.created_at)

                )
            assert cursor.lastrowid is not None
            ticket.id = cursor.lastrowid
            return ticket
        except sqlite3.Error as e:
            raise StorageError(f"添加工单失败：{e}") from e

    def get(self, ticket_id: int) -> Ticket:
        """按id获取工单，如果不存在则抛出TicketNotFoundError."""
        try:
            cursor = self.conn.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,))
            row = cursor.fetchone()
            if row is None:
                raise TicketNotFoundError(f"找不到工单 #{ticket_id}")
            return Ticket.from_dict(dict(row))
        except sqlite3.Error as e:
            raise StorageError(f"获取工单失败：{e}") from e

    def update_status(self, ticket_id: int, new_status: Status) -> Ticket:
        """更新工单状态。如果不存在或状态流转非法，则抛出相应异常"""
        ticket = self.get(ticket_id)
        allowed = _ALLOWED_TRANSITIONS.get(ticket.status, set())
        if new_status not in allowed:
            raise TicketStateError(f"非法状态流转：{ticket.status.value} -> {new_status.value}")
        try:
            with self.conn:
                self.conn.execute(
                    "UPDATE tickets SET status = ? WHERE id = ?",
                    (new_status.value, ticket_id)
                )
            return self.get(ticket_id)
        except sqlite3.Error as e:
            raise StorageError(f"更新工单状态失败：{e}") from e

    def delete(self, ticket_id: int) -> None:
        """删除工单。如果不存在则抛出TicketNotFoundError。"""
        ticket = self.get(ticket_id)  # 确认存在，否则抛异常
        try:
            with transaction(self.conn):
                self.conn.execute("DELETE FROM tickets WHERE id = ?", (ticket.id,))
        except sqlite3.Error as e:
            raise StorageError(f"删除工单失败：{e}") from e
        