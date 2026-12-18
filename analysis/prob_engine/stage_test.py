"""Does the Minervini stage label used by the GA pipeline predict anything?

Pooled over every equity (or FII) and every day since 2011, compares forward
outcomes by stage. Standard errors are clustered by calendar month, because
the same day's observations across tickers are not independent.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from analysis.prob_engine.features import STAGE_LABELS, first_hit_outcome


def stage_frame(assets: dict, cls: str, ibov: pd.Series) -> pd.DataFrame:
    rows = []
    for t, a in assets.items():
        if a.cls != cls or t.startswith("^"):
            continue
        n = a.n
        ok = np.arange(n) + 60 < n
        ok &= np.isfinite(a.feats["dist_ma200"].to_numpy())
        ok &= np.asarray(a.feats["stage"].to_numpy() > 0)
        i = np.where(ok)[0]
        if len(i) == 0:
            continue
        b = ibov.reindex(a.px.index, method="ffill").to_numpy()
        thr = np.log1p(0.05)
        _, code = first_hit_outcome(a.up[i], a.down[i], a.ret[i], np.full(len(i), thr),
                                    np.full(len(i), -np.log1p(-0.05)), 20)
        df = pd.DataFrame({
            "date": a.px.index[i],
            "ticker": t,
            "stage": a.feats["stage"].to_numpy()[i],
            "ret20": np.expm1(a.ret[i, 19]),
            "ret60": np.expm1(a.ret[i, 59]),
            "exc20": np.expm1(a.ret[i, 19]) - (b[i + 20] / b[i] - 1),
            "exc60": np.expm1(a.ret[i, 59]) - (b[i + 60] / b[i] - 1),
            "race5": (code == 1).astype(float),
            "race5_resolved": (code != 0).astype(float),
        })
        rows.append(df)
    return pd.concat(rows, ignore_index=True)


def _cluster_mean_se(df: pd.DataFrame, col: str) -> tuple[float, float]:
    m = df.groupby(df["date"].dt.to_period("M"))[col].mean()
    if len(m) < 3:
        return float(df[col].mean()), np.nan
    return float(m.mean()), float(m.std(ddof=1) / np.sqrt(len(m)))


def stage_table(sf: pd.DataFrame) -> pd.DataFrame:
    out = []
    all_stats = {c: _cluster_mean_se(sf, c) for c in ("exc20", "exc60", "race5", "ret20")}
    for code, g in sf.groupby("stage"):
        rec = {"stage": STAGE_LABELS[int(code)], "code": int(code), "n_obs": int(len(g)),
               "n_tickers": int(g.ticker.nunique()), "share": float(len(g) / len(sf))}
        for c in ("exc20", "exc60", "race5", "ret20"):
            # difference vs all, month-clustered
            d = g.groupby(g["date"].dt.to_period("M"))[c].mean() - \
                sf.groupby(sf["date"].dt.to_period("M"))[c].mean()
            d = d.dropna()
            mean, se = _cluster_mean_se(g, c)
            rec[c] = mean
            rec[f"{c}_diff"] = float(d.mean())
            rec[f"{c}_diff_t"] = float(d.mean() / (d.std(ddof=1) / np.sqrt(len(d)))) if len(d) > 2 else np.nan
        out.append(rec)
    res = pd.DataFrame(out).sort_values("code")
    res.attrs["all"] = all_stats
    return res
