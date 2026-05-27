"""Tests for execution constraints."""

from __future__ import annotations

import pytest

from quanta.backtest.execution import (
    ExecutionState,
    execute_buy_order,
    execute_sell_order,
    is_limit_up,
    is_limit_down,
    is_suspended,
    check_suspended_or_limit,
)
from quanta.data.schema import BacktestConfig


def test_t_plus_one() -> None:
    state = ExecutionState(t_plus_one=True)
    state.record_buy("600000")
    assert not state.can_sell("600000")
    state.new_day()
    assert state.can_sell("600000")


def test_t_plus_one_disabled() -> None:
    state = ExecutionState(t_plus_one=False)
    state.record_buy("600000")
    assert state.can_sell("600000")


def test_is_limit_up() -> None:
    assert is_limit_up(9.9)
    assert is_limit_up(19.8, code="300001")  # 创业板
    assert not is_limit_up(5.0)


def test_is_limit_down() -> None:
    assert is_limit_down(-9.9)
    assert is_limit_down(-19.8, code="688001")  # 科创板
    assert not is_limit_down(-5.0)


def test_is_suspended() -> None:
    assert is_suspended(0)
    assert not is_suspended(1000)


def test_execute_buy_order() -> None:
    config = BacktestConfig(commission_rate=0.0003, slippage_bps=10)
    result = execute_buy_order(10.0, 100000, config)
    assert result.success
    assert result.shares > 0
    assert result.cost > 0


def test_execute_buy_order_insufficient_cash() -> None:
    config = BacktestConfig()
    result = execute_buy_order(10.0, 50, config)
    assert not result.success
    assert "资金不足" in result.reason


def test_execute_buy_order_limit_up_blocked() -> None:
    config = BacktestConfig()
    result = execute_buy_order(10.0, 100000, config, code="600000", pct_chg=9.9)
    assert not result.success
    assert "涨停" in result.reason


def test_execute_sell_order() -> None:
    config = BacktestConfig(commission_rate=0.0003, stamp_duty_sell_rate=0.0005, slippage_bps=10)
    result = execute_sell_order(10.0, 1000, config)
    assert result.success
    assert result.cost > 0


def test_execute_sell_order_limit_down_blocked() -> None:
    config = BacktestConfig()
    result = execute_sell_order(10.0, 1000, config, code="600000", pct_chg=-9.9)
    assert not result.success
    assert "跌停" in result.reason


def test_check_suspended_or_limit() -> None:
    blocked, reason = check_suspended_or_limit({"volume": 0})
    assert blocked
    assert reason == "blocked_suspended"

    blocked, reason = check_suspended_or_limit({"volume": 1000, "pct_chg": -9.9})
    assert blocked
    assert reason == "blocked_limit_down"

    blocked, reason = check_suspended_or_limit({"volume": 1000, "pct_chg": 2.0})
    assert not blocked
