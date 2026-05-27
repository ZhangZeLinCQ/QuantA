"""Data fetching from external sources (AkShare, Eastmoney, Tencent)."""

from __future__ import annotations

import re
import time
from typing import Any

import pandas as pd

try:
    import requests
except ImportError:
    requests = None  # type: ignore[assignment]

EASTMONEY_SPOT_URL = "https://push2.eastmoney.com/api/qt/clist/get"
EASTMONEY_KLINE_URL = "https://push2his.eastmoney.com/api/qt/stock/kline/get"
EASTMONEY_QUOTE_UT = "fa5fd1943c7b386f172d6893dbfba10b"
TENCENT_QUOTE_URL = "https://qt.gtimg.cn/q="
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)

MAIN_BOARD_PREFIXES = ("000", "001", "002", "003", "600", "601", "603", "605")


def _to_ts_code(code: str) -> str:
    code = str(code).zfill(6)
    if code.startswith(("6", "9")):
        return f"{code}.SH"
    return f"{code}.SZ"


def _to_eastmoney_secid(code: str) -> str:
    code = str(code).zfill(6)
    if code.startswith(("6", "9")):
        return f"1.{code}"
    return f"0.{code}"


def _to_tencent_symbol(code: str) -> str:
    code = str(code).zfill(6)
    if code.startswith("6"):
        return f"sh{code}"
    return f"sz{code}"


def fetch_akshare_spot(retry: int = 3, sleep: float = 1.0) -> pd.DataFrame:
    """Fetch A-share real-time quotes via AkShare.

    Returns DataFrame with columns: code, name, close, pct_chg, amount, total_mv, pe, pb.
    Falls back through multiple AkShare endpoints.
    """
    try:
        import akshare as ak
    except ImportError as e:
        raise RuntimeError("akshare not installed. Run: pip install akshare") from e

    methods: list[tuple[str, Any]] = []
    if hasattr(ak, "stock_zh_a_spot_em"):
        methods.append(("stock_zh_a_spot_em", ak.stock_zh_a_spot_em))
    if hasattr(ak, "stock_sh_a_spot_em") and hasattr(ak, "stock_sz_a_spot_em"):
        methods.append((
            "stock_sh/sz_a_spot_em",
            lambda: pd.concat([ak.stock_sh_a_spot_em(), ak.stock_sz_a_spot_em()], ignore_index=True),
        ))

    last_exc: Exception | None = None
    for name, func in methods:
        for i in range(retry):
            try:
                df = func()
                if df is None or df.empty:
                    continue
                return _normalize_spot(df)
            except Exception as e:
                last_exc = e
                time.sleep(sleep * (i + 1))

    raise RuntimeError(f"AkShare spot fetch failed: {last_exc}")


def _normalize_spot(df: pd.DataFrame) -> pd.DataFrame:
    rename = {
        "代码": "code", "名称": "name", "最新价": "close",
        "涨跌幅": "pct_chg", "成交额": "amount", "总市值": "total_mv",
        "流通市值": "float_mv", "市盈率-动态": "pe", "市净率": "pb",
        "换手率": "turnover",
    }
    df = df.rename(columns={k: v for k, v in rename.items() if k in df.columns}).copy()
    if "code" not in df.columns:
        raise RuntimeError(f"No 'code' column found. Columns: {list(df.columns)[:10]}")
    df["code"] = df["code"].astype(str).str.replace(r"\D", "", regex=True).str.zfill(6)
    for col in ("close", "pct_chg", "amount", "total_mv", "float_mv", "pe", "pb", "turnover"):
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def fetch_eastmoney_kline(
    code: str,
    start_date: str,
    end_date: str,
    adjust: str = "qfq",
    retry: int = 3,
    timeout: int = 15,
) -> pd.DataFrame:
    """Fetch daily kline from Eastmoney API.

    Args:
        code: 6-digit stock code.
        start_date: YYYYMMDD.
        end_date: YYYYMMDD.
        adjust: 'qfq' (forward), 'hfq' (backward), '' (no adjust).

    Returns DataFrame with: trade_date, open, high, low, close, volume, amount, pct_chg, turnover_rate.
    """
    if requests is None:
        raise RuntimeError("requests not installed")

    secid = _to_eastmoney_secid(code)
    klt = 101  # daily
    fqt = {"": 0, "qfq": 1, "hfq": 2}.get(adjust, 1)
    params = {
        "secid": secid,
        "ut": EASTMONEY_QUOTE_UT,
        "fields1": "f1,f2,f3,f4,f5,f6",
        "fields2": "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61",
        "klt": klt,
        "fqt": fqt,
        "beg": start_date,
        "end": end_date,
    }
    headers = {"User-Agent": USER_AGENT, "Referer": "https://quote.eastmoney.com/"}

    last_exc: Exception | None = None
    session = requests.Session()
    for attempt in range(retry):
        try:
            resp = session.get(EASTMONEY_KLINE_URL, params=params, headers=headers, timeout=timeout)
            resp.raise_for_status()
            payload = resp.json()
            data = payload.get("data") or {}
            klines = data.get("klines") or []
            if not klines:
                return pd.DataFrame()
            rows = []
            for line in klines:
                parts = line.split(",")
                if len(parts) < 11:
                    continue
                rows.append({
                    "trade_date": parts[0].replace("-", ""),
                    "open": float(parts[1]),
                    "close": float(parts[2]),
                    "high": float(parts[3]),
                    "low": float(parts[4]),
                    "volume": int(float(parts[5])),
                    "amount": float(parts[6]),
                    "amplitude_pct": _safe_float(parts[7]),
                    "pct_chg": _safe_float(parts[8]),
                    "change_amount": _safe_float(parts[9]),
                    "turnover_rate": _safe_float(parts[10]),
                })
            df = pd.DataFrame(rows)
            df["code"] = code
            df["ts_code"] = _to_ts_code(code)
            return df
        except Exception as e:
            last_exc = e
            if attempt < retry - 1:
                time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"Eastmoney kline fetch failed for {code}: {last_exc}")


