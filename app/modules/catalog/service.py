"""Бизнес-логика каталога: проверки, поиск, изменение остатков."""
from app.debug.tools import trace
from app.exceptions import (DuplicateArticleError, InsufficientStockError,
                            ProductNotFoundError, ValidationError)
from app.modules.catalog.repository import CatalogRepository
from app.validation import check_int, check_number, clean_text


class CatalogService:
    def __init__(self, db):
        self.db = db
        self.repo = CatalogRepository(db)

    # --- категории (Ф-1) ---
    @trace
    def add_category(self, name):
        name = clean_text(name, "Название категории")
        if self.repo.get_category_by_name(name):
            raise ValidationError(f"Категория «{name}» уже существует")
        with self.db.transaction():
            return self.repo.add_category(name)

    def list_categories(self):
        return self.repo.list_categories()

    # --- товары (Ф-2) ---
    def _check_fields(self, article, name, category_id, unit, price,
                      min_stock):
        """Проверяет общие поля товара и возвращает очищенные значения."""
        article = clean_text(article, "Артикул")
        name = clean_text(name, "Наименование")
        unit = clean_text(unit, "Единица измерения")
        price = check_number(price, "Цена")
        min_stock = check_int(min_stock, "Минимальный остаток")
        if not self.repo.get_category(category_id):
            raise ValidationError("Категория не найдена")
        return article, name, unit, price, min_stock

    @trace
    def add_product(self, article, name, category_id, unit, price,
                    stock_qty=0, min_stock=0):
        article, name, unit, price, min_stock = self._check_fields(
            article, name, category_id, unit, price, min_stock)
        stock_qty = check_int(stock_qty, "Остаток")
        if self.repo.get_by_article(article):
            raise DuplicateArticleError(
                f"Товар с артикулом «{article}» уже существует")
        with self.db.transaction():
            return self.repo.add_product(article, name, category_id, unit,
                                         price, stock_qty, min_stock)

    @trace
    def update_product(self, product_id, article, name, category_id, unit,
                       price, min_stock):
        """Изменяет данные товара. Остаток меняется только накладными."""
        self.get_product(product_id)
        article, name, unit, price, min_stock = self._check_fields(
            article, name, category_id, unit, price, min_stock)
        other = self.repo.get_by_article(article)
        if other and other.id != product_id:
            raise DuplicateArticleError(
                f"Товар с артикулом «{article}» уже существует")
        with self.db.transaction():
            self.repo.update_product(product_id, article, name, category_id,
                                     unit, price, min_stock)

    @trace
    def delete_product(self, product_id):
        product = self.get_product(product_id)
        if self.repo.product_in_use(product_id):
            raise ValidationError(
                f"Нельзя удалить «{product.name}»: товар используется "
                "в накладных или заявках")
        with self.db.transaction():
            self.repo.delete_product(product_id)

    def get_product(self, product_id):
        product = self.repo.get_product(product_id)
        if product is None:
            raise ProductNotFoundError(f"Товар №{product_id} не найден")
        return product

    # --- поиск и выборки (Ф-3, Ф-4) ---
    def search(self, text="", category_id=None):
        """Поиск по артикулу, наименованию и названию категории.

        Сравнение без учёта регистра делаем в Python: LIKE в SQLite
        не различает регистр только для латиницы.
        """
        needle = (text or "").strip().casefold()
        products = self.repo.list_products(category_id)
        if not needle:
            return products
        return [p for p in products
                if needle in p.article.casefold()
                or needle in p.name.casefold()
                or needle in p.category_name.casefold()]

    def low_stock_products(self):
        return [p for p in self.repo.list_products() if p.is_low]

    # --- остаток (используется модулем «Накладные») ---
    @trace
    def change_stock(self, product_id, delta):
        """Изменяет остаток на delta. Отрицательный итог запрещён."""
        product = self.get_product(product_id)
        new_qty = product.stock_qty + delta
        if new_qty < 0:
            raise InsufficientStockError(
                f"Недостаточно товара «{product.name}»: на складе "
                f"{product.stock_qty}, требуется {-delta}")
        with self.db.transaction():
            self.repo.set_stock(product_id, new_qty)
        return new_qty
