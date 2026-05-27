"""Daily screening CLI."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from quanta.config import load_config
from quanta.data.cache import list_kline_codes, read_kline_for_code
from quanta.data.schema import LowAbsorbParams
from quanta.reports.markdown_report import write_signals_markdown
from quanta.signals.rules import generate_low_absorb_signal


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Screen A-share low-absorb signals.")
    parser.add_argument("--config", default="config/default.yaml")
    parser.add_argument("--kline-dir", default=None)
    parser.add_argument("--output-dir", default=None)
    parser.add_argument("--top-n", type=int, default=20)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--end-date", default=None)
    parser.add_argument("--min-score", type=float, default=None)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    config = load_config(args.config)
    kline_dir = args.kline_dir or config.get("data", {}).get("kline_dir", "data/cache/kline")
    output_dir = Path(args.output_dir or config.get("data", {}).get("output_dir", "data/results"))
    params_values = dict(config.get("strategy", {}))
    if args.min_score is not None:
        params_values["min_low_absorb_score"] = args.min_score
    params = LowAbsorbParams.from_mapping(params_values)

    records = []
    for code in list_kline_codes(kline_dir, limit=args.limit):
        df = read_kline_for_code(kline_dir, code, end_date=args.end_date)
        if df.empty:
            continue
        signal = generate_low_absorb_signal(df, code=code, params=params)
        if signal is not None:
            records.append(signal.to_record())

    out = pd.DataFrame(records)
    if not out.empty:
        out = out.sort_values(["score", "reward_risk_ratio"], ascending=[False, False]).head(args.top_n)
        out.insert(0, "rank", range(1, len(out) + 1))
    output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = output_dir / "latest_signals.csv"
    md_path = output_dir / "latest_signals.md"
    out.to_csv(csv_path, index=False, encoding="utf-8-sig")
    write_signals_markdown(md_path, out)
    print(f"signals={len(out)} csv={csv_path} markdown={md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

