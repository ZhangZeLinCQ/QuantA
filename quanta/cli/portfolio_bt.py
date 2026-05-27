"""Portfolio-level backtest CLI.

Simulates multi-stock portfolio with rebalancing, position sizing,
and realistic execution constraints.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path

import pandas as pd

from quanta.backtest.execution import ExecutionState, execute_buy_order, execute_sell_order, is_suspended
from quanta.backtest.metrics import summarize_trades
from quanta.config import load_config
from quanta.data.cache import list_kline_codes, read_kline_for_code
from quanta.data.schema import BacktestConfig, LowAbsorbParams, Trade
from quanta.portfolio.risk import PortfolioState, Position, should_force_sell
from quanta.portfolio.sizing import equal_weight_sizing
from quanta.reports.csv_report import write_trades_csv
from quanta.reports.html_report import write_backtest_html
from quanta.signals.rules import generate_low_absorb_signal


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run portfolio-level backtest.")
    parser.add_argument("--config", default="config/default.yaml")
    parser.add_argument("--kline-dir", default=None)
    parser.add_argument("--output-dir", default=None)
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--end-date", default=None)
    parser.add_argument("--max-positions", type=int, default=2)
    parser.add_argument("--initial-cash", type=float, default=100000)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    config = load_config(args.config)
    kline_dir = args.kline_dir or config.get("data", {}).get("kline_dir", "data/cache/kline")
    output_root = Path(args.output_dir or config.get("data", {}).get("output_dir", "data/results"))
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_dir = output_root / "backtest" / run_id
    output_dir.mkdir(parents=True, exist_ok=True)

    params = LowAbsorbParams.from_mapping({**config.get("strategy", {}), **config.get("portfolio", {})})
    bt_config = BacktestConfig(
        initial_cash=args.initial_cash,
        max_positions=args.max_positions,
        commission_rate=float(config.get("costs", {}).get("commission_rate", 0.0003)),
        stamp_duty_sell_rate=float(config.get("costs", {}).get("stamp_duty_sell_rate", 0.0005)),
        slippage_bps=float(config.get("costs", {}).get("slippage_bps", 10)),
    )

    # Load all kline data
    codes = list_kline_codes(kline_dir, limit=args.limit)
    kline_data: dict[str, pd.DataFrame] = {}
    for code in codes:
        df = read_kline_for_code(kline_dir, code, end_date=args.end_date)
        if not df.empty:
            kline_data[code] = df

    if not kline_data:
        print("No kline data found.")
        return 1

    # Find common date range
    all_dates = set()
    for df in kline_data.values():
        if "trade_date" in df.columns:
            all_dates.update(df["trade_date"].astype(str).tolist())
        else:
            all_dates.update(pd.to_datetime(df["date"]).dt.strftime("%Y%m%d").tolist())
    sorted_dates = sorted(all_dates)

    # Initialize portfolio
    portfolio = PortfolioState(cash=bt_config.initial_cash, positions=[], total_value=bt_config.initial_cash)
    exec_state = ExecutionState(t_plus_one=True)
    trades: list[Trade] = []
    nav_records: list[dict] = []

    min_index = max(params.lookback_days, 130)

    for date_idx, trade_date in enumerate(sorted_dates[min_index:], start=min_index):
        exec_state.new_day()

        # Get current prices for all stocks
        current_prices: dict[str, float] = {}
        current_highs: dict[str, float] = {}
        current_opens: dict[str, float] = {}
        current_pct_chgs: dict[str, float] = {}

        for code, df in kline_data.items():
            mask = df["trade_date"].astype(str) == trade_date if "trade_date" in df.columns else pd.to_datetime(df["date"]).dt.strftime("%Y%m%d") == trade_date
            matched = df[mask]
            if matched.empty:
                continue
            row = matched.iloc[0]
            current_prices[code] = float(row["close"])
            current_highs[code] = float(row["high"])
            current_opens[code] = float(row["open"])
            current_pct_chgs[code] = float(row.get("pct_chg", 0))

        # Check exits for existing positions
        positions_to_remove = []
        for pos in portfolio.positions:
            if pos.code not in current_prices:
                continue
            price = current_prices[pos.code]
            high = current_highs.get(pos.code, price)
            pos.holding_days += 1

            if not exec_state.can_sell(pos.code):
                continue

            exit_reason = should_force_sell(
                pos, price, high,
                max_hold_days=params.max_hold_days,
                take_profit_pct=params.take_profit_pct,
                stop_loss_pct=params.stop_loss_pct,
            )

            if exit_reason:
                sell_result = execute_sell_order(
                    current_opens.get(pos.code, price),
                    pos.shares,
                    bt_config,
                    code=pos.code,
                    pct_chg=current_pct_chgs.get(pos.code, 0),
                )
                if sell_result.success:
                    ret = (sell_result.price / pos.entry_price - 1) * 100
                    portfolio.cash += sell_result.cost
                    trades.append(Trade(
                        code=pos.code,
                        entry_signal_date=pos.entry_signal_date,
                        entry_trade_date=pos.entry_trade_date,
                        entry_price=pos.entry_price,
                        exit_signal_date=trade_date,
                        exit_trade_date=trade_date,
                        exit_price=sell_result.price,
                        hold_days=pos.holding_days,
                        return_pct=ret,
                        entry_reason="",
                        exit_reason=exit_reason,
                        params_source="default",
                    ))
                    positions_to_remove.append(pos)

        for pos in positions_to_remove:
            portfolio.positions.remove(pos)

        # Generate signals and buy
        available_slots = bt_config.max_positions - portfolio.position_count
        if available_slots > 0:
            candidates = []
            for code, df in kline_data.items():
                if code in portfolio.codes_in_portfolio():
                    continue
                mask = df["trade_date"].astype(str) <= trade_date if "trade_date" in df.columns else pd.to_datetime(df["date"]).dt.strftime("%Y%m%d") <= trade_date
                window = df[mask]
                if len(window) < min_index:
                    continue
                signal = generate_low_absorb_signal(
                    window, code=code, params=params, params_source="default"
                )
                if signal:
                    candidates.append(signal)

            candidates.sort(key=lambda s: s.score, reverse=True)
            for signal in candidates[:available_slots]:
                code = signal.code
                if code in current_opens and not is_suspended(int(current_opens.get(code, 0))):
                    buy_result = execute_buy_order(
                        current_opens[code],
                        portfolio.cash,
                        bt_config,
                        lot_size=100,
                        code=code,
                        pct_chg=current_pct_chgs.get(code, 0),
                    )
                    if buy_result.success:
                        portfolio.cash -= buy_result.cost
                        portfolio.positions.append(Position(
                            code=code,
                            name=signal.name,
                            entry_signal_date=signal.signal_date,
                            entry_trade_date=trade_date,
                            entry_price=buy_result.price,
                            shares=buy_result.shares,
                            cost_basis=buy_result.cost,
                            signal_score=signal.score,
                            stop_price=signal.stop_price,
                            target_price=signal.target_price,
                            high_watermark=current_highs.get(code, buy_result.price),
                        ))

        # Record NAV
        invested = sum(current_prices.get(p.code, p.entry_price) * p.shares for p in portfolio.positions)
        portfolio.total_value = portfolio.cash + invested
        nav_records.append({
            "date": trade_date,
            "nav": portfolio.total_value,
            "cash": portfolio.cash,
            "positions": portfolio.position_count,
        })

    # Final cleanup: sell all remaining positions at last known price
    for pos in list(portfolio.positions):
        price = current_prices.get(pos.code, pos.entry_price)
        ret = (price / pos.entry_price - 1) * 100
        trades.append(Trade(
            code=pos.code,
            entry_signal_date=pos.entry_signal_date,
            entry_trade_date=pos.entry_trade_date,
            entry_price=pos.entry_price,
            exit_signal_date=sorted_dates[-1] if sorted_dates else "",
            exit_trade_date=sorted_dates[-1] if sorted_dates else "",
            exit_price=price,
            hold_days=pos.holding_days,
            return_pct=ret,
            entry_reason="",
            exit_reason="sell_backtest_end",
            params_source="default",
        ))

    # Write results
    trades_df = pd.DataFrame([t.to_record() for t in trades])
    nav_df = pd.DataFrame(nav_records)
    summary = summarize_trades(trades_df)
    summary["run_id"] = run_id
    summary["initial_cash"] = bt_config.initial_cash
    summary["final_nav"] = nav_df["nav"].iloc[-1] if not nav_df.empty else bt_config.initial_cash
    summary["total_return_pct"] = (summary["final_nav"] / bt_config.initial_cash - 1) * 100
    summary["max_positions"] = bt_config.max_positions
    summary["codes_available"] = len(kline_data)

    write_trades_csv(output_dir / "trades.csv", trades_df)
    nav_df.to_csv(output_dir / "nav.csv", index=False, encoding="utf-8-sig")
    (output_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    write_backtest_html(output_dir / "report.html", summary, trades_df)

    print(f"Portfolio backtest complete: {summary['trade_count']} trades, "
          f"return={summary['total_return_pct']:.2f}%, "
          f"win_rate={summary['win_rate']:.1f}%")
    print(f"Output: {output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
