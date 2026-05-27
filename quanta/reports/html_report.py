"""HTML report writers for signals, backtests, and optimization results."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd


def _html_head(title: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
body {{ font-family: -apple-system, "Segoe UI", Roboto, sans-serif; margin: 20px; background: #f5f5f5; }}
.container {{ max-width: 1200px; margin: 0 auto; background: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
h1 {{ color: #333; border-bottom: 2px solid #007bff; padding-bottom: 10px; }}
h2 {{ color: #555; margin-top: 30px; }}
table {{ width: 100%; border-collapse: collapse; margin: 15px 0; }}
th, td {{ padding: 8px 12px; text-align: left; border-bottom: 1px solid #ddd; font-size: 14px; }}
th {{ background: #007bff; color: white; position: sticky; top: 0; }}
tr:hover {{ background: #f0f7ff; }}
.positive {{ color: #28a745; font-weight: bold; }}
.negative {{ color: #dc3545; font-weight: bold; }}
.metric {{ display: inline-block; padding: 10px 20px; margin: 5px; background: #f8f9fa; border-radius: 6px; border-left: 4px solid #007bff; }}
.metric-label {{ font-size: 12px; color: #666; }}
.metric-value {{ font-size: 20px; font-weight: bold; color: #333; }}
.badge {{ display: inline-block; padding: 2px 8px; border-radius: 12px; font-size: 12px; }}
.badge-a {{ background: #d4edda; color: #155724; }}
.badge-b {{ background: #cce5ff; color: #004085; }}
.badge-c {{ background: #fff3cd; color: #856404; }}
.badge-d {{ background: #f8d7da; color: #721c24; }}
.warn {{ background: #fff3cd; padding: 10px; border-radius: 4px; margin: 10px 0; }}
footer {{ margin-top: 30px; padding-top: 10px; border-top: 1px solid #ddd; color: #888; font-size: 12px; }}
</style>
</head>
<body>
<div class="container">
"""


def _html_foot() -> str:
    return """
<footer>QuantA 量化研究系统 - 本报告仅供研究参考，不构成投资建议</footer>
</div>
</body>
</html>
"""


def _grade_badge(score: float) -> str:
    if score >= 85:
        return '<span class="badge badge-a">A</span>'
    if score >= 75:
        return '<span class="badge badge-b">B</span>'
    if score >= 65:
        return '<span class="badge badge-c">C</span>'
    return '<span class="badge badge-d">D</span>'


def _pct_class(value: float) -> str:
    return "positive" if value > 0 else "negative" if value < 0 else ""


