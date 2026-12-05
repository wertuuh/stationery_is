"""Чтение данных для отчётов: только SELECT, ничего не изменяется."""
from app.config import INVOICE_IN, INVOICE_POSTED


class ReportRepository:
    def __init__(self, db):
        self.db = db

    def list_departments(self):
        """Подразделения: (id, название)."""
        return [(r["id"], r["name"]) for r in self.db.query_all(
            "SELECT id, name FROM departments ORDER BY name")]

    def movement_rows(self, date_from, date_to):
        """Движение по проведённым накладным.

        Для каждого товара: приход и расход за период, а также чистое
        движение после конца периода (нужно для остатка на конец периода).
        """
        sql = (
            "SELECT p.id, p.article, p.name, p.unit, p.stock_qty, "
            "COALESCE(SUM(CASE WHEN i.type = :tin AND i.date BETWEEN :d1 "
            "AND :d2 THEN ii.qty END), 0) AS income, "
            "COALESCE(SUM(CASE WHEN i.type <> :tin AND i.date BETWEEN :d1 "
            "AND :d2 THEN ii.qty END), 0) AS outcome, "
            "COALESCE(SUM(CASE WHEN i.date > :d2 THEN "
            "CASE WHEN i.type = :tin THEN ii.qty ELSE -ii.qty END END), 0) "
            "AS after_net "
            "FROM products p "
            "LEFT JOIN invoice_items ii ON ii.product_id = p.id "
            "LEFT JOIN invoices i ON i.id = ii.invoice_id "
            "AND i.status = :posted "
            "GROUP BY p.id ORDER BY p.article"
        )
        params = {"tin": INVOICE_IN, "posted": INVOICE_POSTED,
                  "d1": date_from, "d2": date_to}
        return [tuple(r) for r in self.db.query_all(sql, params)]

    def order_rows(self, date_from, date_to, department_id=None):
        """Заявки по подразделениям и статусам за период.

        Подразделения без заявок тоже попадают в результат (status = None).
        """
        sql = (
            "SELECT d.id, d.name, o.status, COUNT(o.id) AS cnt, "
            "COALESCE(SUM(o.total_sum), 0) AS total "
            "FROM departments d "
            "LEFT JOIN orders o ON o.department_id = d.id "
            "AND o.date BETWEEN :d1 AND :d2 "
            "WHERE (:dep IS NULL OR d.id = :dep) "
            "GROUP BY d.id, o.status ORDER BY d.name"
        )
        params = {"d1": date_from, "d2": date_to, "dep": department_id}
        return [tuple(r) for r in self.db.query_all(sql, params)]
