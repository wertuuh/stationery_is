"""Главное окно: вкладки по модулям (Ф-23)."""
import tkinter as tk
from tkinter import messagebox, ttk

from app.debug.logger import DebugLogger
from app.modules.catalog.service import CatalogService
from app.ui.catalog_tab import CatalogTab


class MainWindow:
    def __init__(self, root, db):
        self.root = root
        self.db = db
        root.title("ИС учёта канцелярских товаров")
        root.geometry("1200x720")
        root.minsize(900, 560)
        root.report_callback_exception = self._on_error
        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill="both", expand=True)
        self.catalog_tab = CatalogTab(self.notebook, CatalogService(db))
        self.notebook.add(self.catalog_tab, text="Каталог")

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
