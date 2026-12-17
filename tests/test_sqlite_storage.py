import pytest
import inspect
from ticket_flow.models import Priority, Status
from ticket_flow.sqlite_storage import SqliteTicketStorage, transaction
from ticket_flow.storage import TicketNotFoundError, TicketStateError
from sqlite3 import IntegrityError
from ticket_flow.storage import StorageError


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

    def test_load_all_and_iter_ticket_is_consistent(self, storage):
        """测试load_all和iter_tickets返回的数据一致"""
        storage.add("测试工单1")
        storage.add("测试工单2")
        tickets_load_all = storage.load_all()
        count = 0
        for t in storage.iter_tickets():
            assert t == tickets_load_all[count]
            count += 1

    def test_iter_ticket_return_itertor(self, storage):
        """测试iter_ticket()返回的是一个生成器"""
        storage.add("测试工单1")
        storage.add("测试工单2")
        assert inspect.isgenerator(storage.iter_tickets()) is True

    def test_iterator_uses_less_memory_than_list(self, storage):
        """生成器比列表省内存：用 tracemalloc 对比两者峰值"""
        import tracemalloc

        # 先造 1 万条数据（在测量之前，不参与内存统计）
        rows = [(f"工单{i}", "open", "medium", "", "", "2026-01-01T00:00:00")
                for i in range(10_000)]
        storage.conn.executemany(
            "INSERT INTO tickets (title, status, priority, assignee, creator, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)", rows)
        storage.conn.commit()

        # 列表版：load_all 一次性把 1 万条全放进内存
        tracemalloc.start()
        storage.load_all()
        list_peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()

        # 生成器版：iter_tickets 逐个产出，内存不随数据量涨
        tracemalloc.start()
        count = sum(1 for _ in storage.iter_tickets())
        gen_peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()

        assert count == 10_000
        assert gen_peak < list_peak, f"生成器峰值 {gen_peak}B 应小于列表峰值 {list_peak}B"

class TestTransaction:
    def test_transaction_rolls_back_everything_on_failure(self, storage):
        with pytest.raises(IntegrityError):
            with transaction(storage.conn):
                # 第一条会成功
                storage.conn.execute(
                    "INSERT INTO tickets (title, created_at) VALUES ('会一起回滚', '2026-01-01T00:00:00')"
                )
                # 第二条故意违反非空约束，会失败
                storage.conn.execute(
                    "INSERT INTO tickets (title, created_at) VALUES (NULL, '2026-01-01T00:00:00')"
                )
        # 两条都没留下
        assert storage.load_all() == []
                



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
