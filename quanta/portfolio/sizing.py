"""Position sizing utilities."""

from __future__ import annotations

import math


def fixed_fraction_sizing(
    cash: float,
    entry_price: float,
    fraction: float = 0.50,
    lot_size: int = 100,
) -> int:
    """Allocate a fixed fraction of cash to a position.

    Returns number of shares (rounded down to lot_size).
    """
    if entry_price <= 0 or cash <= 0:
        return 0
    target_value = cash * fraction
    shares = int(target_value / entry_price // lot_size) * lot_size
    return max(0, shares)


def equal_weight_sizing(
    cash: float,
    entry_price: float,
    num_positions: int,
    lot_size: int = 100,
) -> int:
    """Allocate cash equally across num_positions slots.

    Returns number of shares (rounded down to lot_size).
    """
    if entry_price <= 0 or cash <= 0 or num_positions <= 0:
        return 0
    per_position = cash / num_positions
    shares = int(per_position / entry_price // lot_size) * lot_size
    return max(0, shares)


def risk_based_sizing(
    cash: float,
    entry_price: float,
    stop_price: float,
    risk_per_trade_pct: float = 2.0,
    lot_size: int = 100,
) -> int:
    """Size position so that a stop-loss hit loses at most risk_per_trade_pct of cash.

    Returns number of shares (rounded down to lot_size).
    """
    if entry_price <= 0 or stop_price <= 0 or stop_price >= entry_price or cash <= 0:
        return 0
    risk_per_share = entry_price - stop_price
    max_loss = cash * risk_per_trade_pct / 100
    shares = int(max_loss / risk_per_share // lot_size) * lot_size
    return max(0, shares)
