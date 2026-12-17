"""functools.lru_cache 学习 demo（W3 Step 5 最后一个知识点）。

lru_cache 是 functools 里的装饰器，把「纯函数」的结果按参数缓存起来：
- 相同参数再次调用 → 直接返回缓存结果，不重新执行函数体。
- LRU = Least Recently Used，缓存满时会淘汰最久没被用到的项。
- 前提：函数是纯函数（同样输入必然同样输出、无副作用），且参数可哈希。

注意：单机工单系统里 lru_cache 很难找到自然用途，这里用 demo 学会它即可，
它真正派上用场是 W10 缓存热点查询的时候。
"""

from functools import lru_cache


def test_lru_cache_returns_cached_result():
    """相同参数第二次调用，函数体不会重新执行"""
    calls = {"n": 0}

    @lru_cache(maxsize=None)
    def status_label(value: str) -> str:
        calls["n"] += 1  # 记录函数体真正执行的次数
        return {"open": "待处理", "in_progress": "进行中", "done": "已完成"}[value]

    assert status_label("open") == "待处理"
    assert status_label("open") == "待处理"   # 第二次命中缓存，函数体没跑
    assert calls["n"] == 1                    # 所以只执行了 1 次

    assert status_label("done") == "已完成"   # 新参数，会真正执行一次
    assert calls["n"] == 2


def test_lru_cache_info_reports_hits_and_misses():
    """cache_info() 能查看命中 / 未命中 / 当前缓存大小"""

    @lru_cache(maxsize=None)
    def double(x: int) -> int:
        return x * 2

    double(1)   # miss（未命中，真正执行）
    double(1)   # hit（命中缓存）
    double(2)   # miss

    info = double.cache_info()
    assert info.hits == 1
    assert info.misses == 2
    assert info.currsize == 2
