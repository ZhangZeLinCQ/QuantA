"""Daily workflow CLI.

Unified daily pipeline: screen -> score -> report.
"""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path

import pandas as pd

from quanta.config import load_config
from quanta.data.cache import list_kline_codes, read_kline_for_code
from quanta.data.schema import LowAbsorbParams
from quanta.reports.csv_report import write_signals_csv
from quanta.reports.html_report import write_signals_html
from quanta.reports.markdown_report import write_signals_markdown
from quanta.signals.scoring import generate_hybrid_signal


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="QuantA daily workflow: screen + score + report.")
    parser.add_argument("--config", default="config/default.yaml")
    parser.add_argument("--strategy", choices=["low_absorb", "hybrid"], default="hybrid")
    parser.add_argument("--kline-dir", default=None)
    parser.add_argument("--output-dir", default=None)
    parser.add_argument("--top-n", type=int, default=20)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--end-date", default=None)
    parser.add_argument("--min-score", type=float, default=None)
    parser.add_argument("--gpgetter-csv", default=None, help="Path to GPgetter CSV for quality overlay")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    config = load_config(args.config)
    kline_dir = args.kline_dir or config.get("data", {}).get("kline_dir", "data/cache/kline")
    output_dir = Path(args.output_dir or config.get("data", {}).get("output_dir", "data/results"))
    strategy_config = config.get("strategy", {})
    portfolio_config = config.get("portfolio", {})
    params_values = {**strategy_config, **portfolio_config}

    if args.min_score is not None:
        params_values["min_low_absorb_score"] = args.min_score
    params = LowAbsorbParams.from_mapping(params_values)

    # Load GPgetter scores if provided
    gpgetter_scores: dict[str, float] = {}
    if args.gpgetter_csv:
        try:
            from quanta.candidates.gpgetter_adapter import load_gpgetter_candidates
            for c in load_gpgetter_candidates(args.gpgetter_csv):
                gpgetter_scores[c.code] = c.gpgetter_score
            print(f"Loaded {len(gpgetter_scores)} GPgetter candidates")
        except Exception as e:
            print(f"Warning: Failed to load GPgetter CSV: {e}")

    # Run screening
    records = []
    codes = list_kline_codes(kline_dir, limit=args.limit)
    print(f"Screening {len(codes)} stocks with strategy={args.strategy}...")

    for code in codes:
        df = read_kline_for_code(kline_dir, code, end_date=args.end_date)
        if df.empty:
            continue

        if args.strategy == "hybrid":
            signal = generate_hybrid_signal(
                df,
                code=code,
                params=params,
                gpgetter_score=gpgetter_scores.get(code, 0.0),
            )
            if signal is not None:
                records.append(signal.to_record())
        else:
            from quanta.signals.rules import generate_low_absorb_signal
            signal = generate_low_absorb_signal(df, code=code, params=params)
            if signal is not None:
                records.append(signal.to_record())

    out = pd.DataFrame(records)
    if not out.empty:
        score_col = "hybrid_score" if "hybrid_score" in out.columns else "score"
        out = out.sort_values(score_col, ascending=False).head(args.top_n)
        out.insert(0, "rank", range(1, len(out) + 1))

    # Write outputs
    date_str = datetime.now().strftime("%Y%m%d")
    daily_dir = output_dir / "daily"
    daily_dir.mkdir(parents=True, exist_ok=True)

    csv_path = daily_dir / f"{date_str}_signals.csv"
    md_path = daily_dir / f"{date_str}_signals.md"
    html_path = daily_dir / f"{date_str}_signals.html"

    # Also write to latest
    latest_csv = output_dir / "latest_signals.csv"
    latest_md = output_dir / "latest_signals.md"
    latest_html = output_dir / "latest_signals.html"

    write_signals_csv(csv_path, out)
    write_signals_markdown(md_path, out)
    write_signals_html(html_path, out)

    write_signals_csv(latest_csv, out)
    write_signals_markdown(latest_md, out)
    write_signals_html(latest_html, out)

    print(f"signals={len(out)}")
    print(f"  csv: {csv_path}")
    print(f"  md:  {md_path}")
    print(f"  html: {html_path}")
    print(f"  latest: {latest_csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
