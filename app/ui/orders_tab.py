"""Вкладка «Заявки»: список заявок, создание, утверждение и исполнение."""
import tkinter as tk
from tkinter import messagebox, ttk

from app.config import (ORDER_APPROVED, ORDER_FULFILLED, ORDER_NEW,
                        ORDER_REJECTED)
from app.exceptions import ValidationError
from app.modules.orders.service import STATUS_TITLES
from app.ui.common import safe_action
from app.validation import parse_int

ALL = "Все"
STATUS_FILTER = {"Новые": ORDER_NEW, "Утверждённые": ORDER_APPROVED,
                 "Отклонённые": ORDER_REJECTED, "Исполненные": ORDER_FULFILLED}
ORDER_COLUMNS = (("id", "№", 50), ("dept", "Подразделение", 200),
                 ("date", "Дата", 100), ("status", "Статус", 110),
                 ("total", "Сумма", 100))
ITEM_COLUMNS = (("article", "Артикул", 90), ("name", "Наименование", 240),
                ("unit", "Ед.", 60), ("qty", "Кол-во", 70),
                ("price", "Цена", 80), ("amount", "Сумма", 90))


def _table(parent, columns, height, side=None):
    frame = ttk.Frame(parent)
    if side:
        frame.pack(side=side, fill="both", expand=True, padx=4, pady=2)
    else:
        frame.pack(fill="both", expand=True, padx=8, pady=2)
    tree = ttk.Treeview(frame, columns=[c[0] for c in columns],
                        show="headings", selectmode="browse", height=height)
    for key, title, width in columns:
        tree.heading(key, text=title)
        tree.column(key, width=width, anchor="w")
    scroll = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=scroll.set)
    tree.pack(side="left", fill="both", expand=True)
    scroll.pack(side="right", fill="y")
    return tree


