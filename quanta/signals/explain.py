"""Human-readable and structured signal explanations."""

from __future__ import annotations

from typing import Any


def build_low_absorb_reasons(metrics: dict[str, Any]) -> tuple[list[str], list[str]]:
    reasons: list[str] = []
    risks: list[str] = []

    reasons.append(
        f"近{metrics['recent_days']}日出现{metrics['hit_days']}次下跌地量，"
        f"最差命中分位{metrics['worst_hit_percentile']:.1f}%"
    )
    if metrics.get("latest_volume_percentile") is not None:
        reasons.append(f"最新成交量处于历史{metrics['latest_volume_percentile']:.1f}%分位")
    if metrics.get("recent_volume_ratio") is not None:
        reasons.append(f"近5日/60日均量比{metrics['recent_volume_ratio']:.2f}")
    if metrics.get("not_break_low_volume_low"):
        reasons.append("最新收盘价未跌破最近地量日低点")
    else:
        risks.append("已跌破最近地量日低点，低吸信号失效风险较高")
    if metrics.get("price_above_ma5"):
        reasons.append("收盘价站上MA5，短线有修复迹象")
    if metrics.get("confirm_signal") and metrics["confirm_signal"] != "无":
        reasons.append(f"出现确认信号：{metrics['confirm_signal']}")
    if metrics.get("reward_risk_ratio") is not None:
        reasons.append(f"参考盈亏比{metrics['reward_risk_ratio']:.2f}")
    if metrics.get("drop_20d_pct") is not None and metrics["drop_20d_pct"] < -20:
        risks.append(f"近20日高点回撤{metrics['drop_20d_pct']:.1f}%，趋势破坏风险较高")
    if metrics.get("latest_pct_chg") is not None and metrics["latest_pct_chg"] >= 9.5:
        risks.append("最新日接近涨停，不宜追高")
    return reasons, risks

