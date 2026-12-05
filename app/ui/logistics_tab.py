"""Вкладка «Оптимизация»: транспортная задача (Ф-17...Ф-21)."""
import tkinter as tk
from tkinter import ttk

from app.exceptions import ValidationError
from app.modules.logistics.service import TransportData, format_number
from app.ui.common import safe_action
from app.validation import parse_number


class LogisticsTab(ttk.Frame):
    def __init__(self, parent, service):
        super().__init__(parent)
        self.service = service
        self.data = None
        self.supply_vars = []
        self.demand_vars = []
        self.summary_var = tk.StringVar(value="Нажмите «Рассчитать»")
        self.note_var = tk.StringVar()
        ttk.Label(self, text=(
            "Запасы поставщиков и стоимости доставки берутся из базы данных. "
            "Потребности подразделений и запасы можно изменить в таблице."),
            wraplength=1000).pack(anchor="w", padx=8, pady=(8, 2))
        self.input_box = ttk.LabelFrame(self, text="Исходные данные")
        self.input_box.pack(fill="x", padx=8, pady=6)
        self._build_buttons()
        result_box = ttk.LabelFrame(self, text="План перевозок")
        result_box.pack(fill="both", expand=True, padx=8, pady=6)
        self.tree = ttk.Treeview(result_box, show="headings",
                                 selectmode="none", height=6)
        self.tree.pack(fill="both", expand=True, padx=4, pady=4)
        ttk.Label(result_box, textvariable=self.summary_var,
                  foreground="#1a5fb4").pack(anchor="w", padx=6)
        ttk.Label(result_box, textvariable=self.note_var,
                  foreground="#a51d2d", wraplength=1000).pack(
            anchor="w", padx=6, pady=(0, 6))
        self.on_show()

    # ----- построение окна -----
    def _build_buttons(self):
        bar = ttk.Frame(self)
        bar.pack(fill="x", padx=8, pady=2)
        ttk.Button(bar, text="Рассчитать",
                   command=self.on_calculate).pack(side="left", padx=4)
        ttk.Button(bar, text="Демо-потребности",
                   command=self.on_demo).pack(side="left", padx=4)
        ttk.Button(bar, text="Сбросить из БД",
                   command=self.on_reset).pack(side="left", padx=4)

    def _build_inputs(self):
        """Таблица ввода: запасы по строкам, потребности внизу."""
        for child in self.input_box.winfo_children():
            child.destroy()
        self.supply_vars, self.demand_vars = [], []
        headers = ["Поставщик", "Запас"] + [n for _, n in self.data.departments]
        for column, title in enumerate(headers):
            ttk.Label(self.input_box, text=title,
                      font=("TkDefaultFont", 9, "bold")).grid(
                row=0, column=column, padx=6, pady=2, sticky="w")
        for i, (_id, name) in enumerate(self.data.suppliers, start=1):
            ttk.Label(self.input_box, text=name).grid(
                row=i, column=0, padx=6, sticky="w")
            var = tk.StringVar(value=format_number(self.data.supply[i - 1]))
            self.supply_vars.append(var)
            ttk.Entry(self.input_box, textvariable=var, width=8).grid(
                row=i, column=1, padx=6, pady=1)
            for j, cost in enumerate(self.data.costs[i - 1]):
                ttk.Label(self.input_box,
                          text=f"{format_number(cost)} руб./ед.").grid(
                    row=i, column=2 + j, padx=6)
        last = len(self.data.suppliers) + 1
        ttk.Label(self.input_box, text="Потребность",
                  font=("TkDefaultFont", 9, "bold")).grid(
            row=last, column=0, padx=6, pady=(6, 2), sticky="w")
        demand = self.service.demo_demand(len(self.data.departments))
        for j, value in enumerate(demand):
            var = tk.StringVar(value=format_number(value))
            self.demand_vars.append(var)
            ttk.Entry(self.input_box, textvariable=var, width=8).grid(
                row=last, column=2 + j, padx=6, pady=(6, 2))

    # ----- данные -----
    @safe_action
    def on_show(self):
        """При открытии вкладки перечитываем БД; введённое не затираем,
        если данные в базе не изменились."""
        data = self.service.load_data()
        if data != self.data:
            self.data = data
            self._build_inputs()

    def _show_plan(self, result):
        columns = ["supplier"] + [f"c{j}" for j in range(len(result.columns))]
        self.tree.delete(*self.tree.get_children())
        self.tree["columns"] = columns
        self.tree.heading("supplier", text="Поставщик")
        self.tree.column("supplier", width=180, anchor="w")
        for j, title in enumerate(result.columns):
            self.tree.heading(f"c{j}", text=title)
            self.tree.column(f"c{j}", width=110, anchor="center")
        for name, row in zip(result.rows, result.plan):
            self.tree.insert("", "end", values=[name] + [
                format_number(x) if x else "-" for x in row])
        self.summary_var.set(
            f"Общая стоимость перевозок: {format_number(result.total_cost)} "
            f"руб. (начальный план: {format_number(result.initial_cost)}, "
            f"улучшений методом потенциалов: {result.iterations})")
        self.note_var.set(result.note)

    # ----- обработчики -----
    @safe_action
    def on_calculate(self):
        if self.data is None:
            raise ValidationError("Нет данных для расчёта")
        supply = [parse_number(var.get(), f"Запас: {name}")
                  for var, (_id, name) in zip(self.supply_vars,
                                              self.data.suppliers)]
        demand = [parse_number(var.get(), f"Потребность: {name}")
                  for var, (_id, name) in zip(self.demand_vars,
                                              self.data.departments)]
        data = TransportData(self.data.suppliers, self.data.departments,
                             supply, self.data.costs)
        self._show_plan(self.service.solve(data, demand))

    @safe_action
    def on_demo(self):
        demand = self.service.demo_demand(len(self.demand_vars))
        for var, value in zip(self.demand_vars, demand):
            var.set(format_number(value))

    @safe_action
    def on_reset(self):
        self.data = None
        self.on_show()
        self.summary_var.set("Нажмите «Рассчитать»")
        self.note_var.set("")
        self.tree.delete(*self.tree.get_children())
