"""Markdown report writers."""

from __future__ import annotations

from pathlib import Path

import pandas as pd


def write_signals_markdown(path: str | Path, signals: pd.DataFrame) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["# QuantA 最新信号", ""]
    if signals.empty:
        lines.append("无符合条件的信号。")
    else:
        for _, row in signals.iterrows():
            lines.extend(
                [
                    f"## {row.get('rank', '')}. {row['code']} {row.get('name', '')}",
                    "",
                    f"- 信号类型：{row['signal_type']}",
                    f"- 分数：{row['score']}",
                    f"- 参考入场价：{row['entry_price_ref']}",
                    f"- 参考止损：{row['stop_price']}",
                    f"- 参考目标：{row['target_price']}",
                    f"- 盈亏比：{row['reward_risk_ratio']}",
                    f"- 买入原因：{row['buy_reason_detail']}",
                    f"- 风险提示：{row.get('risk_notes', '') or '无'}",
                    "",
                ]
            )
    path.write_text("\n".join(lines), encoding="utf-8")

