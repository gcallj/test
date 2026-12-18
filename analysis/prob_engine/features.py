"""Causal per-day features and forward outcomes for the probability engine.

Everything in `build_features` at row t uses only data up to and including t.
Everything in `forward_paths` at row t uses only data strictly after t and is
used exclusively as the *label* of an analog, never as a query feature.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view

ANALYSIS_START = "2010-01-01"
MAX_HORIZON = 60
EPS = 1e-12

# Ordered so the code index doubles as a stable id in the JSON output.
STAGE_LABELS = [
    "Indefinido",
    "Stage 1 Base",
    "Stage 2 Alta - cedo",
    "Stage 2 Alta - ideal",
    "Stage 2 Alta - momentum",
    "Stage 2 Alta - atrasado",
    "Stage 2 Alta - pullback",
    "Stage 3 Topo",
    "Stage 4 Queda",
]


def is_crypto(ticker: str) -> bool:
    return ticker.upper().endswith("-USD")


def clean_ohlcv(df: pd.DataFrame, ticker: str, start: str = ANALYSIS_START) -> tuple[pd.DataFrame, list[str]]:
    """Return a cleaned copy plus human-readable notes about what was fixed.

    - keeps data from `start` on;
    - drops zero-volume bars on exchange-traded assets (stale quotes);
    - back-adjusts price-unit breaks (a one-day ratio >= 3x or <= 1/3, which no
      listed B3 asset produced legitimately in this sample, e.g. XPML11 in
      Jan/2026) so the series is continuous. Real crashes such as 26/10/2026
      (IBOV -13.9%, several names -40..-60%) stay untouched.
    """
    notes: list[str] = []
    out = df.loc[df.index >= pd.Timestamp(start), ["Open", "High", "Low", "Close", "Volume"]].copy()
    out = out.dropna(subset=["Close"])
    out = out[out["Close"] > 0]
    if not is_crypto(ticker):
        # Stale quote: no volume, no range and no change vs the previous close.
        # (Yahoo also reports Volume=0 on many valid old bars, so volume alone
        # is not enough to call a bar stale.)
        stale = (
            (out["Volume"].fillna(0) <= 0)
            & (out["High"] == out["Low"])
            & (out["Close"] == out["Close"].shift(1))
        )
        if stale.any():
            notes.append(f"{int(stale.sum())} cotações paradas (sem negócio) removidas")
            out = out[~stale]
    if out.empty:
        return out, notes

    ratio = out["Close"] / out["Close"].shift(1)
    breaks = ratio[(ratio >= 3.0) | (ratio <= 1.0 / 3.0)]
    if not is_crypto(ticker):
        for dt, r in breaks.items():
            factor = float(r)
            mask = out.index < dt
            out.loc[mask, ["Open", "High", "Low", "Close"]] *= factor
            notes.append(f"quebra de unidade em {dt.date()} (x{factor:.2f}) ajustada")

    for col in ("Open", "High", "Low"):
        out[col] = out[col].fillna(out["Close"])
    out["High"] = out[["Open", "High", "Low", "Close"]].max(axis=1)
    out["Low"] = out[["Open", "High", "Low", "Close"]].min(axis=1)
    return out, notes


def _sma(x: pd.Series, n: int) -> pd.Series:
    return x.rolling(n, min_periods=n).mean()


def rsi_wilder(close: pd.Series, n: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)
    avg_gain = gain.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()
    avg_loss = loss.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()
    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    rsi = 100.0 - 100.0 / (1.0 + rs)
    return rsi.where(avg_loss > 0, 100.0).where(avg_gain.notna())


def minervini_stage_codes(close, ma50, ma200, ma50_prev, ma200_prev, legacy_stage3: bool = False) -> np.ndarray:
    """Vectorised port of `ga_run.classify_minervini_stage` (same rule order).

    Returns integer codes indexing STAGE_LABELS.

    legacy_stage3 reproduces the signal path of ga_run.py before the fix: it
    tested `ma200_rising is False`, which numpy.bool_ never matches, so the
    second Stage 3 clause only fired when ma200_prev was missing.
    """
    close = np.asarray(close, float)
    ma50 = np.asarray(ma50, float)
    ma200 = np.asarray(ma200, float)
    ma50_prev = np.asarray(ma50_prev, float)
    ma200_prev = np.asarray(ma200_prev, float)

    valid = np.isfinite(close) & np.isfinite(ma50) & np.isfinite(ma200)
    with np.errstate(invalid="ignore", divide="ignore"):
        above_50 = close >= ma50 * 0.999
        below_50 = close < ma50 * 0.999
        above_200 = close >= ma200 * 0.999
        below_200 = close < ma200 * 0.999
        aligned_up = ma50 >= ma200 * 1.001
        aligned_down = ma50 < ma200 * 0.999
        has50p = np.isfinite(ma50_prev)
        has200p = np.isfinite(ma200_prev)
        ma50_rising = has50p & (ma50 > ma50_prev * 1.001)
        ma50_flat = has50p & (np.abs(ma50 - ma50_prev) / np.maximum(ma50_prev, EPS) <= 0.001)
        ma50_falling = has50p & (ma50 < ma50_prev * 0.999)
        ma200_rising = has200p & (ma200 > ma200_prev * 1.001)
        ma200_falling = has200p & (ma200 < ma200_prev * 0.999)
        dist50 = np.where(ma50 > 0, (close - ma50) / np.maximum(ma50, EPS), 0.0)
        dist200 = np.where(ma200 > 0, (close - ma200) / np.maximum(ma200, EPS), 0.0)
        gap_50_200 = (ma50 - ma200) / np.maximum(ma200, EPS)

    s2_core = above_50 & aligned_up & ma50_rising
    conds = [
        ~valid,
        below_200 & (aligned_down | ma200_falling),
        below_200,
        ma50_falling | ((~has200p if legacy_stage3 else ~ma200_rising) & ma50_flat & (dist200 > 0.05)),
        ma50_flat & ~ma200_rising,
        above_50 & ma50_rising & above_200 & (gap_50_200 >= 0) & (gap_50_200 < 0.03),
        s2_core & (dist50 > 0.15),
        s2_core & (np.abs(dist50) <= 0.03),
        s2_core & (dist50 > 0.03),
        below_50 & above_200 & (ma50_rising | ma200_rising | aligned_up),
        above_200,
    ]
    choices = [0, 8, 8, 7, 1, 2, 5, 3, 4, 6, 1]
    return np.select(conds, choices, default=0).astype(np.int8)


def build_features(px: pd.DataFrame, market_close: pd.Series | None) -> pd.DataFrame:
    """Causal features for every bar of one ticker."""
    c = px["Close"]
    h = px["High"]
    logret = np.log(c).diff()

    ma50 = _sma(c, 50)
    ma200 = _sma(c, 200)
    ma50_prev = ma50.shift(20)
    ma200_prev = ma200.shift(20)

    vol20 = logret.rolling(20, min_periods=15).std()
    vol60 = logret.rolling(60, min_periods=40).std()
    vol252 = logret.rolling(252, min_periods=120).std()
    high252 = h.rolling(252, min_periods=120).max()

    f = pd.DataFrame(index=px.index)
    f["close"] = c
    f["stage"] = minervini_stage_codes(c, ma50, ma200, ma50_prev, ma200_prev)
    f["dist_ma50"] = c / ma50 - 1.0
    f["dist_ma200"] = c / ma200 - 1.0
    f["slope_ma50"] = ma50 / ma50_prev - 1.0
    f["rsi14"] = rsi_wilder(c, 14)
    f["mom20_z"] = np.log(c / c.shift(20)) / (vol252 * np.sqrt(20.0))
    f["mom60_z"] = np.log(c / c.shift(60)) / (vol252 * np.sqrt(60.0))
    f["vol_ratio"] = vol20 / vol252
    f["dd52"] = c / high252 - 1.0
    # Volatility forecast used to put every analog on the same scale.
    # HAR-style mix of short/medium/long windows (volatility clusters, but
    # mean-reverts). Daily returns are winsorised at 5x the 1-year vol so one
    # circuit-breaker day (26/10/2026) cannot dominate the next 60 bars.
    cap = 5.0 * vol252.ffill().fillna(logret.expanding(20).std())
    wr = logret.clip(lower=-cap, upper=cap)
    v20 = wr.rolling(20, min_periods=15).std()
    v60 = wr.rolling(60, min_periods=40).std()
    v252 = wr.rolling(252, min_periods=120).std()
    f["sigma"] = np.sqrt(0.5 * v20**2 + 0.3 * v60**2 + 0.2 * v252**2)
    f["vol_ann"] = f["sigma"] * np.sqrt(252.0)

    if market_close is not None:
        m = market_close.reindex(px.index, method="ffill")
        m_ma200 = _sma(market_close, 200).reindex(px.index, method="ffill")
        m_high = market_close.rolling(252, min_periods=120).max().reindex(px.index, method="ffill")
        f["mkt_dist_ma200"] = m / m_ma200 - 1.0
        f["mkt_dd52"] = m / m_high - 1.0
    else:
        f["mkt_dist_ma200"] = np.nan
        f["mkt_dd52"] = np.nan
    return f


def forward_paths(px: pd.DataFrame, horizon: int = MAX_HORIZON) -> dict[str, np.ndarray]:
    """Forward running-extreme paths relative to today's close (log units).

    up[t, k-1]   = log(max(High[t+1..t+k]) / Close[t])
    down[t, k-1] = log(min(Low[t+1..t+k]) / Close[t])
    ret[t, k-1]  = log(Close[t+k] / Close[t])
    Rows whose window runs past the end of the data are NaN.
    """
    c = px["Close"].to_numpy(float)
    h = px["High"].to_numpy(float)
    lo = px["Low"].to_numpy(float)
    n = len(c)
    up = np.full((n, horizon), np.nan, dtype=np.float32)
    down = np.full((n, horizon), np.nan, dtype=np.float32)
    ret = np.full((n, horizon), np.nan, dtype=np.float32)
    if n <= horizon:
        return {"up": up, "down": down, "ret": ret}
    hw = sliding_window_view(h[1:], horizon)  # row t -> High[t+1 .. t+horizon]
    lw = sliding_window_view(lo[1:], horizon)
    cw = sliding_window_view(c[1:], horizon)
    m = hw.shape[0]  # = n - horizon
    base = c[:m, None]
    up[:m] = np.log(np.maximum.accumulate(hw, axis=1) / base)
    down[:m] = np.log(np.minimum.accumulate(lw, axis=1) / base)
    ret[:m] = np.log(cw / base)
    # Partially-resolved tail rows: fill the horizons that do fit.
    for t in range(m, n - 1):
        k = n - 1 - t
        up[t, :k] = np.log(np.maximum.accumulate(h[t + 1 :]) / c[t])
        down[t, :k] = np.log(np.minimum.accumulate(lo[t + 1 :]) / c[t])
        ret[t, :k] = np.log(c[t + 1 :] / c[t])
    return {"up": up, "down": down, "ret": ret}


def first_hit_outcome(up_path, down_path, ret_path, target_log, stop_log, horizon):
    """Vectorised trade outcome for a target/stop bracket.

    Inputs are (n, H) running extremes. Returns (result_log_return, code) where
    code 1 = target first, -1 = stop first, 0 = neither (exit at close of day
    `horizon`). When both levels are crossed on the same bar the stop is
    assumed first (conservative: daily bars cannot tell the order).
    """
    up = up_path[:, :horizon]
    dn = down_path[:, :horizon]
    hit_t = up >= target_log[:, None] if np.ndim(target_log) else up >= target_log
    hit_s = dn <= -(stop_log[:, None] if np.ndim(stop_log) else stop_log)
    big = horizon + 1
    t_idx = np.where(hit_t.any(axis=1), hit_t.argmax(axis=1), big)
    s_idx = np.where(hit_s.any(axis=1), hit_s.argmax(axis=1), big)
    code = np.where((t_idx < s_idx), 1, np.where(s_idx < big, -1, 0))
    tl = np.broadcast_to(target_log, code.shape)
    sl = np.broadcast_to(stop_log, code.shape)
    res = np.where(code == 1, tl, np.where(code == -1, -sl, ret_path[:, horizon - 1]))
    return res, code
