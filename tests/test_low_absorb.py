from __future__ import annotations

import pandas as pd

from quanta.backtest.engine import backtest_one_stock
from quanta.backtest.per_stock_optimizer import optimize_one_stock
from quanta.data.schema import LowAbsorbParams
from quanta.signals.rules import generate_low_absorb_signal


def sample_kline(days: int = 280) -> pd.DataFrame:
    dates = pd.bdate_range("2024-01-01", periods=days)
    rows = []
    price = 10.0
    for idx, date in enumerate(dates):
        price *= 1.001
        volume = 1_000_000
        pct = 0.1
        if idx in {days - 9, days - 6, days - 3, days - 1}:
            pct = -0.4
            volume = 120_000
        open_price = price * 0.995
        close = price * (1 + pct / 100)
        rows.append(
            {
                "date": date,
                "open": open_price,
                "high": max(open_price, close) * 1.01,
                "low": min(open_price, close) * 0.99,
                "close": close,
                "pct_chg": pct,
                "volume": volume,
                "amount": volume * close,
            }
        )
        price = close
    return pd.DataFrame(rows)


def loose_params() -> LowAbsorbParams:
    return LowAbsorbParams(
        min_hit_days=2,
        max_latest_volume_percentile=60,
        recent_volume_shrink_ratio=1.2,
        min_distance_from_60d_low_pct=0,
        min_reward_risk_ratio=0.5,
        min_low_absorb_score=50,
        require_not_break_low_volume_low=False,
    )


def test_generate_low_absorb_signal() -> None:
    signal = generate_low_absorb_signal(sample_kline(), code="600000", params=loose_params())
    assert signal is not None
    assert signal.code == "600000"
    assert signal.reasons


def test_backtest_one_stock_returns_summary() -> None:
    result = backtest_one_stock(sample_kline(320), code="600000", params=loose_params())
    assert "trade_count" in result.summary
    assert "signal_count" in result.summary


def test_optimize_one_stock_returns_params() -> None:
    search_space = {
        "recent_days": [8, 10],
        "min_hit_days": [1, 2],
        "max_latest_volume_percentile": [60],
    }
    row = optimize_one_stock(
        sample_kline(320),
        code="600000",
        search_space=search_space,
        base_params=loose_params(),
        max_combinations=4,
        min_trades=1,
    )
    assert row["code"] == "600000"
    assert "params_json" in row
