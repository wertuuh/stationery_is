"""Общие средства интерфейса: перехват ошибок верхнего уровня (Ф-24)."""
import functools
from tkinter import messagebox

from app.debug.logger import DebugLogger
from app.exceptions import StationeryError


def safe_action(method):
    """Декоратор обработчиков кнопок.

    Ошибки приложения показываются понятным сообщением, непредвиденные
    пишутся в лог вместе с traceback, окно при этом не закрывается.
    """
    @functools.wraps(method)
    def wrapper(*args, **kwargs):
        log = DebugLogger.get()
        try:
            return method(*args, **kwargs)
        except StationeryError as exc:
            log.info(f"Ошибка пользователя: {type(exc).__name__}: {exc}")
            messagebox.showerror("Ошибка", str(exc))
        except Exception:
            log.error("Необработанная ошибка в обработчике", exc_info=True)
            messagebox.showerror(
                "Ошибка",
                "Непредвиденная ошибка. Подробности в файле logs/debug.log")
    return wrapper
