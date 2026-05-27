"""Shared data contracts for QuantA."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class LowAbsorbParams:
    lookback_days: int = 240
    recent_days: int = 10
    min_hit_days: int = 2
    lowest_down_percent: float = 10.0
    max_latest_volume_percentile: float = 30.0
    recent_volume_shrink_ratio: float = 0.70
    max_20d_drop_pct: float = 20.0
    min_distance_from_60d_low_pct: float = 3.0
    require_not_break_low_volume_low: bool = True
    require_price_above_ma5: bool = False
    require_confirm_signal: bool = False
    min_reward_risk_ratio: float = 1.5
    min_low_absorb_score: float = 70.0
    take_profit_pct: float = 0.08
    stop_loss_pct: float = 0.05
    min_hold_days: int = 5
    max_hold_days: int = 10

    @classmethod
    def from_mapping(cls, values: dict[str, Any] | None) -> "LowAbsorbParams":
        if not values:
            return cls()
        allowed = cls.__dataclass_fields__.keys()
        cleaned = {key: values[key] for key in allowed if key in values}
        return cls(**cleaned)

    def to_dict(self) -> dict[str, Any]:
        return {key: getattr(self, key) for key in self.__dataclass_fields__}


@dataclass(frozen=True)
class Signal:
    signal_date: str
    code: str
    name: str
    signal_type: str
    action: str
    score: float
    entry_price_ref: float
    stop_price: float | None
    target_price: float | None
    reward_risk_ratio: float | None
    suggested_hold_days: int
    params_source: str
    params: dict[str, Any]
    reasons: list[str] = field(default_factory=list)
    reason_metrics: dict[str, Any] = field(default_factory=dict)
    risk_notes: list[str] = field(default_factory=list)

    def to_record(self) -> dict[str, Any]:
        return {
            "signal_date": self.signal_date,
            "code": self.code,
            "name": self.name,
            "action": self.action,
            "signal_type": self.signal_type,
            "score": round(self.score, 2),
            "entry_price_ref": round(self.entry_price_ref, 4),
            "stop_price": round(self.stop_price, 4) if self.stop_price is not None else "",
            "target_price": round(self.target_price, 4) if self.target_price is not None else "",
            "reward_risk_ratio": (
                round(self.reward_risk_ratio, 3)
                if self.reward_risk_ratio is not None
                else ""
            ),
            "suggested_hold_days": self.suggested_hold_days,
            "params_source": self.params_source,
            "buy_reason_short": "；".join(self.reasons[:3]),
            "buy_reason_detail": " | ".join(self.reasons),
            "risk_notes": " | ".join(self.risk_notes),
        }


@dataclass(frozen=True)
class BacktestConfig:
    initial_cash: float = 100000.0
    max_positions: int = 2
    commission_rate: float = 0.0003
    stamp_duty_sell_rate: float = 0.0005
    slippage_bps: float = 10.0


@dataclass(frozen=True)
class Trade:
    code: str
    entry_signal_date: str
    entry_trade_date: str
    entry_price: float
    exit_signal_date: str
    exit_trade_date: str
    exit_price: float
    hold_days: int
    return_pct: float
    entry_reason: str
    exit_reason: str
    params_source: str

    def to_record(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "entry_signal_date": self.entry_signal_date,
            "entry_trade_date": self.entry_trade_date,
            "entry_price": round(self.entry_price, 4),
            "exit_signal_date": self.exit_signal_date,
            "exit_trade_date": self.exit_trade_date,
            "exit_price": round(self.exit_price, 4),
            "hold_days": self.hold_days,
            "return_pct": round(self.return_pct, 4),
            "entry_reason": self.entry_reason,
            "exit_reason": self.exit_reason,
            "params_source": self.params_source,
        }

