"""Simple next-open low-absorb backtest engine."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from quanta.data.schema import BacktestConfig, LowAbsorbParams, Signal, Trade
from quanta.signals.rules import generate_low_absorb_signal
from quanta.backtest.metrics import summarize_trades


@dataclass(frozen=True)
class BacktestResult:
    trades: pd.DataFrame
    signals: pd.DataFrame
    summary: dict


def _apply_buy_cost(price: float, config: BacktestConfig) -> float:
    return price * (1 + config.slippage_bps / 10000 + config.commission_rate)


def _apply_sell_cost(price: float, config: BacktestConfig) -> float:
    return price * (1 - config.slippage_bps / 10000 - config.commission_rate - config.stamp_duty_sell_rate)


def _exit_reason(row: pd.Series, entry_price: float, hold_days: int, params: LowAbsorbParams) -> str | None:
    if hold_days < params.min_hold_days:
        return None
    close = float(row["close"])
    if close >= entry_price * (1 + params.take_profit_pct):
        return "sell_take_profit"
    if close <= entry_price * (1 - params.stop_loss_pct):
        return "sell_stop_loss"
    if hold_days >= params.max_hold_days:
        return "sell_max_hold_days"
    return None


def backtest_one_stock(
    df: pd.DataFrame,
    *,
    code: str,
    name: str = "",
    params: LowAbsorbParams | None = None,
    bt_config: BacktestConfig | None = None,
    params_source: str = "default",
) -> BacktestResult:
    params = params or LowAbsorbParams()
    bt_config = bt_config or BacktestConfig()
    signals: list[Signal] = []
    trades: list[Trade] = []
    position: dict | None = None
    min_index = max(params.lookback_days, 130)

    for idx in range(min_index, len(df) - 1):
        today = df.iloc[idx]
        next_day = df.iloc[idx + 1]

        if position is not None:
            hold_days = idx - int(position["entry_index"])
            reason = _exit_reason(today, float(position["entry_price"]), hold_days, params)
            if reason is not None:
                exit_price = _apply_sell_cost(float(next_day["open"]), bt_config)
                ret = (exit_price / float(position["entry_price"]) - 1) * 100
                trades.append(
                    Trade(
                        code=code,
                        entry_signal_date=position["entry_signal_date"],
                        entry_trade_date=position["entry_trade_date"],
                        entry_price=float(position["entry_price"]),
                        exit_signal_date=str(pd.Timestamp(today["date"]).date()),
                        exit_trade_date=str(pd.Timestamp(next_day["date"]).date()),
                        exit_price=exit_price,
                        hold_days=hold_days,
                        return_pct=ret,
                        entry_reason=position["entry_reason"],
                        exit_reason=reason,
                        params_source=params_source,
                    )
                )
                position = None
                continue

        if position is None:
            signal = generate_low_absorb_signal(
                df,
                code=code,
                name=name,
                params=params,
                params_source=params_source,
                as_of_index=idx,
            )
            if signal is None:
                continue
            signals.append(signal)
            entry_price = _apply_buy_cost(float(next_day["open"]), bt_config)
            position = {
                "entry_index": idx + 1,
                "entry_signal_date": signal.signal_date,
                "entry_trade_date": str(pd.Timestamp(next_day["date"]).date()),
                "entry_price": entry_price,
                "entry_reason": " | ".join(signal.reasons),
            }

    trades_df = pd.DataFrame([trade.to_record() for trade in trades])
    signals_df = pd.DataFrame([signal.to_record() for signal in signals])
    summary = summarize_trades(trades_df)
    summary.update({"code": code, "signal_count": len(signals), "params_source": params_source})
    return BacktestResult(trades=trades_df, signals=signals_df, summary=summary)

