"""Бизнес-логика модуля «Оптимизация снабжения» (Ф-17...Ф-21).

Берёт запасы поставщиков и стоимости доставки из БД, принимает
потребности подразделений и вызывает решатель из transport.py.
"""
from dataclasses import dataclass, field

from app.db.seed import DEMO_DEMAND
from app.debug.tools import Timer, trace
from app.exceptions import ValidationError
from app.modules.logistics import transport
from app.modules.logistics.repository import LogisticsRepository

DUMMY_SUPPLIER = "Фиктивный поставщик"
DUMMY_CONSUMER = "Фиктивный потребитель"


@dataclass
class TransportData:
    """Исходные данные задачи, прочитанные из БД."""
    suppliers: list      # [(id, название)]
    departments: list    # [(id, название)]
    supply: list         # запасы поставщиков
    costs: list          # матрица стоимостей: строки - поставщики


@dataclass
class SupplyPlan:
    """Результат расчёта, готовый к показу в таблице."""
    rows: list           # названия строк (поставщики, возможно фиктивный)
    columns: list        # названия столбцов (подразделения, возможно фиктивный)
    plan: list           # матрица перевозок
    total_cost: float
    initial_cost: float
    iterations: int
    dummy_supplier: bool
    dummy_consumer: bool
    note: str = field(default="")


class LogisticsService:
    def __init__(self, db):
        self.repo = LogisticsRepository(db)

    # --- чтение данных (Ф-17) ---
    def load_data(self):
        """Читает запасы и стоимости из БД; проверяет, что данных достаточно."""
        suppliers = self.repo.list_suppliers()
        departments = self.repo.list_departments()
        if not suppliers or not departments:
            raise ValidationError(
                "Нет данных: нужен хотя бы один поставщик и одно подразделение")
        cost_map = self.repo.cost_map()
        costs = []
        for supplier_id, supplier_name, _supply in suppliers:
            row = []
            for department_id, department_name in departments:
                key = (supplier_id, department_id)
                if key not in cost_map:
                    raise ValidationError(
                        f"Не задана стоимость доставки «{supplier_name}» "
                        f"- «{department_name}»")
                row.append(cost_map[key])
            costs.append(row)
        return TransportData(
            suppliers=[(sid, name) for sid, name, _ in suppliers],
            departments=departments,
            supply=[supply for _, _, supply in suppliers],
            costs=costs)

    @staticmethod
    def demo_demand(count):
        """Демонстрационные потребности; для другого числа подразделений нули."""
        if count == len(DEMO_DEMAND):
            return list(DEMO_DEMAND)
        return [0] * count

    # --- расчёт (Ф-18...Ф-21) ---
    @trace
    def solve(self, data, demand):
        """Решает задачу для данных data и потребностей demand."""
        if len(demand) != len(data.departments):
            raise ValidationError(
                "Нужно указать потребность для каждого подразделения")
        with Timer("Транспортная задача"):
            result = transport.solve(data.supply, demand, data.costs)
        rows = [name for _, name in data.suppliers]
        columns = [name for _, name in data.departments]
        note = ""
        if result.dummy_consumer:
            rows_left = sum(row[-1] for row in result.plan)
            columns.append(DUMMY_CONSUMER)
            note = (f"Запасы больше потребностей: {format_number(rows_left)} ед. "
                    "останутся на складах поставщиков (фиктивный потребитель).")
        if result.dummy_supplier:
            unmet = sum(result.plan[-1])
            rows.append(DUMMY_SUPPLIER)
            note = (f"Потребности больше запасов: {format_number(unmet)} ед. "
                    "поставить нечем (фиктивный поставщик).")
        return SupplyPlan(rows, columns, result.plan, result.total_cost,
                          result.initial_cost, result.iterations,
                          result.dummy_supplier, result.dummy_consumer, note)


def format_number(value):
    """Число без лишнего «.0» для целых значений."""
    if float(value).is_integer():
        return str(int(value))
    return f"{value:.2f}"