def fetch_tencent_kline(
    code: str,
    days: int = 500,
    adjust: str = "qfq",
    retry: int = 3,
    timeout: int = 15,
) -> pd.DataFrame:
    """Fetch daily kline from Tencent API."""
    if requests is None:
        raise RuntimeError("requests not installed")

    symbol = _to_tencent_symbol(code)
    fq = {"qfq": "", "hfq": "hfq", "": ""}.get(adjust, "")
    url = f"https://web.ifzq.gtimg.cn/appstock/app/fqkline/get"
    params = {"param": f"{symbol},day,,,{days},{fq}"}
    headers = {"User-Agent": USER_AGENT, "Referer": "https://gu.qq.com/"}

    last_exc: Exception | None = None
    for attempt in range(retry):
        try:
            resp = requests.get(url, params=params, headers=headers, timeout=timeout)
            resp.raise_for_status()
            payload = resp.json()
            stock_data = payload.get("data", {}).get(symbol, {})
            key = f"day{fq}" if fq else "day"
            klines = stock_data.get(key) or stock_data.get("day") or []
            if not klines:
                return pd.DataFrame()
            rows = []
            for line in klines:
                if len(line) < 6:
                    continue
                rows.append({
                    "trade_date": line[0].replace("-", ""),
                    "open": float(line[1]),
                    "close": float(line[2]),
                    "high": float(line[3]),
                    "low": float(line[4]),
                    "volume": int(float(line[5])),
                    "amount": 0.0,
                    "pct_chg": 0.0,
                    "turnover_rate": 0.0,
                })
            df = pd.DataFrame(rows)
            if not df.empty:
                df["pct_chg"] = df["close"].pct_change() * 100
            df["code"] = code
            df["ts_code"] = _to_ts_code(code)
            return df
        except Exception as e:
            last_exc = e
            if attempt < retry - 1:
                time.sleep(1.0 * (attempt + 1))
    raise RuntimeError(f"Tencent kline fetch failed for {code}: {last_exc}")


def fetch_kline(
    code: str,
    start_date: str = "20230101",
    end_date: str = "20261231",
    source: str = "auto",
    adjust: str = "qfq",
) -> pd.DataFrame:
    """Fetch daily kline with fallback across sources.

    Source priority: eastmoney -> tencent -> akshare.
    """
    sources = {
        "eastmoney": lambda: fetch_eastmoney_kline(code, start_date, end_date, adjust),
        "tencent": lambda: fetch_tencent_kline(code, days=900, adjust=adjust),
        "akshare": lambda: _fetch_akshare_kline(code, start_date, end_date, adjust),
    }

    if source != "auto":
        return sources[source]()

    for name, func in sources.items():
        try:
            df = func()
            if df is not None and not df.empty:
                df["source"] = name
                return df
        except Exception:
            continue
    return pd.DataFrame()


def _fetch_akshare_kline(code: str, start: str, end: str, adjust: str) -> pd.DataFrame:
    try:
        import akshare as ak
    except ImportError as e:
        raise RuntimeError("akshare not installed") from e
    symbol = code.zfill(6)
    df = ak.stock_zh_a_hist(symbol=symbol, period="daily", start_date=start, end_date=end, adjust=adjust)
    if df is None or df.empty:
        return pd.DataFrame()
    col_map = {
        "日期": "trade_date", "开盘": "open", "收盘": "close",
        "最高": "high", "最低": "low", "成交量": "volume",
        "成交额": "amount", "涨跌幅": "pct_chg", "换手率": "turnover_rate",
    }
    df = df.rename(columns={k: v for k, v in col_map.items() if k in df.columns})
    df["trade_date"] = pd.to_datetime(df["trade_date"]).dt.strftime("%Y%m%d")
    df["code"] = code
    df["ts_code"] = _to_ts_code(code)
    return df


def _safe_float(x: Any, default: float = 0.0) -> float:
    try:
        v = float(x)
        return v if not pd.isna(v) else default
    except (ValueError, TypeError):
        return default
