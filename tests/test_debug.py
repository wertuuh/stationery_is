"""Тесты отладочных средств: @trace и Timer (формат записей журнала)."""
import pytest

from app.debug.tools import Timer, trace
from tests.log_helpers import capture_log


class _Box:
    @trace
    def put(self, item, note="x"):
        return item


@trace
def _add(a, b):
    return a + b


@trace
def _echo(text):
    return text


@trace
def _boom():
    raise ValueError("boom")


def _first(lines, prefix):
    return next(line for line in lines if line.startswith(prefix))


def test_trace_plain_function_logs_args_and_result():
    with capture_log() as lines:
        assert _add(2, 3) == 5
    assert "args=(2, 3)" in _first(lines, "CALL _add")
    assert "-> 5" in _first(lines, "RET  _add")


def test_trace_hides_self_for_methods():
    with capture_log() as lines:
        _Box().put(5, note="y")
    call = _first(lines, "CALL _Box.put")
    assert "args=(5,)" in call and "kwargs={'note': 'y'}" in call
    assert "object at" not in call


def test_trace_shortens_long_values():
    with capture_log() as lines:
        _echo("x" * 500)
    for prefix in ("CALL _echo", "RET  _echo"):
        line = _first(lines, prefix)
        assert len(line) < 200 and "…" in line


def test_trace_logs_failure_with_time_and_reraises():
    with capture_log() as lines:
        with pytest.raises(ValueError):
            _boom()
    fail = _first(lines, "FAIL _boom")
    assert "ValueError: boom" in fail and "мс" in fail


def test_timer_writes_label_and_elapsed():
    with capture_log() as lines:
        with Timer("проверка") as timer:
            sum(range(1000))
    assert timer.elapsed >= 0
    assert _first(lines, "TIMER проверка:").endswith("мс")


def test_timer_logs_even_when_block_fails():
    with capture_log() as lines:
        with pytest.raises(RuntimeError):
            with Timer("падение"):
                raise RuntimeError("x")
    assert any(line.startswith("TIMER падение:") for line in lines)
