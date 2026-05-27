"""Adapter for GPgetter screened stock outputs.

Reads GPgetter CSV snapshots and converts them into QuantA candidate records.
GPgetter screens stocks by institutional holder count and limit-up count.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd


@dataclass(frozen=True)
class GPCandidate:
    code: str
    name: str
    industry: str
    concepts: str
    institution_count: int
    institution_ratio_pct: float
    limit_up_count: int
    turnover_amount_100m: float
    holding_report_date: str
    gpgetter_score: float  # 0-100 quality score


def read_gpgetter_csv(path: str | Path) -> pd.DataFrame:
    """Read a GPgetter snapshot CSV and normalize columns."""
    df = pd.read_csv(path, encoding="utf-8-sig")
    col_map = {
        "股票代码": "code", "代码": "code",
        "股票名称": "name", "名称": "name",
        "行业": "industry", "板块": "sector",
        "概念": "concepts",
        "成交额(亿)": "turnover_amount_100m", "turnover_amount_100m": "turnover_amount_100m",
        "机构家数": "institution_count", "institution_count": "institution_count",
        "机构持股比例": "institution_ratio_pct", "institution_ratio_pct": "institution_ratio_pct",
        "涨停次数": "limit_up_count", "limit_up_count": "limit_up_count",
        "报告期": "holding_report_date", "holding_report_date": "holding_report_date",
    }
    df = df.rename(columns={k: v for k, v in col_map.items() if k in df.columns})
    if "code" in df.columns:
        df["code"] = df["code"].astype(str).str.replace(r"\D", "", regex=True).str.zfill(6)
    return df


def compute_gpgetter_score(row: pd.Series) -> float:
    """Compute a 0-100 quality score from GPgetter metrics.

    Higher institution count and limit-up count indicate stronger institutional interest
    and momentum. This score is used as a quality overlay, not a standalone signal.
    """
    inst = float(row.get("institution_count", 0) or 0)
    limit_up = float(row.get("limit_up_count", 0) or 0)
    inst_ratio = float(row.get("institution_ratio_pct", 0) or 0)

    # Institution count score (0-40): 30+ institutions -> full score
    inst_score = min(40.0, inst / 30.0 * 40.0)
    # Limit-up count score (0-35): 8+ limit-ups -> full score
    limit_score = min(35.0, limit_up / 8.0 * 35.0)
    # Institution ratio score (0-25): 10%+ -> full score
    ratio_score = min(25.0, inst_ratio / 10.0 * 25.0)

    return round(inst_score + limit_score + ratio_score, 2)


def load_gpgetter_candidates(path: str | Path, min_score: float = 0.0) -> list[GPCandidate]:
    """Load and score candidates from a GPgetter CSV file."""
    df = read_gpgetter_csv(path)
    if df.empty:
        return []
    candidates = []
    for _, row in df.iterrows():
        score = compute_gpgetter_score(row)
        if score < min_score:
            continue
        candidates.append(GPCandidate(
            code=str(row.get("code", "")),
            name=str(row.get("name", "")),
            industry=str(row.get("industry", "")),
            concepts=str(row.get("concepts", "")),
            institution_count=int(row.get("institution_count", 0) or 0),
            institution_ratio_pct=float(row.get("institution_ratio_pct", 0) or 0),
            limit_up_count=int(row.get("limit_up_count", 0) or 0),
            turnover_amount_100m=float(row.get("turnover_amount_100m", 0) or 0),
            holding_report_date=str(row.get("holding_report_date", "")),
            gpgetter_score=score,
        ))
    return candidates
