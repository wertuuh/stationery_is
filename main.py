"""Точка входа: создаёт БД, заполняет тестовыми данными, открывает окно."""
from app.config import DB_PATH
from app.db.database import Database
from app.db.seed import seed_demo
from app.debug.logger import DebugLogger
from app.ui.main_window import run


def main():
    log = DebugLogger.get()
    db = Database(DB_PATH)
    db.init_schema()
    filled = seed_demo(db)
    log.info(f"Запуск приложения, тестовые данные добавлены: {filled}")
    try:
        run(db)
    finally:
        db.close()
        log.info("Приложение закрыто")


if __name__ == "__main__":
    main()
