"""Экспорт отчёта в CSV (Ф-16).

Кодировка utf-8-sig и разделитель «;» нужны, чтобы файл правильно
открывался в Excel; дробные числа пишутся с запятой.
"""
import csv

from app.exceptions import ValidationError


def format_cell(value):
    """Значение ячейки для CSV."""
    if isinstance(value, float):
        if value.is_integer():
            return str(int(value))
        return f"{value:.2f}".replace(".", ",")
    return str(value)


def write_csv(report, path):
    """Записывает заголовки и строки отчёта в файл path."""
    if not path:
        raise ValidationError("Не указан файл для сохранения")
    try:
        with open(path, "w", encoding="utf-8-sig", newline="") as file:
            writer = csv.writer(file, delimiter=";")
            writer.writerow(report.headers)
            for row in report.rows:
                writer.writerow([format_cell(v) for v in row])
    except OSError as exc:
        raise ValidationError(f"Не удалось сохранить файл: {exc}") from exc
