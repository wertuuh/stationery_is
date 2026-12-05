"""Проверка каркаса: схема, тестовые данные, транзакции, отладка."""
import sqlite3

import pytest

from app.db.seed import seed_demo, SUPPLIERS, DEMO_DEMAND
from app.debug.tools import Timer, trace


def test_schema_creates_all_tables(db):
    names = {r["name"] for r in db.query_all(
        "SELECT name FROM sqlite_master WHERE type='table'")}
    expected = {"categories", "products", "suppliers", "departments",
                "orders", "order_items", "invoices", "invoice_items",
                "transport_costs"}
    assert expected <= names


def test_seed_fills_once(db):
    assert seed_demo(db) is True
    assert seed_demo(db) is False
    assert db.query_one("SELECT COUNT(*) c FROM products")["c"] == 18
    assert db.query_one("SELECT COUNT(*) c FROM departments")["c"] == 4
    assert db.query_one("SELECT COUNT(*) c FROM transport_costs")["c"] == 12


def test_demo_transport_problem_is_balanced():
    assert sum(s[1] for s in SUPPLIERS) == sum(DEMO_DEMAND)


def test_article_is_unique(db):
    seed_demo(db)
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO products(article,name,category_id,unit,price)"
                   " VALUES ('BUM-001','x',1,'шт',1)")


def test_negative_stock_is_rejected(db):
    seed_demo(db)
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("UPDATE products SET stock_qty = -1 WHERE id = 1")


def test_transaction_rolls_back_on_error(db):
    with pytest.raises(RuntimeError):
        with db.transaction():
            db.execute("INSERT INTO categories(name) VALUES ('Тест')")
            raise RuntimeError("сбой")
    assert db.query_one("SELECT COUNT(*) c FROM categories")["c"] == 0


def test_nested_transaction_commits_once(db):
    with db.transaction():
        with db.transaction():
            db.execute("INSERT INTO categories(name) VALUES ('А')")
    assert db.query_one("SELECT COUNT(*) c FROM categories")["c"] == 1


def test_trace_and_timer_work():
    @trace
    def add(a, b):
        return a + b

    with Timer("sum") as t:
        assert add(2, 3) == 5
    assert t.elapsed >= 0
