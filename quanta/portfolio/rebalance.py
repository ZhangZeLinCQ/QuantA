"""Portfolio rebalancing logic.

Builds rebalance plans: which stocks to buy, hold, sell, or replace.
Designed for low-frequency trading (1-2 positions, hold 5-10 days).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from quanta.portfolio.risk import PortfolioState, Position, should_force_sell


@dataclass(frozen=True)
class RebalanceOrder:
    """A single order in a rebalance plan."""
    action: str  # "buy", "sell", "hold"
    code: str
    name: str
    score: float
    reason: str
    reason_code: str
    entry_price_ref: float = 0.0
    stop_price: float | None = None
    target_price: float | None = None
    shares: int = 0


@dataclass
class RebalancePlan:
    """Complete rebalance plan for a given date."""
    signal_date: str
    buy_orders: list[RebalanceOrder] = field(default_factory=list)
    sell_orders: list[RebalanceOrder] = field(default_factory=list)
    hold_orders: list[RebalanceOrder] = field(default_factory=list)
    skipped: list[RebalanceOrder] = field(default_factory=list)

    @property
    def total_actions(self) -> int:
        return len(self.buy_orders) + len(self.sell_orders)

    def summary(self) -> dict[str, Any]:
        return {
            "signal_date": self.signal_date,
            "buy_count": len(self.buy_orders),
            "sell_count": len(self.sell_orders),
            "hold_count": len(self.hold_orders),
            "skipped_count": len(self.skipped),
            "buys": [(o.code, o.score, o.reason_code) for o in self.buy_orders],
            "sells": [(o.code, o.reason_code) for o in self.sell_orders],
        }


def build_rebalance_plan(
    signal_date: str,
    candidates: list[dict[str, Any]],
    portfolio: PortfolioState,
    *,
    max_positions: int = 2,
    max_new_buys: int = 1,
    max_replacements: int = 1,
    min_hold_days: int = 5,
    max_hold_days: int = 10,
    take_profit_pct: float = 0.08,
    stop_loss_pct: float = 0.05,
    trailing_stop_pct: float | None = None,
    current_prices: dict[str, float] | None = None,
    current_highs: dict[str, float] | None = None,
) -> RebalancePlan:
    """Build a rebalance plan given candidates and current portfolio.

    Args:
        signal_date: Date of signal generation.
        candidates: List of candidate dicts with keys: code, name, score, entry_price_ref, stop_price, target_price, reasons.
        portfolio: Current portfolio state.
        max_positions: Maximum positions allowed.
        max_new_buys: Max new buys per rebalance.
        max_replacements: Max replacements per rebalance.
        min_hold_days: Minimum hold before selling.
        max_hold_days: Maximum hold days.
        take_profit_pct: Take profit threshold.
        stop_loss_pct: Stop loss threshold.
        trailing_stop_pct: Trailing stop from high watermark (None to disable).
        current_prices: Dict of code -> current close price.
        current_highs: Dict of code -> current day high.

    Returns:
        RebalancePlan with buy/sell/hold orders.
    """
    plan = RebalancePlan(signal_date=signal_date)
    current_prices = current_prices or {}
    current_highs = current_highs or {}
    portfolio_codes = portfolio.codes_in_portfolio()

    # Step 1: Check existing positions for exit conditions
    replacements_made = 0
    for pos in portfolio.positions:
        price = current_prices.get(pos.code, pos.entry_price)
        high = current_highs.get(pos.code, price)
        exit_reason = should_force_sell(
            pos, price, high,
            max_hold_days=max_hold_days,
            take_profit_pct=take_profit_pct,
            stop_loss_pct=stop_loss_pct,
            trailing_stop_pct=trailing_stop_pct,
        )

        if exit_reason and pos.holding_days >= min_hold_days:
            plan.sell_orders.append(RebalanceOrder(
                action="sell",
                code=pos.code,
                name=pos.name,
                score=pos.signal_score,
                reason=exit_reason,
                reason_code=exit_reason,
                entry_price_ref=pos.entry_price,
                shares=pos.shares,
            ))
        elif exit_reason and pos.holding_days < min_hold_days:
            # T+1 or min-hold blocks selling
            plan.hold_orders.append(RebalanceOrder(
                action="hold",
                code=pos.code,
                name=pos.name,
                score=pos.signal_score,
                reason=f"未达最小持有天数({pos.holding_days}/{min_hold_days})",
                reason_code="blocked_t_plus_one",
                entry_price_ref=pos.entry_price,
            ))
        else:
            plan.hold_orders.append(RebalanceOrder(
                action="hold",
                code=pos.code,
                name=pos.name,
                score=pos.signal_score,
                reason="继续持有",
                reason_code="hold",
                entry_price_ref=pos.entry_price,
            ))

    # Count available slots
    sells_planned = len(plan.sell_orders)
    current_after_sells = portfolio.position_count - sells_planned
    available_slots = max(0, max_positions - current_after_sells)
    buy_budget = min(available_slots, max_new_buys + replacements_made + sells_planned)

    # Step 2: Rank candidates and fill slots
    ranked = sorted(candidates, key=lambda c: c.get("score", 0), reverse=True)
    buys_made = 0

    for cand in ranked:
        if buys_made >= buy_budget:
            break
        code = cand.get("code", "")
        if code in portfolio_codes:
            continue  # Already holding

        # Check if candidate is significantly better than worst held position
        if portfolio.position_count >= max_positions and replacements_made < max_replacements:
            worst = min(portfolio.positions, key=lambda p: p.signal_score, default=None)
            if worst and cand.get("score", 0) <= worst.signal_score:
                plan.skipped.append(RebalanceOrder(
                    action="skip",
                    code=code,
                    name=cand.get("name", ""),
                    score=cand.get("score", 0),
                    reason=f"分数{cand.get('score', 0):.1f}不优于持仓{worst.code}({worst.signal_score:.1f})",
                    reason_code="skipped_score_too_low",
                ))
                continue
            replacements_made += 1

        plan.buy_orders.append(RebalanceOrder(
            action="buy",
            code=code,
            name=cand.get("name", ""),
            score=cand.get("score", 0),
            reason=cand.get("buy_reason_short", ""),
            reason_code=cand.get("reason_code", "added_low_absorb_confirm"),
            entry_price_ref=cand.get("entry_price_ref", 0),
            stop_price=cand.get("stop_price"),
            target_price=cand.get("target_price"),
        ))
        buys_made += 1

    return plan


def format_rebalance_preview(plan: RebalancePlan) -> str:
    """Format a human-readable rebalance preview."""
    lines = [f"# 调仓预览 {plan.signal_date}", ""]

    if plan.sell_orders:
        lines.append("## 卖出")
        for o in plan.sell_orders:
            lines.append(f"- {o.code} {o.name}: {o.reason} [{o.reason_code}]")
        lines.append("")

    if plan.buy_orders:
        lines.append("## 买入")
        for o in plan.buy_orders:
            price_info = f"参考价{o.entry_price_ref:.2f}" if o.entry_price_ref else ""
            lines.append(f"- {o.code} {o.name}: 分数{o.score:.1f} {price_info} [{o.reason_code}]")
        lines.append("")

    if plan.hold_orders:
        lines.append("## 继续持有")
        for o in plan.hold_orders:
            lines.append(f"- {o.code} {o.name}: {o.reason}")
        lines.append("")

    if plan.skipped:
        lines.append("## 跳过")
        for o in plan.skipped[:5]:
            lines.append(f"- {o.code} {o.name}: {o.reason}")

    return "\n".join(lines)
