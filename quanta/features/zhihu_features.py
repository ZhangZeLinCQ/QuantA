"""Zhihu-style composite stock scoring features.

Implements the scoring logic from zhihu_quant_screener.py:
fundamentals, trend quality, breakout/pullback patterns, volume, risk deduction.
"""

from __future__ import annotations

import math
from typing import Any

import pandas as pd

from quanta.features.technical import enrich_technical


def detect_low_absorb_days(
    df: pd.DataFrame,
    lookback_days: int = 60,
    recent_days: int = 10,
    lowest_green_percent: float = 10.0,
    min_hit_days: int = 2,
    down_day_mode: str = "pct",
) -> tuple[bool, int, str]:
    """Detect low-absorb (selling exhaustion) days.

    Returns (is_ok, hit_days, detail_description).
    """
    if len(df) < lookback_days:
        return False, 0, "数据不足"

    lookback = df.tail(lookback_days).copy()
    recent = lookback.tail(recent_days)

    if down_day_mode == "pct":
        down = lookback[lookback["pct_chg"] < 0].copy()
    else:
        down = lookback[lookback["close"] < lookback["open"]].copy()

    if down.empty:
        return False, 0, "无下跌日"

    cutoff_count = max(1, math.ceil(len(down) * lowest_green_percent / 100))
    cutoff_volume = float(down.sort_values("volume").head(cutoff_count)["volume"].max())

    if down_day_mode == "pct":
        hit = recent[(recent["pct_chg"] < 0) & (recent["volume"] <= cutoff_volume)]
    else:
        hit = recent[(recent["close"] < recent["open"]) & (recent["volume"] <= cutoff_volume)]

    hit_count = len(hit)
    ok = hit_count >= min_hit_days
    detail = f"近{recent_days}日命中{hit_count}次下跌地量"
    return ok, hit_count, detail


def compute_zhihu_score(
    row: pd.Series,
    *,
    args: dict[str, Any] | None = None,
) -> tuple[float, str, list[str]]:
    """Compute zhihu-style composite score for a stock.

    Returns (score, pattern, reasons).
    """
    args = args or {}
    score = 0.0
    reasons: list[str] = []

    # --- Fundamentals (up to 25 points) ---
    total_mv = float(row.get("total_mv_yi", 0) or 0)
    avg_amount = float(row.get("avg_amount20_yi", 0) or 0)
    pe = float(row.get("pe", 0) or 0)
    pb = float(row.get("pb", 0) or 0)
    roe = float(row.get("roe", 0) or 0)
    revenue_yoy = float(row.get("revenue_yoy", 0) or 0)
    netprofit_yoy = float(row.get("netprofit_yoy", 0) or 0)
    debt_to_assets = float(row.get("debt_to_assets", 0) or 0)

    min_mv = args.get("min_market_cap_yi", 100)
    min_avg_amount = args.get("min_avg_amount_yi", 1.0)

    if total_mv >= min_mv:
        score += 5; reasons.append("市值充足")
    if avg_amount >= min_avg_amount:
        score += 5; reasons.append("流动性较好")
    if 0 < pe < 80:
        score += 5; reasons.append("PE合理")
    if 0 < pb < 10:
        score += 5; reasons.append("PB合理")
    if roe > 0:
        if roe >= args.get("min_roe", 10):
            score += 5; reasons.append(f"ROE达标{roe:.1f}%")
    if revenue_yoy > 0:
        if revenue_yoy >= args.get("min_revenue_yoy", 10):
            score += 5; reasons.append(f"营收增长{revenue_yoy:.1f}%")
    if netprofit_yoy > 0:
        if netprofit_yoy >= args.get("min_netprofit_yoy", 10):
            score += 5; reasons.append(f"净利增长{netprofit_yoy:.1f}%")
    if 0 < debt_to_assets < 80:
        score += 3; reasons.append(f"负债率可控{debt_to_assets:.1f}%")

    # --- Trend quality (up to 22 points) ---
    close = float(row.get("close", 0) or 0)
    ma5 = float(row.get("ma5", 0) or 0)
    ma10 = float(row.get("ma10", 0) or 0)
    ma20 = float(row.get("ma20", 0) or 0)
    ma60 = float(row.get("ma60", 0) or 0)
    ma120 = float(row.get("ma120", 0) or 0)
    dif = float(row.get("dif", 0) or 0)
    dea = float(row.get("dea", 0) or 0)
    macd_hist = float(row.get("macd_hist", 0) or 0)
    ret_20d = float(row.get("ret_20d", 0) or 0)
    ret_60d = float(row.get("ret_60d", 0) or 0)

    ma120_tol = args.get("ma120_tolerance_pct", 3.0)
    bull_ma = bool(close > ma20 > 0 and ma20 > ma60 > 0 and ma60 >= ma120 * (1 - ma120_tol / 100) if ma120 > 0 else False)

    if bull_ma:
        score += 10; reasons.append("MA20>MA60且站上MA20")
    elif close > ma20 > ma60 > 0:
        score += 8; reasons.append("短中期均线多头")

    if dif > 0 and dea > 0 and dif > dea:
        score += 6; reasons.append("MACD零轴上方强势")
    elif dif > dea and macd_hist > 0:
        score += 4; reasons.append("MACD金叉/多头")
    elif macd_hist > 0:
        score += 4; reasons.append("MACD近期转强")

    if ret_60d > 0:
        score += 2; reasons.append("60日收益为正")

    # --- Pattern detection (up to 24 points) ---
    high60 = float(row.get("high60", 0) or 0)
    volume_ratio_5 = float(row.get("volume_ratio_5", 0) or 0)
    pct_chg = float(row.get("pct_chg", 0) or 0)
    close_to_60d_high = float(row.get("close_to_60d_high_pct", 0) or 0)
    close_from_120d_low = float(row.get("close_from_120d_low_pct", 0) or 0)
    drawdown_120d = float(row.get("drawdown_120d_pct", 0) or 0)
    low_absorb_days = int(row.get("low_absorb_days", 0) or 0)

    breakout_near_pct = args.get("breakout_near_pct", 3.0)
    breakout_min_vol_ratio = args.get("breakout_min_volume_ratio", 1.2)
    breakout_min_pct = args.get("breakout_min_pct_chg", 1.0)

    breakout_flag = bool(
        high60 > 0
        and close >= high60 * (1 - breakout_near_pct / 100)
        and volume_ratio_5 >= breakout_min_vol_ratio
        and pct_chg >= breakout_min_pct
    )

    pullback_near_ma_pct = args.get("pullback_near_ma_pct", 5.0)
    pullback_min_dd = args.get("pullback_min_drawdown_pct", 5.0)
    pullback_max_dd = args.get("pullback_max_drawdown_pct", 30.0)

    near_ma20 = ma20 > 0 and abs(close / ma20 - 1) * 100 <= pullback_near_ma_pct
    near_ma60 = ma60 > 0 and abs(close / ma60 - 1) * 100 <= pullback_near_ma_pct * 1.5
    pullback_depth_ok = pullback_min_dd <= abs(drawdown_120d) <= pullback_max_dd
    pullback_flag = bool(close > ma60 > 0 and (near_ma20 or near_ma60) and pullback_depth_ok and low_absorb_days > 0)

    if breakout_flag:
        score += 12; reasons.append("接近/突破60日高点并放量")
    if pullback_flag:
        score += 12; reasons.append("趋势内缩量回踩低吸")

    # Volume ratio bonus
    if 0.8 <= volume_ratio_5 <= 2.0:
        score += 5; reasons.append(f"量比适中{volume_ratio_5:.2f}")

    # Position relative to 120d range
    if close_from_120d_low > 20:
        score += 4; reasons.append("脱离120日低点")
    if close_to_60d_high < 30:
        score += 4; reasons.append("距120日高点不远")

    if low_absorb_days >= args.get("low_absorb_min_hit_days", 2):
        score += 5; reasons.append(f"近期缩量阴K {low_absorb_days}次")

    # --- Risk deduction (up to -25 points) ---
    risk_penalty = 0.0
    if pct_chg >= 9.5:
        risk_penalty += 4; reasons.append("扣分：当日接近涨停，不追高")
    if ret_20d > 30:
        risk_penalty += 8; reasons.append("扣分：近20日涨幅过大")
    if drawdown_120d < -40:
        risk_penalty += 8; reasons.append("扣分：120日回撤过大")
    if volume_ratio_5 > 5.0:
        risk_penalty += 5; reasons.append("扣分：异常爆量")

    score = max(0.0, min(100.0, score - risk_penalty))

    # --- Pattern label ---
    if breakout_flag and pullback_flag:
        pattern = "突破+低吸共振"
    elif breakout_flag:
        pattern = "趋势突破"
    elif pullback_flag:
        pattern = "缩量回踩低吸"
    elif bull_ma:
        pattern = "趋势持有"
    else:
        pattern = "其他"

    grade = "A" if score >= 85 else "B" if score >= 75 else "C" if score >= 65 else "D"

    return score, pattern, reasons


