"""Модель отчёта: заголовок, колонки и строки."""
from dataclasses import dataclass, field


@dataclass
class Report:
    title: str
    headers: list
    rows: list
    note: str = field(default="")
