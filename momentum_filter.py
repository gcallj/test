"""12-month momentum filter for the GA's BUY signals.

Evidence (analysis/prob_engine/momentum_test.py and ga_filter_test.py): over
2011-2026, stocks in the bottom third by 12-month momentum, skipping the
latest month, trailed the equal-weight portfolio of all stocks by about 6% a
year, in both 2011-2018 and 2019-2026. Among the GA's real BUY signals of
Mar-Apr/2026, those in the bottom third won 25% of trades against 44% for the
rest.

The filter turns a BUY into a HOLD when the stock is in that bottom third on
the signal day. It never creates a BUY. Only equities are ranked: FIIs and
crypto were not tested. Set GA_MOMENTUM_FILTER=0 to switch it off.
"""

from __future__ import annotations

import os
from typing import Dict, Iterable, Mapping, Optional, Tuple

import numpy as np
import pandas as pd

LOOKBACK = 252  # about 12 months of sessions
SKIP = 21  # the latest month is left out: it tends to reverse
BOTTOM_FRACTION = 1.0 / 3.0
MIN_RANKED = 15  # fewer equities than this on a day: no ranking, no filter
RANKED_CLASSES = ("equity",)


def enabled() -> bool:
    return str(os.environ.get("GA_MOMENTUM_FILTER", "1")).strip().lower() not in ("0", "false", "no", "off")


def momentum_12_1(close: np.ndarray, i: int) -> float:
    """Return from LOOKBACK sessions ago to SKIP sessions ago, at bar i."""
    if i < LOOKBACK or i >= len(close):
        return float("nan")
    a = float(close[i - LOOKBACK])
    b = float(close[i - SKIP])
    if not (np.isfinite(a) and np.isfinite(b)) or a <= 0:
        return float("nan")
    return b / a - 1.0


def momentum_percentiles(
    series: Mapping[str, Tuple[pd.DatetimeIndex, np.ndarray, str]],
    last_n: int,
) -> Dict[pd.Timestamp, Dict[str, float]]:
    """Percentile (0-1, ties averaged, as pandas rank(pct=True)) of each
    equity's 12-1 momentum among all equities, for each of the last `last_n`
    bars of every ticker. `series` maps ticker -> (dates, close, asset_class).
    """
    rows = []
    for tkr, (dates, close, asset_class) in series.items():
        if asset_class not in RANKED_CLASSES:
            continue
        close = np.asarray(close, dtype=np.float64)
        dates = pd.DatetimeIndex(dates)
        n = len(close)
        for i in range(max(0, n - last_n), n):
            m = momentum_12_1(close, i)
            if np.isfinite(m):
                rows.append((dates[i].normalize(), tkr, m))
    if not rows:
        return {}
    df = pd.DataFrame(rows, columns=["date", "ticker", "mom"])
    out: Dict[pd.Timestamp, Dict[str, float]] = {}
    for d, g in df.groupby("date"):
        if len(g) < MIN_RANKED:
            continue
        pct = g["mom"].rank(pct=True)
        out[pd.Timestamp(d)] = dict(zip(g["ticker"], pct.astype(float)))
    return out


def percentile_for(pcts: Mapping[pd.Timestamp, Mapping[str, float]], ticker: str, date) -> Optional[float]:
    day = pcts.get(pd.Timestamp(date).normalize())
    if not day:
        return None
    v = day.get(ticker)
    return None if v is None or not np.isfinite(v) else float(v)


def demote_low_momentum_buy(sig: str, pct: Optional[float]) -> Tuple[str, str]:
    """BUY in the bottom third becomes HOLD, with the reason shown to the user."""
    if sig != "buy" or pct is None or not enabled():
        return sig, ""
    if pct <= BOTTOM_FRACTION:
        return "hold", (
            f"Momento 12m fraco: percentil {pct * 100:.0f} entre as acoes "
            f"(terco inferior rendeu ~6% a.a. abaixo da media em 2011-2026)"
        )
    return sig, ""


def store_series(store, tickers: Iterable[str], meta_fn) -> Dict[str, Tuple[pd.DatetimeIndex, np.ndarray, str]]:
    """Inputs for momentum_percentiles from ga_run's PayloadStore."""
    out = {}
    for tkr in tickers:
        arr = store.get_ticker_arrays(tkr)
        if "dates" not in arr or "close" not in arr:
            continue
        dates = pd.to_datetime(np.asarray(arr["dates"], dtype=np.int64), unit="ns")
        out[tkr] = (dates, np.asarray(arr["close"], dtype=np.float64), meta_fn(tkr).get("asset_class", ""))
    return out
