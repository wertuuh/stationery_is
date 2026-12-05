"""Общие фикстуры: временная БД для каждого теста."""
import pytest

from app.db.database import Database


@pytest.fixture
def db(tmp_path):
    database = Database(tmp_path / "test.db")
    database.init_schema()
    yield database
    database.close()
