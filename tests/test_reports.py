"""Тесты модуля «Отчётность»: остатки, движение, заявки, CSV."""
import csv
from types import SimpleNamespace

import pytest

from app.exceptions import ValidationError
from app.modules.catalog.service import CatalogService
from app.modules.invoices.service import InvoiceService
from app.modules.orders.service import OrderService
from app.modules.reports.export import write_csv
from app.modules.reports.service import LOW, NORMAL, ReportService


@pytest.fixture
def env(db):
    catalog = CatalogService(db)
    invoices = InvoiceService(db, catalog)
    cat = catalog.add_category("Канцтовары")
    p1 = catalog.add_product("P-1", "Бумага", cat, "пачка", 100.0, 10, 5)
    p2 = catalog.add_product("P-2", "Ручка", cat, "шт", 50.5, 2, 5)
    with db.transaction():
        db.execute("INSERT INTO departments(name, monthly_limit) "
                   "VALUES ('Бухгалтерия', 100000)")
        db.execute("INSERT INTO departments(name, monthly_limit) "
                   "VALUES ('Кадры', 100000)")
        db.execute("INSERT INTO suppliers(name, supply_capacity) "
                   "VALUES ('Канцопт', 100)")
    return SimpleNamespace(db=db, catalog=catalog, invoices=invoices,
                           orders=OrderService(db, catalog, invoices),
                           reports=ReportService(db, catalog),
                           p1=p1, p2=p2)


def post(env, inv_type, product_id, qty, date):
    """Создаёт и проводит накладную с одной позицией."""
    if inv_type == "in":
        inv = env.invoices.create_invoice("in", supplier_id=1, date=date)
    else:
        inv = env.invoices.create_invoice("out", department_id=1, date=date)
    env.invoices.add_item(inv, product_id, qty)
    env.invoices.post_invoice(inv)
    return inv


def test_stock_report_flags_low_stock(env):
    report = env.reports.stock_report()
    by_article = {row[0]: row for row in report.rows}
    assert len(report.rows) == 2
    assert by_article["P-1"][-1] == NORMAL and by_article["P-1"][4] == 10
    assert by_article["P-2"][-1] == LOW
    assert by_article["P-1"][2] == "Канцтовары"
    assert "требуют пополнения: 1" in report.note


def test_movement_report_for_period(env):
    post(env, "in", env.p1, 20, "2026-11-05")
    post(env, "out", env.p1, 5, "2026-11-10")
    post(env, "out", env.p1, 4, "2026-12-03")     # после периода
    draft = env.invoices.create_invoice("in", supplier_id=1,
                                        date="2026-11-15")
    env.invoices.add_item(draft, env.p1, 99)       # черновик не учитывается
    report = env.reports.movement_report("2026-11-01", "2026-11-30")
    row = {r[0]: r for r in report.rows}["P-1"]
    # начало, приход, расход, конец
    assert (row[3], row[4], row[5], row[6]) == (10, 20, 5, 25)
    assert env.catalog.get_product(env.p1).stock_qty == 21


def test_movement_report_period_boundaries_inclusive(env):
    post(env, "in", env.p1, 7, "2026-11-01")
    post(env, "out", env.p1, 3, "2026-11-30")
    row = {r[0]: r for r in env.reports.movement_report(
        "2026-11-01", "2026-11-30").rows}["P-1"]
    assert row[4] == 7 and row[5] == 3


def test_movement_report_empty_period(env):
    post(env, "in", env.p1, 20, "2026-11-05")
    report = env.reports.movement_report("2026-10-01", "2026-10-31")
    row = {r[0]: r for r in report.rows}["P-1"]
    assert row[4] == 0 and row[5] == 0
    assert row[3] == row[6] == 10      # остаток до прихода


def test_period_validation(env):
    with pytest.raises(ValidationError):
        env.reports.movement_report("2026-11-30", "2026-11-01")
    with pytest.raises(ValidationError):
        env.reports.movement_report("30.11.2026", "2026-11-30")
    with pytest.raises(ValidationError):
        env.reports.orders_report("", "2026-11-30")


def test_orders_report_by_department_and_status(env):
    o1 = env.orders.create_order(1, [(env.p1, 2)], date="2026-11-03")
    o2 = env.orders.create_order(1, [(env.p1, 1)], date="2026-11-04")
    env.orders.create_order(1, [(env.p1, 1)], date="2026-11-05")
    env.orders.approve(o1)
    env.orders.fulfill(o1)
    env.orders.reject(o2)
    env.orders.create_order(1, [(env.p1, 5)], date="2026-12-01")  # вне периода
    report = env.reports.orders_report("2026-11-01", "2026-11-30")
    rows = {r[0]: r for r in report.rows}
    # новые, утверждены, отклонены, исполнены, всего, сумма без отклонённых
    assert rows["Бухгалтерия"][1:] == (1, 0, 1, 1, 3, 300.0)
    assert rows["Кадры"][1:] == (0, 0, 0, 0, 0, 0.0)
    assert rows["Итого"][1:] == (1, 0, 1, 1, 3, 300.0)


def test_orders_report_department_filter(env):
    env.orders.create_order(2, [(env.p1, 1)], date="2026-11-03")
    report = env.reports.orders_report("2026-11-01", "2026-11-30", 2)
    assert [r[0] for r in report.rows] == ["Кадры", "Итого"]
    assert report.rows[0][5] == 1
    with pytest.raises(ValidationError):
        env.reports.orders_report("2026-11-01", "2026-11-30", 999)


def test_export_csv_content(env, tmp_path):
    report = env.reports.stock_report()
    path = tmp_path / "stock.csv"
    write_csv(report, path)
    raw = path.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")            # utf-8-sig для Excel
    with open(path, encoding="utf-8-sig", newline="") as file:
        rows = list(csv.reader(file, delimiter=";"))
    assert rows[0] == report.headers
    assert len(rows) == 1 + len(report.rows)
    assert rows[1][0] == "P-1" and rows[1][4] == "10"


def test_export_csv_decimal_comma_and_errors(env, tmp_path):
    env.orders.create_order(1, [(env.p2, 1)], date="2026-11-03")
    report = env.reports.orders_report("2026-11-01", "2026-11-30")
    path = tmp_path / "orders.csv"
    write_csv(report, path)
    assert "50,50" in path.read_text(encoding="utf-8-sig")
    with pytest.raises(ValidationError):
        write_csv(report, "")
    with pytest.raises(ValidationError):
        write_csv(report, tmp_path / "нет_такой_папки" / "x.csv")
