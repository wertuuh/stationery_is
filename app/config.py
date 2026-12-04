"""Конфигурация приложения: пути и константы."""
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
LOGS_DIR = BASE_DIR / "logs"
DB_PATH = DATA_DIR / "stationery.db"
SCHEMA_PATH = BASE_DIR / "app" / "db" / "schema.sql"
LOG_PATH = LOGS_DIR / "debug.log"

# Статусы заявки (Ф-11)
ORDER_NEW = "new"
ORDER_APPROVED = "approved"
ORDER_REJECTED = "rejected"
ORDER_FULFILLED = "fulfilled"

# Заявки с этими статусами учитываются в месячном лимите (Ф-10).
# Отклонённые заявки в лимит не входят.
LIMIT_COUNTED_STATUSES = (ORDER_NEW, ORDER_APPROVED, ORDER_FULFILLED)

# Накладные
INVOICE_IN = "in"
INVOICE_OUT = "out"
INVOICE_DRAFT = "draft"
INVOICE_POSTED = "posted"
