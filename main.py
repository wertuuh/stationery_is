"""Точка входа. Пока (шаг 4) создаёт БД и заполняет её тестовыми данными."""
from app.config import DB_PATH
from app.db.database import Database
from app.db.seed import seed_demo
from app.debug.logger import DebugLogger


def main():
    log = DebugLogger.get()
    db = Database(DB_PATH)
    db.init_schema()
    filled = seed_demo(db)
    log.info(f"Запуск приложения, тестовые данные добавлены: {filled}")
    count = db.query_one("SELECT COUNT(*) AS c FROM products")["c"]
    print(f"База: {DB_PATH}")
    print(f"Товаров в каталоге: {count}")
    db.close()


if __name__ == "__main__":
    main()
