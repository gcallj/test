"""Price-history loader for the probability engine.

Downloads daily OHLCV (dividend/split adjusted) via yfinance and caches one
parquet-free CSV per ticker so reruns are offline-friendly. The ticker list
defaults to the universe of the latest apply snapshot in the repo.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Iterable

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CACHE = REPO_ROOT / "output" / "prob_engine_cache"
MARKET_TICKER = "^BVSP"


def default_universe() -> list[str]:
    """Tickers of the most recent apply snapshot committed to the repo."""
    src = REPO_ROOT / "apply_last_5d__H5.csv"
    df = pd.read_csv(src, usecols=["ticker"])
    return sorted(df["ticker"].dropna().astype(str).unique().tolist())


def _cache_path(cache_dir: Path, ticker: str) -> Path:
    safe = ticker.replace("^", "IDX_").replace("/", "_")
    return cache_dir / f"{safe}.csv"


def _download_one(ticker: str, retries: int = 3) -> pd.DataFrame:
    import yfinance as yf

    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            raw = yf.download(ticker, period="max", auto_adjust=True, progress=False, threads=False)
            if raw is None or raw.empty:
                return pd.DataFrame()
            if isinstance(raw.columns, pd.MultiIndex):
                raw.columns = raw.columns.get_level_values(0)
            out = raw[["Open", "High", "Low", "Close", "Volume"]].copy()
            out.index = pd.to_datetime(out.index).tz_localize(None)
            out.index.name = "Date"
            return out.dropna(subset=["Close"])
        except Exception as exc:  # network hiccups
            last_err = exc
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"download failed for {ticker}: {last_err}")


def load_prices(
    tickers: Iterable[str],
    cache_dir: Path = DEFAULT_CACHE,
    refresh: bool = False,
) -> dict[str, pd.DataFrame]:
    """Return {ticker: OHLCV DataFrame}; downloads what is missing from cache."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    out: dict[str, pd.DataFrame] = {}
    for t in tickers:
        p = _cache_path(cache_dir, t)
        if p.exists() and not refresh:
            df = pd.read_csv(p, index_col="Date", parse_dates=True)
        else:
            df = _download_one(t)
            if not df.empty:
                df.to_csv(p)
        if df is not None and not df.empty:
            out[t] = df
    return out
