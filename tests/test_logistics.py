"""Тесты модуля «Оптимизация снабжения» (транспортная задача)."""
import random

import pytest

from app.exceptions import TransportProblemError
from app.modules.logistics import transport

linprog = pytest.importorskip("scipy.optimize").linprog


def reference_cost(supply, demand, costs):
    """Контрольное решение через scipy (только для сверки, алгоритм написан вручную)."""
    a, b, c, *_ = transport.balance(supply, demand, costs)
    m, n = len(a), len(b)
    flat = [c[i][j] for i in range(m) for j in range(n)]
    rows = [[1 if k // n == i else 0 for k in range(m * n)] for i in range(m)]
    cols = [[1 if k % n == j else 0 for k in range(m * n)] for j in range(n)]
    res = linprog(flat, A_eq=rows + cols, b_eq=list(a) + list(b), bounds=(0, None))
    return res.fun


def check_plan(result, supply, demand):
    """План допустим: суммы по строкам и столбцам равны запасам и потребностям."""
    a, b, *_ = transport.balance(supply, demand, [[0] * len(demand)] * len(supply))
    plan = result.plan
    assert [sum(row) for row in plan] == pytest.approx(a)
    assert [sum(col) for col in zip(*plan)] == pytest.approx(b)
    assert all(x >= -1e-9 for row in plan for x in row)


def test_balanced_problem_matches_reference():
    supply, demand = [120, 80, 100], [80, 70, 90, 60]
    costs = [[4, 6, 8, 5], [7, 3, 5, 9], [6, 8, 4, 7]]
    result = transport.solve(supply, demand, costs)
    check_plan(result, supply, demand)
    assert not result.dummy_supplier and not result.dummy_consumer
    assert result.total_cost == pytest.approx(reference_cost(supply, demand, costs))
    assert result.total_cost <= result.initial_cost


def test_trivial_known_answer():
    result = transport.solve([10, 10], [10, 10], [[1, 2], [2, 1]])
    assert result.total_cost == 20
    assert result.plan == [[10, 0], [0, 10]]


def test_surplus_supply_adds_dummy_consumer():
    supply, demand = [50, 40], [30, 20]
    costs = [[2, 5], [4, 1]]
    result = transport.solve(supply, demand, costs)
    assert result.dummy_consumer and not result.dummy_supplier
    assert len(result.plan[0]) == 3
    check_plan(result, supply, demand)
    assert result.total_cost == pytest.approx(reference_cost(supply, demand, costs))


def test_shortage_adds_dummy_supplier():
    supply, demand = [20, 15], [30, 25]
    costs = [[3, 1], [2, 4]]
    result = transport.solve(supply, demand, costs)
    assert result.dummy_supplier and not result.dummy_consumer
    assert len(result.plan) == 3
    check_plan(result, supply, demand)
    assert result.total_cost == pytest.approx(reference_cost(supply, demand, costs))


def test_degenerate_problem():
    """Вырожденный случай: частичные суммы запасов и потребностей совпадают."""
    supply, demand = [20, 30], [20, 30]
    costs = [[1, 3], [4, 2]]
    result = transport.solve(supply, demand, costs)
    check_plan(result, supply, demand)
    assert result.total_cost == pytest.approx(reference_cost(supply, demand, costs))


def test_random_problems_match_reference():
    rng = random.Random(20)
    for _ in range(25):
        m, n = rng.randint(2, 5), rng.randint(2, 5)
        supply = [rng.randint(1, 40) for _ in range(m)]
        demand = [rng.randint(1, 40) for _ in range(n)]
        costs = [[rng.randint(1, 15) for _ in range(n)] for _ in range(m)]
        result = transport.solve(supply, demand, costs)
        check_plan(result, supply, demand)
        assert result.total_cost == pytest.approx(reference_cost(supply, demand, costs))


@pytest.mark.parametrize("supply, demand, costs", [
    ([], [5], []),
    ([5, 5], [5], [[1], [2], [3]]),
    ([-5], [5], [[1]]),
    ([5], [5], [[-1]]),
    ([5], ["x"], [[1]]),
    ([float("inf")], [5], [[1]]),
    ([5], [5], [[float("inf")]]),
    ([float("nan")], [5], [[1]]),
    ([0], [0], [[1]]),
    ([0, 0], [5], [[1], [2]]),
])
def test_invalid_input(supply, demand, costs):
    with pytest.raises(TransportProblemError):
        transport.solve(supply, demand, costs)
