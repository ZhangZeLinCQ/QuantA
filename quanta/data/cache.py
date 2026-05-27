"""K-line cache readers."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

COLUMN_ALIASES = {
    "date": ["date", "trade_date", "日期", "交易日期"],
    "open": ["open", "open_price", "开盘", "开盘价"],
    "high": ["high", "high_price", "最高", "最高价"],
    "low": ["low", "low_price", "最低", "最低价"],
    "close": ["close", "close_price", "收盘", "收盘价"],
    "pct_chg": ["pct_chg", "pct_change", "涨跌幅", "涨跌幅(%)"],
    "volume": ["volume", "成交量"],
    "amount": ["amount", "成交额"],
}


def normalize_code(value: str | int) -> str:
    text = str(value).strip()
    if text.endswith(".csv"):
        text = text[:-4]
    return text.zfill(6)


def kline_path(kline_dir: str | Path, code: str) -> Path:
    return Path(kline_dir) / f"{normalize_code(code)}.csv"


def list_kline_codes(kline_dir: str | Path, limit: int = 0) -> list[str]:
    paths = sorted(Path(kline_dir).glob("*.csv"))
    codes = [normalize_code(path.stem) for path in paths]
    return codes[:limit] if limit and limit > 0 else codes


def _pick_column(df: pd.DataFrame, canonical: str) -> str | None:
    lower_map = {str(column).strip().lower(): column for column in df.columns}
    for candidate in COLUMN_ALIASES[canonical]:
        key = candidate.lower()
        if key in lower_map:
            return lower_map[key]
    return None


def read_kline_csv(path: str | Path, *, end_date: str | None = None) -> pd.DataFrame:
    path = Path(path)
    if not path.exists():
        return pd.DataFrame()
    df = pd.read_csv(path, encoding="utf-8-sig")
    if df.empty:
        return pd.DataFrame()

    normalized: dict[str, pd.Series] = {}
    for canonical in COLUMN_ALIASES:
        source = _pick_column(df, canonical)
        if source is not None:
            normalized[canonical] = df[source]
    required = {"date", "open", "high", "low", "close", "volume"}
    if not required.issubset(normalized):
        missing = ", ".join(sorted(required - set(normalized)))
        raise ValueError(f"{path} missing required columns: {missing}")

    out = pd.DataFrame(normalized)
    out["date"] = pd.to_datetime(out["date"])
    for column in ["open", "high", "low", "close", "pct_chg", "volume", "amount"]:
        if column in out:
            out[column] = pd.to_numeric(out[column], errors="coerce")
    if "pct_chg" not in out:
        out["pct_chg"] = out["close"].pct_change() * 100
    if "amount" not in out:
        out["amount"] = out["close"] * out["volume"]
    out = out.dropna(subset=["date", "open", "high", "low", "close", "volume"])
    out = out.sort_values("date").drop_duplicates("date", keep="last").reset_index(drop=True)
    if end_date:
        end = pd.to_datetime(end_date)
        out = out[out["date"] <= end].reset_index(drop=True)
    return out


def read_kline_for_code(kline_dir: str | Path, code: str, *, end_date: str | None = None) -> pd.DataFrame:
    return read_kline_csv(kline_path(kline_dir, code), end_date=end_date)
