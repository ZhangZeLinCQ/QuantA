"""Backtest CLI."""

from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path

from quanta.config import load_config
from quanta.backtest.engine import backtest_one_stock
from quanta.data.cache import list_kline_codes, read_kline_for_code
from quanta.data.schema import BacktestConfig, LowAbsorbParams


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run QuantA backtests.")
    parser.add_argument("--config", default="config/default.yaml")
    parser.add_argument("--code", default=None)
    parser.add_argument("--portfolio", action="store_true")
    parser.add_argument("--kline-dir", default=None)
    parser.add_argument("--output-dir", default=None)
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--end-date", default=None)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    config = load_config(args.config)
    kline_dir = args.kline_dir or config.get("data", {}).get("kline_dir", "data/cache/kline")
    output_root = Path(args.output_dir or config.get("data", {}).get("output_dir", "data/results")) / "backtest"
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_dir = output_root / run_id
    output_dir.mkdir(parents=True, exist_ok=True)
    params = LowAbsorbParams.from_mapping({**config.get("strategy", {}), **config.get("portfolio", {})})
    bt_config = BacktestConfig(
        commission_rate=float(config.get("costs", {}).get("commission_rate", 0.0003)),
        stamp_duty_sell_rate=float(config.get("costs", {}).get("stamp_duty_sell_rate", 0.0005)),
        slippage_bps=float(config.get("costs", {}).get("slippage_bps", 10)),
    )
    codes = [args.code] if args.code else list_kline_codes(kline_dir, limit=args.limit)
    summaries = []
    for code in codes:
        df = read_kline_for_code(kline_dir, code, end_date=args.end_date)
        if df.empty:
            continue
        result = backtest_one_stock(df, code=code, params=params, bt_config=bt_config)
        summaries.append(result.summary)
        prefix = output_dir / code
        result.trades.to_csv(f"{prefix}_trades.csv", index=False, encoding="utf-8-sig")
        result.signals.to_csv(f"{prefix}_signals.csv", index=False, encoding="utf-8-sig")
    summary = {"run_id": run_id, "codes": len(codes), "results": summaries}
    (output_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"backtest_results={len(summaries)} output={output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

