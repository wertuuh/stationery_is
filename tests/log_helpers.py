"""Помощник для тестов: перехват сообщений DebugLogger в памяти."""
import logging
from contextlib import contextmanager

from app.debug.logger import DebugLogger


class _ListHandler(logging.Handler):
    def __init__(self):
        super().__init__()
        self.lines = []

    def emit(self, record):
        self.lines.append(record.getMessage())


@contextmanager
def capture_log():
    """with capture_log() as lines: ... - lines содержит записи журнала."""
    DebugLogger.get()
    logger = logging.getLogger("stationery")
    handler = _ListHandler()
    logger.addHandler(handler)
    try:
        yield handler.lines
    finally:
        logger.removeHandler(handler)