def enrich_zhihu_features(df: pd.DataFrame) -> pd.DataFrame:
    """Add zhihu-specific features to a kline DataFrame.

    Includes: volume ratios, close-to-high/low percentages, drawdown,
    low_absorb_days detection, breakout/pullback flags.
    """
    df = enrich_technical(df)
    if df.empty:
        return df

    df["volume_ratio_5"] = df["volume"] / df["volume"].rolling(5).mean()
    df["volume_ratio_20"] = df["volume"] / df["volume"].rolling(20).mean()
    df["ret_20d"] = df["close"].pct_change(20) * 100
    df["ret_60d"] = df["close"].pct_change(60) * 100

    # Close relative to 60d high and 120d low
    high60 = df["high"].rolling(60).max()
    low120 = df["low"].rolling(120).min()
    df["close_to_60d_high_pct"] = (df["close"] / high60 - 1) * 100
    df["close_from_120d_low_pct"] = (df["close"] / low120 - 1) * 100
    df["drawdown_120d_pct"] = (df["close"] / df["high"].rolling(120).max() - 1) * 100

    # Low absorb days detection (rolling)
    lookback = 60
    recent = 10
    low_absorb_col = pd.Series(0, index=df.index)
    for i in range(lookback, len(df)):
        window = df.iloc[max(0, i - lookback):i + 1]
        recent_window = window.tail(recent)
        down = window[window["pct_chg"] < 0]
        if down.empty:
            continue
        cutoff_count = max(1, math.ceil(len(down) * 10 / 100))
        cutoff_vol = float(down.sort_values("volume").head(cutoff_count)["volume"].max())
        hit = recent_window[(recent_window["pct_chg"] < 0) & (recent_window["volume"] <= cutoff_vol)]
        low_absorb_col.iloc[i] = len(hit)
    df["low_absorb_days"] = low_absorb_col

    return df
