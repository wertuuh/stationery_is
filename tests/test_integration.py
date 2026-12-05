"""Интеграционные тесты: сквозные сценарии через несколько модулей."""
from types import SimpleNamespace

import pytest

from app.exceptions import InsufficientStockError, LimitExceededError
from app.modules.catalog.service import CatalogService
from app.modules.invoices.service import InvoiceService
from app.modules.orders.service import OrderService
from app.modules.reports.service import ReportService


@pytest.fixture
def env(db):
    catalog = CatalogService(db)
    invoices = InvoiceService(db, catalog)
    cat = catalog.add_category("Канцтовары")
    p1 = catalog.add_product("P-1", "Бумага", cat, "пачка", 100.0, 50, 10)
    p2 = catalog.add_product("P-2", "Ручка", cat, "шт", 50.0, 5, 3)
    with db.transaction():
        db.execute("INSERT INTO departments(name, monthly_limit) "
                   "VALUES ('Бухгалтерия', 1000)")
        db.execute("INSERT INTO suppliers(name, supply_capacity) "
                   "VALUES ('Канцопт', 100)")
    return SimpleNamespace(db=db, catalog=catalog, invoices=invoices,
                           orders=OrderService(db, catalog, invoices),
                           reports=ReportService(db, catalog),
                           p1=p1, p2=p2, dept=1, supplier=1)


def stock(env, product_id):
    return env.catalog.get_product(product_id).stock_qty


def test_order_to_invoice_to_stock(env):
    """Заявка -> утверждение -> накладная -> исполнение -> остаток."""
    oid = env.orders.create_order(env.dept, [(env.p1, 2), (env.p2, 3)])
    env.orders.approve(oid)
    invoice = env.invoices.get_invoice_by_order(oid)
    assert invoice.status == "draft" and invoice.type == "out"
    assert invoice.total == env.orders.get_order(oid).total_sum == 350
    assert stock(env, env.p1) == 50 and stock(env, env.p2) == 5
    env.orders.fulfill(oid)
    assert env.orders.get_order(oid).status == "fulfilled"
    assert env.invoices.get_invoice(invoice.id).status == "posted"
    assert stock(env, env.p1) == 48 and stock(env, env.p2) == 2


def test_limit_refusal_leaves_no_traces(env):
    """Отказ по лимиту: ни заявки, ни накладной, остатки прежние."""
    with pytest.raises(LimitExceededError):
        env.orders.create_order(env.dept, [(env.p1, 11)])
    assert env.orders.list_orders() == []
    assert env.invoices.list_invoices() == []
    assert stock(env, env.p1) == 50


def test_shortage_then_receipt_then_fulfill(env):
    """Нехватка остатка -> приход товара -> успешное исполнение заявки."""
    oid = env.orders.create_order(env.dept, [(env.p2, 8)])
    env.orders.approve(oid)
    with pytest.raises(InsufficientStockError):
        env.orders.fulfill(oid)
    assert env.orders.get_order(oid).status == "approved"
    assert stock(env, env.p2) == 5
    receipt = env.invoices.create_invoice("in", supplier_id=env.supplier)
    env.invoices.add_item(receipt, env.p2, 10)
    env.invoices.post_invoice(receipt)
    assert stock(env, env.p2) == 15
    env.orders.fulfill(oid)
    assert env.orders.get_order(oid).status == "fulfilled"
    assert stock(env, env.p2) == 7


def test_low_stock_flag_after_write_off(env):
    """После списания товар попадает в список «требует пополнения»."""
    assert env.p2 not in [p.id for p in env.catalog.low_stock_products()]
    oid = env.orders.create_order(env.dept, [(env.p2, 3)])
    env.orders.approve(oid)
    env.orders.fulfill(oid)
    assert stock(env, env.p2) == 2
    assert env.p2 in [p.id for p in env.catalog.low_stock_products()]


def test_order_to_report(env):
    """Заявка -> накладная -> остаток -> отчёты (остатки и движение)."""
    oid = env.orders.create_order(env.dept, [(env.p1, 4), (env.p2, 3)])
    env.orders.approve(oid)
    env.orders.fulfill(oid)
    stock_rows = {r[0]: r for r in env.reports.stock_report().rows}
    assert stock_rows["P-1"][4] == 46 and stock_rows["P-2"][4] == 2
    assert stock_rows["P-2"][-1] == "требует пополнения"
    today = env.orders.get_order(oid).date
    moves = {r[0]: r for r in env.reports.movement_report(today, today).rows}
    assert (moves["P-1"][3], moves["P-1"][5], moves["P-1"][6]) == (50, 4, 46)
    assert (moves["P-2"][3], moves["P-2"][5], moves["P-2"][6]) == (5, 3, 2)
    orders = {r[0]: r for r in env.reports.orders_report(today, today).rows}
    assert orders["Бухгалтерия"][4] == 1       # одна исполненная заявка
