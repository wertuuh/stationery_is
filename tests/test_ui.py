"""Тесты интерфейса: главное окно и вкладки (нужен дисплей, на Windows он есть)."""
import tkinter as tk
from tkinter import messagebox, ttk
from types import SimpleNamespace

import pytest

from app.modules.catalog.service import CatalogService
from app.ui.main_window import MainWindow

TAB_TITLES = ["Каталог", "Накладные", "Заявки", "Оптимизация", "Отчёты"]
FORM = {"article": "UI-1", "name": "Тестовая ручка", "unit": "шт",
        "price": "12.5", "stock": "7", "min": "2", "category": "Канцтовары"}


@pytest.fixture(scope="module")
def tk_root():
    """Один корневой Tk на весь файл: повторное создание и уничтожение Tk
    в одном процессе на Windows работает ненадёжно (тесты пропускались
    через один). Окна отдельных тестов создаются как Toplevel."""
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        pytest.skip(f"Нет графического окружения: {exc}")
    root.withdraw()
    yield root
    root.destroy()


@pytest.fixture
def ui(db, monkeypatch, tk_root):
    """Окно на временной БД. Окна с сообщениями об ошибках не показываются,
    их тексты собираются в список errors."""
    errors = []
    monkeypatch.setattr(messagebox, "showerror",
                        lambda title, text, **kw: errors.append(text))
    monkeypatch.setattr(messagebox, "showinfo", lambda *args, **kw: None)
    catalog = CatalogService(db)
    category_id = catalog.add_category("Канцтовары")
    catalog.add_product("SEED-1", "Бумага А4", category_id, "пачка",
                        100.0, 50, 10)
    with db.transaction():
        db.execute("INSERT INTO suppliers(name, supply_capacity) "
                   "VALUES ('Поставщик', 10)")
        db.execute("INSERT INTO departments(name, monthly_limit) "
                   "VALUES ('Бухгалтерия', 1000)")
        db.execute("INSERT INTO transport_costs"
                   "(supplier_id, department_id, cost_per_unit) "
                   "VALUES (1, 1, 3)")
    window_root = tk.Toplevel(tk_root)
    window_root.withdraw()
    window = MainWindow(window_root, db)
    yield SimpleNamespace(root=window_root, win=window, catalog=catalog,
                          errors=errors)
    window_root.destroy()


def button_texts(widget):
    """Подписи всех кнопок внутри виджета."""
    texts = set()
    for child in widget.winfo_children():
        if isinstance(child, ttk.Button):
            texts.add(child.cget("text"))
        texts |= button_texts(child)
    return texts


def fill_form(tab, **changes):
    for key, value in {**FORM, **changes}.items():
        tab.vars[key].set(value)


def test_window_opens_with_five_tabs(ui):
    notebook = ui.win.notebook
    titles = [notebook.tab(tab, "text") for tab in notebook.tabs()]
    assert titles == TAB_TITLES
    assert ui.errors == []


def test_catalog_tab_has_buttons(ui):
    texts = button_texts(ui.win.catalog_tab)
    expected = {"Добавить", "Сохранить изменения", "Удалить",
                "Очистить форму", "Новая категория"}
    assert expected <= texts


def test_add_product_via_form_shows_row(ui):
    tab = ui.win.catalog_tab
    before = len(tab.tree.get_children())
    fill_form(tab)
    tab.on_add()
    rows = [tab.tree.item(iid, "values") for iid in tab.tree.get_children()]
    assert len(rows) == before + 1
    added = next(row for row in rows if str(row[0]) == "UI-1")
    assert added[1] == "Тестовая ручка" and float(added[4]) == 12.5
    assert ui.errors == []


def test_empty_name_shows_error_and_adds_nothing(ui):
    tab = ui.win.catalog_tab
    before = len(tab.tree.get_children())
    fill_form(tab, name="")
    tab.on_add()
    assert ui.errors and "Наименование" in ui.errors[-1]
    assert len(tab.tree.get_children()) == before


def test_switching_tabs_does_not_break_window(ui):
    notebook = ui.win.notebook
    for index in range(len(TAB_TITLES)):
        notebook.select(index)
        ui.root.update()
    assert notebook.index("current") == len(TAB_TITLES) - 1
    assert ui.errors == []


def test_reports_tab_builds_stock_report(ui):
    tab = ui.win.reports_tab
    tab.on_build()
    assert len(tab.tree.get_children()) == 1
    assert "Строк: 1" in tab.status_var.get()
    assert ui.errors == []


def test_logistics_tab_calculates_plan(ui):
    tab = ui.win.logistics_tab
    tab.demand_vars[0].set("10")
    tab.on_calculate()
    assert "Общая стоимость перевозок: 30" in tab.summary_var.get()
    assert ui.errors == []


def test_logistics_tab_rejects_text_instead_of_number(ui):
    tab = ui.win.logistics_tab
    tab.demand_vars[0].set("abc")
    tab.on_calculate()
    assert ui.errors
