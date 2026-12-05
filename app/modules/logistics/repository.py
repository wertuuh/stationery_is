"""Доступ к данным для транспортной задачи: только SQL."""


class LogisticsRepository:
    def __init__(self, db):
        self.db = db

    def list_suppliers(self):
        """Поставщики: (id, название, запас), по порядку добавления."""
        return [(r["id"], r["name"], r["supply_capacity"])
                for r in self.db.query_all(
                    "SELECT id, name, supply_capacity FROM suppliers "
                    "ORDER BY id")]

    def list_departments(self):
        """Подразделения: (id, название), по порядку добавления."""
        return [(r["id"], r["name"]) for r in self.db.query_all(
            "SELECT id, name FROM departments ORDER BY id")]

    def cost_map(self):
        """Стоимости доставки единицы: {(id поставщика, id подразделения): цена}."""
        return {(r["supplier_id"], r["department_id"]): r["cost_per_unit"]
                for r in self.db.query_all(
                    "SELECT supplier_id, department_id, cost_per_unit "
                    "FROM transport_costs")}
