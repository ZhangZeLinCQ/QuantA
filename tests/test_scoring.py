"""Tests for zhihu features and hybrid scoring."""

from __future__ import annotations

import pandas as pd
import pytest

from quanta.features.zhihu_features import compute_zhihu_score, enrich_zhihu_features, detect_low_absorb_days
from quanta.signals.scoring import generate_hybrid_signal
from tests.test_low_absorb import sample_kline, loose_params


def test_enrich_zhihu_features() -> None:
    df = sample_kline(200)
    enriched = enrich_zhihu_features(df)
    assert "volume_ratio_5" in enriched.columns
    assert "low_absorb_days" in enriched.columns
    assert "drawdown_120d_pct" in enriched.columns


def test_compute_zhihu_score() -> None:
    row = pd.Series({
        "close": 15.0,
        "ma5": 14.8,
        "ma10": 14.5,
        "ma20": 14.0,
        "ma60": 13.5,
        "ma120": 13.0,
        "dif": 0.5,
        "dea": 0.3,
        "macd_hist": 0.4,
        "pct_chg": 2.0,
        "total_mv_yi": 300,
        "avg_amount20_yi": 3.0,
        "pe": 25.0,
        "pb": 3.0,
        "volume_ratio_5": 1.3,
        "ret_20d": 5.0,
        "ret_60d": 10.0,
        "close_to_60d_high_pct": 5.0,
        "close_from_120d_low_pct": 30.0,
        "drawdown_120d_pct": -8.0,
        "low_absorb_days": 3,
        "high60": 16.0,
        "roe": 15.0,
        "revenue_yoy": 20.0,
        "netprofit_yoy": 25.0,
        "debt_to_assets": 40.0,
    })
    score, pattern, reasons = compute_zhihu_score(row)
    assert 0 <= score <= 100
    assert pattern in ("突破+低吸共振", "趋势突破", "缩量回踩低吸", "趋势持有", "其他")
    assert len(reasons) > 0


def test_detect_low_absorb_days() -> None:
    df = sample_kline(200)
    ok, hit_count, detail = detect_low_absorb_days(df, lookback_days=60, recent_days=10, min_hit_days=1)
    assert isinstance(ok, bool)
    assert isinstance(hit_count, int)
    assert isinstance(detail, str)


def test_generate_hybrid_signal() -> None:
    df = sample_kline(280)
    signal = generate_hybrid_signal(
        df, code="600000", name="测试股票", params=loose_params()
    )
    # May or may not trigger depending on data
    if signal is not None:
        assert signal.code == "600000"
        assert signal.hybrid_score >= 0
        assert signal.low_absorb_score >= 0
        assert signal.buy_reason_detail
