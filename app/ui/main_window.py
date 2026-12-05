"""Главное окно: вкладки по модулям (Ф-23)."""
import tkinter as tk
from tkinter import messagebox, ttk

from app.debug.logger import DebugLogger
from app.modules.catalog.service import CatalogService
from app.modules.invoices.service import InvoiceService
from app.ui.catalog_tab import CatalogTab
from app.ui.invoices_tab import InvoicesTab


class MainWindow:
    def __init__(self, root, db):
        self.root = root
        self.db = db
        root.title("ИС учёта канцелярских товаров")
        root.geometry("1100x700")
        root.minsize(900, 600)
        root.report_callback_exception = self._on_error
        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill="both", expand=True)
        self.notebook.bind("<<NotebookTabChanged>>", self._on_tab_changed)
        catalog = CatalogService(db)
        invoices = InvoiceService(db, catalog)
        self.catalog_tab = CatalogTab(self.notebook, catalog)
        self.invoices_tab = InvoicesTab(self.notebook, invoices, catalog)
        self.notebook.add(self.catalog_tab, text="Каталог")
        self.notebook.add(self.invoices_tab, text="Накладные")

    def _on_tab_changed(self, _event=None):
        """При переходе на вкладку обновляем её данные (остатки могли
        измениться на другой вкладке)."""
        tab = self.notebook.nametowidget(self.notebook.select())
        hook = getattr(tab, "on_show", None)
        if hook:
            hook()

    @staticmethod
    def _on_error(exc_type, exc, tb):
        """Последний рубеж: пишем traceback в лог и не роняем окно."""
        DebugLogger.get().error(
            "Необработанное исключение в окне",
            exc_info=(exc_type, exc, tb))
        messagebox.showerror(
            "Ошибка",
            "Непредвиденная ошибка. Подробности в файле logs/debug.log")


def run(db):
    root = tk.Tk()
    MainWindow(root, db)
    root.mainloop()
