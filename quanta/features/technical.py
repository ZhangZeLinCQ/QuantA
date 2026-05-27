"""Technical feature helpers."""

from __future__ import annotations

import pandas as pd


def enrich_technical(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["pct_chg"] = out.get("pct_chg", out["close"].pct_change() * 100)
    for window in (5, 10, 20, 60, 120):
        out[f"ma{window}"] = out["close"].rolling(window).mean()
        out[f"vol_ma{window}"] = out["volume"].rolling(window).mean()
    out["amount_ma20"] = out["amount"].rolling(20).mean()
    out["high20"] = out["high"].rolling(20).max()
    out["high60"] = out["high"].rolling(60).max()
    out["low60"] = out["low"].rolling(60).min()
    out["high120"] = out["high"].rolling(120).max()
    out["low120"] = out["low"].rolling(120).min()
    ema12 = out["close"].ewm(span=12, adjust=False).mean()
    ema26 = out["close"].ewm(span=26, adjust=False).mean()
    out["dif"] = ema12 - ema26
    out["dea"] = out["dif"].ewm(span=9, adjust=False).mean()
    out["macd_hist"] = (out["dif"] - out["dea"]) * 2
    return out


def percentile_rank(value: float, series: pd.Series) -> float:
    valid = pd.to_numeric(series, errors="coerce").dropna()
    if valid.empty:
        return float("nan")
    return float((valid <= value).sum() / len(valid) * 100)

