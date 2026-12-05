"""Вкладка «Каталог»: таблица товаров, поиск, форма редактирования."""
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

from app.exceptions import ValidationError
from app.ui.common import safe_action
from app.validation import parse_int, parse_number

ALL_CATEGORIES = "Все категории"
COLUMNS = (("article", "Артикул", 90), ("name", "Наименование", 230),
           ("category", "Категория", 170), ("unit", "Ед.", 60),
           ("price", "Цена", 80), ("stock", "Остаток", 80),
           ("min", "Мин.", 70))
FORM_FIELDS = (("article", "Артикул"), ("name", "Наименование"),
               ("unit", "Ед. изм."), ("price", "Цена"),
               ("stock", "Остаток"), ("min", "Мин. остаток"))


class CatalogTab(ttk.Frame):
    def __init__(self, parent, service):
        super().__init__(parent)
        self.service = service
        self.selected_id = None
        self.categories = {}
        self.vars = {key: tk.StringVar() for key, _ in FORM_FIELDS}
        self.vars["category"] = tk.StringVar()
        self.search_var = tk.StringVar()
        self.filter_var = tk.StringVar(value=ALL_CATEGORIES)
        self._build_search()
        self._build_table()
        self._build_form()
        self.reload_categories()
        self.refresh()
        self.search_var.trace_add("write", lambda *_: self.refresh())

    # ----- построение окна -----
    def _build_search(self):
        bar = ttk.Frame(self)
        bar.pack(fill="x", padx=8, pady=6)
        ttk.Label(bar, text="Поиск:").pack(side="left")
        ttk.Entry(bar, textvariable=self.search_var, width=30).pack(
            side="left", padx=6)
        self.filter_box = ttk.Combobox(bar, textvariable=self.filter_var,
                                       state="readonly", width=28)
        self.filter_box.pack(side="left", padx=6)
        self.filter_box.bind("<<ComboboxSelected>>",
                             lambda _e: self.refresh())
        ttk.Label(bar, text="Красным выделены товары с остатком "
                  "ниже минимального", foreground="#a00000").pack(
            side="right")

    def _build_table(self):
        frame = ttk.Frame(self)
        frame.pack(fill="both", expand=True, padx=8)
        self.tree = ttk.Treeview(frame, columns=[c[0] for c in COLUMNS],
                                 show="headings", selectmode="browse")
        for key, title, width in COLUMNS:
            self.tree.heading(key, text=title)
            self.tree.column(key, width=width, anchor="w")
        scroll = ttk.Scrollbar(frame, orient="vertical",
                               command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.tree.tag_configure("low", background="#ffd6d6",
                                foreground="#a00000")
        self.tree.bind("<<TreeviewSelect>>", self.on_select)

    def _build_form(self):
        form = ttk.LabelFrame(self, text="Карточка товара")
        form.pack(fill="x", padx=8, pady=8)
        for i, (key, title) in enumerate(FORM_FIELDS):
            row, col = divmod(i, 3)
            ttk.Label(form, text=title).grid(row=row, column=col * 2,
                                             sticky="e", padx=4, pady=3)
            ttk.Entry(form, textvariable=self.vars[key], width=22).grid(
                row=row, column=col * 2 + 1, sticky="w", padx=4, pady=3)
        ttk.Label(form, text="Категория").grid(row=2, column=0, sticky="e",
                                               padx=4, pady=3)
        self.category_box = ttk.Combobox(form, textvariable=self.vars[
            "category"], state="readonly", width=20)
        self.category_box.grid(row=2, column=1, sticky="w", padx=4, pady=3)
        buttons = ttk.Frame(form)
        buttons.grid(row=3, column=0, columnspan=6, sticky="w", pady=6)
        for text, command in (("Добавить", self.on_add),
                              ("Сохранить изменения", self.on_save),
                              ("Удалить", self.on_delete),
                              ("Очистить форму", self.on_clear),
                              ("Новая категория", self.on_add_category)):
            ttk.Button(buttons, text=text, command=command).pack(
                side="left", padx=4)

    # ----- данные -----
    def on_show(self):
        """Вызывается при открытии вкладки."""
        self.reload_categories()
        self.refresh()

    def reload_categories(self):
        cats = self.service.list_categories()
        self.categories = {c.name: c.id for c in cats}
        names = list(self.categories)
        self.category_box["values"] = names
        self.filter_box["values"] = [ALL_CATEGORIES] + names

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        name = self.filter_var.get()
        cat_id = self.categories.get(name) if name != ALL_CATEGORIES else None
        for p in self.service.search(self.search_var.get(), cat_id):
            tags = ("low",) if p.is_low else ()
            self.tree.insert("", "end", iid=str(p.id), tags=tags, values=(
                p.article, p.name, p.category_name, p.unit,
                f"{p.price:.2f}", p.stock_qty, p.min_stock))

    def _read_form(self):
        """Читает и проверяет значения формы."""
        cat_name = self.vars["category"].get()
        if cat_name not in self.categories:
            raise ValidationError("Выберите категорию товара")
        return {
            "article": self.vars["article"].get(),
            "name": self.vars["name"].get(),
            "unit": self.vars["unit"].get(),
            "price": parse_number(self.vars["price"].get(), "Цена"),
            "min_stock": parse_int(self.vars["min"].get() or "0",
                                   "Минимальный остаток"),
            "category_id": self.categories[cat_name],
        }

    # ----- обработчики -----
    def on_select(self, _event=None):
        selection = self.tree.selection()
        if not selection:
            return
        product = self.service.get_product(int(selection[0]))
        self.selected_id = product.id
        values = {"article": product.article, "name": product.name,
                  "unit": product.unit, "price": f"{product.price:.2f}",
                  "stock": product.stock_qty, "min": product.min_stock,
                  "category": product.category_name}
        for key, value in values.items():
            self.vars[key].set(value)

    @safe_action
    def on_add(self):
        data = self._read_form()
        stock = parse_int(self.vars["stock"].get() or "0", "Остаток")
        self.service.add_product(data["article"], data["name"],
                                 data["category_id"], data["unit"],
                                 data["price"], stock, data["min_stock"])
        self.refresh()
        self.on_clear()

    @safe_action
    def on_save(self):
        if self.selected_id is None:
            messagebox.showinfo("Каталог", "Выберите товар в таблице")
            return
        data = self._read_form()
        self.service.update_product(self.selected_id, data["article"],
                                    data["name"], data["category_id"],
                                    data["unit"], data["price"],
                                    data["min_stock"])
        self.refresh()

    @safe_action
    def on_delete(self):
        if self.selected_id is None:
            messagebox.showinfo("Каталог", "Выберите товар в таблице")
            return
        if not messagebox.askyesno("Удаление", "Удалить выбранный товар?"):
            return
        self.service.delete_product(self.selected_id)
        self.refresh()
        self.on_clear()

    def on_clear(self):
        self.selected_id = None
        for var in self.vars.values():
            var.set("")
        self.tree.selection_remove(self.tree.selection())

    @safe_action
    def on_add_category(self):
        name = simpledialog.askstring("Новая категория", "Название:",
                                      parent=self)
        if name is None:
            return
        self.service.add_category(name)
        self.reload_categories()
