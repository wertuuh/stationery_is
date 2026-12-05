"""Тесты модуля «Каталог»: классы эквивалентности и граничные значения."""
import pytest

from app.exceptions import (DuplicateArticleError, InsufficientStockError,
                            ProductNotFoundError, ValidationError)
from app.modules.catalog.service import CatalogService
from app.validation import parse_int, parse_number


@pytest.fixture
def catalog(db):
    return CatalogService(db)


@pytest.fixture
def cat_id(catalog):
    return catalog.add_category("Бумага")


def make(catalog, cat_id, article="A-1", **kw):
    args = dict(name="Бумага А4", unit="пачка", price=450.0,
                stock_qty=10, min_stock=5)
    args.update(kw)
    return catalog.add_product(article, args["name"], cat_id, args["unit"],
                               args["price"], args["stock_qty"],
                               args["min_stock"])


def test_add_product_ok(catalog, cat_id):
    pid = make(catalog, cat_id)
    p = catalog.get_product(pid)
    assert (p.article, p.price, p.stock_qty) == ("A-1", 450.0, 10)
    assert p.category_name == "Бумага"


def test_duplicate_article_rejected(catalog, cat_id):
    make(catalog, cat_id)
    with pytest.raises(DuplicateArticleError):
        make(catalog, cat_id)


def test_negative_price_rejected(catalog, cat_id):
    with pytest.raises(ValidationError):
        make(catalog, cat_id, price=-1)


def test_zero_price_allowed(catalog, cat_id):
    assert make(catalog, cat_id, price=0) > 0


def test_empty_name_and_bad_category_rejected(catalog, cat_id):
    with pytest.raises(ValidationError):
        make(catalog, cat_id, name="   ")
    with pytest.raises(ValidationError):
        catalog.add_product("X", "Имя", 999, "шт", 1)


def test_negative_stock_rejected(catalog, cat_id):
    with pytest.raises(ValidationError):
        make(catalog, cat_id, stock_qty=-1)


def test_update_product_and_duplicate_check(catalog, cat_id):
    first = make(catalog, cat_id, "A-1")
    make(catalog, cat_id, "A-2")
    catalog.update_product(first, "A-1", "Новое имя", cat_id, "шт", 10, 2)
    assert catalog.get_product(first).name == "Новое имя"
    with pytest.raises(DuplicateArticleError):
        catalog.update_product(first, "A-2", "Имя", cat_id, "шт", 10, 2)


def test_search_by_article_name_category_case_insensitive(catalog, cat_id):
    make(catalog, cat_id, "BUM-1", name="Бумага А4")
    other = catalog.add_category("Ручки")
    make(catalog, other, "PEN-1", name="Ручка синяя")
    assert [p.article for p in catalog.search("bum")] == ["BUM-1"]
    assert [p.article for p in catalog.search("РУЧКА")] == ["PEN-1"]
    assert [p.article for p in catalog.search("ручки")] == ["PEN-1"]
    assert len(catalog.search("")) == 2
    assert catalog.search("нет такого") == []
    assert len(catalog.search("", category_id=other)) == 1


def test_delete_product(catalog, cat_id):
    pid = make(catalog, cat_id)
    catalog.delete_product(pid)
    with pytest.raises(ProductNotFoundError):
        catalog.get_product(pid)


def test_delete_used_product_rejected(catalog, cat_id, db):
    pid = make(catalog, cat_id)
    with db.transaction():
        db.execute("INSERT INTO invoices(number,type,date) "
                   "VALUES ('N1','in','2026-12-01')")
        db.execute("INSERT INTO invoice_items(invoice_id,product_id,qty,"
                   "price) VALUES (1,?,1,1)", (pid,))
    with pytest.raises(ValidationError):
        catalog.delete_product(pid)


def test_low_stock_boundary(catalog, cat_id):
    below = make(catalog, cat_id, "L-1", stock_qty=4, min_stock=5)
    equal = make(catalog, cat_id, "L-2", stock_qty=5, min_stock=5)
    zero = make(catalog, cat_id, "L-3", stock_qty=0, min_stock=0)
    low_ids = {p.id for p in catalog.low_stock_products()}
    assert low_ids == {below}
    assert equal not in low_ids and zero not in low_ids


def test_change_stock_boundaries(catalog, cat_id):
    pid = make(catalog, cat_id, stock_qty=10)
    assert catalog.change_stock(pid, 5) == 15
    assert catalog.change_stock(pid, -15) == 0
    with pytest.raises(InsufficientStockError):
        catalog.change_stock(pid, -1)
    assert catalog.get_product(pid).stock_qty == 0


def test_get_missing_product(catalog):
    with pytest.raises(ProductNotFoundError):
        catalog.get_product(12345)


def test_duplicate_category_rejected(catalog, cat_id):
    with pytest.raises(ValidationError):
        catalog.add_category("Бумага")


def test_parse_helpers():
    assert parse_number("12,5", "Цена") == 12.5
    assert parse_int(" 7 ", "Остаток") == 7
    for bad in ("abc", "", "-3"):
        with pytest.raises(ValidationError):
            parse_number(bad, "Цена")
    with pytest.raises(ValidationError):
        parse_int("1.5", "Остаток")
