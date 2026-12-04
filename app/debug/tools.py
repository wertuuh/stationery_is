"""Отладочные средства: декоратор @trace и контекстный менеджер Timer."""
import functools
import time

from app.debug.logger import DebugLogger


def trace(func):
    """Логирует вызов функции, аргументы, результат и время выполнения."""
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        log = DebugLogger.get()
        log.debug(f"CALL {func.__qualname__} args={args} kwargs={kwargs}")
        start = time.perf_counter()
        try:
            result = func(*args, **kwargs)
        except Exception as exc:
            log.error(f"FAIL {func.__qualname__}: "
                      f"{type(exc).__name__}: {exc}")
            raise
        ms = (time.perf_counter() - start) * 1000
        log.debug(f"RET  {func.__qualname__} -> {result!r} ({ms:.2f} мс)")
        return result
    return wrapper


class Timer:
    """with Timer('название'): ... замеряет время блока и пишет в лог."""

    def __init__(self, label):
        self.label = label
        self.elapsed = 0.0

    def __enter__(self):
        self._start = time.perf_counter()
        return self

    def __exit__(self, exc_type, exc, tb):
        self.elapsed = time.perf_counter() - self._start
        DebugLogger.get().info(
            f"TIMER {self.label}: {self.elapsed * 1000:.2f} мс")
        return False
