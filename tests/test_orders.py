"""Тесты модуля «Заявки»: лимит, статусы, связь с накладными."""
from types import SimpleNamespace

import pytest

from app.exceptions import (InsufficientStockError,
                            InvalidStatusTransitionError, LimitExceededError,
                            ProductNotFoundError, ValidationError)
from app.modules.catalog.service import CatalogService
from app.modules.invoices.service import InvoiceService
from app.modules.orders.service import OrderService


@pytest.fixture
def env(db):
    catalog = CatalogService(db)
    invoices = InvoiceService(db, catalog)
    cat = catalog.add_category("Бумага")
    p1 = catalog.add_product("P-1", "Бумага", cat, "пачка", 100.0, 50, 2)
    p2 = catalog.add_product("P-2", "Ручка", cat, "шт", 50.0, 5, 1)
    with db.transaction():
        db.execute("INSERT INTO departments(name, monthly_limit) "
                   "VALUES ('Бухгалтерия', 1000)")
        db.execute("INSERT INTO departments(name, monthly_limit) "
                   "VALUES ('Кадры', 1000)")
    return SimpleNamespace(db=db, catalog=catalog, invoices=invoices,
                           orders=OrderService(db, catalog, invoices),
                           p1=p1, p2=p2, d1=1, d2=2)


def stock(env, product_id):
    return env.catalog.get_product(product_id).stock_qty


def test_create_order_calculates_total(env):
    oid = env.orders.create_order(env.d1, [(env.p1, 2), (env.p2, 3)])
    order = env.orders.get_order(oid)
    assert order.status == "new"
    assert order.total_sum == 2 * 100 + 3 * 50
    assert len(env.orders.list_items(oid)) == 2


def test_create_rejects_bad_input(env):
    with pytest.raises(ValidationError):
        env.orders.create_order(env.d1, [])
    with pytest.raises(ValidationError):
        env.orders.create_order(env.d1, [(env.p1, 0)])
    with pytest.raises(ValidationError):
        env.orders.create_order(999, [(env.p1, 1)])
    with pytest.raises(ProductNotFoundError):
        env.orders.create_order(env.d1, [(999, 1)])
    with pytest.raises(ValidationError):
        env.orders.create_order(env.d1, [(env.p1, 1)], date="5.12.2026")


def test_duplicate_products_are_merged(env):
    oid = env.orders.create_order(env.d1, [(env.p1, 1), (env.p1, 2)])
    items = env.orders.list_items(oid)
    assert len(items) == 1 and items[0].qty == 3


def test_limit_below_equal_above(env):
    env.orders.create_order(env.d1, [(env.p1, 9)])
    env.orders.create_order(env.d1, [(env.p1, 1)])
    with pytest.raises(LimitExceededError):
        env.orders.create_order(env.d1, [(env.p2, 1)])
    assert len(env.orders.list_orders(env.d1)) == 2


def test_single_order_above_limit(env):
    with pytest.raises(LimitExceededError):
        env.orders.create_order(env.d1, [(env.p1, 11)])
    assert env.orders.list_orders() == []


def test_rejected_orders_do_not_use_limit(env):
    oid = env.orders.create_order(env.d1, [(env.p1, 10)])
    env.orders.reject(oid)
    assert env.orders.limit_info(env.d1)[1] == 0
    env.orders.create_order(env.d1, [(env.p1, 10)])


def test_limit_is_per_month_and_per_department(env):
    env.orders.create_order(env.d1, [(env.p1, 10)], date="2026-11-15")
    env.orders.create_order(env.d1, [(env.p1, 10)], date="2026-12-01")
    env.orders.create_order(env.d2, [(env.p1, 10)], date="2026-12-01")
    with pytest.raises(LimitExceededError):
        env.orders.create_order(env.d1, [(env.p1, 1)], date="2026-12-31")


def test_valid_status_transitions(env):
    a = env.orders.create_order(env.d1, [(env.p1, 1)])
    env.orders.approve(a)
    env.orders.fulfill(a)
    assert env.orders.get_order(a).status == "fulfilled"
    b = env.orders.create_order(env.d1, [(env.p1, 1)])
    env.orders.reject(b)
    assert env.orders.get_order(b).status == "rejected"


def test_invalid_status_transitions(env):
    new = env.orders.create_order(env.d1, [(env.p1, 1)])
    with pytest.raises(InvalidStatusTransitionError):
        env.orders.fulfill(new)
    approved = env.orders.create_order(env.d1, [(env.p1, 1)])
    env.orders.approve(approved)
    for action in (env.orders.approve, env.orders.reject):
        with pytest.raises(InvalidStatusTransitionError):
            action(approved)
    rejected = env.orders.create_order(env.d1, [(env.p1, 1)])
    env.orders.reject(rejected)
    for action in (env.orders.approve, env.orders.fulfill,
                   env.orders.reject):
        with pytest.raises(InvalidStatusTransitionError):
            action(rejected)
    env.orders.fulfill(approved)
    for action in (env.orders.approve, env.orders.reject,
                   env.orders.fulfill):
        with pytest.raises(InvalidStatusTransitionError):
            action(approved)


def test_approve_creates_linked_draft_invoice(env):
    oid = env.orders.create_order(env.d1, [(env.p1, 4), (env.p2, 2)])
    invoice_id = env.orders.approve(oid)
    invoice = env.invoices.get_invoice(invoice_id)
    assert (invoice.type, invoice.status) == ("out", "draft")
    assert invoice.order_id == oid and invoice.total == 500.0
    assert len(env.invoices.list_items(invoice_id)) == 2
    assert stock(env, env.p1) == 50


def test_fulfill_posts_invoice_and_writes_off_stock(env):
    oid = env.orders.create_order(env.d1, [(env.p1, 4), (env.p2, 2)])
    env.orders.approve(oid)
    env.orders.fulfill(oid)
    assert stock(env, env.p1) == 46 and stock(env, env.p2) == 3
    invoice = env.invoices.get_invoice_by_order(oid)
    assert invoice.status == "posted"


def test_fulfill_rolls_back_on_shortage(env):
    oid = env.orders.create_order(env.d1, [(env.p1, 4), (env.p2, 6)])
    env.orders.approve(oid)
    with pytest.raises(InsufficientStockError):
        env.orders.fulfill(oid)
    assert env.orders.get_order(oid).status == "approved"
    assert stock(env, env.p1) == 50 and stock(env, env.p2) == 5
    assert env.invoices.get_invoice_by_order(oid).status == "draft"


def test_approve_rechecks_limit(env):
    oid = env.orders.create_order(env.d1, [(env.p1, 9)])
    with env.db.transaction():
        env.db.execute("UPDATE departments SET monthly_limit = 500 "
                       "WHERE id = ?", (env.d1,))
    with pytest.raises(LimitExceededError):
        env.orders.approve(oid)
    assert env.orders.get_order(oid).status == "new"
    assert env.invoices.get_invoice_by_order(oid) is None


def test_list_filters(env):
    a = env.orders.create_order(env.d1, [(env.p1, 1)])
    b = env.orders.create_order(env.d2, [(env.p1, 1)])
    env.orders.reject(b)
    assert [o.id for o in env.orders.list_orders(department_id=env.d1)] == [a]
    assert [o.id for o in env.orders.list_orders(status="rejected")] == [b]
    assert len(env.orders.list_orders()) == 2
