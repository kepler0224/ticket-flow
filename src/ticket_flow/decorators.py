import functools
import time
import logging
from typing import Any, Callable, TypeVar

F = TypeVar("F", bound=Callable[..., Any])

logger = logging.getLogger(__name__)


def retry(times: int = 3, delay: float = 0.5) -> Callable[[F], F]:
    """带参装饰器工厂：返回真正的装饰器"""
    def decorator(func: F) -> F:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            for attempt in range(1, times + 1):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    if attempt == times:
                        raise
                    logger.warning(f"第{attempt}次失败：{e}，{delay}秒后重试")
                    time.sleep(delay)
        return wrapper  # type: ignore[return-value]
    return decorator


def timing(func: F) -> F:
    """不带参装饰器"""
    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        start = time.perf_counter()
        result = func(*args, **kwargs)
        logger.info("%s 耗时 %.4f 秒", func.__name__, time.perf_counter() - start)
        return result
    return wrapper  # type: ignore[return-value]


def log_call(func: F) -> F:
    """不带参装饰器"""
    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        logger.info("调用 %s(args=%r, kwargs=%r)", func.__name__, args, kwargs)
        return func(*args, **kwargs)
    return wrapper  # type: ignore[return-value]