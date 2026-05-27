"""Portfolio risk management."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Position:
    """Tracks a single open position."""
    code: str
    name: str
    entry_signal_date: str
    entry_trade_date: str
    entry_price: float
    shares: int
    cost_basis: float  # total cost including fees
    signal_score: float
    stop_price: float | None = None
    target_price: float | None = None
    high_watermark: float = 0.0
    holding_days: int = 0
    last_buy_date: str = ""

    @property
    def market_value(self) -> float:
        """Current market value (needs external price update)."""
        return self.entry_price * self.shares

    def update_holding_days(self, trade_date: str) -> None:
        self.holding_days += 1
        self.last_buy_date = trade_date

    def update_high_watermark(self, high: float) -> None:
        if high > self.high_watermark:
            self.high_watermark = high


@dataclass
class PortfolioState:
    """Snapshot of portfolio state."""
    cash: float
    positions: list[Position]
    total_value: float  # cash + sum of market values

    @property
    def position_count(self) -> int:
        return len(self.positions)

    @property
    def exposure_ratio(self) -> float:
        if self.total_value <= 0:
            return 0.0
        invested = sum(p.entry_price * p.shares for p in self.positions)
        return invested / self.total_value

    def codes_in_portfolio(self) -> set[str]:
        return {p.code for p in self.positions}


def check_portfolio_constraints(
    portfolio: PortfolioState,
    max_positions: int = 2,
    max_exposure: float = 0.90,
    cash_buffer_ratio: float = 0.10,
) -> dict[str, bool]:
    """Check if portfolio is within risk constraints.

    Returns dict of constraint_name -> is_ok.
    """
    min_cash = portfolio.total_value * cash_buffer_ratio
    return {
        "position_count_ok": portfolio.position_count <= max_positions,
        "exposure_ok": portfolio.exposure_ratio <= max_exposure,
        "cash_buffer_ok": portfolio.cash >= min_cash,
    }


def should_force_sell(
    position: Position,
    current_close: float,
    current_high: float,
    max_hold_days: int = 10,
    take_profit_pct: float = 0.08,
    stop_loss_pct: float = 0.05,
    trailing_stop_pct: float | None = None,
) -> str | None:
    """Check if a position should be force-sold.

    Returns exit reason or None.
    """
    position.update_high_watermark(current_high)

    # Take profit
    if current_close >= position.entry_price * (1 + take_profit_pct):
        return "sell_take_profit"

    # Stop loss
    if current_close <= position.entry_price * (1 - stop_loss_pct):
        return "sell_stop_loss"

    # Trailing stop (from high watermark)
    if trailing_stop_pct and position.high_watermark > 0:
        trailing_stop_price = position.high_watermark * (1 - trailing_stop_pct)
        if current_close <= trailing_stop_price:
            return "sell_trailing_stop"

    # Max hold days
    if position.holding_days >= max_hold_days:
        return "sell_max_hold_days"

    return None
