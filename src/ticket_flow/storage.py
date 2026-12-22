import json
from pathlib import Path
from collections.abc import Iterator

from .models import Priority, Status, Ticket
from .base import Storage

DATA_FILE = Path(__file__).resolve().parents[2] / "tickets.json"

# 状态流转规则（全 12 周固定）：open -> in_progress -> done，其余一律非法。
# 表里没有的起点（例如 done）自然落到空集合，任何流转都会被拒绝。
_ALLOWED_TRANSITIONS = {
    Status.OPEN: {Status.IN_PROGRESS},
    Status.IN_PROGRESS: {Status.DONE},
}


class TicketNotFoundError(Exception):
    """按 id 找不到工单"""


class TicketStateError(Exception):
    """非法状态流转，例如把 done 的工单 start"""


class StorageError(Exception):
    """文件损坏、读写失败"""


class TicketStorage(Storage):
    """工单存储：对外一律用 Ticket 对象，只有读写 JSON 时才碰 dict。"""

    def __init__(self, path: Path = DATA_FILE) -> None:
        self.path = path

    def iter_tickets(self) -> Iterator[Ticket]:
        yield from self.load_all()

    def load_all(self) -> list[Ticket]:
        """从 JSON 加载全部工单，还原成 Ticket 对象；文件不存在视为空库。"""
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except FileNotFoundError:
            return []
        except json.JSONDecodeError as e:
            raise StorageError("文件损坏，无法解析 JSON") from e

        if not isinstance(data, list):
            raise StorageError("文件损坏，JSON 顶层不是列表")

        try:
            return [Ticket.from_dict(item) for item in data]
        except (ValueError, TypeError) as e:
            raise StorageError(f"文件损坏，工单数据不合法：{e}") from e

    def save_all(self, tickets: list[Ticket]) -> None:
        """把 Ticket 对象列表序列化回 JSON 文件。"""
        payload = [t.to_dict() for t in tickets]
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
        except OSError as e:
            raise StorageError(f"保存失败：{e}") from e

    def next_id(self, tickets: list[Ticket] | None = None) -> int:
        """下一个可用 id = 当前最大 id + 1；删除过的 id 不复用。"""
        if tickets is None:
            tickets = self.load_all()
        if not tickets:
            return 1
        return max(t.id for t in tickets) + 1

    def add(self, title: str, priority: Priority = Priority.MEDIUM,
            assignee: str = "", creator: str = "") -> Ticket:
        """新建工单并落盘，返回新工单对象。"""
        tickets = self.load_all()
        ticket = Ticket(
            id=self.next_id(tickets),
            title=title,
            priority=Priority(priority),
            assignee=assignee,
            creator=creator,
        )
        tickets.append(ticket)
        self.save_all(tickets)
        return ticket

    def get(self, ticket_id: int) -> Ticket:
        """按 id 查工单，找不到抛 TicketNotFoundError。"""
        for ticket in self.load_all():
            if ticket.id == ticket_id:
                return ticket
        raise TicketNotFoundError(f"找不到 id 为 {ticket_id} 的工单")

    def update_status(self, ticket_id: int, new_status: Status) -> Ticket:
        """按规则流转状态并落盘，返回更新后的工单。"""
        tickets = self.load_all()
        for ticket in tickets:
            if ticket.id == ticket_id:
                allowed = _ALLOWED_TRANSITIONS.get(ticket.status, set())
                if new_status not in allowed:
                    raise TicketStateError(
                        f"非法状态流转：{ticket.status.value} -> {new_status.value}"
                    )
                ticket.status = new_status
                self.save_all(tickets)
                return ticket
        raise TicketNotFoundError(f"找不到 id 为 {ticket_id} 的工单")

    def delete(self, ticket_id: int) -> None:
        """删除工单，找不到抛 TicketNotFoundError。"""
        tickets = self.load_all()
        for i, ticket in enumerate(tickets):
            if ticket.id == ticket_id:
                del tickets[i]
                self.save_all(tickets)
                return
        raise TicketNotFoundError(f"找不到 id 为 {ticket_id} 的工单")
