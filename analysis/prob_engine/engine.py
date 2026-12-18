"""Analog-based probability engine.

For a ticker on a given day it answers questions like "what is the chance the
price touches +Y% (or -Y%) at some point in the next Z trading days?" using
only what happened after historically similar days.

Estimators (all strictly causal: an analog counts only once its outcome is
known on the query date):

  base      ticker's own unconditional hit rate (raw thresholds)
  base_vol  ticker's own history, thresholds rescaled by today's volatility
  knn_tk    nearest days in the ticker's own history, shrunk toward base_vol
  knn_pool  nearest days across every asset of the same class, outcomes
            rescaled by each analog's volatility
  blend     average of knn_tk and knn_pool
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from analysis.prob_engine.features import (
    MAX_HORIZON,
    build_features,
    clean_ohlcv,
    forward_paths,
    is_crypto,
)

YS = (0.03, 0.05, 0.10, 0.15, 0.20)
ZS = (5, 10, 20, 60)
MIN_HISTORY = 750
KNN_FEATURES = (
    "f_dist50",
    "f_dist200",
    "f_slope50",
    "f_rsi",
    "f_mom20",
    "f_mom60",
    "f_volr",
    "f_dd52",
    "f_mkt",
)
ESTIMATORS = ("base", "base_vol", "knn_tk", "knn_pool", "blend")
SHRINK_EPISODES = 10.0
K_POOL = 400


# Units/ETFs ending in 11 that ticker_metadata files under "fii" but that
# trade like equities (Sanepar units, S&P 500 ETF).
EQUITY_OVERRIDES = {"SAPR11.SA", "IVVB11.SA"}


def asset_class(ticker: str) -> str:
    if ticker.startswith("^") or ticker.upper() in EQUITY_OVERRIDES:
        return "equity"
    if is_crypto(ticker):
        return "crypto"
    try:
        from ticker_metadata import get_ticker_meta

        return get_ticker_meta(ticker)["asset_class"]
    except Exception:
        return "fii" if ticker.upper().endswith("11.SA") else "equity"


def knn_matrix(f: pd.DataFrame) -> pd.DataFrame:
    """Volatility-normalised features so distances are comparable across assets."""
    s = f["sigma252"]
    out = pd.DataFrame(index=f.index)
    out["f_dist50"] = np.log1p(f["dist_ma50"]) / (s * np.sqrt(50.0))
    out["f_dist200"] = np.log1p(f["dist_ma200"]) / (s * np.sqrt(200.0))
    out["f_slope50"] = np.log1p(f["slope_ma50"]) / (s * np.sqrt(20.0))
    out["f_rsi"] = (f["rsi14"] - 50.0) / 10.0
    out["f_mom20"] = f["mom20_z"]
    out["f_mom60"] = f["mom60_z"]
    out["f_volr"] = np.log(f["vol_ratio"])
    out["f_dd52"] = np.log1p(f["dd52"]) / (s * np.sqrt(252.0))
    out["f_mkt"] = f["mkt_dist_ma200"]
    return out


@dataclass
class Asset:
    ticker: str
    cls: str
    px: pd.DataFrame
    feats: pd.DataFrame
    X: np.ndarray
    up: np.ndarray
    down: np.ndarray
    ret: np.ndarray
    sigma: np.ndarray
    day: np.ndarray  # int day number of each row
    res_day: dict[int, np.ndarray]  # day number when the Z-day label is known
    notes: list[str] = field(default_factory=list)

    @property
    def n(self) -> int:
        return len(self.day)


def _day_numbers(idx: pd.DatetimeIndex) -> np.ndarray:
    return (idx.values.astype("datetime64[D]").astype(np.int64)).astype(np.int64)


def prepare_asset(ticker: str, raw: pd.DataFrame, market: dict[str, pd.Series],
                  start: str | None = None) -> Asset | None:
    px, notes = clean_ohlcv(raw, ticker) if start is None else clean_ohlcv(raw, ticker, start)
    if len(px) < 260:
        return None
    cls = asset_class(ticker)
    mkt = market.get("crypto" if cls == "crypto" else "b3")
    f = build_features(px, mkt)
    logret = np.log(px["Close"]).diff()
    f["sigma252"] = logret.rolling(252, min_periods=120).std()
    X = knn_matrix(f)
    paths = forward_paths(px, MAX_HORIZON)
    day = _day_numbers(px.index)
    n = len(day)
    res_day = {}
    for z in ZS:
        r = np.full(n, np.iinfo(np.int64).max, dtype=np.int64)
        if n > z:
            r[: n - z] = day[z:]
        res_day[z] = r
    return Asset(
        ticker=ticker,
        cls=cls,
        px=px,
        feats=f,
        X=X.to_numpy(np.float64),
        up=paths["up"],
        down=paths["down"],
        ret=paths["ret"],
        sigma=f["sigma"].to_numpy(np.float64),
        day=day,
        res_day=res_day,
        notes=notes,
    )


@dataclass
class Pool:
    """All usable rows of one asset class, concatenated."""

    cls: str
    tickers: list[str]
    X: np.ndarray
    sigma: np.ndarray
    upn: np.ndarray
    downn: np.ndarray
    retn: np.ndarray
    day: np.ndarray
    res_day: dict[int, np.ndarray]
    owner: np.ndarray  # index into tickers
    row: np.ndarray  # row index inside the owner asset
    offsets: dict[str, tuple[int, int]]


def usable_rows(a: Asset) -> np.ndarray:
    ok = np.isfinite(a.X).all(axis=1) & np.isfinite(a.sigma) & (a.sigma > 0)
    return np.where(ok)[0]


def build_pool(cls: str, assets: list[Asset], scale: np.ndarray) -> Pool:
    parts = {k: [] for k in ("X", "sigma", "upn", "downn", "retn", "day", "owner", "row")}
    res = {z: [] for z in ZS}
    offsets = {}
    tickers = []
    start = 0
    for a in assets:
        rows = usable_rows(a)
        if len(rows) == 0:
            continue
        oid = len(tickers)
        tickers.append(a.ticker)
        sig = a.sigma[rows][:, None]
        parts["X"].append((a.X[rows] / scale).astype(np.float32))
        parts["sigma"].append(a.sigma[rows])
        parts["upn"].append((a.up[rows] / sig).astype(np.float32))
        parts["downn"].append((a.down[rows] / sig).astype(np.float32))
        parts["retn"].append((a.ret[rows] / sig).astype(np.float32))
        parts["day"].append(a.day[rows])
        parts["owner"].append(np.full(len(rows), oid, dtype=np.int32))
        parts["row"].append(rows.astype(np.int32))
        for z in ZS:
            res[z].append(a.res_day[z][rows])
        offsets[a.ticker] = (start, start + len(rows))
        start += len(rows)
    cat = {k: np.concatenate(v) for k, v in parts.items()}
    return Pool(
        cls=cls,
        tickers=tickers,
        X=cat["X"],
        sigma=cat["sigma"],
        upn=cat["upn"],
        downn=cat["downn"],
        retn=cat["retn"],
        day=cat["day"],
        res_day={z: np.concatenate(res[z]) for z in ZS},
        owner=cat["owner"],
        row=cat["row"],
        offsets=offsets,
    )


def feature_scale(assets: list[Asset], before: str = "2016-01-01") -> np.ndarray:
    """Robust per-feature scale from data before the first walk-forward date."""
    cut = np.datetime64(before, "D").astype(np.int64)
    chunks = []
    for a in assets:
        rows = usable_rows(a)
        rows = rows[a.day[rows] < cut]
        if len(rows):
            chunks.append(a.X[rows])
    allx = np.concatenate(chunks)
    q75, q25 = np.nanpercentile(allx, [75, 25], axis=0)
    scale = (q75 - q25) / 1.349
    scale[~np.isfinite(scale) | (scale <= 0)] = 1.0
    return scale


def n_episodes(rows: np.ndarray, owners: np.ndarray | None, z: int) -> int:
    """Independent-episode count: analogs whose Z-day windows overlap count once."""
    if len(rows) == 0:
        return 0
    bins = rows // max(z, 1)
    if owners is None:
        return int(len(np.unique(bins)))
    return int(len(np.unique(owners.astype(np.int64) * 1_000_000 + bins)))


def pool_episodes(days: np.ndarray, z: int) -> int:
    """Conservative: analogs from the same calendar window count once, across tickers."""
    if len(days) == 0:
        return 0
    span = max(int(round(z * 1.45)), 1)
    return int(len(np.unique(days // span)))


def wilson(p: float, n: float, zc: float = 1.96) -> tuple[float, float]:
    if n <= 0 or not np.isfinite(p):
        return (0.0, 1.0)
    denom = 1 + zc * zc / n
    centre = (p + zc * zc / (2 * n)) / denom
    half = zc * np.sqrt(p * (1 - p) / n + zc * zc / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


@dataclass
class Query:
    """Neighbour sets for one (asset, row, as-of day)."""

    tk_rows: dict[int, np.ndarray]  # per Z: pool indices of ticker analogs
    pool_rows: dict[int, np.ndarray]  # per Z: pool indices of pooled analogs
    tk_valid: dict[int, np.ndarray]  # per Z: all resolved pool indices of the ticker
    sigma_now: float


def k_ticker(n_valid: int) -> int:
    return int(np.clip(round(0.04 * n_valid), 40, 200))


def resolved_masks(pool: Pool, asof_day: int) -> dict[int, np.ndarray]:
    return {z: pool.res_day[z] <= asof_day for z in ZS}


def find_neighbours(pool: Pool, ticker: str, x_now: np.ndarray, sigma_now: float, asof_day: int,
                    k_pool: int = K_POOL, masks: dict[int, np.ndarray] | None = None) -> Query | None:
    """x_now must already be divided by the pool's feature scale."""
    lo, hi = pool.offsets[ticker]
    if masks is None:
        masks = resolved_masks(pool, asof_day)
    d = np.sqrt(((pool.X - x_now[None, :].astype(np.float32)) ** 2).sum(axis=1))
    tk_rows, pool_rows, tk_valid = {}, {}, {}
    for z in ZS:
        valid = masks[z]
        vt = np.where(valid[lo:hi])[0] + lo
        if len(vt) < MIN_HISTORY * 0.5:
            return None
        tk_valid[z] = vt
        k = k_ticker(len(vt))
        dt = d[vt]
        sel = np.argpartition(dt, min(k, len(dt) - 1))[:k]
        tk_rows[z] = vt[sel]
        dv = np.where(valid, d, np.inf)
        kp = min(k_pool, int(valid.sum()) - 1)
        pool_rows[z] = np.argpartition(dv, kp)[:kp]
    return Query(tk_rows=tk_rows, pool_rows=pool_rows, tk_valid=tk_valid, sigma_now=sigma_now)


