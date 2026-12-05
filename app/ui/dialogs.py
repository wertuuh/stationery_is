"""Небольшие диалоги, общие для вкладок."""
import tkinter as tk
from tkinter import ttk


def choose_from_list(parent, title, label, options):
    """Окно выбора одного значения из списка.

    options - словарь {название: id}. Возвращает id или None при отмене.
    """
    result = {"value": None}
    win = tk.Toplevel(parent)
    win.title(title)
    win.resizable(False, False)
    win.transient(parent.winfo_toplevel())
    ttk.Label(win, text=label).pack(padx=12, pady=(12, 4))
    var = tk.StringVar()
    box = ttk.Combobox(win, textvariable=var, values=list(options),
                       state="readonly", width=34)
    box.pack(padx=12, pady=4)
    if options:
        box.current(0)

    def accept():
        result["value"] = options.get(var.get())
        win.destroy()

    row = ttk.Frame(win)
    row.pack(pady=10)
    ttk.Button(row, text="OK", command=accept).pack(side="left", padx=6)
    ttk.Button(row, text="Отмена", command=win.destroy).pack(side="left")
    win.grab_set()
    win.wait_window()
    return result["value"]
