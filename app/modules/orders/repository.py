"""Слой доступа к данным заявок: только SQL."""
from app.modules.orders.models import Department, Order, OrderItem

_ORDER = (
    "SELECT o.id, o.department_id, d.name AS department_name, o.date, "
    "o.status, o.total_sum FROM orders o "
    "JOIN departments d ON d.id = o.department_id"
)
_ITEM = (
    "SELECT oi.id, oi.order_id, oi.product_id, p.article, "
    "p.name AS product_name, p.unit, oi.qty, p.price "
    "FROM order_items oi JOIN products p ON p.id = oi.product_id"
)


class OrderRepository:
    def __init__(self, db):
        self.db = db

    def list_departments(self):
        rows = self.db.query_all(
            "SELECT id, name, monthly_limit FROM departments ORDER BY name")
        return [Department(**dict(r)) for r in rows]

    def get_department(self, department_id):
        row = self.db.query_one(
            "SELECT id, name, monthly_limit FROM departments WHERE id = ?",
            (department_id,))
        return Department(**dict(row)) if row else None

    def create_order(self, department_id, date, total_sum):
        cur = self.db.execute(
            "INSERT INTO orders(department_id, date, status, total_sum) "
            "VALUES (?, ?, 'new', ?)", (department_id, date, total_sum))
        return cur.lastrowid

    def add_item(self, order_id, product_id, qty):
        self.db.execute(
            "INSERT INTO order_items(order_id, product_id, qty) "
            "VALUES (?,?,?)", (order_id, product_id, qty))

    def get_order(self, order_id):
        row = self.db.query_one(_ORDER + " WHERE o.id = ?", (order_id,))
        return Order(**dict(row)) if row else None

    def list_orders(self, department_id=None, status=None):
        where, params = [], []
        if department_id:
            where.append("o.department_id = ?")
            params.append(department_id)
        if status:
            where.append("o.status = ?")
            params.append(status)
        sql = _ORDER + (" WHERE " + " AND ".join(where) if where else "")
        rows = self.db.query_all(sql + " ORDER BY o.id DESC", params)
        return [Order(**dict(r)) for r in rows]

    def list_items(self, order_id):
        rows = self.db.query_all(
            _ITEM + " WHERE oi.order_id = ? ORDER BY oi.id", (order_id,))
        return [OrderItem(**dict(r)) for r in rows]

    def set_status(self, order_id, status):
        self.db.execute("UPDATE orders SET status=? WHERE id=?",
                        (status, order_id))

    def month_sum(self, department_id, month, statuses, exclude_id=None):
        """Сумма заявок подразделения за месяц (ГГГГ-ММ) по статусам."""
        marks = ",".join("?" * len(statuses))
        sql = ("SELECT COALESCE(SUM(total_sum), 0) AS s FROM orders "
               "WHERE department_id = ? AND substr(date, 1, 7) = ? "
               f"AND status IN ({marks})")
        params = [department_id, month, *statuses]
        if exclude_id is not None:
            sql += " AND id != ?"
            params.append(exclude_id)
        return self.db.query_one(sql, params)["s"]
