"""Per-stock parameter search."""

from __future__ import annotations

import itertools
import json
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from quanta.backtest.engine import backtest_one_stock
from quanta.backtest.metrics import objective_score
from quanta.data.schema import LowAbsorbParams


def load_search_space(path: str | Path) -> dict[str, list[Any]]:
    payload = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    return {key: list(value) for key, value in payload.items()}


def iter_param_grid(search_space: dict[str, list[Any]], *, max_combinations: int = 300):
    keys = list(search_space)
    for index, values in enumerate(itertools.product(*(search_space[key] for key in keys))):
        if max_combinations and index >= max_combinations:
            break
        yield dict(zip(keys, values))


def optimize_one_stock(
    df: pd.DataFrame,
    *,
    code: str,
    search_space: dict[str, list[Any]],
    base_params: LowAbsorbParams | None = None,
    max_combinations: int = 300,
    min_trades: int = 8,
) -> dict[str, Any]:
    base = (base_params or LowAbsorbParams()).to_dict()
    best: dict[str, Any] | None = None
    for candidate in iter_param_grid(search_space, max_combinations=max_combinations):
        merged = {**base, **candidate}
        params = LowAbsorbParams.from_mapping(merged)
        result = backtest_one_stock(df, code=code, params=params, params_source="search")
        score = objective_score(result.summary, min_trades=min_trades)
        row = {
            "code": code,
            "objective_score": score,
            "trade_count": result.summary["trade_count"],
            "win_rate": result.summary["win_rate"],
            "avg_return_pct": result.summary["avg_return_pct"],
            "total_return_pct": result.summary["total_return_pct"],
            "avg_hold_days": result.summary["avg_hold_days"],
            "overfit_flag": int(result.summary["trade_count"] < min_trades),
            "params_json": json.dumps(params.to_dict(), ensure_ascii=False, sort_keys=True),
        }
        if best is None or row["objective_score"] > best["objective_score"]:
            best = row
    return best or {
        "code": code,
        "objective_score": -999,
        "trade_count": 0,
        "win_rate": 0,
        "avg_return_pct": 0,
        "total_return_pct": 0,
        "avg_hold_days": 0,
        "overfit_flag": 1,
        "params_json": json.dumps((base_params or LowAbsorbParams()).to_dict(), ensure_ascii=False),
    }

