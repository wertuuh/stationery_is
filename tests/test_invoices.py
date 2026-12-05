"""Тесты модуля «Накладные»: проведение, откат, неизменность проведённых."""
from types import SimpleNamespace

import pytest

from app.exceptions import (InsufficientStockError,
                            InvalidStatusTransitionError, ProductNotFoundError,
                            ValidationError)
from app.modules.catalog.service import CatalogService
from app.modules.invoices.service import InvoiceService


@pytest.fixture
def env(db):
    catalog = CatalogService(db)
    cat = catalog.add_category("Бумага")
    p1 = catalog.add_product("P-1", "Бумага", cat, "пачка", 100.0, 10, 2)
    p2 = catalog.add_product("P-2", "Ручка", cat, "шт", 50.0, 5, 1)
    with db.transaction():
        db.execute("INSERT INTO suppliers(name, supply_capacity) "
                   "VALUES ('Поставщик', 100)")
        db.execute("INSERT INTO departments(name, monthly_limit) "
                   "VALUES ('Отдел', 1000)")
    return SimpleNamespace(catalog=catalog, p1=p1, p2=p2, sup=1, dep=1,
                           inv=InvoiceService(db, catalog))


def stock(env, product_id):
    return env.catalog.get_product(product_id).stock_qty


def draft_in(env):
    return env.inv.create_invoice("in", supplier_id=env.sup)


def draft_out(env):
    return env.inv.create_invoice("out", department_id=env.dep)


def test_create_validates_header(env):
    with pytest.raises(ValidationError):
        env.inv.create_invoice("in")
    with pytest.raises(ValidationError):
        env.inv.create_invoice("out", department_id=999)
    with pytest.raises(ValidationError):
        env.inv.create_invoice("move")
    with pytest.raises(ValidationError):
        env.inv.create_invoice("in", supplier_id=env.sup, date="01.12.2026")


def test_numbers_are_sequential_by_type(env):
    a, b, c = draft_in(env), draft_in(env), draft_out(env)
    numbers = [env.inv.get_invoice(i).number for i in (a, b, c)]
    assert numbers == ["ПН-0001", "ПН-0002", "РН-0001"]
    assert env.inv.get_invoice(a).status == "draft"


def test_add_item_default_price_and_total(env):
    inv = draft_in(env)
    env.inv.add_item(inv, env.p1, 3)
    env.inv.add_item(inv, env.p2, 2, price=40)
    items = env.inv.list_items(inv)
    assert items[0].price == 100.0
    assert env.inv.get_invoice(inv).total == 3 * 100 + 2 * 40


def test_add_item_rejects_bad_input(env):
    inv = draft_in(env)
    for bad_qty in (0, -1):
        with pytest.raises(ValidationError):
            env.inv.add_item(inv, env.p1, bad_qty)
    with pytest.raises(ValidationError):
        env.inv.add_item(inv, env.p1, 1, price=-5)
    with pytest.raises(ProductNotFoundError):
        env.inv.add_item(inv, 999, 1)
    env.inv.add_item(inv, env.p1, 1)
    with pytest.raises(ValidationError):
        env.inv.add_item(inv, env.p1, 1)


def test_post_in_increases_stock(env):
    inv = draft_in(env)
    env.inv.add_item(inv, env.p1, 7)
    env.inv.post_invoice(inv)
    assert stock(env, env.p1) == 17
    assert env.inv.get_invoice(inv).status == "posted"


def test_post_out_decreases_stock(env):
    inv = draft_out(env)
    env.inv.add_item(inv, env.p1, 4)
    env.inv.post_invoice(inv)
    assert stock(env, env.p1) == 6


def test_post_out_stock_boundaries(env):
    exact = draft_out(env)
    env.inv.add_item(exact, env.p1, 10)
    env.inv.post_invoice(exact)
    assert stock(env, env.p1) == 0
    over = draft_out(env)
    env.inv.add_item(over, env.p2, 6)
    with pytest.raises(InsufficientStockError):
        env.inv.post_invoice(over)
    assert env.inv.get_invoice(over).status == "draft"


def test_post_rolls_back_all_items_on_shortage(env):
    inv = draft_out(env)
    env.inv.add_item(inv, env.p1, 3)
    env.inv.add_item(inv, env.p2, 6)
    with pytest.raises(InsufficientStockError):
        env.inv.post_invoice(inv)
    assert stock(env, env.p1) == 10
    assert stock(env, env.p2) == 5
    assert env.inv.get_invoice(inv).status == "draft"


def test_repeat_posting_rejected(env):
    inv = draft_in(env)
    env.inv.add_item(inv, env.p1, 1)
    env.inv.post_invoice(inv)
    with pytest.raises(InvalidStatusTransitionError):
        env.inv.post_invoice(inv)
    assert stock(env, env.p1) == 11


def test_posted_invoice_is_immutable(env):
    inv = draft_in(env)
    item = env.inv.add_item(inv, env.p1, 1)
    env.inv.post_invoice(inv)
    with pytest.raises(InvalidStatusTransitionError):
        env.inv.add_item(inv, env.p2, 1)
    with pytest.raises(InvalidStatusTransitionError):
        env.inv.update_item(item, 5, 10)
    with pytest.raises(InvalidStatusTransitionError):
        env.inv.delete_item(item)
    with pytest.raises(InvalidStatusTransitionError):
        env.inv.delete_invoice(inv)


def test_empty_invoice_cannot_be_posted(env):
    with pytest.raises(ValidationError):
        env.inv.post_invoice(draft_in(env))


def test_update_and_delete_items_in_draft(env):
    inv = draft_in(env)
    item = env.inv.add_item(inv, env.p1, 1)
    env.inv.update_item(item, 9, 80)
    assert env.inv.list_items(inv)[0].qty == 9
    env.inv.delete_item(item)
    assert env.inv.list_items(inv) == []
    env.inv.delete_invoice(inv)
    with pytest.raises(ValidationError):
        env.inv.get_invoice(inv)


def test_list_filters(env):
    a, b = draft_in(env), draft_out(env)
    env.inv.add_item(a, env.p1, 1)
    env.inv.post_invoice(a)
    assert [i.id for i in env.inv.list_invoices(inv_type="out")] == [b]
    assert [i.id for i in env.inv.list_invoices(status="posted")] == [a]
    assert len(env.inv.list_invoices()) == 2
