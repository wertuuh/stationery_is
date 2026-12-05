"""Вкладка «Накладные»: список накладных, позиции, проведение."""
import tkinter as tk
from tkinter import messagebox, ttk

from app.config import INVOICE_DRAFT, INVOICE_IN, INVOICE_OUT
from app.exceptions import ValidationError
from app.ui.common import safe_action
from app.ui.dialogs import choose_from_list
from app.validation import parse_int, parse_number

TYPE_TITLES = {INVOICE_IN: "Приходная", INVOICE_OUT: "Расходная"}
STATUS_TITLES = {"draft": "Черновик", "posted": "Проведена"}
ALL = "Все"
INV_COLUMNS = (("number", "Номер", 90), ("type", "Тип", 100),
               ("date", "Дата", 100), ("status", "Статус", 100),
               ("party", "Контрагент", 220), ("total", "Сумма", 100))
ITEM_COLUMNS = (("article", "Артикул", 90), ("name", "Наименование", 260),
                ("unit", "Ед.", 60), ("qty", "Кол-во", 80),
                ("price", "Цена", 90), ("amount", "Сумма", 100))


def _table(parent, columns, height):
    frame = ttk.Frame(parent)
    frame.pack(fill="both", expand=True, padx=8, pady=4)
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


class InvoicesTab(ttk.Frame):
    def __init__(self, parent, service, catalog):
        super().__init__(parent)
        self.service = service
        self.catalog = catalog
        self.invoice_id = None
        self.item_id = None
        self.products = {}
        self.type_var = tk.StringVar(value=ALL)
        self.status_var = tk.StringVar(value=ALL)
        self.product_var = tk.StringVar()
        self.qty_var = tk.StringVar()
        self.price_var = tk.StringVar()
        self.info_var = tk.StringVar(value="Выберите накладную")
        self._build_top()
        self.inv_tree = _table(self, INV_COLUMNS, 8)
        self.inv_tree.bind("<<TreeviewSelect>>", self.on_select_invoice)
        ttk.Label(self, textvariable=self.info_var,
                  font=("TkDefaultFont", 10, "bold")).pack(anchor="w", padx=8)
        self.item_tree = _table(self, ITEM_COLUMNS, 6)
        self.item_tree.bind("<<TreeviewSelect>>", self.on_select_item)
        self._build_form()
        self.on_show()

    # ----- построение окна -----
    def _build_top(self):
        bar = ttk.Frame(self)
        bar.pack(fill="x", padx=8, pady=6)
        ttk.Label(bar, text="Тип:").pack(side="left")
        type_box = ttk.Combobox(
            bar, textvariable=self.type_var, state="readonly", width=12,
            values=[ALL, "Приходные", "Расходные"])
        type_box.pack(side="left", padx=4)
        ttk.Label(bar, text="Статус:").pack(side="left", padx=(8, 0))
        status_box = ttk.Combobox(
            bar, textvariable=self.status_var, state="readonly", width=12,
            values=[ALL, "Черновики", "Проведённые"])
        status_box.pack(side="left", padx=4)
        for box in (type_box, status_box):
            box.bind("<<ComboboxSelected>>", lambda _e: self.refresh())
        ttk.Button(bar, text="Новая расходная",
                   command=self.on_new_out).pack(side="right", padx=4)
        ttk.Button(bar, text="Новая приходная",
                   command=self.on_new_in).pack(side="right", padx=4)

    def _build_form(self):
        form = ttk.LabelFrame(self, text="Позиция накладной")
        form.pack(fill="x", padx=8, pady=6)
        ttk.Label(form, text="Товар").grid(row=0, column=0, padx=4, pady=3)
        self.product_box = ttk.Combobox(form, textvariable=self.product_var,
                                        state="readonly", width=42)
        self.product_box.grid(row=0, column=1, padx=4, pady=3)
        ttk.Label(form, text="Кол-во").grid(row=0, column=2, padx=4)
        ttk.Entry(form, textvariable=self.qty_var, width=8).grid(
            row=0, column=3, padx=4)
        ttk.Label(form, text="Цена").grid(row=0, column=4, padx=4)
        ttk.Entry(form, textvariable=self.price_var, width=10).grid(
            row=0, column=5, padx=4)
        ttk.Label(form, text="(пусто = цена из каталога)").grid(
            row=0, column=6, padx=4)
        buttons = ttk.Frame(form)
        buttons.grid(row=1, column=0, columnspan=7, sticky="w", pady=6)
        for text, command in (("Добавить позицию", self.on_add_item),
                              ("Изменить позицию", self.on_update_item),
                              ("Удалить позицию", self.on_delete_item),
                              ("Провести накладную", self.on_post),
                              ("Удалить накладную", self.on_delete_invoice)):
            ttk.Button(buttons, text=text, command=command).pack(
                side="left", padx=4)

    # ----- данные -----
    def on_show(self):
        """Вызывается при открытии вкладки: обновляет списки и таблицы."""
        products = self.catalog.search("")
        self.products = {f"{p.article} - {p.name} (остаток {p.stock_qty})":
                         p.id for p in products}
        self.product_box["values"] = list(self.products)
        self.refresh()

    def refresh(self):
        type_map = {"Приходные": INVOICE_IN, "Расходные": INVOICE_OUT}
        status_map = {"Черновики": "draft", "Проведённые": "posted"}
        invoices = self.service.list_invoices(
            type_map.get(self.type_var.get()),
            status_map.get(self.status_var.get()))
        self.inv_tree.delete(*self.inv_tree.get_children())
        for inv in invoices:
            self.inv_tree.insert("", "end", iid=str(inv.id), values=(
                inv.number, TYPE_TITLES[inv.type], inv.date,
                STATUS_TITLES[inv.status], inv.counterparty,
                f"{inv.total:.2f}"))
        if self.invoice_id is not None and self.inv_tree.exists(
                str(self.invoice_id)):
            self.inv_tree.selection_set(str(self.invoice_id))
        self._show_items()

    def _show_items(self):
        self.item_tree.delete(*self.item_tree.get_children())
        self.item_id = None
        if self.invoice_id is None:
            self.info_var.set("Выберите накладную")
            return
        invoice = self.service.get_invoice(self.invoice_id)
        self.info_var.set(
            f"{invoice.number} от {invoice.date}, "
            f"{STATUS_TITLES[invoice.status]}, сумма {invoice.total:.2f}")
        for it in self.service.list_items(self.invoice_id):
            self.item_tree.insert("", "end", iid=str(it.id), values=(
                it.article, it.product_name, it.unit, it.qty,
                f"{it.price:.2f}", f"{it.amount:.2f}"))

    def _require_invoice(self):
        if self.invoice_id is None:
            raise ValidationError("Сначала выберите накладную в списке")

    def _require_item(self):
        if self.item_id is None:
            raise ValidationError("Выберите позицию в таблице")

    # ----- обработчики -----
    @safe_action
    def on_select_invoice(self, _event=None):
        selection = self.inv_tree.selection()
        if selection:
            self.invoice_id = int(selection[0])
            self._show_items()

    @safe_action
    def on_select_item(self, _event=None):
        selection = self.item_tree.selection()
        if not selection:
            return
        self.item_id = int(selection[0])
        for it in self.service.list_items(self.invoice_id):
            if it.id == self.item_id:
                self.qty_var.set(str(it.qty))
                self.price_var.set(f"{it.price:.2f}")
                for label, pid in self.products.items():
                    if pid == it.product_id:
                        self.product_var.set(label)

    def _new_invoice(self, inv_type):
        if inv_type == INVOICE_IN:
            options = {n: i for i, n in self.service.list_suppliers()}
            title, label = "Приходная накладная", "Поставщик:"
        else:
            options = {n: i for i, n in self.service.list_departments()}
            title, label = "Расходная накладная", "Подразделение:"
        party_id = choose_from_list(self, title, label, options)
        if party_id is None:
            return
        if inv_type == INVOICE_IN:
            new_id = self.service.create_invoice(inv_type,
                                                 supplier_id=party_id)
        else:
            new_id = self.service.create_invoice(inv_type,
                                                 department_id=party_id)
        self.invoice_id = new_id
        self.refresh()

    @safe_action
    def on_new_in(self):
        self._new_invoice(INVOICE_IN)

    @safe_action
    def on_new_out(self):
        self._new_invoice(INVOICE_OUT)

    def _read_item_form(self):
        product_id = self.products.get(self.product_var.get())
        if product_id is None:
            raise ValidationError("Выберите товар")
        qty = parse_int(self.qty_var.get(), "Количество")
        price_text = self.price_var.get().strip()
        price = parse_number(price_text, "Цена") if price_text else None
        return product_id, qty, price

    @safe_action
    def on_add_item(self):
        self._require_invoice()
        product_id, qty, price = self._read_item_form()
        self.service.add_item(self.invoice_id, product_id, qty, price)
        self.refresh()

    @safe_action
    def on_update_item(self):
        self._require_item()
        _product_id, qty, price = self._read_item_form()
        if price is None:
            raise ValidationError("Для изменения позиции укажите цену")
        self.service.update_item(self.item_id, qty, price)
        self.refresh()

    @safe_action
    def on_delete_item(self):
        self._require_item()
        self.service.delete_item(self.item_id)
        self.refresh()

    @safe_action
    def on_post(self):
        self._require_invoice()
        invoice = self.service.get_invoice(self.invoice_id)
        if invoice.status != INVOICE_DRAFT:
            raise ValidationError("Накладная уже проведена")
        if not messagebox.askyesno(
                "Проведение", f"Провести накладную {invoice.number}?"):
            return
        self.service.post_invoice(self.invoice_id)
        self.on_show()
        messagebox.showinfo("Накладные", "Накладная проведена, "
                            "остатки обновлены")

    @safe_action
    def on_delete_invoice(self):
        self._require_invoice()
        if not messagebox.askyesno("Удаление", "Удалить черновик накладной?"):
            return
        self.service.delete_invoice(self.invoice_id)
        self.invoice_id = None
        self.refresh()
