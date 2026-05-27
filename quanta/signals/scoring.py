"""Hybrid scoring combining low_absorb, zhihu, and gpgetter signals.

Implements the hybrid strategy from the integration analysis:
  hybrid_score = low_absorb * 0.50 + zhihu * 0.25 + gpgetter * 0.15 + per_stock * 0.10
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pandas as pd

from quanta.data.schema import LowAbsorbParams, Signal
from quanta.features.zhihu_features import compute_zhihu_score, enrich_zhihu_features
from quanta.signals.rules import generate_low_absorb_signal


@dataclass(frozen=True)
class HybridSignal:
    """Combined signal from multiple scoring systems."""
    signal_date: str
    code: str
    name: str
    signal_type: str
    action: str
    hybrid_score: float
    low_absorb_score: float
    zhihu_score: float
    gpgetter_score: float
    entry_price_ref: float
    stop_price: float | None
    target_price: float | None
    reward_risk_ratio: float | None
    suggested_hold_days: int
    params_source: str
    pattern: str
    buy_reason_short: str
    buy_reason_detail: str
    risk_notes: str
    reasons: list[str]

    def to_record(self) -> dict[str, Any]:
        return {
            "signal_date": self.signal_date,
            "code": self.code,
            "name": self.name,
            "signal_type": self.signal_type,
            "action": self.action,
            "hybrid_score": round(self.hybrid_score, 2),
            "low_absorb_score": round(self.low_absorb_score, 2),
            "zhihu_score": round(self.zhihu_score, 2),
            "gpgetter_score": round(self.gpgetter_score, 2),
            "entry_price_ref": round(self.entry_price_ref, 4),
            "stop_price": round(self.stop_price, 4) if self.stop_price else "",
            "target_price": round(self.target_price, 4) if self.target_price else "",
            "reward_risk_ratio": round(self.reward_risk_ratio, 3) if self.reward_risk_ratio else "",
            "suggested_hold_days": self.suggested_hold_days,
            "params_source": self.params_source,
            "pattern": self.pattern,
            "buy_reason_short": self.buy_reason_short,
            "buy_reason_detail": self.buy_reason_detail,
            "risk_notes": self.risk_notes,
        }


def generate_hybrid_signal(
    raw: pd.DataFrame,
    *,
    code: str,
    name: str = "",
    params: LowAbsorbParams | None = None,
    params_source: str = "default",
    gpgetter_score: float = 0.0,
    low_absorb_weight: float = 0.50,
    zhihu_weight: float = 0.25,
    gpgetter_weight: float = 0.15,
    per_stock_weight: float = 0.10,
    per_stock_param_score: float = 0.0,
    zhihu_args: dict[str, Any] | None = None,
) -> HybridSignal | None:
    """Generate a hybrid signal combining low_absorb, zhihu, and gpgetter scores.

    Returns None if low_absorb signal is not triggered (low_absorb is the gatekeeper).
    """
    # Step 1: Generate low_absorb signal (gatekeeper)
    la_signal = generate_low_absorb_signal(
        raw, code=code, name=name, params=params, params_source=params_source
    )
    if la_signal is None:
        return None

    # Step 2: Compute zhihu score
    enriched = enrich_zhihu_features(raw)
    if enriched.empty:
        zhihu_score = 0.0
        pattern = "低吸确认"
        zhihu_reasons: list[str] = []
    else:
        latest = enriched.iloc[-1]
        row_data = latest.to_dict()
        row_data["code"] = code
        row_data["name"] = name
        zhihu_score, pattern, zhihu_reasons = compute_zhihu_score(
            pd.Series(row_data), args=zhihu_args
        )

    # Step 3: Compute hybrid score
    hybrid = (
        la_signal.score * low_absorb_weight
        + zhihu_score * zhihu_weight
        + gpgetter_score * gpgetter_weight
        + per_stock_param_score * per_stock_weight
    )

    # Step 4: Merge reasons
    all_reasons = list(la_signal.reasons)
    if zhihu_reasons:
        # Add unique zhihu reasons not already in low_absorb reasons
        for r in zhihu_reasons:
            if r not in all_reasons:
                all_reasons.append(r)

    short_reasons = "；".join(all_reasons[:3])
    detail_reasons = " | ".join(all_reasons)

    return HybridSignal(
        signal_date=la_signal.signal_date,
        code=code,
        name=name or code,
        signal_type=la_signal.signal_type,
        action="buy",
        hybrid_score=round(hybrid, 2),
        low_absorb_score=la_signal.score,
        zhihu_score=round(zhihu_score, 2),
        gpgetter_score=round(gpgetter_score, 2),
        entry_price_ref=la_signal.entry_price_ref,
        stop_price=la_signal.stop_price,
        target_price=la_signal.target_price,
        reward_risk_ratio=la_signal.reward_risk_ratio,
        suggested_hold_days=la_signal.suggested_hold_days,
        params_source=params_source,
        pattern=pattern,
        buy_reason_short=short_reasons,
        buy_reason_detail=detail_reasons,
        risk_notes=" | ".join(la_signal.risk_notes),
        reasons=all_reasons,
    )
