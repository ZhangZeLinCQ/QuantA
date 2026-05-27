"""Adapter for low_absorb_screener4_0 candidate tables.

Reads the candidate_table.csv and latest_low_absorb.csv output from
the low_absorb_screener4_0 project.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd


@dataclass(frozen=True)
class LowAbsorbCandidate:
    code: str
    name: str
    market: str
    industry: str
    concepts: str
    theme_tags: list[str]
    theme_score: float
    low_absorb_score: float
    final_score: float
    exhaustion_score: float
    shrink_score: float
    confirm_signal: str
    reward_risk_ratio: float
    latest_close: float
    suggested_status: str


def read_low_absorb_candidate_table(path: str | Path) -> pd.DataFrame:
    """Read low_absorb candidate_table.csv."""
    df = pd.read_csv(path, encoding="utf-8-sig")
    if "code" in df.columns:
        df["code"] = df["code"].astype(str).str.replace(r"\D", "", regex=True).str.zfill(6)
    return df


def read_low_absorb_result(path: str | Path) -> list[LowAbsorbCandidate]:
    """Read latest_low_absorb.csv output and convert to candidate objects."""
    df = pd.read_csv(path, encoding="utf-8-sig")
    if df.empty:
        return []

    col_map = {
        "代码": "code", "名称": "name", "市场": "market",
        "行业": "industry", "概念": "concepts",
        "主题标签": "theme_tags", "主题评分": "theme_score",
        "低吸评分": "low_absorb_score", "最终评分": "final_score",
        "卖盘枯竭评分": "exhaustion_score", "缩量评分": "shrink_score",
        "确认信号": "confirm_signal", "盈亏比": "reward_risk_ratio",
        "最新收盘": "latest_close", "建议状态": "suggested_status",
    }
    df = df.rename(columns={k: v for k, v in col_map.items() if k in df.columns})
    if "code" in df.columns:
        df["code"] = df["code"].astype(str).str.replace(r"\D", "", regex=True).str.zfill(6)

    candidates = []
    for _, row in df.iterrows():
        theme_tags_raw = row.get("theme_tags", "")
        theme_tags = [t.strip() for t in str(theme_tags_raw).split(",") if t.strip()] if pd.notna(theme_tags_raw) else []
        candidates.append(LowAbsorbCandidate(
            code=str(row.get("code", "")),
            name=str(row.get("name", "")),
            market=str(row.get("market", "")),
            industry=str(row.get("industry", "")),
            concepts=str(row.get("concepts", "")),
            theme_tags=theme_tags,
            theme_score=float(row.get("theme_score", 0) or 0),
            low_absorb_score=float(row.get("low_absorb_score", 0) or 0),
            final_score=float(row.get("final_score", 0) or 0),
            exhaustion_score=float(row.get("exhaustion_score", 0) or 0),
            shrink_score=float(row.get("shrink_score", 0) or 0),
            confirm_signal=str(row.get("confirm_signal", "无")),
            reward_risk_ratio=float(row.get("reward_risk_ratio", 0) or 0),
            latest_close=float(row.get("latest_close", 0) or 0),
            suggested_status=str(row.get("suggested_status", "")),
        ))
    return candidates
