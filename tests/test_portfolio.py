"""Tests for portfolio management."""

from __future__ import annotations

import pytest

from quanta.portfolio.risk import PortfolioState, Position, should_force_sell, check_portfolio_constraints
from quanta.portfolio.rebalance import build_rebalance_plan, format_rebalance_preview
from quanta.portfolio.sizing import fixed_fraction_sizing, equal_weight_sizing, risk_based_sizing


def test_fixed_fraction_sizing() -> None:
    shares = fixed_fraction_sizing(cash=100000, entry_price=10.0, fraction=0.5)
    assert shares == 5000
    assert fixed_fraction_sizing(cash=0, entry_price=10.0) == 0
    assert fixed_fraction_sizing(cash=100000, entry_price=0) == 0


def test_equal_weight_sizing() -> None:
    shares = equal_weight_sizing(cash=100000, entry_price=10.0, num_positions=2)
    assert shares == 5000


def test_risk_based_sizing() -> None:
    shares = risk_based_sizing(cash=100000, entry_price=10.0, stop_price=9.5, risk_per_trade_pct=2.0)
    assert shares > 0
    # Risk per share = 0.5, max loss = 2000, shares = 4000
    assert shares == 4000


def test_should_force_sell_take_profit() -> None:
    pos = Position(
        code="600000", name="test", entry_signal_date="2024-01-01",
        entry_trade_date="2024-01-02", entry_price=10.0, shares=1000,
        cost_basis=10000, signal_score=80.0, high_watermark=10.0,
    )
    pos.holding_days = 6
    reason = should_force_sell(pos, current_close=11.0, current_high=11.0, take_profit_pct=0.08)
    assert reason == "sell_take_profit"


def test_should_force_sell_stop_loss() -> None:
    pos = Position(
        code="600000", name="test", entry_signal_date="2024-01-01",
        entry_trade_date="2024-01-02", entry_price=10.0, shares=1000,
        cost_basis=10000, signal_score=80.0, high_watermark=10.0,
    )
    pos.holding_days = 6
    reason = should_force_sell(pos, current_close=9.4, current_high=10.0, stop_loss_pct=0.05)
    assert reason == "sell_stop_loss"


def test_should_force_sell_max_hold() -> None:
    pos = Position(
        code="600000", name="test", entry_signal_date="2024-01-01",
        entry_trade_date="2024-01-02", entry_price=10.0, shares=1000,
        cost_basis=10000, signal_score=80.0, high_watermark=10.5,
    )
    pos.holding_days = 10
    reason = should_force_sell(pos, current_close=10.3, current_high=10.5, max_hold_days=10)
    assert reason == "sell_max_hold_days"


def test_should_force_sell_none() -> None:
    pos = Position(
        code="600000", name="test", entry_signal_date="2024-01-01",
        entry_trade_date="2024-01-02", entry_price=10.0, shares=1000,
        cost_basis=10000, signal_score=80.0, high_watermark=10.2,
    )
    pos.holding_days = 3
    reason = should_force_sell(pos, current_close=10.1, current_high=10.2, max_hold_days=10)
    assert reason is None


def test_portfolio_constraints() -> None:
    pos = Position(
        code="600000", name="test", entry_signal_date="2024-01-01",
        entry_trade_date="2024-01-02", entry_price=10.0, shares=5000,
        cost_basis=50000, signal_score=80.0,
    )
    portfolio = PortfolioState(cash=50000, positions=[pos], total_value=100000)
    constraints = check_portfolio_constraints(portfolio, max_positions=2)
    assert constraints["position_count_ok"]
    assert constraints["exposure_ok"]
    assert constraints["cash_buffer_ok"]


def test_build_rebalance_plan() -> None:
    portfolio = PortfolioState(cash=100000, positions=[], total_value=100000)
    candidates = [
        {"code": "600000", "name": "A", "score": 80, "entry_price_ref": 10.0,
         "buy_reason_short": "低吸确认", "reason_code": "added_low_absorb_confirm"},
        {"code": "000001", "name": "B", "score": 70, "entry_price_ref": 15.0,
         "buy_reason_short": "趋势回踩", "reason_code": "added_low_absorb_light"},
    ]
    plan = build_rebalance_plan(
        signal_date="2024-06-01",
        candidates=candidates,
        portfolio=portfolio,
        max_positions=2,
        max_new_buys=2,
    )
    assert len(plan.buy_orders) == 2
    assert plan.buy_orders[0].code == "600000"  # higher score first


def test_format_rebalance_preview() -> None:
    portfolio = PortfolioState(cash=100000, positions=[], total_value=100000)
    candidates = [
        {"code": "600000", "name": "A", "score": 80, "entry_price_ref": 10.0,
         "buy_reason_short": "低吸确认", "reason_code": "added_low_absorb_confirm"},
    ]
    plan = build_rebalance_plan(
        signal_date="2024-06-01", candidates=candidates, portfolio=portfolio
    )
    text = format_rebalance_preview(plan)
    assert "调仓预览" in text
    assert "600000" in text
