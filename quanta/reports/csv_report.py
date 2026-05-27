"""CSV report writers."""

from __future__ import annotations

from pathlib import Path

import pandas as pd


def write_signals_csv(path: str | Path, signals: pd.DataFrame) -> Path:
    """Write signals to CSV with utf-8-sig encoding for Excel compatibility."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    signals.to_csv(path, index=False, encoding="utf-8-sig")
    return path


def write_trades_csv(path: str | Path, trades: pd.DataFrame) -> Path:
    """Write trade records to CSV."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    trades.to_csv(path, index=False, encoding="utf-8-sig")
    return path


def write_backtest_summary_csv(path: str | Path, summary: dict) -> Path:
    """Write backtest summary as a single-row CSV."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame([summary])
    df.to_csv(path, index=False, encoding="utf-8-sig")
    return path


def write_optimization_csv(path: str | Path, results: pd.DataFrame) -> Path:
    """Write per-stock optimization results."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    results.to_csv(path, index=False, encoding="utf-8-sig")
    return path


def write_walk_forward_csv(path: str | Path, results: pd.DataFrame) -> Path:
    """Write walk-forward validation results."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    results.to_csv(path, index=False, encoding="utf-8-sig")
    return path
