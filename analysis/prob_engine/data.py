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
B3_TZ = "America/Sao_Paulo"
B3_FINAL_AFTER = (18, 30)  # local time after which the day's B3 bar is taken as final


def drop_unfinished_bar(df: pd.DataFrame, ticker: str, now=None) -> pd.DataFrame:
    """Drop the bar of a session that has not closed yet. Yahoo serves today's
    bar while it trades, and its "close" is then just the latest price.
    B3 (and the index): today's bar until 18:30 in Sao Paulo. Crypto trades in
    UTC days, so today's UTC bar is never complete."""
    if df is None or df.empty:
        return df
    now = pd.Timestamp.now(tz="UTC") if now is None else pd.Timestamp(now).tz_convert("UTC")
    if ticker.upper().endswith("-USD"):
        cut = now.tz_localize(None).normalize()
        return df[df.index < cut]
    local = now.tz_convert(B3_TZ)
    if (local.hour, local.minute) >= B3_FINAL_AFTER:
        return df
    return df[df.index < local.tz_localize(None).normalize()]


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
            df = drop_unfinished_bar(_download_one(t), t)
            if not df.empty:
                df.to_csv(p)
        df = drop_unfinished_bar(df, t)
        if df is not None and not df.empty:
            out[t] = df
    return out


def refresh_prices(tickers: Iterable[str], cache_dir: Path = DEFAULT_CACHE) -> dict[str, str]:
    """Download every ticker again (closed sessions only) and say, per ticker,
    what happened: its last date, or why it was not updated."""
    status: dict[str, str] = {}
    for t in tickers:
        old = _cache_path(cache_dir, t)
        try:
            got = load_prices([t], cache_dir, refresh=True)
        except RuntimeError as exc:
            status[t] = f"falhou ({exc}); cache mantido" if old.exists() else f"falhou ({exc})"
            continue
        if t in got and not got[t].empty:
            status[t] = str(got[t].index.max().date())
        else:
            status[t] = "sem dados; cache mantido" if old.exists() else "sem dados"
    return status
