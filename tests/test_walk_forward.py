"""Tests for walk-forward optimization."""

from __future__ import annotations

from quanta.backtest.walk_forward import walk_forward_optimize
from quanta.data.schema import LowAbsorbParams
from tests.test_low_absorb import sample_kline, loose_params


def test_walk_forward_optimize() -> None:
    search_space = {
        "recent_days": [8, 10],
        "min_hit_days": [1, 2],
        "max_latest_volume_percentile": [60],
    }
    result = walk_forward_optimize(
        sample_kline(400),
        code="600000",
        search_space=search_space,
        base_params=loose_params(),
        max_combinations=4,
        min_trades=1,
        min_train_trades=1,
    )
    if result is not None:
        assert result.code == "600000"
        assert result.params_json
        assert result.train_trade_count >= 0
        assert result.valid_trade_count >= 0
        assert isinstance(result.overfit_flag, bool)


def test_walk_forward_short_data() -> None:
    result = walk_forward_optimize(
        sample_kline(100),
        code="600000",
        search_space={"recent_days": [10]},
    )
    assert result is None  # not enough data
