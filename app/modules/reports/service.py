"""Бизнес-логика отчётов (Ф-13...Ф-15). Модуль только читает данные."""
from app.config import (ORDER_APPROVED, ORDER_FULFILLED, ORDER_NEW,
                        ORDER_REJECTED)
from app.debug.tools import Timer, trace
from app.exceptions import ValidationError
from app.modules.reports.models import Report
from app.modules.reports.repository import ReportRepository
from app.validation import check_date

LOW = "требует пополнения"
NORMAL = "норма"
STATUS_ORDER = (ORDER_NEW, ORDER_APPROVED, ORDER_REJECTED, ORDER_FULFILLED)


class ReportService:
    def __init__(self, db, catalog):
        """catalog - CatalogService: остатки читаем через него."""
        self.catalog = catalog
        self.repo = ReportRepository(db)

    def list_departments(self):
        return self.repo.list_departments()

    @staticmethod
    def _period(date_from, date_to):
        date_from, date_to = check_date(date_from), check_date(date_to)
        if date_from > date_to:
            raise ValidationError(
                "Начало периода не может быть позже его конца")
        return date_from, date_to

    # --- Ф-13: остатки на складе ---
    @trace
    def stock_report(self):
        rows = []
        with Timer("Отчёт: остатки на складе"):
            for p in self.catalog.search(""):
                rows.append((p.article, p.name, p.category_name, p.unit,
                             p.stock_qty, p.min_stock,
                             LOW if p.is_low else NORMAL))
        low = sum(1 for row in rows if row[-1] == LOW)
        return Report(
            "Остатки на складе",
            ["Артикул", "Наименование", "Категория", "Ед.", "Остаток",
             "Мин. остаток", "Состояние"],
            rows, f"Товаров: {len(rows)}, требуют пополнения: {low}")

    # --- Ф-14: движение товаров за период ---
    @trace
    def movement_report(self, date_from, date_to):
        """Движение по проведённым накладным за период.

        Остаток на конец периода = текущий остаток минус движение
        проведённых накладных после конца периода. Учитывается дата
        документа, а не момент проведения.
        """
        date_from, date_to = self._period(date_from, date_to)
        rows = []
        with Timer("Отчёт: движение товаров"):
            for (_pid, article, name, unit, stock, income, outcome,
                 after_net) in self.repo.movement_rows(date_from, date_to):
                closing = stock - after_net
                opening = closing - income + outcome
                rows.append((article, name, unit, opening, income, outcome,
                             closing))
        return Report(
            f"Движение товаров за период {date_from} - {date_to}",
            ["Артикул", "Наименование", "Ед.", "Остаток на начало",
             "Приход", "Расход", "Остаток на конец"],
            rows, "Учитываются только проведённые накладные")

    # --- Ф-15: заявки подразделений ---
    def _check_department(self, department_id):
        """Если подразделение указано, оно должно существовать."""
        if department_id is None:
            return
        known = {dep_id for dep_id, _name in self.repo.list_departments()}
        if department_id not in known:
            raise ValidationError("Подразделение не найдено")

    @staticmethod
    def _collect_stats(raw_rows):
        """Свернуть строки запроса: по подразделению счётчики статусов и сумма."""
        stats = {}
        for dep_id, name, status, count, total in raw_rows:
            entry = stats.setdefault(
                dep_id, {"name": name, "count": {}, "sum": 0.0})
            if status is None:
                continue
            entry["count"][status] = count
            if status != ORDER_REJECTED:
                entry["sum"] += total
        return stats

    @staticmethod
    def _department_row(entry):
        """Строка отчёта: название, четыре статуса, всего, сумма."""
        counts = [entry["count"].get(status, 0) for status in STATUS_ORDER]
        return (entry["name"], *counts, sum(counts), round(entry["sum"], 2))

    @staticmethod
    def _totals_row(rows):
        """Итоговая строка по всем подразделениям."""
        counts = [sum(row[i] for row in rows) for i in range(1, 6)]
        money = round(sum(row[6] for row in rows), 2)
        return ("Итого", *counts, money)

    @trace
    def orders_report(self, date_from, date_to, department_id=None):
        date_from, date_to = self._period(date_from, date_to)
        self._check_department(department_id)
        with Timer("Отчёт: заявки подразделений"):
            stats = self._collect_stats(
                self.repo.order_rows(date_from, date_to, department_id))
            rows = [self._department_row(entry) for entry in stats.values()]
            rows.append(self._totals_row(rows))
        return Report(
            f"Заявки подразделений за период {date_from} - {date_to}",
            ["Подразделение", "Новые", "Утверждены", "Отклонены",
             "Исполнены", "Всего заявок", "Сумма без отклонённых, руб."],
            rows, "")
