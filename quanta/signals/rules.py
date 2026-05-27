"""Explainable low-absorb signal rules."""

from __future__ import annotations

import math
from typing import Any

import pandas as pd

from quanta.data.schema import LowAbsorbParams, Signal
from quanta.features.technical import enrich_technical, percentile_rank
from quanta.signals.explain import build_low_absorb_reasons


def _is_down_day(row: pd.Series) -> bool:
    return float(row["pct_chg"]) < 0


def _reward_risk(close: float, stop: float | None, target: float | None) -> float | None:
    if stop is None or target is None:
        return None
    risk = close - stop
    reward = target - close
    if risk <= 0 or reward <= 0:
        return None
    return reward / risk


def _confirm_signal(rows: pd.DataFrame, hit_index: int) -> str:
    hit = rows.iloc[hit_index]
    start = hit_index + 1
    end = min(hit_index + 4, len(rows))
    if start >= end:
        return "无"
    avg_vol = rows["volume"].iloc[max(0, hit_index - 5) : hit_index + 1].mean()
    for _, row in rows.iloc[start:end].iterrows():
        if row["pct_chg"] > 0 and row["close"] > hit["high"] and row["volume"] > avg_vol:
            return f"{row['date'].date()} 放量阳线突破地量日高点"
    return "无"


def score_low_absorb(metrics: dict[str, Any]) -> tuple[float, dict[str, float]]:
    hit_percentiles = metrics["hit_percentiles"]
    worst_hit = max(hit_percentiles) if hit_percentiles else 100.0
    hit_score = max(0.0, min(100.0, 110 - worst_hit * 6))
    latest_candidates = [
        value
        for value in (
            metrics.get("latest_down_volume_percentile"),
            metrics.get("latest_volume_percentile"),
        )
        if value is not None and not math.isnan(value)
    ]
    latest_score = max(0.0, min(100.0, 110 - min(latest_candidates) * 3)) if latest_candidates else 40.0
    exhaustion = hit_score * 0.70 + latest_score * 0.30

    ratio = metrics.get("recent_volume_ratio")
    if ratio is None or math.isnan(ratio):
        shrink = 45.0
    elif ratio <= 0.55:
        shrink = 100.0
    elif ratio <= 0.70:
        shrink = 85.0
    elif ratio <= 0.85:
        shrink = 65.0
    elif ratio <= 1.0:
        shrink = 45.0
    else:
        shrink = 20.0

    position = 100.0
    drop_20 = metrics.get("drop_20d_pct")
    if drop_20 is not None and not math.isnan(drop_20):
        if drop_20 < -25:
            position -= 55
        elif drop_20 < -20:
            position -= 40
        elif drop_20 < -15:
            position -= 22
        elif drop_20 < -10:
            position -= 10
    dist_low = metrics.get("distance_from_60d_low_pct")
    if dist_low is not None and not math.isnan(dist_low):
        if dist_low < 2:
            position -= 45
        elif dist_low < 5:
            position -= 25
        elif dist_low < 8:
            position -= 10
    if not metrics.get("not_break_low_volume_low"):
        position -= 45
    position = max(0.0, min(100.0, position))

    trend = 35.0
    trend += 25 if metrics.get("price_above_ma5") else 0
    trend += 20 if metrics.get("price_above_ma10") else 0
    trend += 15 if metrics.get("price_above_ma20") else 0
    trend += 5 if metrics.get("price_above_ma60") else 0
    trend = max(0.0, min(100.0, trend))

    confirm = 100.0 if metrics.get("confirm_signal") != "无" else 45.0
    rr = metrics.get("reward_risk_ratio")
    if rr is None or math.isnan(rr):
        reward_risk = 35.0
    elif rr >= 3:
        reward_risk = 100.0
    elif rr >= 2:
        reward_risk = 82.0
    elif rr >= 1.5:
        reward_risk = 62.0
    elif rr >= 1:
        reward_risk = 42.0
    else:
        reward_risk = 18.0

    total = exhaustion * 0.25 + shrink * 0.15 + position * 0.20 + trend * 0.15 + confirm * 0.15 + reward_risk * 0.10
    detail = {
        "exhaustion_score": round(exhaustion, 2),
        "shrink_score": round(shrink, 2),
        "position_score": round(position, 2),
        "trend_score": round(trend, 2),
        "confirm_score": round(confirm, 2),
        "reward_risk_score": round(reward_risk, 2),
    }
    return round(total, 2), detail


