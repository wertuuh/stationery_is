"""Модели модуля «Каталог товаров»."""
from dataclasses import dataclass


@dataclass
class Category:
    id: int
    name: str


@dataclass
class Product:
    id: int
    article: str
    name: str
    category_id: int
    category_name: str
    unit: str
    price: float
    stock_qty: int
    min_stock: int

    @property
    def is_low(self):
        """Остаток меньше минимального (Ф-4)."""
        return self.stock_qty < self.min_stock
