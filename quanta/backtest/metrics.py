"""Backtest metrics."""

from __future__ import annotations

import pandas as pd


def summarize_trades(trades: pd.DataFrame) -> dict[str, float | int]:
    if trades.empty:
        return {
            "trade_count": 0,
            "win_rate": 0.0,
            "avg_return_pct": 0.0,
            "median_return_pct": 0.0,
            "total_return_pct": 0.0,
            "avg_hold_days": 0.0,
            "profit_loss_ratio": 0.0,
            "max_consecutive_losses": 0,
        }
    returns = pd.to_numeric(trades["return_pct"], errors="coerce").fillna(0.0)
    wins = returns[returns > 0]
    losses = returns[returns < 0]
    max_consecutive_losses = 0
    current_losses = 0
    for value in returns:
        if value < 0:
            current_losses += 1
            max_consecutive_losses = max(max_consecutive_losses, current_losses)
        else:
            current_losses = 0
    profit_loss_ratio = (
        abs(float(wins.mean()) / float(losses.mean()))
        if not wins.empty and not losses.empty and losses.mean() != 0
        else 0.0
    )
    compounded = float((1 + returns / 100).prod() - 1) * 100
    return {
        "trade_count": int(len(trades)),
        "win_rate": round(float((returns > 0).mean()) * 100, 2),
        "avg_return_pct": round(float(returns.mean()), 3),
        "median_return_pct": round(float(returns.median()), 3),
        "total_return_pct": round(compounded, 3),
        "avg_hold_days": round(float(pd.to_numeric(trades["hold_days"]).mean()), 2),
        "profit_loss_ratio": round(profit_loss_ratio, 3),
        "max_consecutive_losses": int(max_consecutive_losses),
    }


def objective_score(summary: dict[str, float | int], *, min_trades: int = 8) -> float:
    trade_count = int(summary.get("trade_count", 0))
    if trade_count == 0:
        return -999.0
    count_penalty = max(0, min_trades - trade_count) * 8
    score = (
        float(summary.get("total_return_pct", 0)) * 0.30
        + float(summary.get("avg_return_pct", 0)) * 8
        + float(summary.get("win_rate", 0)) * 0.20
        + float(summary.get("profit_loss_ratio", 0)) * 4
        - count_penalty
    )
    return round(score, 4)

