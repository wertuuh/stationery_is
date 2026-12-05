"""Исключения приложения. Все наследуются от StationeryError."""


class StationeryError(Exception):
    """Базовый класс всех ошибок приложения."""


class ValidationError(StationeryError):
    """Некорректный ввод (пустое имя, отрицательная цена и т. п.)."""


class DuplicateArticleError(StationeryError):
    """Товар с таким артикулом уже существует."""


class ProductNotFoundError(StationeryError):
    """Товар не найден."""


class InsufficientStockError(StationeryError):
    """Не хватает остатка при проведении расходной накладной."""


class LimitExceededError(StationeryError):
    """Превышен месячный лимит подразделения."""


class InvalidStatusTransitionError(StationeryError):
    """Запрещённая смена статуса заявки или накладной."""


class TransportProblemError(StationeryError):
    """Некорректные данные транспортной задачи."""
