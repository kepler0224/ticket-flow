"""内存基准：对比 load_all（列表）vs iter_tickets（生成器）的峰值内存。

用法（默认 10 万条，可传数量参数）：
    uv run python -m ticket_flow.scripts.benchmark_memory
    uv run python -m ticket_flow.scripts.benchmark_memory 50000
"""

import sys
import tempfile
import tracemalloc
from collections.abc import Iterator
from pathlib import Path
from typing import Callable

from ticket_flow.sqlite_storage import SqliteTicketStorage


def peak_memory(fn: Callable[[], object]) -> int:
    """跑 fn，返回执行期间 Python 内存峰值（字节）。"""
    tracemalloc.start()
    fn()
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return peak


def main(argv: list[str]) -> int:
    n = int(argv[0]) if argv else 100_000

    # 用临时文件，不污染真实的 tickets.db
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    db_path = Path(tmp.name)
    storage = SqliteTicketStorage(db_path)

    # 造 n 条数据（测量之前，不参与统计）
    def gen_rows(n: int) -> Iterator[tuple[str, ...]]:
        for i in range(n):
            row = f"工单{i}", "open", "medium", "", "", "2026-01-01T00:00:00"
            yield row
    
    storage.conn.executemany(
        "INSERT INTO tickets (title, status, priority, assignee, creator, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?)", gen_rows(n))
    storage.conn.commit()

    list_peak = peak_memory(lambda: storage.load_all())
    gen_peak = peak_memory(lambda: sum(1 for _ in storage.iter_tickets()))

    print(f"{n} 条工单：")
    print(f"  列表版（load_all）峰值：{list_peak / 1024 / 1024:.2f} MB")
    print(f"  生成器版（iter_tickets）峰值：{gen_peak / 1024:.2f} KB")

    storage.conn.close()
    db_path.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
