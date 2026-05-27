"""Tests for report writers."""

from __future__ import annotations

import tempfile
from pathlib import Path

import pandas as pd

from quanta.reports.csv_report import write_signals_csv, write_trades_csv
from quanta.reports.html_report import write_signals_html, write_backtest_html, write_optimization_html
from quanta.reports.markdown_report import write_signals_markdown


def test_write_signals_csv() -> None:
    signals = pd.DataFrame([
        {"rank": 1, "code": "600000", "name": "测试", "signal_type": "LOW_ABSORB_CONFIRM",
         "score": 80, "entry_price_ref": 10.0, "stop_price": 9.5, "target_price": 11.0,
         "reward_risk_ratio": 2.0, "suggested_hold_days": 10,
         "buy_reason_short": "低吸确认", "buy_reason_detail": "详细原因", "risk_notes": ""}
    ])
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "signals.csv"
        write_signals_csv(path, signals)
        assert path.exists()
        df = pd.read_csv(path, encoding="utf-8-sig")
        assert len(df) == 1


def test_write_signals_html() -> None:
    signals = pd.DataFrame([
        {"rank": 1, "code": "600000", "name": "测试", "signal_type": "LOW_ABSORB_CONFIRM",
         "score": 80, "entry_price_ref": 10.0, "stop_price": 9.5, "target_price": 11.0,
         "reward_risk_ratio": 2.0, "suggested_hold_days": 10,
         "buy_reason_short": "低吸确认", "buy_reason_detail": "详细原因", "risk_notes": "风险"}
    ])
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "signals.html"
        write_signals_html(path, signals)
        content = path.read_text(encoding="utf-8")
        assert "600000" in content
        assert "QuantA" in content


def test_write_signals_html_empty() -> None:
    signals = pd.DataFrame()
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "signals.html"
        write_signals_html(path, signals)
        content = path.read_text(encoding="utf-8")
        assert "无符合条件" in content


def test_write_backtest_html() -> None:
    summary = {"trade_count": 5, "win_rate": 60.0, "avg_return_pct": 2.5, "total_return_pct": 12.5}
    trades = pd.DataFrame([
        {"code": "600000", "entry_signal_date": "2024-01-01", "entry_trade_date": "2024-01-02",
         "entry_price": 10.0, "exit_signal_date": "2024-01-10", "exit_trade_date": "2024-01-11",
         "exit_price": 10.5, "hold_days": 8, "return_pct": 5.0,
         "entry_reason": "低吸", "exit_reason": "止盈"}
    ])
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "report.html"
        write_backtest_html(path, summary, trades)
        content = path.read_text(encoding="utf-8")
        assert "回测报告" in content
        assert "600000" in content


def test_write_optimization_html() -> None:
    results = pd.DataFrame([
        {"code": "600000", "objective_score": 15.5, "trade_count": 10, "win_rate": 60.0,
         "avg_return_pct": 2.5, "total_return_pct": 25.0, "avg_hold_days": 7.0, "overfit_flag": 0}
    ])
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "optimization.html"
        write_optimization_html(path, results)
        content = path.read_text(encoding="utf-8")
        assert "参数寻优" in content


def test_write_signals_markdown() -> None:
    signals = pd.DataFrame([
        {"rank": 1, "code": "600000", "name": "测试", "signal_type": "LOW_ABSORB_CONFIRM",
         "score": 80, "entry_price_ref": 10.0, "stop_price": 9.5, "target_price": 11.0,
         "reward_risk_ratio": 2.0, "suggested_hold_days": 10,
         "buy_reason_short": "低吸确认", "buy_reason_detail": "详细原因", "risk_notes": ""}
    ])
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "signals.md"
        write_signals_markdown(path, signals)
        content = path.read_text(encoding="utf-8")
        assert "600000" in content
