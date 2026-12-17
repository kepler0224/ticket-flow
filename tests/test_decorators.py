import logging

import pytest

from ticket_flow.decorators import log_call, retry, timing


class TestRetry:
    def test_succeeds_after_retries(self):
        """前 2 次失败、第 3 次成功：最终返回结果，且被调用 3 次"""
        calls = {"count": 0}

        @retry(times=3, delay=0)
        def flaky():
            calls["count"] += 1
            if calls["count"] < 3:
                raise ValueError("还没好")
            return "ok"

        assert flaky() == "ok"
        assert calls["count"] == 3

    def test_gives_up_after_max_retries(self):
        """一直失败时，重试到上限后抛出原异常"""
        calls = {"count": 0}

        @retry(times=2, delay=0)
        def always_fail():
            calls["count"] += 1
            raise ValueError("一直失败")

        with pytest.raises(ValueError):
            always_fail()
        assert calls["count"] == 2

    def test_preserves_function_name(self):
        """wraps 应保留原函数名"""

        @retry(times=2, delay=0)
        def my_func():
            return 1

        assert my_func.__name__ == "my_func"


class TestTiming:
    def test_returns_result(self):
        @timing
        def add(a, b):
            return a + b

        assert add(2, 3) == 5

    def test_preserves_function_name(self):
        @timing
        def my_func():
            return 1

        assert my_func.__name__ == "my_func"

    def test_logs_elapsed_time(self, caplog):
        caplog.set_level(logging.INFO)

        @timing
        def work():
            return "done"

        assert work() == "done"
        assert "耗时" in caplog.text


class TestLogCall:
    def test_returns_result(self):
        @log_call
        def add(a, b):
            return a + b

        assert add(2, 3) == 5

    def test_preserves_function_name(self):
        @log_call
        def my_func():
            return 1

        assert my_func.__name__ == "my_func"

    def test_logs_args(self, caplog):
        caplog.set_level(logging.INFO)

        @log_call
        def greet(name):
            return f"hi {name}"

        assert greet("张三") == "hi 张三"
        assert "greet" in caplog.text
        assert "张三" in caplog.text
