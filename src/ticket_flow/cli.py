"""TicketFlow 命令行入口：增删改查工单。

用法（src layout，用 `python -m` 运行包内模块）：
    uv run python -m ticket_flow.cli add "修复登录 500" --priority high --assignee zhangsan
    uv run python -m ticket_flow.cli list [--status open]
    uv run python -m ticket_flow.cli start 1
    uv run python -m ticket_flow.cli done 1
    uv run python -m ticket_flow.cli delete 1
"""

import argparse
import logging
import sys
import csv
from collections import Counter
import itertools

from .models import Priority, Status
from .storage import StorageError, TicketNotFoundError, TicketStateError
from .sqlite_storage import SqliteTicketStorage as TicketStorage

# 错误统一走 logging（默认写 stderr），正常结果用 print 写 stdout。
# 好处：stdout 是干净的命令输出，可以重定向/管道；stderr 是给人看的错误，
# 两者分开，也满足 W1「错误信息给人看、不退 traceback」的要求。
logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


def build_parser() -> argparse.ArgumentParser:
    """构造解析器：add / list / start / done / delete 五个子命令。

    核心知识点：`add_subparsers` 让一条命令分支出多个子命令，
    每个子命令有自己的一套参数；`choices` 在 argparse 层就拦住非法枚举值。
    """
    parser = argparse.ArgumentParser(
        prog="ticket-flow",
        description="CLI 工单管理器",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # add：新建工单
    p = sub.add_parser("add", help="新建工单")
    p.add_argument("title", help="工单标题")
    p.add_argument(
        "--priority",
        choices=[x.value for x in Priority],
        default=Priority.MEDIUM.value,
        help="优先级（默认 medium）",
    )
    p.add_argument("--assignee", default="", help="负责人")

    # list：列出工单，可按状态过滤
    p = sub.add_parser("list", help="列出工单")
    p.add_argument(
        "--status",
        choices=[x.value for x in Status],
        default=None,
        help="只显示指定状态",
    )

    # start / done / delete：都只吃一个位置参数 id（type=int 让 argparse 自动挡非整数）
    for name, help_text in (
        ("start", "开始处理工单"),
        ("done", "完成工单"),
        ("delete", "删除工单"),
    ):
        p = sub.add_parser(name, help=help_text)
        p.add_argument("id", type=int, help="工单 id")

    # export：导出工单到csv文件
    p = sub.add_parser("export", help="导出工单到csv文件")
    p.add_argument("--output", default="tickets.csv", help="输出文件路径")

    return parser

# def _cmd_export(args: argparse.Namespace, storage: TicketStorage) -> int:
#     """导出工单到csv文件"""
#     tickets = storage.load_all()
#     if not tickets:
#         print("（暂无工单）")
#         return 0
    
#     with open(args.output, "w", newline="", encoding="utf-8-sig") as f:
#         writer = csv.writer(f)
#         writer.writerow(["id", "title", "status", "priority", "assignee", "creator", "created_at"])
#         for t in tickets:
#             writer.writerow([t.id, t.title, t.status.value, t.priority.value, t.assignee, t.creator, t.created_at])
#     print(f"[OK] 导出 {len(tickets)} 条工单到 {args.output}")
#     return 0

def _cmd_export(args: argparse.Namespace, storage: TicketStorage) -> int:
    """流式导出工单到csv文件"""
    count = 0
    with open(args.output, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "title", "status", "priority", "assignee", "creator", "created_at"])
        for t in storage.iter_tickets():
            writer.writerow([t.id, t.title, t.status.value, t.priority.value, t.assignee, t.creator, t.created_at])
            count += 1
    print(f"[OK] 导出 {count} 条工单到 {args.output}")
    return 0


def _cmd_add(args: argparse.Namespace, storage: TicketStorage) -> int:
    if not args.title.strip():
        logger.error("标题不能为空")
        return 1
    ticket = storage.add(
        args.title,
        priority=Priority(args.priority),
        assignee=args.assignee,
    )
    print(f"[OK] 创建工单 #{ticket.id}")
    return 0


def _cmd_list(args: argparse.Namespace, storage: TicketStorage) -> int:
    tickets = storage.load_all()
    if args.status is not None:
        status = Status(args.status)
        tickets = [t for t in tickets if t.status is status]
    if not tickets:
        print("（暂无工单）")
        return 0
    print(f"{'id':<4} {'status':<12} {'priority':<12} {'title':<12}")
    for t in tickets:
        print(f"{t.id:<4} {t.status.value:<12} {t.priority.value:<12} {t.title:<12}")
    return 0


def _cmd_start(args: argparse.Namespace, storage: TicketStorage) -> int:
    storage.update_status(args.id, Status.IN_PROGRESS)
    print(f"[OK] #{args.id} -> in_progress")
    return 0


def _cmd_done(args: argparse.Namespace, storage: TicketStorage) -> int:
    storage.update_status(args.id, Status.DONE)
    print(f"[OK] #{args.id} -> done")
    return 0


def _cmd_delete(args: argparse.Namespace, storage: TicketStorage) -> int:
    storage.delete(args.id)
    print(f"[OK] 删除工单 #{args.id}")
    return 0

def _cmd_stats(args: argparse.Namespace, storage: TicketStorage) -> int:
    tickets = storage.iter_tickets()
    if not tickets:
        print("暂无工单")
        return 0
    by_status = Counter(t.status.value for t in tickets)
    by_priority = Counter(t.priority.value for t in tickets)
    by_assignee = Counter(t.assginee or "未指派" for t in tickets)

    print(f"共 {len(tickets)} 条工单")
    print("按状态：  ", dict(by_status))
    print("按优先级：", dict(by_priority))
    print("按负责人：", dict(by_assignee))

    # itertools.groupby：按状态分组，列出每组有哪些 id（要先按状态排序）
    tickets_sorted = sorted(tickets, key=lambda t: t.status.value)
    for status, group in itertools.groupby(tickets_sorted, key=lambda t: t.status.value):
        ids = [t.id for t in group]
        print(f"  {status}: {ids}")
    return 0


# 命令名 -> 处理函数。用字典分发代替一堆 if/elif，加新命令只需加一行。
_COMMANDS = {
    "add": _cmd_add,
    "list": _cmd_list,
    "start": _cmd_start,
    "done": _cmd_done,
    "delete": _cmd_delete,
    "export": _cmd_export,
    "stats":_cmd_stats,
}


def main(
    argv: list[str] | None = None,
    storage: TicketStorage | None = None,
) -> int:
    """命令行入口，返回进程退出码（0 成功，1 失败）。

    `storage` 参数是留给测试的注入点：测试传一个指向临时文件的 TicketStorage，
    就不会污染真实的 tickets.json。
    """
    args = build_parser().parse_args(argv)
    if storage is None:
        storage = TicketStorage()
    try:
        return _COMMANDS[args.command](args, storage)
    except (TicketNotFoundError, TicketStateError, StorageError) as e:
        # 只捕我们自己定义的业务异常：错误是给人看的，不往外抛 traceback。
        logger.error("%s", e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
