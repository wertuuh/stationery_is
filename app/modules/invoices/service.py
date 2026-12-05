"""Бизнес-логика накладных: черновик, позиции, атомарное проведение."""
from datetime import date as _date

from app.config import (INVOICE_DRAFT, INVOICE_IN, INVOICE_OUT,
                        INVOICE_POSTED)
from app.debug.tools import Timer, trace
from app.exceptions import InvalidStatusTransitionError, ValidationError
from app.modules.invoices.repository import InvoiceRepository
from app.validation import check_number, check_positive_int

_PREFIX = {INVOICE_IN: "ПН", INVOICE_OUT: "РН"}


class InvoiceService:
    def __init__(self, db, catalog):
        """catalog - CatalogService: остатки меняем только через него."""
        self.db = db
        self.catalog = catalog
        self.repo = InvoiceRepository(db)

    # --- создание (Ф-5) ---
    def _check_header(self, inv_type, supplier_id, department_id):
        if inv_type == INVOICE_IN:
            if not supplier_id or not self.repo.supplier_exists(supplier_id):
                raise ValidationError("Укажите поставщика")
        elif inv_type == INVOICE_OUT:
            if (not department_id
                    or not self.repo.department_exists(department_id)):
                raise ValidationError("Укажите подразделение")
        else:
            raise ValidationError("Неизвестный тип накладной")

    @staticmethod
    def _check_date(value):
        if value is None:
            return _date.today().isoformat()
        try:
            return _date.fromisoformat(value).isoformat()
        except (TypeError, ValueError):
            raise ValidationError(
                "Дата должна быть в формате ГГГГ-ММ-ДД") from None

    def _next_number(self, inv_type):
        seq = self.repo.count_by_type(inv_type) + 1
        number = f"{_PREFIX[inv_type]}-{seq:04d}"
        while self.repo.number_exists(number):
            seq += 1
            number = f"{_PREFIX[inv_type]}-{seq:04d}"
        return number

    @trace
    def create_invoice(self, inv_type, supplier_id=None, department_id=None,
                       date=None, order_id=None):
        """Создаёт накладную-черновик и возвращает её id."""
        self._check_header(inv_type, supplier_id, department_id)
        date = self._check_date(date)
        with self.db.transaction():
            number = self._next_number(inv_type)
            return self.repo.create_invoice(
                number, inv_type, date,
                supplier_id if inv_type == INVOICE_IN else None,
                department_id if inv_type == INVOICE_OUT else None,
                order_id)

    # --- чтение ---
    def get_invoice(self, invoice_id):
        invoice = self.repo.get_invoice(invoice_id)
        if invoice is None:
            raise ValidationError(f"Накладная №{invoice_id} не найдена")
        return invoice

    def get_invoice_by_order(self, order_id):
        """Накладная, созданная по заявке, или None."""
        return self.repo.get_by_order(order_id)

    def list_invoices(self, inv_type=None, status=None):
        return self.repo.list_invoices(inv_type, status)

    def list_items(self, invoice_id):
        return self.repo.list_items(invoice_id)

    def list_suppliers(self):
        return self.repo.list_suppliers()

    def list_departments(self):
        return self.repo.list_departments()

    # --- позиции черновика (Ф-6, Ф-8) ---
    def _get_draft(self, invoice_id):
        invoice = self.get_invoice(invoice_id)
        if invoice.status != INVOICE_DRAFT:
            raise InvalidStatusTransitionError(
                f"Накладная {invoice.number} проведена, изменять её нельзя")
        return invoice

    def _get_item(self, item_id):
        item = self.repo.get_item(item_id)
        if item is None:
            raise ValidationError(f"Позиция №{item_id} не найдена")
        return item

    @trace
    def add_item(self, invoice_id, product_id, qty, price=None):
        self._get_draft(invoice_id)
        product = self.catalog.get_product(product_id)
        qty = check_positive_int(qty, "Количество")
        price = product.price if price is None else check_number(
            price, "Цена")
        if self.repo.item_exists(invoice_id, product_id):
            raise ValidationError(
                f"Товар «{product.name}» уже есть в накладной, "
                "измените количество в существующей позиции")
        with self.db.transaction():
            return self.repo.add_item(invoice_id, product_id, qty, price)

    @trace
    def update_item(self, item_id, qty, price):
        item = self._get_item(item_id)
        self._get_draft(item.invoice_id)
        qty = check_positive_int(qty, "Количество")
        price = check_number(price, "Цена")
        with self.db.transaction():
            self.repo.update_item(item_id, qty, price)

    @trace
    def delete_item(self, item_id):
        item = self._get_item(item_id)
        self._get_draft(item.invoice_id)
        with self.db.transaction():
            self.repo.delete_item(item_id)

    @trace
    def delete_invoice(self, invoice_id):
        self._get_draft(invoice_id)
        with self.db.transaction():
            self.repo.delete_invoice(invoice_id)

    # --- проведение (Ф-7) ---
    @trace
    def post_invoice(self, invoice_id):
        """Проводит накладную по принципу «всё или ничего».

        Приходная увеличивает остатки, расходная уменьшает. Если по любой
        позиции не хватает остатка, InsufficientStockError откатывает
        всю транзакцию, ни один остаток не меняется.
        """
        invoice = self.get_invoice(invoice_id)
        if invoice.status == INVOICE_POSTED:
            raise InvalidStatusTransitionError(
                f"Накладная {invoice.number} уже проведена")
        items = self.repo.list_items(invoice_id)
        if not items:
            raise ValidationError("Нельзя провести пустую накладную")
        sign = 1 if invoice.type == INVOICE_IN else -1
        with Timer(f"Проведение накладной {invoice.number}"):
            with self.db.transaction():
                for item in items:
                    self.catalog.change_stock(item.product_id,
                                              sign * item.qty)
                self.repo.set_status(invoice_id, INVOICE_POSTED)
