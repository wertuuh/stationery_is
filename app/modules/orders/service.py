"""Бизнес-логика заявок: лимит, статусы, связь с накладными."""
from app.config import (INVOICE_OUT, LIMIT_COUNTED_STATUSES, ORDER_APPROVED,
                        ORDER_FULFILLED, ORDER_NEW, ORDER_REJECTED)
from app.debug.tools import Timer, trace
from app.exceptions import (InvalidStatusTransitionError, LimitExceededError,
                            ValidationError)
from app.modules.orders.repository import OrderRepository
from app.validation import check_date, check_positive_int

# Допустимые переходы статусов (Ф-11)
TRANSITIONS = {
    ORDER_NEW: {ORDER_APPROVED, ORDER_REJECTED},
    ORDER_APPROVED: {ORDER_FULFILLED},
    ORDER_REJECTED: set(),
    ORDER_FULFILLED: set(),
}
STATUS_TITLES = {ORDER_NEW: "новая", ORDER_APPROVED: "утверждена",
                 ORDER_REJECTED: "отклонена", ORDER_FULFILLED: "исполнена"}


class OrderService:
    def __init__(self, db, catalog, invoices):
        """Работает с остальными модулями только через их сервисы."""
        self.db = db
        self.catalog = catalog
        self.invoices = invoices
        self.repo = OrderRepository(db)

    # --- чтение ---
    def list_departments(self):
        return self.repo.list_departments()

    def get_order(self, order_id):
        order = self.repo.get_order(order_id)
        if order is None:
            raise ValidationError(f"Заявка №{order_id} не найдена")
        return order

    def list_orders(self, department_id=None, status=None):
        return self.repo.list_orders(department_id, status)

    def list_items(self, order_id):
        return self.repo.list_items(order_id)

    def _department(self, department_id):
        department = self.repo.get_department(department_id)
        if department is None:
            raise ValidationError("Подразделение не найдено")
        return department

    def limit_info(self, department_id, date=None):
        """Возвращает (лимит, использовано) за месяц указанной даты."""
        department = self._department(department_id)
        month = check_date(date)[:7]
        used = self.repo.month_sum(department_id, month,
                                   LIMIT_COUNTED_STATUSES)
        return department.monthly_limit, used

    # --- создание (Ф-9, Ф-10) ---
    @staticmethod
    def _merge_items(items):
        if not items:
            raise ValidationError(
                "Заявка должна содержать хотя бы одну позицию")
        merged = {}
        for product_id, qty in items:
            qty = check_positive_int(qty, "Количество")
            merged[product_id] = merged.get(product_id, 0) + qty
        return merged

    def _calc_total(self, merged):
        total = 0.0
        for product_id, qty in merged.items():
            total += self.catalog.get_product(product_id).price * qty
        return round(total, 2)

    def _check_limit(self, department, month, total, exclude_id=None):
        used = self.repo.month_sum(department.id, month,
                                   LIMIT_COUNTED_STATUSES, exclude_id)
        if round(used + total, 2) > department.monthly_limit:
            raise LimitExceededError(
                f"Превышен месячный лимит подразделения «{department.name}»:"
                f" лимит {department.monthly_limit:.2f}, уже заявлено "
                f"{used:.2f}, эта заявка {total:.2f}")

    @trace
    def create_order(self, department_id, items, date=None):
        """Создаёт заявку. items - список пар (product_id, qty)."""
        department = self._department(department_id)
        date = check_date(date)
        merged = self._merge_items(items)
        total = self._calc_total(merged)
        with self.db.transaction():
            self._check_limit(department, date[:7], total)
            order_id = self.repo.create_order(department_id, date, total)
            for product_id, qty in merged.items():
                self.repo.add_item(order_id, product_id, qty)
        return order_id

    # --- статусы (Ф-11, Ф-12) ---
    @staticmethod
    def _check_transition(order, new_status):
        if new_status not in TRANSITIONS[order.status]:
            raise InvalidStatusTransitionError(
                f"Заявка №{order.id}: переход из статуса "
                f"«{STATUS_TITLES[order.status]}» в статус "
                f"«{STATUS_TITLES[new_status]}» запрещён")

    @trace
    def approve(self, order_id):
        """Утверждает заявку и создаёт расходную накладную-черновик."""
        order = self.get_order(order_id)
        self._check_transition(order, ORDER_APPROVED)
        department = self._department(order.department_id)
        with self.db.transaction():
            self._check_limit(department, order.date[:7], order.total_sum,
                              exclude_id=order_id)
            invoice_id = self.invoices.create_invoice(
                INVOICE_OUT, department_id=order.department_id,
                order_id=order_id)
            for item in self.repo.list_items(order_id):
                self.invoices.add_item(invoice_id, item.product_id, item.qty)
            self.repo.set_status(order_id, ORDER_APPROVED)
        return invoice_id

    @trace
    def reject(self, order_id):
        order = self.get_order(order_id)
        self._check_transition(order, ORDER_REJECTED)
        with self.db.transaction():
            self.repo.set_status(order_id, ORDER_REJECTED)

    @trace
    def fulfill(self, order_id):
        """Исполняет заявку: проводит её накладную и списывает остатки.

        Если остатка не хватает, откатывается всё, заявка остаётся
        утверждённой.
        """
        order = self.get_order(order_id)
        self._check_transition(order, ORDER_FULFILLED)
        invoice = self.invoices.get_invoice_by_order(order_id)
        if invoice is None:
            raise ValidationError("Для заявки не найдена накладная")
        with Timer(f"Исполнение заявки №{order_id}"):
            with self.db.transaction():
                self.invoices.post_invoice(invoice.id)
                self.repo.set_status(order_id, ORDER_FULFILLED)