class OrdersTab(ttk.Frame):
    def __init__(self, parent, service, catalog):
        super().__init__(parent)
        self.service = service
        self.catalog = catalog
        self.order_id = None
        self.cart = []  # список пар [product_id, qty]
        self.departments = {}
        self.products = {}
        self.dept_filter = tk.StringVar(value=ALL)
        self.status_filter = tk.StringVar(value=ALL)
        self.new_dept = tk.StringVar()
        self.product_var = tk.StringVar()
        self.qty_var = tk.StringVar()
        self.limit_var = tk.StringVar(value="Выберите подразделение")
        self._build_filters()
        self.order_tree = _table(self, ORDER_COLUMNS, 7)
        self.order_tree.bind("<<TreeviewSelect>>", self.on_select_order)
        self.item_tree = _table(self, ITEM_COLUMNS, 4)
        self._build_actions()
        self._build_new_order()
        self.on_show()

    # ----- построение окна -----
    def _build_filters(self):
        bar = ttk.Frame(self)
        bar.pack(fill="x", padx=8, pady=6)
        ttk.Label(bar, text="Подразделение:").pack(side="left")
        self.dept_box = ttk.Combobox(bar, textvariable=self.dept_filter,
                                     state="readonly", width=24)
        self.dept_box.pack(side="left", padx=4)
        ttk.Label(bar, text="Статус:").pack(side="left", padx=(8, 0))
        status_box = ttk.Combobox(
            bar, textvariable=self.status_filter, state="readonly", width=14,
            values=[ALL] + list(STATUS_FILTER))
        status_box.pack(side="left", padx=4)
        for box in (self.dept_box, status_box):
            box.bind("<<ComboboxSelected>>", lambda _e: self.refresh())

    def _build_actions(self):
        bar = ttk.Frame(self)
        bar.pack(fill="x", padx=8, pady=4)
        ttk.Label(bar, text="Выбранная заявка:").pack(side="left")
        for text, command in (("Утвердить", self.on_approve),
                              ("Отклонить", self.on_reject),
                              ("Исполнить", self.on_fulfill)):
            ttk.Button(bar, text=text, command=command).pack(
                side="left", padx=4)

    def _build_new_order(self):
        box = ttk.LabelFrame(self, text="Новая заявка")
        box.pack(fill="both", expand=True, padx=8, pady=6)
        left = ttk.Frame(box)
        left.pack(side="left", fill="y", padx=6, pady=4)
        ttk.Label(left, text="Подразделение").grid(row=0, column=0,
                                                   sticky="w")
        self.new_dept_box = ttk.Combobox(left, textvariable=self.new_dept,
                                         state="readonly", width=34)
        self.new_dept_box.grid(row=1, column=0, pady=2)
        self.new_dept_box.bind("<<ComboboxSelected>>",
                               lambda _e: self.update_limit())
        ttk.Label(left, textvariable=self.limit_var,
                  foreground="#1a5fb4").grid(row=2, column=0, sticky="w")
        ttk.Label(left, text="Товар").grid(row=3, column=0, sticky="w")
        self.product_box = ttk.Combobox(left, textvariable=self.product_var,
                                        state="readonly", width=34)
        self.product_box.grid(row=4, column=0, pady=2)
        qty_row = ttk.Frame(left)
        qty_row.grid(row=5, column=0, sticky="w", pady=2)
        ttk.Label(qty_row, text="Кол-во").pack(side="left")
        ttk.Entry(qty_row, textvariable=self.qty_var, width=8).pack(
            side="left", padx=4)
        ttk.Button(qty_row, text="Добавить в заявку",
                   command=self.on_add_to_cart).pack(side="left", padx=4)
        btn_row = ttk.Frame(left)
        btn_row.grid(row=6, column=0, sticky="w", pady=6)
        ttk.Button(btn_row, text="Создать заявку",
                   command=self.on_create).pack(side="left", padx=2)
        ttk.Button(btn_row, text="Убрать позицию",
                   command=self.on_remove_from_cart).pack(side="left", padx=2)
        ttk.Button(btn_row, text="Очистить",
                   command=self.on_clear_cart).pack(side="left", padx=2)
        self.cart_tree = _table(box, (("article", "Артикул", 80),
                                      ("name", "Наименование", 220),
                                      ("qty", "Кол-во", 60),
                                      ("amount", "Сумма", 90)), 5,
                                side="left")

    # ----- данные -----
    def on_show(self):
        """Вызывается при открытии вкладки."""
        departments = self.service.list_departments()
        self.departments = {d.name: d.id for d in departments}
        names = list(self.departments)
        self.dept_box["values"] = [ALL] + names
        self.new_dept_box["values"] = names
        self.products = {f"{p.article} - {p.name}": p.id
                         for p in self.catalog.search("")}
        self.product_box["values"] = list(self.products)
        self.refresh()
        self._show_cart()

    def refresh(self):
        dept_id = self.departments.get(self.dept_filter.get())
        status = STATUS_FILTER.get(self.status_filter.get())
        self.order_tree.delete(*self.order_tree.get_children())
        for o in self.service.list_orders(dept_id, status):
            self.order_tree.insert("", "end", iid=str(o.id), values=(
                o.id, o.department_name, o.date, STATUS_TITLES[o.status],
                f"{o.total_sum:.2f}"))
        if self.order_id is not None and self.order_tree.exists(
                str(self.order_id)):
            self.order_tree.selection_set(str(self.order_id))
        self._show_items()
        self.update_limit()

    def _show_items(self):
        self.item_tree.delete(*self.item_tree.get_children())
        if self.order_id is None:
            return
        for it in self.service.list_items(self.order_id):
            self.item_tree.insert("", "end", values=(
                it.article, it.product_name, it.unit, it.qty,
                f"{it.price:.2f}", f"{it.amount:.2f}"))

    def _show_cart(self):
        self.cart_tree.delete(*self.cart_tree.get_children())
        for index, (product_id, qty) in enumerate(self.cart):
            product = self.catalog.get_product(product_id)
            self.cart_tree.insert("", "end", iid=str(index), values=(
                product.article, product.name, qty,
                f"{product.price * qty:.2f}"))

    def update_limit(self):
        dept_id = self.departments.get(self.new_dept.get())
        if dept_id is None:
            return
        limit, used = self.service.limit_info(dept_id)
        self.limit_var.set(f"Лимит {limit:.2f}, заявлено в этом месяце "
                           f"{used:.2f}, доступно {limit - used:.2f}")

    def _require_order(self):
        if self.order_id is None:
            raise ValidationError("Сначала выберите заявку в списке")

    # ----- обработчики -----
    @safe_action
    def on_select_order(self, _event=None):
        selection = self.order_tree.selection()
        if selection:
            self.order_id = int(selection[0])
            self._show_items()

    @safe_action
    def on_add_to_cart(self):
        product_id = self.products.get(self.product_var.get())
        if product_id is None:
            raise ValidationError("Выберите товар")
        qty = parse_int(self.qty_var.get(), "Количество")
        if qty == 0:
            raise ValidationError("Количество должно быть больше нуля")
        for row in self.cart:
            if row[0] == product_id:
                row[1] += qty
                break
        else:
            self.cart.append([product_id, qty])
        self.qty_var.set("")
        self._show_cart()

    @safe_action
    def on_remove_from_cart(self):
        selection = self.cart_tree.selection()
        if not selection:
            raise ValidationError("Выберите позицию в списке заявки")
        del self.cart[int(selection[0])]
        self._show_cart()

    def on_clear_cart(self):
        self.cart = []
        self._show_cart()

    @safe_action
    def on_create(self):
        dept_id = self.departments.get(self.new_dept.get())
        if dept_id is None:
            raise ValidationError("Выберите подразделение")
        new_id = self.service.create_order(
            dept_id, [tuple(row) for row in self.cart])
        self.cart = []
        self.order_id = new_id
        self.on_show()
        messagebox.showinfo("Заявки", f"Заявка №{new_id} создана")

    @safe_action
    def on_approve(self):
        self._require_order()
        invoice_id = self.service.approve(self.order_id)
        self.on_show()
        messagebox.showinfo(
            "Заявки", f"Заявка утверждена. Создана расходная накладная "
            f"(№ записи {invoice_id}), она ждёт проведения.")

    @safe_action
    def on_reject(self):
        self._require_order()
        if messagebox.askyesno("Отклонение", "Отклонить заявку?"):
            self.service.reject(self.order_id)
            self.on_show()

    @safe_action
    def on_fulfill(self):
        self._require_order()
        if not messagebox.askyesno(
                "Исполнение", "Исполнить заявку? Накладная будет проведена, "
                "остатки списаны."):
            return
        self.service.fulfill(self.order_id)
        self.on_show()
        messagebox.showinfo("Заявки", "Заявка исполнена, остатки списаны")
