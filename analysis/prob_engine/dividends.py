"""Dividends per share, for the dividend-yield rules of the third batch.

The price caches hold prices adjusted for dividends (Yahoo's auto_adjust),
which is right for returns but wrong for a yield: an adjusted past price is
scaled down by the dividends paid after it, so its yield would look into
the future. This module keeps a second download per ticker: the close
adjusted for splits only, the adjusted close, and Yahoo's dividend column
(per share, in the currency of the quote).

The yield uses the dividend column. Checked before the batch ran, over
2015-2026 and 428 stocks: for 395 the column matches the dividends read
from the step of adjusted close over close on each ex-day; for 33 it does
not, nearly all companies that pay in another currency (ABB, AstraZeneca,
Evolution, Nordea, Frontline, Hafnia, SQM...), where the adjusted close
takes the foreign amount as if it were local and under-adjusts, so their
total return in the price caches is understated by roughly their yield.
The column is right for them.

The trailing yield on day t is the sum of the dividends with ex-day in the
last 252 sessions over the close of t. A stock that paid nothing in that
year has yield 0.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd

from analysis.prob_engine.data import REPO_ROOT, _cache_path

DIV_CACHE = REPO_ROOT / "output" / "prob_engine_divs"
WINDOW = 252
MIN_STEP = 1e-4  # ratio steps smaller than this are rounding, not dividends


def _download(ticker: str, retries: int = 3) -> pd.DataFrame:
    import yfinance as yf

    last: Exception | None = None
    for attempt in range(retries):
        try:
            raw = yf.download(ticker, period="max", auto_adjust=False, actions=True, progress=False, threads=False)
            if raw is None or raw.empty:
                return pd.DataFrame()
            if isinstance(raw.columns, pd.MultiIndex):
                raw.columns = raw.columns.get_level_values(0)
            out = raw[["Close", "Adj Close"]].rename(columns={"Close": "close", "Adj Close": "adj_close"})
            out["dividend_yahoo"] = raw["Dividends"] if "Dividends" in raw else 0.0
            out.index = pd.to_datetime(out.index).tz_localize(None)
            out.index.name = "Date"
            return out.dropna(subset=["close", "adj_close"])
        except Exception as exc:  # network hiccups
            last = exc
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"download failed for {ticker}: {last}")


def load(tickers: Iterable[str], cache_dir: Path = DIV_CACHE, refresh: bool = False) -> dict[str, pd.DataFrame]:
    """{ticker: close, adjusted close and Yahoo's dividend column}, from cache
    or downloaded."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    out = {}
    for t in tickers:
        p = _cache_path(cache_dir, t)
        if p.exists() and not refresh:
            df = pd.read_csv(p, index_col="Date", parse_dates=True)
        else:
            df = _download(t)
            if not df.empty:
                df.to_csv(p)
        if df is not None and not df.empty:
            out[t] = df
    return out


def dividends(df: pd.DataFrame) -> pd.Series:
    """Dividend per share on each ex-day (Yahoo's column), in units of the close."""
    return df.dividend_yahoo.fillna(0.0).astype(float)


def dividends_from_prices(df: pd.DataFrame) -> pd.Series:
    """The same read from the adjusted close, f(t) = adjusted close / close and
    D(t) / close(t-1) = 1 - f(t-1) / f(t); kept for the check above."""
    f = (df.adj_close / df.close).astype(float)
    step = 1.0 - f.shift(1) / f
    d = (step * df.close.shift(1)).where(step > MIN_STEP, 0.0)
    return d.fillna(0.0)


def trailing_yield(df: pd.DataFrame, window: int = WINDOW) -> pd.Series:
    """Dividends with ex-day in the last `window` sessions over today's close."""
    d = dividends(df).rolling(window, min_periods=1).sum()
    y = d / df.close.astype(float)
    return y.where(np.isfinite(y))
