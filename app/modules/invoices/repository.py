"""Слой доступа к данным накладных: только SQL."""
from app.modules.invoices.models import Invoice, InvoiceItem

_INV = (
    "SELECT i.id, i.number, i.type, i.date, i.status, i.supplier_id, "
    "i.department_id, i.order_id, "
    "COALESCE(s.name, d.name, '') AS counterparty, "
    "COALESCE((SELECT SUM(ii.qty * ii.price) FROM invoice_items ii "
    "WHERE ii.invoice_id = i.id), 0) AS total "
    "FROM invoices i "
    "LEFT JOIN suppliers s ON s.id = i.supplier_id "
    "LEFT JOIN departments d ON d.id = i.department_id"
)
_ITEM = (
    "SELECT ii.id, ii.invoice_id, ii.product_id, p.article, "
    "p.name AS product_name, p.unit, ii.qty, ii.price "
    "FROM invoice_items ii JOIN products p ON p.id = ii.product_id"
)


class InvoiceRepository:
    def __init__(self, db):
        self.db = db

    # --- справочники контрагентов ---
    def list_suppliers(self):
        rows = self.db.query_all(
            "SELECT id, name FROM suppliers ORDER BY name")
        return [(r["id"], r["name"]) for r in rows]

    def list_departments(self):
        rows = self.db.query_all(
            "SELECT id, name FROM departments ORDER BY name")
        return [(r["id"], r["name"]) for r in rows]

    def supplier_exists(self, supplier_id):
        return self.db.query_one(
            "SELECT 1 FROM suppliers WHERE id=?", (supplier_id,)) is not None

    def department_exists(self, department_id):
        return self.db.query_one(
            "SELECT 1 FROM departments WHERE id=?",
            (department_id,)) is not None

    # --- накладные ---
    def count_by_type(self, inv_type):
        return self.db.query_one(
            "SELECT COUNT(*) AS n FROM invoices WHERE type=?",
            (inv_type,))["n"]

    def number_exists(self, number):
        return self.db.query_one(
            "SELECT 1 FROM invoices WHERE number=?", (number,)) is not None

    def create_invoice(self, number, inv_type, date, supplier_id,
                       department_id, order_id):
        cur = self.db.execute(
            "INSERT INTO invoices(number, type, date, status, supplier_id, "
            "department_id, order_id) VALUES (?,?,?,'draft',?,?,?)",
            (number, inv_type, date, supplier_id, department_id, order_id))
        return cur.lastrowid

    def get_invoice(self, invoice_id):
        row = self.db.query_one(_INV + " WHERE i.id = ?", (invoice_id,))
        return Invoice(**dict(row)) if row else None

    def get_by_order(self, order_id):
        row = self.db.query_one(
            _INV + " WHERE i.order_id = ? ORDER BY i.id LIMIT 1", (order_id,))
        return Invoice(**dict(row)) if row else None

    def list_invoices(self, inv_type=None, status=None):
        where, params = [], []
        if inv_type:
            where.append("i.type = ?")
            params.append(inv_type)
        if status:
            where.append("i.status = ?")
            params.append(status)
        sql = _INV + (" WHERE " + " AND ".join(where) if where else "")
        rows = self.db.query_all(sql + " ORDER BY i.id DESC", params)
        return [Invoice(**dict(r)) for r in rows]

    def set_status(self, invoice_id, status):
        self.db.execute("UPDATE invoices SET status=? WHERE id=?",
                        (status, invoice_id))

    def delete_invoice(self, invoice_id):
        self.db.execute("DELETE FROM invoices WHERE id=?", (invoice_id,))

    # --- позиции ---
    def list_items(self, invoice_id):
        rows = self.db.query_all(
            _ITEM + " WHERE ii.invoice_id = ? ORDER BY ii.id", (invoice_id,))
        return [InvoiceItem(**dict(r)) for r in rows]

    def get_item(self, item_id):
        row = self.db.query_one(_ITEM + " WHERE ii.id = ?", (item_id,))
        return InvoiceItem(**dict(row)) if row else None

    def item_exists(self, invoice_id, product_id):
        return self.db.query_one(
            "SELECT 1 FROM invoice_items WHERE invoice_id=? AND product_id=?",
            (invoice_id, product_id)) is not None

    def add_item(self, invoice_id, product_id, qty, price):
        cur = self.db.execute(
            "INSERT INTO invoice_items(invoice_id, product_id, qty, price) "
            "VALUES (?,?,?,?)", (invoice_id, product_id, qty, price))
        return cur.lastrowid

    def update_item(self, item_id, qty, price):
        self.db.execute("UPDATE invoice_items SET qty=?, price=? WHERE id=?",
                        (qty, price, item_id))

    def delete_item(self, item_id):
        self.db.execute("DELETE FROM invoice_items WHERE id=?", (item_id,))
