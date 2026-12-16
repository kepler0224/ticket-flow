import pytest

from ticket_flow.cli import main
from ticket_flow.models import Priority, Status
# from ticket_flow.storage import TicketStorage
from ticket_flow.sqlite_storage import SqliteTicketStorage as TicketStorage


def test_help_exits_cleanly():
    """--help 应打印帮助并以退出码 0 结束"""
    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0


def test_add_empty_title_rejected(tmp_path, caplog):
    """空标题（含纯空格）应被拒绝，退出码 1"""
    storage = TicketStorage(tmp_path / "tickets.db")
    assert main(["add", "   "], storage) == 1
    assert "标题不能为空" in caplog.text


def test_add_then_list(tmp_path, capsys):
    """add 后 list 能看到这条工单，且 [OK] 提示正确"""
    storage = TicketStorage(tmp_path / "tickets.db")
    code = main(["add", "修复登录 500", "--priority", "high", "--assignee", "张三"], storage)
    assert code == 0
    out = capsys.readouterr().out
    assert "[OK] 创建工单 #1" in out

    assert main(["list"], storage) == 0
    listed = capsys.readouterr().out
    assert "修复登录 500" in listed
    assert "high" in listed


def test_add_persists_with_correct_fields(tmp_path):
    """add 落盘后字段正确：默认 status=open，priority 按参数解析"""
    storage = TicketStorage(tmp_path / "tickets.db")
    main(["add", "任务", "--priority", "high"], storage)
    ticket = storage.load_all()[0]
    assert ticket.title == "任务"
    assert ticket.priority is Priority.HIGH
    assert ticket.status is Status.OPEN


def test_start_done_flow(tmp_path):
    """start/done 按状态机流转：open -> in_progress -> done"""
    storage = TicketStorage(tmp_path / "tickets.db")
    main(["add", "任务"], storage)
    assert main(["start", "1"], storage) == 0
    assert storage.get(1).status is Status.IN_PROGRESS
    assert main(["done", "1"], storage) == 0
    assert storage.get(1).status is Status.DONE


def test_delete_removes(tmp_path):
    storage = TicketStorage(tmp_path / "tickets.db")
    main(["add", "任务"], storage)
    assert main(["delete", "1"], storage) == 0
    assert storage.load_all() == []


def test_not_found_returns_nonzero(tmp_path, caplog):
    """操作不存在的 id 应退出码 1，错误信息友好"""
    storage = TicketStorage(tmp_path / "tickets.db")
    assert main(["start", "999"], storage) == 1
    assert "找不到" in caplog.text


def test_illegal_transition_returns_nonzero(tmp_path, caplog):
    """open 直接 done 是非法流转，应退出码 1"""
    storage = TicketStorage(tmp_path / "tickets.db")
    main(["add", "任务"], storage)
    assert main(["done", "1"], storage) == 1
    assert "非法状态流转" in caplog.text

def test_export_creates_csv(tmp_path, caplog):
    """export 命令应创建CSV文件，内容包含工单数据"""
    storage = TicketStorage(tmp_path / "tickets.db")
    main(["add", "任务1"], storage)
    main(["add", "任务2"], storage)
    output_file = tmp_path / "tickets.csv"
    assert main(["export", "--output", str(output_file)], storage) == 0
    assert output_file.exists()
    content = output_file.read_text(encoding="utf-8-sig")
    assert "任务1" in content
    assert "任务2" in content

    