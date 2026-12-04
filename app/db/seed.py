"""Тестовые данные: 3 поставщика, 4 подразделения, 18 товаров."""
from app.db.database import Database

CATEGORIES = ["Бумага", "Письменные принадлежности", "Папки и архив",
              "Офисные мелочи", "Расходные материалы"]

# (артикул, наименование, категория, ед., цена, остаток, мин. остаток)
PRODUCTS = [
    ("BUM-001", "Бумага А4 500 л.", "Бумага", "пачка", 450, 120, 30),
    ("BUM-002", "Бумага А3 500 л.", "Бумага", "пачка", 890, 25, 10),
    ("BUM-003", "Блокнот А5 60 л.", "Бумага", "шт", 65, 8, 20),
    ("BUM-004", "Стикеры 76x76", "Бумага", "блок", 55, 90, 25),
    ("PIS-001", "Ручка шариковая синяя", "Письменные принадлежности",
     "шт", 15, 300, 100),
    ("PIS-002", "Ручка гелевая чёрная", "Письменные принадлежности",
     "шт", 35, 150, 50),
    ("PIS-003", "Карандаш HB", "Письменные принадлежности", "шт", 12, 200, 60),
    ("PIS-004", "Маркер текстовый", "Письменные принадлежности",
     "шт", 40, 12, 30),
    ("PAP-001", "Папка-регистратор А4", "Папки и архив", "шт", 180, 40, 15),
    ("PAP-002", "Папка-скоросшиватель", "Папки и архив", "шт", 20, 180, 50),
    ("PAP-003", "Файл А4 (100 шт.)", "Папки и архив", "упак", 120, 60, 20),
    ("OFF-001", "Скрепки 28 мм", "Офисные мелочи", "упак", 45, 70, 20),
    ("OFF-002", "Степлер", "Офисные мелочи", "шт", 250, 15, 5),
    ("OFF-003", "Скобы №24/6", "Офисные мелочи", "упак", 30, 4, 15),
    ("OFF-004", "Ножницы офисные", "Офисные мелочи", "шт", 110, 22, 8),
    ("RAS-001", "Картридж для принтера", "Расходные материалы",
     "шт", 3200, 10, 4),
    ("RAS-002", "Клей-карандаш", "Расходные материалы", "шт", 50, 95, 30),
    ("RAS-003", "Корректирующая лента", "Расходные материалы",
     "шт", 60, 80, 25),
]

# Запасы поставщиков (сумма = 300)
SUPPLIERS = [("ООО «Канцопт»", 120), ("ИП Петров", 80),
             ("ООО «Офис-Сервис»", 100)]

# (название подразделения, месячный лимит)
DEPARTMENTS = [("Бухгалтерия", 15000), ("Отдел кадров", 8000),
               ("Учебная часть", 20000), ("Администрация", 12000)]

# Стоимость доставки единицы: строки - поставщики, столбцы - подразделения
TRANSPORT_COSTS = [[4, 8, 8, 6], [6, 3, 5, 9], [9, 7, 2, 5]]

# Потребности подразделений для демонстрации транспортной задачи
# (сумма = 300, задача сбалансирована)
DEMO_DEMAND = [70, 90, 60, 80]


def seed_demo(db: Database) -> bool:
    """Заполняет пустую БД тестовыми данными. True, если заполнила."""
    if db.query_one("SELECT 1 FROM categories LIMIT 1"):
        return False
    with db.transaction():
        for name in CATEGORIES:
            db.execute("INSERT INTO categories(name) VALUES (?)", (name,))
        cat_ids = {r["name"]: r["id"]
                   for r in db.query_all("SELECT id, name FROM categories")}
        for art, name, cat, unit, price, qty, min_q in PRODUCTS:
            db.execute(
                "INSERT INTO products(article, name, category_id, unit, "
                "price, stock_qty, min_stock) VALUES (?,?,?,?,?,?,?)",
                (art, name, cat_ids[cat], unit, price, qty, min_q))
        db.conn.executemany(
            "INSERT INTO suppliers(name, supply_capacity) VALUES (?,?)",
            SUPPLIERS)
        db.conn.executemany(
            "INSERT INTO departments(name, monthly_limit) VALUES (?,?)",
            DEPARTMENTS)
        sup_ids = [r["id"] for r in db.query_all(
            "SELECT id FROM suppliers ORDER BY id")]
        dep_ids = [r["id"] for r in db.query_all(
            "SELECT id FROM departments ORDER BY id")]
        for i, sid in enumerate(sup_ids):
            for j, did in enumerate(dep_ids):
                db.execute(
                    "INSERT INTO transport_costs VALUES (?,?,?)",
                    (sid, did, TRANSPORT_COSTS[i][j]))
    return True
