"""Execution constraints for realistic backtesting.

Handles A-share market rules: T+1, limit-up/down, suspended stocks,
minimum lot sizes, commission, stamp duty, slippage.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from quanta.data.schema import BacktestConfig


LIMIT_UP_PCT = 10.0
LIMIT_DOWN_PCT = -10.0
STAR_LIMIT_UP_PCT = 20.0  # 科创板/创业板 20%
STAR_LIMIT_DOWN_PCT = -20.0
LOT_SIZE = 100


@dataclass
class ExecutionState:
    """Tracks execution constraints during backtest."""
    t_plus_one: bool = True
    min_lot_size: int = LOT_SIZE

    # Current position tracking for T+1
    _bought_today: dict[str, bool] = None  # code -> bought today

    def __post_init__(self):
        if self._bought_today is None:
            self._bought_today = {}

    def new_day(self) -> None:
        """Reset daily tracking (call at start of each trading day)."""
        self._bought_today.clear()

    def can_sell(self, code: str) -> bool:
        """Check if a stock can be sold (T+1 constraint)."""
        if not self.t_plus_one:
            return True
        return not self._bought_today.get(code, False)

    def record_buy(self, code: str) -> None:
        """Record that a stock was bought today."""
        self._bought_today[code] = True


def is_limit_up(pct_chg: float, code: str = "") -> bool:
    """Check if stock hit limit up."""
    threshold = STAR_LIMIT_UP_PCT if _is_star_board(code) else LIMIT_UP_PCT
    return pct_chg >= threshold - 0.2  # small tolerance


def is_limit_down(pct_chg: float, code: str = "") -> bool:
    """Check if stock hit limit down."""
    threshold = STAR_LIMIT_DOWN_PCT if _is_star_board(code) else LIMIT_DOWN_PCT
    return pct_chg <= threshold + 0.2  # small tolerance


def is_suspended(volume: int) -> bool:
    """Check if stock appears suspended (zero volume)."""
    return volume <= 0


def _is_star_board(code: str) -> bool:
    """Check if stock is on 科创板 (688xxx) or 创业板 (300xxx/301xxx)."""
    code = str(code).zfill(6)
    return code.startswith(("688", "300", "301"))


@dataclass(frozen=True)
class OrderResult:
    """Result of attempting to execute an order."""
    success: bool
    price: float
    shares: int
    cost: float  # total cost including fees
    reason: str = ""
    reason_code: str = ""


def execute_buy_order(
    price: float,
    cash: float,
    config: BacktestConfig,
    *,
    target_shares: int = 0,
    lot_size: int = LOT_SIZE,
    code: str = "",
    pct_chg: float = 0.0,
) -> OrderResult:
    """Execute a buy order with realistic constraints.

    Args:
        price: Expected execution price (next-day open).
        cash: Available cash.
        config: Backtest configuration.
        target_shares: Desired shares (0 = use all available cash).
        lot_size: Minimum lot size.
        code: Stock code for limit-up check.
        pct_chg: Price change pct for limit-up check.

    Returns:
        OrderResult with actual execution details.
    """
    # Check limit up - cannot buy at limit up
    if is_limit_up(pct_chg, code):
        return OrderResult(0, 0, 0, 0, "涨停无法买入", "blocked_limit_up")

    # Apply slippage and commission
    effective_price = price * (1 + config.slippage_bps / 10000)
    commission = max(5.0, effective_price * config.commission_rate)  # min 5 yuan

    if target_shares <= 0:
        # Use all available cash
        shares = int(cash / (effective_price + commission) // lot_size) * lot_size
    else:
        shares = target_shares

    if shares < lot_size:
        return OrderResult(0, 0, 0, 0, "资金不足", "skipped_insufficient_cash")

    total_cost = effective_price * shares + max(5.0, effective_price * shares * config.commission_rate)
    if total_cost > cash:
        shares -= lot_size
        if shares < lot_size:
            return OrderResult(0, 0, 0, 0, "资金不足", "skipped_insufficient_cash")
        total_cost = effective_price * shares + max(5.0, effective_price * shares * config.commission_rate)

    return OrderResult(
        success=True,
        price=effective_price,
        shares=shares,
        cost=total_cost,
        reason="买入成功",
        reason_code="buy",
    )


def execute_sell_order(
    price: float,
    shares: int,
    config: BacktestConfig,
    *,
    code: str = "",
    pct_chg: float = 0.0,
) -> OrderResult:
    """Execute a sell order with realistic constraints.

    Args:
        price: Expected execution price (next-day open).
        shares: Shares to sell.
        config: Backtest configuration.
        code: Stock code for limit-down check.
        pct_chg: Price change pct for limit-down check.

    Returns:
        OrderResult with actual execution details.
    """
    if shares <= 0:
        return OrderResult(0, 0, 0, 0, "无可卖股份", "blocked_no_shares")

    # Check limit down - cannot sell at limit down
    if is_limit_down(pct_chg, code):
        return OrderResult(0, 0, 0, 0, "跌停无法卖出", "blocked_limit_down")

    # Apply slippage and costs
    effective_price = price * (1 - config.slippage_bps / 10000)
    commission = max(5.0, effective_price * shares * config.commission_rate)
    stamp_duty = effective_price * shares * config.stamp_duty_sell_rate
    net_proceeds = effective_price * shares - commission - stamp_duty

    return OrderResult(
        success=True,
        price=effective_price,
        shares=shares,
        cost=net_proceeds,
        reason="卖出成功",
        reason_code="sell",
    )


def check_suspended_or_limit(
    row: dict[str, Any],
    code: str = "",
) -> tuple[bool, str]:
    """Check if a stock is suspended or at limit price.

    Returns (is_blocked, reason).
    """
    volume = float(row.get("volume", 0) or 0)
    if is_suspended(volume):
        return True, "blocked_suspended"

    pct_chg = float(row.get("pct_chg", 0) or 0)
    if is_limit_down(pct_chg, code):
        return True, "blocked_limit_down"

    return False, ""
