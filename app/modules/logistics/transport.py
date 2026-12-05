"""Транспортная задача: баланс, метод минимальной стоимости, метод потенциалов."""
import math
from dataclasses import dataclass

from app.exceptions import TransportProblemError

EPS = 1e-9
MAX_ITERATIONS = 1000


@dataclass
class TransportResult:
    plan: list            # матрица перевозок (с фиктивными строкой/столбцом, если были)
    total_cost: float
    initial_cost: float   # стоимость начального плана
    iterations: int       # число улучшений методом потенциалов
    dummy_supplier: bool
    dummy_consumer: bool
    potentials: tuple     # (u, v) для итогового плана


def _check_number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TransportProblemError(f"Некорректное значение: {value!r}")
    if not math.isfinite(value):
        raise TransportProblemError("Запасы, потребности и стоимости должны быть "
                                    "конечными числами")
    if value < 0:
        raise TransportProblemError("Запасы, потребности и стоимости не могут быть "
                                    "отрицательными")


def _check_shape(supply, demand, costs):
    """Проверить, что данные не пусты и размеры согласованы."""
    if not supply or not demand:
        raise TransportProblemError("Нужен хотя бы один поставщик и один потребитель")
    if len(costs) != len(supply) or any(len(row) != len(demand) for row in costs):
        raise TransportProblemError("Размер матрицы стоимостей не совпадает с запасами "
                                    "и потребностями")


def validate(supply, demand, costs):
    """Проверить корректность исходных данных."""
    _check_shape(supply, demand, costs)
    for value in [*supply, *demand, *(c for row in costs for c in row)]:
        _check_number(value)
    if sum(supply) <= 0 or sum(demand) <= 0:
        raise TransportProblemError("Суммарные запасы и суммарные потребности "
                                    "должны быть больше нуля")


def balance(supply, demand, costs):
    """Привести задачу к закрытому виду.

    Возвращает (запасы, потребности, стоимости, есть фикт. поставщик, есть фикт. потребитель).
    """
    supply, demand = list(supply), list(demand)
    costs = [list(row) for row in costs]
    diff = sum(supply) - sum(demand)
    if diff > EPS:
        demand.append(diff)
        for row in costs:
            row.append(0)
        return supply, demand, costs, False, True
    if diff < -EPS:
        supply.append(-diff)
        costs.append([0] * len(demand))
        return supply, demand, costs, True, False
    return supply, demand, costs, False, False


def initial_plan(supply, demand, costs):
    """Метод минимальной стоимости. Возвращает (матрица, множество базисных клеток)."""
    m, n = len(supply), len(demand)
    rest_s, rest_d = list(supply), list(demand)
    plan = [[0] * n for _ in range(m)]
    rows, cols = set(range(m)), set(range(n))
    basis = set()
    while rows and cols:
        i, j = min(((r, c) for r in rows for c in cols),
                   key=lambda cell: (costs[cell[0]][cell[1]], cell))
        amount = min(rest_s[i], rest_d[j])
        plan[i][j] = amount
        basis.add((i, j))
        rest_s[i] -= amount
        rest_d[j] -= amount
        _close_line(i, j, rest_s, rest_d, rows, cols)
    return plan, basis


def _close_line(i, j, rest_s, rest_d, rows, cols):
    """Вычеркнуть строку или столбец. При вырождении вычёркиваем только одно."""
    row_done, col_done = rest_s[i] <= EPS, rest_d[j] <= EPS
    if row_done and col_done:
        if len(rows) > 1:
            rows.discard(i)
        else:
            cols.discard(j)
    elif row_done:
        rows.discard(i)
    else:
        cols.discard(j)


def potentials(costs, basis, m, n):
    """Потенциалы u_i, v_j из условия u_i + v_j = c_ij для базисных клеток."""
    u, v = [None] * m, [None] * n
    u[0] = 0
    pending = True
    while pending:
        pending = False
        for i, j in basis:
            if u[i] is not None and v[j] is None:
                v[j] = costs[i][j] - u[i]
                pending = True
            elif v[j] is not None and u[i] is None:
                u[i] = costs[i][j] - v[j]
                pending = True
    if None in u or None in v:
        raise TransportProblemError("Базис несвязен: не удалось вычислить потенциалы")
    return u, v


def entering_cell(costs, basis, u, v):
    """Свободная клетка с наименьшей отрицательной оценкой или None."""
    best, best_delta = None, -EPS
    for i in range(len(costs)):
        for j in range(len(costs[0])):
            if (i, j) in basis:
                continue
            delta = costs[i][j] - u[i] - v[j]
            if delta < best_delta:
                best, best_delta = (i, j), delta
    return best


def find_cycle(basis, start):
    """Цикл пересчёта: старт — вводимая клетка, далее чередуем + и -."""
    i0, j0 = start
    adjacency = {}
    for i, j in basis:
        adjacency.setdefault(("r", i), []).append((i, j))
        adjacency.setdefault(("c", j), []).append((i, j))
    path = _search(("r", i0), ("c", j0), adjacency, [], {("r", i0)})
    if path is None:
        raise TransportProblemError("Не удалось построить цикл пересчёта")
    return [start] + path


def _search(node, target, adjacency, path, seen):
    """Поиск пути по дереву базисных клеток от строки к столбцу."""
    if node == target:
        return path
    for cell in adjacency.get(node, []):
        if cell in path:
            continue
        nxt = ("c", cell[1]) if node[0] == "r" else ("r", cell[0])
        if nxt in seen:
            continue
        found = _search(nxt, target, adjacency, path + [cell], seen | {nxt})
        if found is not None:
            return found
    return None


def improve(plan, basis, entering):
    """Один шаг метода потенциалов: перераспределить поставки по циклу."""
    cycle = find_cycle(basis, entering)
    minus = cycle[1::2]
    leaving = min(minus, key=lambda cell: (plan[cell[0]][cell[1]], cell))
    theta = plan[leaving[0]][leaving[1]]
    for index, (i, j) in enumerate(cycle):
        plan[i][j] += theta if index % 2 == 0 else -theta
    basis.add(entering)
    basis.discard(leaving)


def total_cost(plan, costs):
    return sum(plan[i][j] * costs[i][j] for i in range(len(plan)) for j in range(len(plan[0])))


def solve(supply, demand, costs):
    """Полное решение: баланс -> минимальная стоимость -> потенциалы."""
    validate(supply, demand, costs)
    a, b, c, dummy_s, dummy_c = balance(supply, demand, costs)
    plan, basis = initial_plan(a, b, c)
    start_cost = total_cost(plan, c)
    iterations = 0
    while True:
        u, v = potentials(c, basis, len(a), len(b))
        cell = entering_cell(c, basis, u, v)
        if cell is None:
            break
        if iterations >= MAX_ITERATIONS:
            raise TransportProblemError("Превышено число итераций")
        improve(plan, basis, cell)
        iterations += 1
    return TransportResult(plan, total_cost(plan, c), start_cost, iterations,
                           dummy_s, dummy_c, (u, v))
