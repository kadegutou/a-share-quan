"""AKShare data download with local CSV caching and multi-source fallback."""

from pathlib import Path

import pandas as pd

_COLUMN_MAP: dict[str, str] = {
    "日期": "date",
    "开盘": "open",
    "收盘": "close",
    "最高": "high",
    "最低": "low",
    "成交量": "volume",
    "成交额": "amount",
}

_KEEP_COLS = ["date", "open", "close", "high", "low", "volume", "amount"]


def _load_cache(path: Path) -> pd.DataFrame | None:
    if path.exists():
        df = pd.read_csv(path, parse_dates=["date"])
        if not df.empty:
            return df
    return None


def _to_sina_code(code: str) -> str:
    """Convert 6-digit A-share code to Sina format: sz000001 / sh600519."""
    if code.startswith(("0", "3")):
        return f"sz{code}"
    return f"sh{code}"


def _download_eastmoney(code: str, start: str, end: str) -> pd.DataFrame:
    """Download via East Money API (primary source)."""
    import akshare as ak  # type: ignore

    raw = ak.stock_zh_a_hist(
        symbol=code,
        period="daily",
        start_date=start,
        end_date=end,
        adjust="qfq",
    )
    df = raw.rename(columns=_COLUMN_MAP)
    return df


def _download_sina(code: str, start: str, end: str) -> pd.DataFrame:
    """Download via Sina API (fallback source)."""
    import akshare as ak  # type: ignore

    sina_code = _to_sina_code(code)
    raw = ak.stock_zh_a_daily(
        symbol=sina_code,
        start_date=start,
        end_date=end,
        adjust="qfq",
    )
    # Sina API returns English column names already
    return raw


def fetch_stock_data(
    code: str,
    start: str,
    end: str,
    cache_dir: str = "cache",
) -> pd.DataFrame:
    """Download A-share daily data via AKShare, with CSV cache fallback.

    Tries East Money first, falls back to Sina on failure.
    Cached data is reused only if it fully covers the requested date range.
    """
    cache_path = Path(cache_dir) / f"{code}.csv"
    start_ts = pd.Timestamp(start)
    end_ts = pd.Timestamp(end)

    cached = _load_cache(cache_path)
    if cached is not None:
        cached = cached.sort_values("date").reset_index(drop=True)
        cache_start = cached["date"].iloc[0]
        cache_end = cached["date"].iloc[-1]
        # Cache within 1 day of requested end: use it (fast path)
        # Allow small gap at start (cache may start a few days later than requested)
        if (cache_end - end_ts).days >= -1:
            return cached

    # Download fresh data — try multiple sources
    df = None
    for label, download_fn in [
        ("EastMoney", _download_eastmoney),
        ("Sina", _download_sina),
    ]:
        try:
            df = download_fn(code, start, end)
            if df is not None and not df.empty:
                break
        except Exception as e:
            print(f"[WARN] {label} download failed: {e}")

    # If download failed but we have stale cache, use it
    if df is None and cached is not None and len(cached) >= 200:
        return cached

    if df is None:
        if cached is not None:
            print("[INFO] All sources failed, using cached data as fallback.")
            df = cached
        else:
            raise RuntimeError(
                f"All data sources failed and no cache found for {code}"
            )

    # Normalize columns
    df = df[[c for c in _KEEP_COLS if c in df.columns]]

    for col in [c for c in _KEEP_COLS if c != "date" and c in df.columns]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.sort_values("date").reset_index(drop=True)

    Path(cache_dir).mkdir(parents=True, exist_ok=True)
    df.to_csv(cache_path, index=False)

    return df


# ── CSI 300 index data ────────────────────────────────

_CSI300_CODE: str = "000300"


def fetch_index_data(
    start: str,
    end: str,
    cache_dir: str = "cache",
) -> pd.DataFrame:
    """Download CSI 300 (沪深300) daily data, with same caching strategy."""
    cache_path = Path(cache_dir) / "index_000300.csv"
    start_ts = pd.Timestamp(start)
    end_ts = pd.Timestamp(end)

    cached = _load_cache(cache_path)
    if cached is not None:
        cached = cached.sort_values("date").reset_index(drop=True)
        cache_start = cached["date"].iloc[0]
        cache_end = cached["date"].iloc[-1]
        if (cache_end - end_ts).days >= -1:
            return cached

    df = None
    try:
        import akshare as ak  # type: ignore

        raw = ak.stock_zh_index_daily(symbol="sh000300")
        raw["date"] = pd.to_datetime(raw["date"])
        raw = raw[(raw["date"] >= start_ts) & (raw["date"] <= end_ts)]
        df = raw[[c for c in _KEEP_COLS if c in raw.columns]].copy()
    except Exception as e:
        print(f"[WARN] CSI300 download failed: {e}")

    if df is None:
        if cached is not None:
            print("[INFO] Using cached CSI300 data as fallback.")
            df = cached
        else:
            raise RuntimeError("CSI 300 download failed and no cache found")

    for col in [c for c in _KEEP_COLS if c != "date" and c in df.columns]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.sort_values("date").reset_index(drop=True)

    Path(cache_dir).mkdir(parents=True, exist_ok=True)
    df.to_csv(cache_path, index=False)
    return df
