"""Per-stock optimization CLI."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from quanta.backtest.per_stock_optimizer import load_search_space, optimize_one_stock
from quanta.config import load_config
from quanta.data.cache import list_kline_codes, read_kline_for_code
from quanta.data.schema import LowAbsorbParams


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Optimize low-absorb params per stock.")
    parser.add_argument("--config", default="config/default.yaml")
    parser.add_argument("--search-space", default="config/search_spaces/per_stock_low_absorb.yaml")
    parser.add_argument("--kline-dir", default=None)
    parser.add_argument("--output-dir", default=None)
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--max-combinations", type=int, default=200)
    parser.add_argument("--min-trades", type=int, default=8)
    parser.add_argument("--end-date", default=None)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    config = load_config(args.config)
    kline_dir = args.kline_dir or config.get("data", {}).get("kline_dir", "data/cache/kline")
    output_dir = Path(args.output_dir or config.get("data", {}).get("output_dir", "data/results")) / "optimization"
    output_dir.mkdir(parents=True, exist_ok=True)
    base_params = LowAbsorbParams.from_mapping({**config.get("strategy", {}), **config.get("portfolio", {})})
    search_space = load_search_space(args.search_space)
    rows = []
    for code in list_kline_codes(kline_dir, limit=args.limit):
        df = read_kline_for_code(kline_dir, code, end_date=args.end_date)
        if df.empty:
            continue
        rows.append(
            optimize_one_stock(
                df,
                code=code,
                search_space=search_space,
                base_params=base_params,
                max_combinations=args.max_combinations,
                min_trades=args.min_trades,
            )
        )
    out = pd.DataFrame(rows).sort_values("objective_score", ascending=False) if rows else pd.DataFrame()
    csv_path = output_dir / "per_stock_params.csv"
    out.to_csv(csv_path, index=False, encoding="utf-8-sig")
    print(f"optimized={len(out)} output={csv_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