def generate_low_absorb_signal(
    raw: pd.DataFrame,
    *,
    code: str,
    name: str = "",
    params: LowAbsorbParams | None = None,
    params_source: str = "default",
    as_of_index: int | None = None,
) -> Signal | None:
    params = params or LowAbsorbParams()
    df = enrich_technical(raw)
    if as_of_index is not None:
        df = df.iloc[: as_of_index + 1].copy()
    if len(df) < params.lookback_days:
        return None
    lookback = df.tail(params.lookback_days).reset_index(drop=True)
    recent = lookback.tail(params.recent_days)
    latest = lookback.iloc[-1]

    avg_amount_20 = float(lookback["amount"].tail(20).mean())
    recent_volume_ratio = float(lookback["volume"].tail(5).mean() / lookback["volume"].tail(60).mean())
    if recent_volume_ratio > params.recent_volume_shrink_ratio:
        return None

    high_20 = float(lookback["high"].tail(20).max())
    drop_20d_pct = (float(latest["close"]) / high_20 - 1) * 100 if high_20 > 0 else None
    if drop_20d_pct is not None and drop_20d_pct < -params.max_20d_drop_pct:
        return None

    low_60 = float(lookback["low"].tail(60).min())
    distance_from_60d_low_pct = (float(latest["close"]) / low_60 - 1) * 100 if low_60 > 0 else None
    if (
        distance_from_60d_low_pct is not None
        and distance_from_60d_low_pct < params.min_distance_from_60d_low_pct
    ):
        return None

    down = lookback[lookback.apply(_is_down_day, axis=1)].copy()
    if down.empty:
        return None
    cutoff_count = max(1, math.ceil(len(down) * params.lowest_down_percent / 100))
    cutoff_volume = float(down.sort_values("volume").head(cutoff_count)["volume"].max())

    hit_rows = recent[(recent["pct_chg"] < 0) & (recent["volume"] <= cutoff_volume)].copy()
    if len(hit_rows) < params.min_hit_days:
        return None

    latest_volume_percentile = percentile_rank(float(latest["volume"]), lookback["volume"])
    if latest_volume_percentile > params.max_latest_volume_percentile:
        return None

    hit_percentiles = [percentile_rank(float(row["volume"]), down["volume"]) for _, row in hit_rows.iterrows()]
    latest_down_volume_percentile = (
        percentile_rank(float(latest["volume"]), down["volume"]) if _is_down_day(latest) else None
    )
    latest_hit_idx = int(hit_rows.index.max())
    latest_hit = lookback.iloc[latest_hit_idx]
    confirm_signal = _confirm_signal(lookback, latest_hit_idx)
    if params.require_confirm_signal and confirm_signal == "无":
        return None

    not_break = float(latest["close"]) >= float(latest_hit["low"])
    if params.require_not_break_low_volume_low and not not_break:
        return None

    price_above_ma5 = bool(float(latest["close"]) >= float(latest["ma5"])) if pd.notna(latest["ma5"]) else False
    price_above_ma10 = bool(float(latest["close"]) >= float(latest["ma10"])) if pd.notna(latest["ma10"]) else False
    price_above_ma20 = bool(float(latest["close"]) >= float(latest["ma20"])) if pd.notna(latest["ma20"]) else False
    price_above_ma60 = bool(float(latest["close"]) >= float(latest["ma60"])) if pd.notna(latest["ma60"]) else False
    if params.require_price_above_ma5 and not price_above_ma5:
        return None

    latest_close = float(latest["close"])
    stop_price = float(latest_hit["low"]) * (1 - params.stop_loss_pct)
    target_price = latest_close * (1 + params.take_profit_pct)
    high_60 = float(lookback["high"].tail(60).max())
    target_price = max(target_price, high_60)
    rr = _reward_risk(latest_close, stop_price, target_price)
    if rr is None or rr < params.min_reward_risk_ratio:
        return None

    metrics: dict[str, Any] = {
        "recent_days": params.recent_days,
        "hit_days": len(hit_rows),
        "hit_percentiles": hit_percentiles,
        "worst_hit_percentile": max(hit_percentiles),
        "latest_volume_percentile": latest_volume_percentile,
        "latest_down_volume_percentile": latest_down_volume_percentile,
        "recent_volume_ratio": recent_volume_ratio,
        "drop_20d_pct": drop_20d_pct,
        "distance_from_60d_low_pct": distance_from_60d_low_pct,
        "confirm_signal": confirm_signal,
        "not_break_low_volume_low": not_break,
        "price_above_ma5": price_above_ma5,
        "price_above_ma10": price_above_ma10,
        "price_above_ma20": price_above_ma20,
        "price_above_ma60": price_above_ma60,
        "reward_risk_ratio": rr,
        "avg_amount_20": avg_amount_20,
        "latest_pct_chg": float(latest["pct_chg"]),
    }
    score, detail = score_low_absorb(metrics)
    if score < params.min_low_absorb_score:
        return None
    metrics.update(detail)
    reasons, risks = build_low_absorb_reasons(metrics)
    signal_type = "LOW_ABSORB_CONFIRM" if confirm_signal != "无" else "LOW_ABSORB_EARLY"
    return Signal(
        signal_date=str(pd.Timestamp(latest["date"]).date()),
        code=code,
        name=name or code,
        signal_type=signal_type,
        action="buy",
        score=score,
        entry_price_ref=latest_close,
        stop_price=stop_price,
        target_price=target_price,
        reward_risk_ratio=rr,
        suggested_hold_days=params.max_hold_days,
        params_source=params_source,
        params=params.to_dict(),
        reasons=reasons,
        reason_metrics=metrics,
        risk_notes=risks,
    )

