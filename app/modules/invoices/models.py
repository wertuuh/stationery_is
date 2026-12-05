"""Модели модуля «Накладные»."""
from dataclasses import dataclass


@dataclass
class Invoice:
    id: int
    number: str
    type: str
    date: str
    status: str
    supplier_id: int
    department_id: int
    order_id: int
    counterparty: str
    total: float


@dataclass
class InvoiceItem:
    id: int
    invoice_id: int
    product_id: int
    article: str
    product_name: str
    unit: str
    qty: int
    price: float

    @property
    def amount(self):
        return self.qty * self.price
