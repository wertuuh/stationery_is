"""Отладочные средства: декоратор @trace и контекстный менеджер Timer."""
import functools
import time

from app.debug.logger import DebugLogger

MAX_VALUE_LEN = 80


def _short(value, limit=MAX_VALUE_LEN):
    """repr значения, обрезанный до limit символов (чтобы журнал читался)."""
    text = repr(value)
    return text if len(text) <= limit else text[:limit - 1] + "…"


def _is_method_call(func, args):
    """True, если первый аргумент - self (вызван метод класса)."""
    parts = func.__qualname__.split(".")
    in_class = len(parts) > 1 and parts[-2] != "<locals>"
    return in_class and bool(args) and hasattr(args[0], func.__name__)


def _format_args(args):
    items = [_short(arg) for arg in args]
    tail = "," if len(items) == 1 else ""
    return "(" + ", ".join(items) + tail + ")"


def _format_kwargs(kwargs):
    return "{" + ", ".join(f"{key!r}: {_short(val)}"
                           for key, val in kwargs.items()) + "}"


def trace(func):
    """Логирует вызов функции, аргументы, результат и время выполнения.

    Для методов аргумент self не печатается, длинные значения обрезаются.
    """
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        log = DebugLogger.get()
        shown = args[1:] if _is_method_call(func, args) else args
        log.debug(f"CALL {func.__qualname__} args={_format_args(shown)} "
                  f"kwargs={_format_kwargs(kwargs)}")
        start = time.perf_counter()
        try:
            result = func(*args, **kwargs)
        except Exception as exc:
            ms = (time.perf_counter() - start) * 1000
            log.error(f"FAIL {func.__qualname__}: "
                      f"{type(exc).__name__}: {exc} ({ms:.2f} мс)")
            raise
        ms = (time.perf_counter() - start) * 1000
        log.debug(f"RET  {func.__qualname__} -> {_short(result)} "
                  f"({ms:.2f} мс)")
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
