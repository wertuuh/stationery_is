"""Слой доступа к данным каталога: только SQL, без бизнес-правил."""
from app.modules.catalog.models import Category, Product

_SELECT = (
    "SELECT p.id, p.article, p.name, p.category_id, "
    "c.name AS category_name, p.unit, p.price, p.stock_qty, p.min_stock "
    "FROM products p JOIN categories c ON c.id = p.category_id"
)


def _to_product(row):
    return Product(**dict(row)) if row else None


class CatalogRepository:
    def __init__(self, db):
        self.db = db

    # --- категории ---
    def add_category(self, name):
        cur = self.db.execute("INSERT INTO categories(name) VALUES (?)",
                              (name,))
        return cur.lastrowid

    def get_category(self, category_id):
        row = self.db.query_one(
            "SELECT id, name FROM categories WHERE id = ?", (category_id,))
        return Category(**dict(row)) if row else None

    def get_category_by_name(self, name):
        row = self.db.query_one(
            "SELECT id, name FROM categories WHERE name = ?", (name,))
        return Category(**dict(row)) if row else None

    def list_categories(self):
        rows = self.db.query_all(
            "SELECT id, name FROM categories ORDER BY name")
        return [Category(**dict(r)) for r in rows]

    # --- товары ---
    def add_product(self, article, name, category_id, unit, price,
                    stock_qty, min_stock):
        cur = self.db.execute(
            "INSERT INTO products(article, name, category_id, unit, price, "
            "stock_qty, min_stock) VALUES (?,?,?,?,?,?,?)",
            (article, name, category_id, unit, price, stock_qty, min_stock))
        return cur.lastrowid

    def update_product(self, product_id, article, name, category_id, unit,
                       price, min_stock):
        self.db.execute(
            "UPDATE products SET article=?, name=?, category_id=?, unit=?, "
            "price=?, min_stock=? WHERE id=?",
            (article, name, category_id, unit, price, min_stock, product_id))

    def set_stock(self, product_id, stock_qty):
        self.db.execute("UPDATE products SET stock_qty=? WHERE id=?",
                        (stock_qty, product_id))

    def delete_product(self, product_id):
        self.db.execute("DELETE FROM products WHERE id=?", (product_id,))

    def get_product(self, product_id):
        return _to_product(self.db.query_one(
            _SELECT + " WHERE p.id = ?", (product_id,)))

    def get_by_article(self, article):
        return _to_product(self.db.query_one(
            _SELECT + " WHERE p.article = ?", (article,)))

    def list_products(self, category_id=None):
        if category_id is None:
            rows = self.db.query_all(_SELECT + " ORDER BY p.article")
        else:
            rows = self.db.query_all(
                _SELECT + " WHERE p.category_id = ? ORDER BY p.article",
                (category_id,))
        return [_to_product(r) for r in rows]

    def product_in_use(self, product_id):
        """Есть ли товар в позициях накладных или заявок."""
        row = self.db.query_one(
            "SELECT (SELECT COUNT(*) FROM invoice_items WHERE product_id=?)"
            " + (SELECT COUNT(*) FROM order_items WHERE product_id=?) AS n",
            (product_id, product_id))
        return row["n"] > 0
