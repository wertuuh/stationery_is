"""Тесты сервиса «Оптимизация снабжения»: данные из БД и расчёт плана."""
import pytest

from app.db.seed import DEMO_DEMAND, SUPPLIERS, TRANSPORT_COSTS, seed_demo
from app.exceptions import ValidationError
from app.modules.logistics.service import (DUMMY_CONSUMER, DUMMY_SUPPLIER,
                                           LogisticsService, TransportData,
                                           format_number)


@pytest.fixture
def service(db):
    seed_demo(db)
    return LogisticsService(db)


def test_load_data_reads_seeded_database(service):
    data = service.load_data()
    assert data.supply == [s[1] for s in SUPPLIERS]
    assert data.costs == TRANSPORT_COSTS
    assert [name for _id, name in data.departments] == [
        "Бухгалтерия", "Отдел кадров", "Учебная часть", "Администрация"]


def test_load_data_empty_database_rejected(db):
    with pytest.raises(ValidationError):
        LogisticsService(db).load_data()


def test_load_data_missing_cost_rejected(db, service):
    with db.transaction():
        db.execute("DELETE FROM transport_costs WHERE supplier_id = 1 "
                   "AND department_id = 2")
    with pytest.raises(ValidationError, match="стоимость доставки"):
        service.load_data()


def test_solve_demo_problem(service):
    data = service.load_data()
    result = service.solve(data, service.demo_demand(4))
    assert result.total_cost == 1160
    assert result.rows == [name for _id, name in data.suppliers]
    assert len(result.columns) == 4 and not result.note
    assert [sum(row) for row in result.plan] == data.supply
    assert [sum(col) for col in zip(*result.plan)] == DEMO_DEMAND


def test_surplus_supply_adds_dummy_consumer(service):
    result = service.solve(service.load_data(), [50, 60, 40, 70])
    assert result.dummy_consumer and not result.dummy_supplier
    assert result.columns[-1] == DUMMY_CONSUMER
    assert result.total_cost == 820
    assert "80" in result.note


def test_shortage_adds_dummy_supplier(service):
    result = service.solve(service.load_data(), [100, 110, 80, 90])
    assert result.dummy_supplier and not result.dummy_consumer
    assert result.rows[-1] == DUMMY_SUPPLIER
    assert result.total_cost == 1020
    assert "80" in result.note


def test_edited_supply_is_used(service):
    data = service.load_data()
    edited = TransportData(data.suppliers, data.departments,
                           [150, 80, 70], data.costs)
    result = service.solve(edited, [70, 90, 60, 80])
    assert [sum(row) for row in result.plan] == [150, 80, 70]


def test_wrong_demand_length_rejected(service):
    with pytest.raises(ValidationError):
        service.solve(service.load_data(), [10, 20])


def test_demo_demand_for_other_size_is_zeros(service):
    assert service.demo_demand(4) == DEMO_DEMAND
    assert service.demo_demand(2) == [0, 0]


def test_format_number():
    assert format_number(5) == "5"
    assert format_number(5.0) == "5"
    assert format_number(2.5) == "2.50"
