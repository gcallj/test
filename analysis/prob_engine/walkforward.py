"""Walk-forward (out-of-sample) evaluation of the probability estimators.

On the first trading day of each month every asset is queried using only
analogs whose outcome was already known that day; the forecast is then scored
against what actually happened. This is the test that says whether the
"x% chance" numbers deserve trust.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from analysis.prob_engine.engine import (
    ESTIMATORS,
    YS,
    ZS,
    close_up_probs,
    find_neighbours,
    resolved_masks,
    touch_probs,
    usable_rows,
)

TARGETS = [(d, y, z) for z in ZS for y in YS for d in ("up", "down")] + [("close", 0.0, z) for z in ZS]


def target_key(t) -> str:
    d, y, z = t
    return f"{d}_{int(round(y * 100))}_{z}" if d != "close" else f"close_{z}"


def eval_dates(assets, start="2016-01-01", horizon=60) -> list[pd.Timestamp]:
    ref = max(assets.values(), key=lambda a: a.n)  # longest calendar (index or crypto ok)
    idx = assets["^BVSP"].px.index if "^BVSP" in assets else ref.px.index
    last_ok = idx[-horizon - 1]
    months = pd.date_range(start, last_ok, freq="MS")
    out = []
    for m in months:
        pos = idx.searchsorted(m)
        if pos < len(idx) and idx[pos] <= last_ok:
            out.append(idx[pos])
    return out


def run(assets, pools, scale, start="2016-01-01", min_resolved=500, progress=True):
    dates = eval_dates(assets, start)
    usable = {t: set(usable_rows(a).tolist()) for t, a in assets.items()}
    meta, P, Y, EXTRA = [], [], [], []
    for di, D in enumerate(dates):
        dnum = int(np.datetime64(D.date(), "D").astype(np.int64))
        masks = {cls: resolved_masks(pool, dnum) for cls, pool in pools.items()}
        for t, a in assets.items():
            pool = pools[a.cls]
            if t not in pool.offsets:
                continue
            i = int(np.searchsorted(a.day, dnum, side="right") - 1)
            if i < 0 or i not in usable[t] or i + 60 >= a.n:
                continue
            if dnum - int(a.day[i]) > 7:  # stale/halted asset on that date
                continue
            lo, hi = pool.offsets[t]
            if int(masks[a.cls][60][lo:hi].sum()) < min_resolved:
                continue
            q = find_neighbours(pool, t, a.X[i] / scale, float(a.sigma[i]), dnum, masks=masks[a.cls])
            if q is None:
                continue
            p_row = np.full((len(TARGETS), len(ESTIMATORS)), np.nan)
            y_row = np.full(len(TARGETS), np.nan)
            cache = {}
            for ti, (d, y, z) in enumerate(TARGETS):
                if d == "close":
                    pr = close_up_probs(pool, q, z)
                    y_row[ti] = float(a.ret[i, z - 1] > 0)
                else:
                    key = (y, z)
                    if key not in cache:
                        cache[key] = touch_probs(pool, q, y, z)
                    pr = cache[key][d]
                    if d == "up":
                        y_row[ti] = float(a.up[i, z - 1] >= np.log1p(y))
                    else:
                        y_row[ti] = float(a.down[i, z - 1] <= np.log1p(-y))
                p_row[ti] = [pr[e] for e in ESTIMATORS]
            # Expected 20d return from analogs (for cross-sectional ranking test)
            col = 19
            tk_mean = float(np.mean(pool.retn[q.tk_rows[20], col] * pool.sigma[q.tk_rows[20]]))
            pool_mean = float(np.mean(pool.retn[q.pool_rows[20], col]) * a.sigma[i])
            EXTRA.append((tk_mean, pool_mean, float(a.ret[i, col]), float(a.ret[i, 59])))
            meta.append((D, t, a.cls, int(a.feats["stage"].iloc[i])))
            P.append(p_row)
            Y.append(y_row)
        if progress and (di % 12 == 0 or di == len(dates) - 1):
            print(f"  walk-forward {D.date()} ({di + 1}/{len(dates)}) queries={len(meta)}", flush=True)
    meta = pd.DataFrame(meta, columns=["date", "ticker", "cls", "stage"])
    extra = pd.DataFrame(EXTRA, columns=["pred_ret20_tk", "pred_ret20_pool", "real_ret20", "real_ret60"])
    return meta.join(extra), np.array(P), np.array(Y)


def brier(p, y):
    m = np.isfinite(p) & np.isfinite(y)
    return float(np.mean((p[m] - y[m]) ** 2)) if m.any() else np.nan


def summarize(meta, P, Y, ref="base"):
    """Brier score and skill vs `ref` for every target x estimator."""
    ref_i = ESTIMATORS.index(ref)
    rows = []
    for ti, t in enumerate(TARGETS):
        y = Y[:, ti]
        b_ref = brier(P[:, ti, ref_i], y)
        for ei, e in enumerate(ESTIMATORS):
            b = brier(P[:, ti, ei], y)
            rows.append({
                "target": target_key(t), "dir": t[0], "y": t[1], "z": t[2], "estimator": e,
                "brier": b, "bss_vs_base": 1 - b / b_ref if b_ref > 0 else np.nan,
                "base_rate": float(np.nanmean(y)), "n": int(np.isfinite(y).sum()),
            })
    return pd.DataFrame(rows)


def reliability(p, y, bins=10):
    m = np.isfinite(p) & np.isfinite(y)
    p, y = p[m], y[m]
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(p, edges) - 1, 0, bins - 1)
    out = []
    for b in range(bins):
        s = idx == b
        if s.sum() >= 30:
            out.append({"p_mean": float(p[s].mean()), "freq": float(y[s].mean()), "n": int(s.sum())})
    return out


def per_ticker_skill(meta, P, Y, est="blend", ref="base", target_idx=None):
    ei, ri = ESTIMATORS.index(est), ESTIMATORS.index(ref)
    tidx = target_idx if target_idx is not None else [i for i, t in enumerate(TARGETS) if t[0] != "close"]
    out = {}
    for tk, g in meta.groupby("ticker").groups.items():
        g = np.asarray(list(g))
        b_e = np.nanmean([brier(P[g, ti, ei], Y[g, ti]) for ti in tidx])
        b_r = np.nanmean([brier(P[g, ti, ri], Y[g, ti]) for ti in tidx])
        out[tk] = {"bss": float(1 - b_e / b_r) if b_r > 0 else np.nan, "n_months": int(len(g))}
    return out


def ranking_ic(meta, pred_col="pred_ret20_pool", real_col="real_ret20", cls="equity", min_n=15):
    from scipy.stats import spearmanr

    ics = []
    for D, g in meta[meta.cls == cls].groupby("date"):
        if len(g) >= min_n:
            r = spearmanr(g[pred_col], g[real_col]).statistic
            if np.isfinite(r):
                ics.append((D, float(r)))
    s = pd.Series(dict(ics))
    t = s.mean() / (s.std(ddof=1) / np.sqrt(len(s))) if len(s) > 2 else np.nan
    return {"mean_ic": float(s.mean()), "t_stat": float(t), "n_dates": int(len(s)),
            "pct_positive": float((s > 0).mean())}
