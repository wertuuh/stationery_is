"""Timer в рабочих операциях: проведение, исполнение заявки, отчёты."""
from types import SimpleNamespace

import pytest

from app.modules.catalog.service import CatalogService
from app.modules.invoices.service import InvoiceService
from app.modules.orders.service import OrderService
from app.modules.reports.service import ReportService
from tests.log_helpers import capture_log


@pytest.fixture
def env(db):
    catalog = CatalogService(db)
    invoices = InvoiceService(db, catalog)
    cat = catalog.add_category("Канцтовары")
    p1 = catalog.add_product("P-1", "Бумага", cat, "пачка", 100.0, 50, 10)
    with db.transaction():
        db.execute("INSERT INTO departments(name, monthly_limit) "
                   "VALUES ('Бухгалтерия', 1000)")
    return SimpleNamespace(catalog=catalog, invoices=invoices,
                           orders=OrderService(db, catalog, invoices),
                           reports=ReportService(db, catalog),
                           p1=p1, dept=1)


def timers(lines):
    return [line for line in lines if line.startswith("TIMER")]


def test_post_invoice_writes_timer(env):
    invoice_id = env.invoices.create_invoice("out", department_id=env.dept)
    env.invoices.add_item(invoice_id, env.p1, 2)
    with capture_log() as lines:
        env.invoices.post_invoice(invoice_id)
    assert any("Проведение накладной" in line for line in timers(lines))


def test_fulfill_order_writes_timer(env):
    order_id = env.orders.create_order(env.dept, [(env.p1, 2)])
    env.orders.approve(order_id)
    with capture_log() as lines:
        env.orders.fulfill(order_id)
    assert any("Исполнение заявки" in line for line in timers(lines))


def test_reports_write_timers(env):
    with capture_log() as lines:
        env.reports.stock_report()
        env.reports.movement_report("2026-12-01", "2026-12-31")
        env.reports.orders_report("2026-12-01", "2026-12-31")
    text = "\n".join(timers(lines))
    assert "Отчёт: остатки" in text
    assert "Отчёт: движение" in text
    assert "Отчёт: заявки" in text
