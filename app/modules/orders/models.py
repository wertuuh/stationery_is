"""Модели модуля «Заявки подразделений»."""
from dataclasses import dataclass


@dataclass
class Department:
    id: int
    name: str
    monthly_limit: float


@dataclass
class Order:
    id: int
    department_id: int
    department_name: str
    date: str
    status: str
    total_sum: float


@dataclass
class OrderItem:
    id: int
    order_id: int
    product_id: int
    article: str
    product_name: str
    unit: str
    qty: int
    price: float

    @property
    def amount(self):
        return self.qty * self.price
