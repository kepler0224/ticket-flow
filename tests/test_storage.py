import pytest

from ticket_flow.models import Priority, Status
from ticket_flow.storage import (
    StorageError,
    TicketNotFoundError,
    TicketStateError,
    TicketStorage,
)


@pytest.fixture
def storage(tmp_path):
    """每个测试用例使用独立的临时文件，测试之间互不影响。

    tmp_path 是 pytest 内置 fixture，指向本次测试专属的临时目录；
    测试结束后 pytest 会自动删除它，所以无需手写清理代码。

    yield 之前的代码 = 每个测试前的初始化（setup）
    yield 之后的代码 = 每个测试后的清理（teardown），例如关闭数据库连接等
    """
    ts = TicketStorage(tmp_path / "tickets.json")
    yield ts


class TestTicketErrorHandling:
    def test_get_nonexistent_raises(self, storage):
        """获取不存在的工单应抛出 TicketNotFoundError"""
        with pytest.raises(TicketNotFoundError):
            storage.get(999)

    def test_open_to_done_is_illegal(self, storage):
        """OPEN 直接跳到 DONE 属于非法流转"""
        storage.add(title="测试工单1")
        with pytest.raises(TicketStateError):
            storage.update_status(ticket_id=1, new_status=Status.DONE)

    def test_in_progress_back_to_open_is_illegal(self, storage):
        """IN_PROGRESS 退回 OPEN 属于非法流转"""
        storage.add(title="测试工单2")
        storage.update_status(ticket_id=1, new_status=Status.IN_PROGRESS)
        with pytest.raises(TicketStateError):
            storage.update_status(ticket_id=1, new_status=Status.OPEN)

    def test_update_nonexistent_raises_not_found(self, storage):
        """更新不存在的工单应抛出 TicketNotFoundError"""
        with pytest.raises(TicketNotFoundError):
            storage.update_status(ticket_id=1, new_status=Status.IN_PROGRESS)

    def test_corrupted_file_raises_storage_error(self, storage):
        """文件损坏时应抛出 StorageError，而不是静默返回或崩溃"""
        storage.path.write_text("{ 这不是合法 JSON", encoding="utf-8")
        with pytest.raises(StorageError):
            storage.load_all()


class TestTicketStorage:
    def test_add_and_get(self, storage):
        ticket = storage.add(title="修 bug", priority=Priority.HIGH, assignee="张三")
        assert ticket.id == 1
        loaded = storage.get(1)
        assert loaded.title == "修 bug"
        assert loaded.priority is Priority.HIGH
        assert loaded.assignee == "张三"
        assert loaded.status is Status.OPEN

    def test_next_id_starts_at_one(self, storage):
        tickets = storage.load_all()
        assert storage.next_id(tickets) == 1

    def test_next_id_increments(self, storage):
        storage.add(title="a")
        storage.add(title="b")
        tickets = storage.load_all()
        assert storage.next_id(tickets) == 3

    def test_update_status_happy_path(self, storage):
        storage.add(title="a")
        storage.update_status(ticket_id=1, new_status=Status.IN_PROGRESS)
        assert storage.get(1).status is Status.IN_PROGRESS
        storage.update_status(ticket_id=1, new_status=Status.DONE)
        assert storage.get(1).status is Status.DONE

    def test_delete(self, storage):
        storage.add(title="a")
        storage.delete(1)
        with pytest.raises(TicketNotFoundError):
            storage.get(1)
