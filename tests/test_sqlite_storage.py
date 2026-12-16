import pytest

from ticket_flow.models import Priority, Status
from ticket_flow.sqlite_storage import SqliteTicketStorage
from ticket_flow.storage import TicketNotFoundError, TicketStateError


@pytest.fixture
def storage(tmp_path):
    """每个测试用例使用独立的临时文件，测试之间互不影响。
    tmp_path 是pytest内置fixture, 指向本次测试专属的临时目录；
    测试结束后pytest会自动删除它，所以无需手写清理代码。"""
    ts = SqliteTicketStorage(tmp_path / "tickets.db")
    yield ts


class TestTicketErrorHandling:
    def test_get_nonexistent_raises(self, storage):
        """获取不存在的工单应抛出 TicketNotFoundError"""
        with pytest.raises(TicketNotFoundError):
            storage.get(999)

    def test_open_to_done_is_illegal(self, storage):
        """OPEN 直接跳到DONE属于非法流转"""
        storage.add(title="测试工单1")
        with pytest.raises(TicketStateError):
            storage.update_status(ticket_id=1, new_status=Status.DONE)

    def test_in_progress_back_to_open_is_illegal(self, storage):
        """IN_PROGRESS退回OPEN属于非法流转"""
        storage.add(title="测试工单2")
        storage.update_status(ticket_id=1, new_status=Status.IN_PROGRESS)
        with pytest.raises(TicketStateError):
            storage.update_status(ticket_id=1, new_status=Status.OPEN)

    def test_update_nonexistent_raises_not_found(self, storage):
        """更新不存在的工单应抛出TicketNotFoundError"""
        with pytest.raises(TicketNotFoundError):
            storage.update_status(ticket_id=1, new_status=Status.IN_PROGRESS)


class TestTicketStorage:
    def test_add_and_get(self, storage):
        ticket = storage.add(title="修bug", priority=Priority.HIGH, assignee="张三", creator="李四")
        assert ticket.id == 1
        retrieved_ticket = storage.get(1)
        assert retrieved_ticket.title == "修bug"
        assert retrieved_ticket.priority == Priority.HIGH
        assert retrieved_ticket.assignee == "张三"
        assert retrieved_ticket.creator == "李四"
        assert retrieved_ticket.status == Status.OPEN

    def test_update_status_happy_path(self, storage):
        ticket = storage.add(title="修bug")
        assert ticket.id == 1
        assert ticket.status == Status.OPEN
        ticket = storage.update_status(ticket_id=1, new_status=Status.IN_PROGRESS)
        assert ticket.status == Status.IN_PROGRESS
        ticket = storage.update_status(ticket_id=1, new_status=Status.DONE)
        assert ticket.status == Status.DONE

    def test_delete_ticket(self, storage):
        ticket = storage.add(title="测试工单")
        assert ticket.id == 1
        storage.delete(ticket_id=1)
        with pytest.raises(TicketNotFoundError):
            storage.get(1)

    def test_delete_and_add_new_ticket(self, storage):
        """删除中间 id 后，新工单 id 不复用（AUTOINCREMENT 只增不减）"""
        storage.add(title="工单1")
        storage.add(title="工单2")
        storage.add(title="工单3")
        storage.delete(ticket_id=2)
        new_ticket = storage.add(title="工单4")
        assert new_ticket.id == 4

    def test_load_all_returns_all_tickets(self, storage):
        """load_all 应返回所有工单，按 id 升序"""
        storage.add(title="工单1")
        storage.add(title="工单2")
        storage.add(title="工单3")
        all_tickets = storage.load_all()
        assert len(all_tickets) == 3
        assert [t.id for t in all_tickets] == [1, 2, 3]


class TestSqlInjectionAndTransactions:
    def test_sql_injection_is_neutralized(self, storage):
        """参数化查询应把恶意字符串当普通数据，表不能被删"""
        malicious = "'; DROP TABLE tickets; --"
        storage.add(malicious)
        tickets = storage.load_all()
        assert len(tickets) == 1
        assert tickets[0].title == malicious
        # 表结构完好，还能继续正常 add
        storage.add("正常工单")
        assert len(storage.load_all()) == 2

    def test_rollback_discards_partial_changes(self, storage):
        """未 commit 就 rollback，半截数据不应留下"""
        storage.conn.execute(
            "INSERT INTO tickets (title, created_at) VALUES ('临时数据', '2026-01-01T00:00:00')"
        )
        storage.conn.rollback()
        assert storage.load_all() == []

    def test_with_conn_commits_on_success(self, storage):
        """with conn 正常退出会自动 commit"""
        with storage.conn:
            storage.conn.execute(
                "INSERT INTO tickets (title, created_at) VALUES ('数据', '2026-01-01T00:00:00')"
            )
        assert len(storage.load_all()) == 1
