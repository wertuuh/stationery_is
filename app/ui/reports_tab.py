"""Вкладка «Отчёты»: формирование отчётов и экспорт в CSV (Ф-13...Ф-16)."""
import tkinter as tk
from datetime import date
from tkinter import filedialog, messagebox, ttk

from app.exceptions import ValidationError
from app.modules.reports.export import write_csv
from app.ui.common import safe_action

STOCK = "Остатки на складе"
MOVEMENT = "Движение товаров за период"
ORDERS = "Заявки подразделений"
ALL_DEPARTMENTS = "Все подразделения"


class ReportsTab(ttk.Frame):
    def __init__(self, parent, service):
        super().__init__(parent)
        self.service = service
        self.report = None
        self.departments = {}
        today = date.today()
        self.kind = tk.StringVar(value=STOCK)
        self.date_from = tk.StringVar(value=today.replace(day=1).isoformat())
        self.date_to = tk.StringVar(value=today.isoformat())
        self.department = tk.StringVar(value=ALL_DEPARTMENTS)
        self.status_var = tk.StringVar(value="Выберите отчёт и нажмите "
                                             "«Сформировать»")
        self._build_controls()
        self.tree = ttk.Treeview(self, show="headings", selectmode="browse",
                                 height=16)
        self.tree.pack(fill="both", expand=True, padx=8, pady=4)
        ttk.Label(self, textvariable=self.status_var,
                  foreground="#1a5fb4").pack(anchor="w", padx=10, pady=(0, 8))
        self.on_show()

    # ----- построение окна -----
    def _build_controls(self):
        bar = ttk.Frame(self)
        bar.pack(fill="x", padx=8, pady=8)
        ttk.Label(bar, text="Отчёт:").pack(side="left")
        kind_box = ttk.Combobox(bar, textvariable=self.kind, width=28,
                                state="readonly",
                                values=[STOCK, MOVEMENT, ORDERS])
        kind_box.pack(side="left", padx=4)
        kind_box.bind("<<ComboboxSelected>>", lambda _e: self._update_fields())
        ttk.Label(bar, text="с").pack(side="left", padx=(10, 2))
        self.from_entry = ttk.Entry(bar, textvariable=self.date_from,
                                    width=11)
        self.from_entry.pack(side="left")
        ttk.Label(bar, text="по").pack(side="left", padx=(6, 2))
        self.to_entry = ttk.Entry(bar, textvariable=self.date_to, width=11)
        self.to_entry.pack(side="left")
        ttk.Label(bar, text="Подразделение:").pack(side="left", padx=(10, 2))
        self.dept_box = ttk.Combobox(bar, textvariable=self.department,
                                     width=22, state="readonly")
        self.dept_box.pack(side="left")
        buttons = ttk.Frame(self)
        buttons.pack(fill="x", padx=8)
        ttk.Button(buttons, text="Сформировать",
                   command=self.on_build).pack(side="left", padx=4)
        ttk.Button(buttons, text="Экспорт в CSV",
                   command=self.on_export).pack(side="left", padx=4)
        ttk.Label(buttons, text="Даты в формате ГГГГ-ММ-ДД").pack(
            side="left", padx=12)

    def _update_fields(self):
        """Поля периода и подразделения доступны не для всех отчётов."""
        kind = self.kind.get()
        period = "normal" if kind in (MOVEMENT, ORDERS) else "disabled"
        self.from_entry.configure(state=period)
        self.to_entry.configure(state=period)
        self.dept_box.configure(
            state="readonly" if kind == ORDERS else "disabled")

    # ----- данные -----
    @safe_action
    def on_show(self):
        self.departments = {name: dep_id for dep_id, name
                            in self.service.list_departments()}
        self.dept_box["values"] = [ALL_DEPARTMENTS] + list(self.departments)
        self._update_fields()

    def _make_report(self):
        kind = self.kind.get()
        if kind == STOCK:
            return self.service.stock_report()
        if kind == MOVEMENT:
            return self.service.movement_report(self.date_from.get(),
                                                self.date_to.get())
        if kind == ORDERS:
            dep_id = self.departments.get(self.department.get())
            return self.service.orders_report(self.date_from.get(),
                                              self.date_to.get(), dep_id)
        raise ValidationError("Выберите отчёт")

    def _show(self, report):
        columns = [f"c{i}" for i in range(len(report.headers))]
        self.tree.delete(*self.tree.get_children())
        self.tree["columns"] = columns
        for key, title in zip(columns, report.headers):
            self.tree.heading(key, text=title)
            self.tree.column(key, width=130, anchor="w")
        for row in report.rows:
            self.tree.insert("", "end", values=list(row))
        text = f"{report.title}. Строк: {len(report.rows)}."
        if report.note:
            text += f" {report.note}."
        self.status_var.set(text)

    # ----- обработчики -----
    @safe_action
    def on_build(self):
        self.report = self._make_report()
        self._show(self.report)

    @safe_action
    def on_export(self):
        if self.report is None:
            raise ValidationError("Сначала сформируйте отчёт")
        path = filedialog.asksaveasfilename(
            defaultextension=".csv", filetypes=[("CSV", "*.csv")],
            initialfile="report.csv")
        if not path:
            return
        write_csv(self.report, path)
        messagebox.showinfo("Отчёты", f"Отчёт сохранён: {path}")
