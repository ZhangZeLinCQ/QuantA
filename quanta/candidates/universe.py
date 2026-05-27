"""Candidate universe management.

Merges candidates from multiple sources (GPgetter, low_absorb, zhihu, manual watchlist)
and provides a unified view with source tags and quality scores.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from quanta.candidates.gpgetter_adapter import GPCandidate, load_gpgetter_candidates
from quanta.candidates.low_absorb_candidate_adapter import LowAbsorbCandidate, read_low_absorb_result
from quanta.candidates.zhihu_candidate_adapter import ZhihuCandidate, read_zhihu_result


@dataclass
class UniverseCandidate:
    code: str
    name: str
    sources: list[str] = field(default_factory=list)
    low_absorb_score: float = 0.0
    zhihu_score: float = 0.0
    gpgetter_score: float = 0.0
    hybrid_score: float = 0.0
    industry: str = ""
    concepts: str = ""
    confirm_signal: str = ""
    reward_risk_ratio: float = 0.0
    reasons: str = ""


def build_universe(
    gpgetter_path: str | Path | None = None,
    low_absorb_path: str | Path | None = None,
    zhihu_path: str | Path | None = None,
    manual_codes: list[str] | None = None,
) -> dict[str, UniverseCandidate]:
    """Build a unified candidate universe from multiple sources.

    Returns dict keyed by stock code.
    """
    universe: dict[str, UniverseCandidate] = {}

    if gpgetter_path:
        for c in load_gpgetter_candidates(gpgetter_path):
            entry = _get_or_create(universe, c.code, c.name)
            entry.sources.append("gpgetter")
            entry.gpgetter_score = c.gpgetter_score
            entry.industry = entry.industry or c.industry
            entry.concepts = entry.concepts or c.concepts

    if low_absorb_path:
        for c in read_low_absorb_result(low_absorb_path):
            entry = _get_or_create(universe, c.code, c.name)
            entry.sources.append("low_absorb")
            entry.low_absorb_score = c.final_score
            entry.confirm_signal = c.confirm_signal
            entry.reward_risk_ratio = c.reward_risk_ratio
            entry.industry = entry.industry or c.industry
            entry.concepts = entry.concepts or c.concepts

    if zhihu_path:
        for c in read_zhihu_result(zhihu_path):
            entry = _get_or_create(universe, c.code, c.name)
            entry.sources.append("zhihu_quant")
            entry.zhihu_score = c.score
            entry.reasons = c.reasons

    if manual_codes:
        for code in manual_codes:
            code = str(code).zfill(6)
            entry = _get_or_create(universe, code, code)
            entry.sources.append("manual_watchlist")

    return universe


def _get_or_create(universe: dict[str, UniverseCandidate], code: str, name: str) -> UniverseCandidate:
    if code not in universe:
        universe[code] = UniverseCandidate(code=code, name=name)
    return universe[code]


def compute_hybrid_score(
    candidate: UniverseCandidate,
    *,
    low_absorb_weight: float = 0.50,
    zhihu_weight: float = 0.25,
    gpgetter_weight: float = 0.15,
    multi_source_bonus: float = 0.10,
) -> float:
    """Compute hybrid score combining all source scores.

    Multi-source candidates get a bonus for appearing in multiple screening systems.
    """
    score = (
        candidate.low_absorb_score * low_absorb_weight
        + candidate.zhihu_score * zhihu_weight
        + candidate.gpgetter_score * gpgetter_weight
    )
    # Bonus for appearing in multiple sources
    unique_sources = set(candidate.sources)
    if len(unique_sources) >= 3:
        score += multi_source_bonus * 100
    elif len(unique_sources) >= 2:
        score += multi_source_bonus * 50
    return round(score, 2)


def rank_universe(
    universe: dict[str, UniverseCandidate],
    min_hybrid_score: float = 0.0,
) -> list[UniverseCandidate]:
    """Rank universe candidates by hybrid score, descending."""
    for code, candidate in universe.items():
        candidate.hybrid_score = compute_hybrid_score(candidate)
    ranked = sorted(universe.values(), key=lambda c: c.hybrid_score, reverse=True)
    if min_hybrid_score > 0:
        ranked = [c for c in ranked if c.hybrid_score >= min_hybrid_score]
    return ranked
