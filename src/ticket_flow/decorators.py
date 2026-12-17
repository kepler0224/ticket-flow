import functools
import time
import logging

logger = logging.getLogger(__name__)

def retry(times=3, delay=0.5):
    """带参装饰器工厂：返回真正的装饰器"""
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in range(1, times + 1):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    if attempt == times:
                        raise
                    logger.warning(f"第{attempt}次失败：{e}，{delay}秒后重试")
                    time.sleep(delay)
        return wrapper
    return decorator

def timing(func):
    """不带参装饰器"""
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        start = time.perf_counter()
        result = func(*args, **kwargs)
        logger.info("%s 耗时 %.4f 秒", func.__name__, time.perf_counter() - start)
        return result
    return wrapper

def log_call(func):
    """不带参装饰器"""
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        logger.info("调用 %s(args=%r, kwargs=%r)", func.__name__, args, kwargs)
        return func(*args, **kwargs)
    return wrapper


