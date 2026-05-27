"""Walk-forward validation for per-stock parameter optimization.

Splits data into training and validation windows to detect overfitting.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

import pandas as pd

from quanta.backtest.engine import backtest_one_stock
from quanta.backtest.metrics import objective_score, summarize_trades
from quanta.backtest.per_stock_optimizer import iter_param_grid
from quanta.data.schema import LowAbsorbParams


@dataclass(frozen=True)
class WalkForwardResult:
    """Result of walk-forward optimization for a single stock."""
    code: str
    params_json: str
    params_hash: str
    train_start: str
    train_end: str
    valid_start: str
    valid_end: str
    train_trade_count: int
    valid_trade_count: int
    train_return: float
    valid_return: float
    train_win_rate: float
    valid_win_rate: float
    train_max_drawdown: float
    valid_max_drawdown: float
    train_objective: float
    valid_objective: float
    objective_score: float
    overfit_flag: bool

    def to_dict(self) -> dict[str, Any]:
        return {k: v for k, v in self.__dict__.items()}


def _split_train_valid(
    df: pd.DataFrame,
    train_ratio: float = 0.70,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split dataframe into training and validation sets."""
    split_idx = int(len(df) * train_ratio)
    train = df.iloc[:split_idx].copy().reset_index(drop=True)
    valid = df.iloc[split_idx:].copy().reset_index(drop=True)
    return train, valid


def _params_hash(params: dict[str, Any]) -> str:
    """Create a short hash for parameter combination."""
    import hashlib
    text = json.dumps(params, sort_keys=True, ensure_ascii=False)
    return hashlib.md5(text.encode()).hexdigest()[:12]


def walk_forward_optimize(
    df: pd.DataFrame,
    *,
    code: str,
    search_space: dict[str, list[Any]],
    base_params: LowAbsorbParams | None = None,
    train_ratio: float = 0.70,
    max_combinations: int = 300,
    min_trades: int = 8,
    min_train_trades: int = 5,
) -> WalkForwardResult | None:
    """Run walk-forward optimization for a single stock.

    1. Split data into train (70%) and validation (30%).
    2. Grid search on training set to find best params.
    3. Validate best params on validation set.
    4. Flag as overfit if train >> validation performance.

    Returns WalkForwardResult or None if no valid solution found.
    """
    if len(df) < 300:
        return None

    train_df, valid_df = _split_train_valid(df, train_ratio)
    base = (base_params or LowAbsorbParams()).to_dict()

    best_train_score = -999.0
    best_params: dict[str, Any] | None = None
    best_train_summary: dict | None = None

    # Grid search on training set
    for candidate in iter_param_grid(search_space, max_combinations=max_combinations):
        merged = {**base, **candidate}
        params = LowAbsorbParams.from_mapping(merged)
        result = backtest_one_stock(train_df, code=code, params=params, params_source="search")
        score = objective_score(result.summary, min_trades=min_train_trades)

        if score > best_train_score:
            best_train_score = score
            best_params = merged
            best_train_summary = result.summary

    if best_params is None or best_train_summary is None:
        return None

    # Validate on out-of-sample data
    params = LowAbsorbParams.from_mapping(best_params)
    valid_result = backtest_one_stock(valid_df, code=code, params=params, params_source="walk_forward_valid")
    valid_summary = valid_result.summary
    valid_score = objective_score(valid_summary, min_trades=max(1, min_trades // 2))

    # Detect overfitting
    train_return = float(best_train_summary.get("total_return_pct", 0))
    valid_return = float(valid_summary.get("total_return_pct", 0))
    train_win = float(best_train_summary.get("win_rate", 0))
    valid_win = float(valid_summary.get("win_rate", 0))
    train_count = int(best_train_summary.get("trade_count", 0))
    valid_count = int(valid_summary.get("trade_count", 0))

    # Overfit heuristics:
    # 1. Train return >> valid return (3x+ difference)
    # 2. Train win rate >> valid win rate (20%+ difference)
    # 3. Very few validation trades
    overfit = False
    if train_count >= min_train_trades:
        if train_return > 0 and valid_return < 0:
            overfit = True
        elif train_return > 0 and valid_return > 0 and train_return > valid_return * 3:
            overfit = True
        if train_win > 0 and valid_win > 0 and train_win - valid_win > 20:
            overfit = True
        if valid_count < max(1, min_trades // 3):
            overfit = True

    # Compute composite score (penalize overfitting)
    composite = valid_score if not overfit else valid_score * 0.5

    # Extract train/valid date ranges
    train_dates = pd.to_datetime(train_df["trade_date"] if "trade_date" in train_df.columns else train_df.index)
    valid_dates = pd.to_datetime(valid_df["trade_date"] if "trade_date" in valid_df.columns else valid_df.index)

    return WalkForwardResult(
        code=code,
        params_json=json.dumps(best_params, ensure_ascii=False, sort_keys=True),
        params_hash=_params_hash(best_params),
        train_start=str(train_dates.min().date()) if len(train_dates) > 0 else "",
        train_end=str(train_dates.max().date()) if len(train_dates) > 0 else "",
        valid_start=str(valid_dates.min().date()) if len(valid_dates) > 0 else "",
        valid_end=str(valid_dates.max().date()) if len(valid_dates) > 0 else "",
        train_trade_count=train_count,
        valid_trade_count=valid_count,
        train_return=round(train_return, 3),
        valid_return=round(valid_return, 3),
        train_win_rate=round(train_win, 2),
        valid_win_rate=round(valid_win, 2),
        train_max_drawdown=0.0,  # not computed in basic summary
        valid_max_drawdown=0.0,
        train_objective=round(best_train_score, 4),
        valid_objective=round(valid_score, 4),
        objective_score=round(composite, 4),
        overfit_flag=overfit,
    )