def write_signals_html(path: str | Path, signals: pd.DataFrame) -> None:
    """Write signal report as HTML."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [_html_head("QuantA 最新信号")]

    if signals.empty:
        lines.append("<h1>QuantA 最新信号</h1><p>无符合条件的信号。</p>")
    else:
        lines.append("<h1>QuantA 最新信号</h1>")
        lines.append(f"<p>共 {len(signals)} 只候选股票</p>")
        lines.append("<table>")
        lines.append("<tr><th>#</th><th>代码</th><th>名称</th><th>类型</th><th>分数</th>"
                     "<th>入场价</th><th>止损</th><th>目标</th><th>盈亏比</th><th>持有天数</th><th>买入原因</th></tr>")
        for _, row in signals.iterrows():
            rank = row.get("rank", "")
            score = float(row.get("score", 0))
            lines.append(
                f"<tr><td>{rank}</td>"
                f"<td>{row.get('code', '')}</td>"
                f"<td>{row.get('name', '')}</td>"
                f"<td>{row.get('signal_type', '')}</td>"
                f"<td>{_grade_badge(score)} {score:.1f}</td>"
                f"<td>{row.get('entry_price_ref', '')}</td>"
                f"<td>{row.get('stop_price', '')}</td>"
                f"<td>{row.get('target_price', '')}</td>"
                f"<td>{row.get('reward_risk_ratio', '')}</td>"
                f"<td>{row.get('suggested_hold_days', '')}</td>"
                f"<td>{row.get('buy_reason_short', '')}</td></tr>"
            )
        lines.append("</table>")

        # Detailed reasons
        lines.append("<h2>详细买入理由</h2>")
        for _, row in signals.iterrows():
            code = row.get("code", "")
            name = row.get("name", "")
            lines.append(f"<h3>{code} {name}</h3>")
            detail = row.get("buy_reason_detail", "")
            if detail:
                for part in str(detail).split(" | "):
                    lines.append(f"<p>- {part}</p>")
            risk = row.get("risk_notes", "")
            if risk:
                lines.append(f'<div class="warn"><strong>风险提示：</strong>{risk}</div>')

    lines.append(_html_foot())
    path.write_text("\n".join(lines), encoding="utf-8")


def write_backtest_html(path: str | Path, summary: dict, trades: pd.DataFrame) -> None:
    """Write backtest report as HTML."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [_html_head("QuantA 回测报告")]

    lines.append("<h1>QuantA 回测报告</h1>")

    # Key metrics
    lines.append("<h2>核心指标</h2>")
    metrics = [
        ("交易次数", summary.get("trade_count", 0)),
        ("胜率", f"{summary.get('win_rate', 0):.1f}%"),
        ("平均收益", f"{summary.get('avg_return_pct', 0):.2f}%"),
        ("总收益", f"{summary.get('total_return_pct', 0):.2f}%"),
        ("平均持有天数", f"{summary.get('avg_hold_days', 0):.1f}"),
        ("盈亏比", f"{summary.get('profit_loss_ratio', 0):.2f}"),
        ("最大连续亏损", summary.get("max_consecutive_losses", 0)),
    ]
    for label, value in metrics:
        lines.append(f'<div class="metric"><div class="metric-label">{label}</div>'
                     f'<div class="metric-value">{value}</div></div>')

    # Trade table
    if not trades.empty:
        lines.append("<h2>交易明细</h2>")
        lines.append("<table>")
        lines.append("<tr><th>代码</th><th>入场信号日</th><th>入场日</th><th>入场价</th>"
                     "<th>出场信号日</th><th>出场日</th><th>出场价</th>"
                     "<th>持有天数</th><th>收益%</th><th>入场原因</th><th>出场原因</th></tr>")
        for _, row in trades.iterrows():
            ret = float(row.get("return_pct", 0))
            lines.append(
                f"<tr><td>{row.get('code', '')}</td>"
                f"<td>{row.get('entry_signal_date', '')}</td>"
                f"<td>{row.get('entry_trade_date', '')}</td>"
                f"<td>{row.get('entry_price', '')}</td>"
                f"<td>{row.get('exit_signal_date', '')}</td>"
                f"<td>{row.get('exit_trade_date', '')}</td>"
                f"<td>{row.get('exit_price', '')}</td>"
                f"<td>{row.get('hold_days', '')}</td>"
                f'<td class="{_pct_class(ret)}">{ret:.2f}%</td>'
                f"<td>{row.get('entry_reason', '')[:50]}</td>"
                f"<td>{row.get('exit_reason', '')}</td></tr>"
            )
        lines.append("</table>")

    lines.append(_html_foot())
    path.write_text("\n".join(lines), encoding="utf-8")


def write_optimization_html(path: str | Path, results: pd.DataFrame) -> None:
    """Write optimization results as HTML."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [_html_head("QuantA 参数寻优报告")]

    lines.append("<h1>QuantA 每股参数寻优报告</h1>")
    if results.empty:
        lines.append("<p>无寻优结果。</p>")
    else:
        lines.append(f"<p>共优化 {len(results)} 只股票</p>")
        overfit_count = int(results.get("overfit_flag", pd.Series([0])).sum())
        if overfit_count > 0:
            lines.append(f'<div class="warn"><strong>警告：</strong>{overfit_count} 只股票检测到过拟合风险</div>')

        lines.append("<table>")
        cols = [c for c in ["code", "objective_score", "trade_count", "win_rate", "avg_return_pct",
                            "total_return_pct", "avg_hold_days", "overfit_flag"] if c in results.columns]
        headers = {"code": "代码", "objective_score": "目标分数", "trade_count": "交易次数",
                   "win_rate": "胜率%", "avg_return_pct": "平均收益%", "total_return_pct": "总收益%",
                   "avg_hold_days": "平均持有天", "overfit_flag": "过拟合"}
        lines.append("<tr>" + "".join(f"<th>{headers.get(c, c)}</th>" for c in cols) + "</tr>")
        for _, row in results.iterrows():
            cells = []
            for c in cols:
                val = row.get(c, "")
                if c == "overfit_flag":
                    val = "是" if val else "否"
                elif isinstance(val, float):
                    val = f"{val:.2f}"
                cells.append(f"<td>{val}</td>")
            lines.append("<tr>" + "".join(cells) + "</tr>")
        lines.append("</table>")

    lines.append(_html_foot())
    path.write_text("\n".join(lines), encoding="utf-8")
