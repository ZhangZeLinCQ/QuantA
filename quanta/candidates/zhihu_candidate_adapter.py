"""Adapter for zhihu_quant_screener candidate tables.

Reads screen_result.csv from zhihu_quant_screener and converts to QuantA candidates.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd


@dataclass(frozen=True)
class ZhihuCandidate:
    code: str
    name: str
    close: float
    pct_chg: float
    total_mv_yi: float
    amount_yi: float
    avg_amount20_yi: float
    pe: float
    pb: float
    score: float
    grade: str
    pattern: str
    reasons: str
    ma5: float
    ma10: float
    ma20: float
    ma60: float
    ma120: float
    dif: float
    dea: float
    macd_hist: float
    volume_ratio_5: float
    volume_ratio_20: float
    close_to_60d_high_pct: float
    close_from_120d_low_pct: float
    drawdown_120d_pct: float
    low_absorb_days: int
    breakout_flag: bool
    pullback_flag: bool
    bull_ma_flag: bool
    macd_positive_flag: bool
    roe: float
    revenue_yoy: float
    netprofit_yoy: float
    debt_to_assets: float


def read_zhihu_result(path: str | Path) -> list[ZhihuCandidate]:
    """Read zhihu_quant_screener screen_result.csv."""
    df = pd.read_csv(path, encoding="utf-8-sig")
    if df.empty:
        return []

    col_map = {
        "代码": "code", "名称": "name", "最新价": "close", "涨跌幅": "pct_chg",
        "总市值(亿)": "total_mv_yi", "成交额(亿)": "amount_yi",
        "20日均成交额(亿)": "avg_amount20_yi",
        "市盈率": "pe", "市净率": "pb",
        "综合评分": "score", "评级": "grade", "形态": "pattern", "入选理由": "reasons",
        "MA5": "ma5", "MA10": "ma10", "MA20": "ma20", "MA60": "ma60", "MA120": "ma120",
        "DIF": "dif", "DEA": "dea", "MACD柱": "macd_hist",
        "5日量比": "volume_ratio_5", "20日量比": "volume_ratio_20",
        "距60日高点%": "close_to_60d_high_pct", "距120日低点%": "close_from_120d_low_pct",
        "120日回撤%": "drawdown_120d_pct", "低吸天数": "low_absorb_days",
        "突破标记": "breakout_flag", "回踩标记": "pullback_flag",
        "均线多头": "bull_ma_flag", "MACD金叉": "macd_positive_flag",
        "ROE": "roe", "营收同比%": "revenue_yoy", "净利同比%": "netprofit_yoy",
        "资产负债率%": "debt_to_assets",
    }
    df = df.rename(columns={k: v for k, v in col_map.items() if k in df.columns})
    if "code" in df.columns:
        df["code"] = df["code"].astype(str).str.replace(r"\D", "", regex=True).str.zfill(6)

    candidates = []
    for _, row in df.iterrows():
        candidates.append(ZhihuCandidate(
            code=str(row.get("code", "")),
            name=str(row.get("name", "")),
            close=float(row.get("close", 0) or 0),
            pct_chg=float(row.get("pct_chg", 0) or 0),
            total_mv_yi=float(row.get("total_mv_yi", 0) or 0),
            amount_yi=float(row.get("amount_yi", 0) or 0),
            avg_amount20_yi=float(row.get("avg_amount20_yi", 0) or 0),
            pe=float(row.get("pe", 0) or 0),
            pb=float(row.get("pb", 0) or 0),
            score=float(row.get("score", 0) or 0),
            grade=str(row.get("grade", "")),
            pattern=str(row.get("pattern", "")),
            reasons=str(row.get("reasons", "")),
            ma5=float(row.get("ma5", 0) or 0),
            ma10=float(row.get("ma10", 0) or 0),
            ma20=float(row.get("ma20", 0) or 0),
            ma60=float(row.get("ma60", 0) or 0),
            ma120=float(row.get("ma120", 0) or 0),
            dif=float(row.get("dif", 0) or 0),
            dea=float(row.get("dea", 0) or 0),
            macd_hist=float(row.get("macd_hist", 0) or 0),
            volume_ratio_5=float(row.get("volume_ratio_5", 0) or 0),
            volume_ratio_20=float(row.get("volume_ratio_20", 0) or 0),
            close_to_60d_high_pct=float(row.get("close_to_60d_high_pct", 0) or 0),
            close_from_120d_low_pct=float(row.get("close_from_120d_low_pct", 0) or 0),
            drawdown_120d_pct=float(row.get("drawdown_120d_pct", 0) or 0),
            low_absorb_days=int(row.get("low_absorb_days", 0) or 0),
            breakout_flag=bool(row.get("breakout_flag", False)),
            pullback_flag=bool(row.get("pullback_flag", False)),
            bull_ma_flag=bool(row.get("bull_ma_flag", False)),
            macd_positive_flag=bool(row.get("macd_positive_flag", False)),
            roe=float(row.get("roe", 0) or 0),
            revenue_yoy=float(row.get("revenue_yoy", 0) or 0),
            netprofit_yoy=float(row.get("netprofit_yoy", 0) or 0),
            debt_to_assets=float(row.get("debt_to_assets", 0) or 0),
        ))
    return candidates
