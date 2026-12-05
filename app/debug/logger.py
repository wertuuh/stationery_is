"""DebugLogger: обёртка над logging, пишет в logs/debug.log."""
import logging

from app.config import LOG_PATH


class DebugLogger:
    """Единая точка журналирования (Ф-25). Уровни: DEBUG, INFO, ERROR."""

    _instance = None

    def __init__(self, path=LOG_PATH, name="stationery"):
        path.parent.mkdir(parents=True, exist_ok=True)
        self._log = logging.getLogger(name)
        self._log.setLevel(logging.DEBUG)
        self._log.propagate = False
        if not self._log.handlers:
            handler = logging.FileHandler(path, encoding="utf-8")
            handler.setFormatter(logging.Formatter(
                "%(asctime)s [%(levelname)s] %(message)s"))
            self._log.addHandler(handler)

    @classmethod
    def get(cls):
        """Общий экземпляр логгера для всего приложения."""
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def debug(self, msg):
        self._log.debug(msg)

    def info(self, msg):
        self._log.info(msg)

    def error(self, msg, exc_info=False):
        self._log.error(msg, exc_info=exc_info)
