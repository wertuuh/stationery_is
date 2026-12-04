"""Подключение к SQLite и управление транзакциями."""
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from app.config import DB_PATH, SCHEMA_PATH


class Database:
    """Обёртка над sqlite3: одно соединение, транзакции через with."""

    def __init__(self, path=DB_PATH):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self._depth = 0

    def init_schema(self):
        """Создаёт таблицы, если их ещё нет."""
        sql = Path(SCHEMA_PATH).read_text(encoding="utf-8")
        self.conn.executescript(sql)

    @contextmanager
    def transaction(self):
        """Транзакция: commit при успехе, rollback при любом исключении.

        Вложенные вызовы участвуют во внешней транзакции, поэтому
        сервисы могут вызывать друг друга без потери атомарности.
        """
        self._depth += 1
        try:
            yield self.conn
        except BaseException:
            if self._depth == 1:
                self.conn.rollback()
            raise
        else:
            if self._depth == 1:
                self.conn.commit()
        finally:
            self._depth -= 1

    def execute(self, sql, params=()):
        return self.conn.execute(sql, params)

    def query_all(self, sql, params=()):
        return self.conn.execute(sql, params).fetchall()

    def query_one(self, sql, params=()):
        return self.conn.execute(sql, params).fetchone()

    def close(self):
        self.conn.close()
