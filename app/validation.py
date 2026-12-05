"""Общие функции проверки и разбора вводимых данных (Ф-24)."""
import math
from datetime import date as _date

from app.exceptions import ValidationError


def clean_text(value, field):
    """Возвращает строку без пробелов по краям; пустое значение - ошибка."""
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"Поле «{field}» не может быть пустым")
    return value.strip()


def check_number(value, field):
    """Число не меньше нуля (int или float, не bool, не NaN/inf)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValidationError(f"Поле «{field}» должно быть числом")
    if not math.isfinite(value):
        raise ValidationError(f"Поле «{field}» должно быть числом")
    if value < 0:
        raise ValidationError(f"Поле «{field}» не может быть отрицательным")
    return value


def check_int(value, field):
    """Целое число не меньше нуля."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValidationError(f"Поле «{field}» должно быть целым числом")
    if value < 0:
        raise ValidationError(f"Поле «{field}» не может быть отрицательным")
    return value


def parse_number(text, field):
    """Разбирает число из строки ввода (допускается запятая)."""
    try:
        value = float(str(text).strip().replace(",", "."))
    except ValueError:
        raise ValidationError(f"Поле «{field}» должно быть числом") from None
    return check_number(value, field)


def parse_int(text, field):
    """Разбирает целое число из строки ввода."""
    try:
        value = int(str(text).strip())
    except ValueError:
        raise ValidationError(
            f"Поле «{field}» должно быть целым числом") from None
    return check_int(value, field)


def check_positive_int(value, field):
    """Целое число строго больше нуля (количество в позиции)."""
    value = check_int(value, field)
    if value == 0:
        raise ValidationError(f"Поле «{field}» должно быть больше нуля")
    return value


def check_date(value):
    """Дата в формате ГГГГ-ММ-ДД; None означает сегодняшнюю дату."""
    if value is None:
        return _date.today().isoformat()
    try:
        return _date.fromisoformat(value).isoformat()
    except (TypeError, ValueError):
        raise ValidationError(
            "Дата должна быть в формате ГГГГ-ММ-ДД") from None