def _touch_rate(vals: np.ndarray, thr: np.ndarray | float, up: bool) -> float:
    if len(vals) == 0:
        return np.nan
    hit = vals >= thr if up else vals <= -thr
    return float(np.mean(hit))


def touch_probs(pool: Pool, q: Query, y: float, z: int) -> dict[str, dict[str, float]]:
    """P(touch +y) and P(touch -y) within z bars for every estimator."""
    out = {}
    s_now = q.sigma_now
    thr_up = np.log1p(y)
    thr_dn = -np.log1p(-y)
    for direction, arr, thr in (("up", pool.upn, thr_up), ("down", pool.downn, thr_dn)):
        up = direction == "up"
        col = z - 1
        vt = q.tk_valid[z]
        raw_vals = arr[vt, col] * pool.sigma[vt]  # back to log returns
        base = _touch_rate(raw_vals, thr, up)
        base_vol = _touch_rate(arr[vt, col], thr / s_now, up)
        tr = q.tk_rows[z]
        p_k = _touch_rate(arr[tr, col], thr / s_now, up)
        ne_tk = n_episodes(pool.row[tr].astype(np.int64), None, z)
        knn_tk = (ne_tk * p_k + SHRINK_EPISODES * base_vol) / (ne_tk + SHRINK_EPISODES)
        pr = q.pool_rows[z]
        knn_pool = _touch_rate(arr[pr, col], thr / s_now, up)
        ne_pool = pool_episodes(pool.day[pr], z)
        out[direction] = {
            "base": base,
            "base_vol": base_vol,
            "knn_tk": knn_tk,
            "knn_tk_raw": p_k,
            "knn_pool": knn_pool,
            "blend": 0.5 * (knn_tk + knn_pool),
            "n_tk": float(len(tr)),
            "ne_tk": float(ne_tk),
            "n_pool": float(len(pr)),
            "ne_pool": float(ne_pool),
            "n_base": float(len(vt)),
        }
    return out


def close_up_probs(pool: Pool, q: Query, z: int) -> dict[str, float]:
    col = z - 1
    vt = q.tk_valid[z]
    base = float(np.mean(pool.retn[vt, col] > 0))
    tr = q.tk_rows[z]
    p_k = float(np.mean(pool.retn[tr, col] > 0))
    ne = n_episodes(pool.row[tr].astype(np.int64), None, z)
    knn_tk = (ne * p_k + SHRINK_EPISODES * base) / (ne + SHRINK_EPISODES)
    knn_pool = float(np.mean(pool.retn[q.pool_rows[z], col] > 0))
    return {"base": base, "base_vol": base, "knn_tk": knn_tk, "knn_pool": knn_pool,
            "blend": 0.5 * (knn_tk + knn_pool)}
