"""Does a volatility stop help the 12-month momentum portfolio?

The dashboard suggests a stop at k daily-volatility units scaled to the hold
(stop = k * sigma * sqrt(20), k = 1 by default) and a target at twice that
distance. The momentum test that backs the recommendation held each stock to
the end of the 20-session period, with no stop. This module runs the same
portfolio with the stops, on the same yardstick as momentum_test:

- signal at the close of each rebalance date, entry at the next close, exit
  20 sessions later; all 20 possible rebalance grids; 0.55% round trip on
  turnover; judged against the equal-weight portfolio of all eligible stocks
  (held without a stop, as in the other tests);
- sigma is the daily log-volatility forecast known at the signal close (the
  same 20/60/252-session mix the dashboard uses);
- the stop is checked on each session's low from the session after entry to
  the exit day. The position leaves at the stop price, or at the open when the
  session opened below it, pays the one-way cost, and the money earns nothing
  until the next rebalance, where the stock is bought again if still selected;
- the plan variant adds a target at 2x the stop distance (log terms), checked
  on the highs; when one session touches both, the stop counts.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view

from analysis.prob_engine import momentum_test as M
from analysis.prob_engine import stage_rule_test as R

MULTS = (0.5, 1.0, 1.5)
PLAN_RR = 2.0
VARIANTS = tuple([("stop", k) for k in MULTS] + [("plan", 1.0)])
FULL = M.FULL


def variant_name(kind: str, k: float) -> str:
    return f"{kind}{int(round(k * 10)):02d}"


LABELS = {
    "top_12m": "Terço superior de momento, sem stop",
    "stop05": "Com stop de 0,5 desvio",
    "stop10": "Com stop de 1 desvio",
    "stop15": "Com stop de 1,5 desvio (a proteção opcional do painel)",
    "plan10": "Com stop de 1 desvio e alvo de 2x",
    "universo_stop10": "Todas as ações, com stop de 1 desvio",
}


def exits(o: np.ndarray, h: np.ndarray, low: np.ndarray, entry: np.ndarray, dist: np.ndarray,
          target_rr: float | None) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """First exit along each row's path. Rows are positions, columns the
    sessions after entry. Returns (exit price or NaN when held to the end,
    exit kind: 0 held, 1 stop, 2 target, session index of the exit)."""
    stop = entry * np.exp(-dist)
    hit_s = low <= stop[:, None]
    n, hold = low.shape
    first_s = np.where(hit_s.any(axis=1), hit_s.argmax(axis=1), hold)
    if target_rr is None:
        first_t = np.full(n, hold)
        target = np.full(n, np.nan)
    else:
        target = entry * np.exp(target_rr * dist)
        hit_t = h >= target[:, None]
        first_t = np.where(hit_t.any(axis=1), hit_t.argmax(axis=1), hold)
    kind = np.where((first_s < hold) & (first_s <= first_t), 1, np.where(first_t < hold, 2, 0))
    j = np.where(kind == 1, first_s, np.where(kind == 2, first_t, hold - 1))
    rows = np.arange(n)
    op = o[rows, j]
    op = np.where(np.isfinite(op) & (op > 0), op, np.nan)
    px = np.full(n, np.nan)
    px = np.where(kind == 1, np.fmin(op, stop), px)  # gap below the stop: out at the open
    px = np.where(kind == 2, np.fmax(op, target), px)  # gap above the target: out at the open
    return px, kind, j


def position_frame(assets: dict, dates: pd.DatetimeIndex, cls: str = "equity",
                   hold: int = R.HOLD) -> pd.DataFrame:
    """One row per (rebalance date, stock): the plain 20-session return and the
    return under every stop variant, with how each position ended."""
    rows = []
    for t, a in assets.items():
        if a.cls != cls or t.startswith("^"):
            continue
        pos = a.px.index.get_indexer(dates)
        keep = (pos >= 0) & (pos + hold + 1 < a.n)
        i = pos[keep]
        if len(i) == 0:
            continue
        c = a.px["Close"].to_numpy(np.float64)
        o = a.px["Open"].to_numpy(np.float64)
        h = a.px["High"].to_numpy(np.float64)
        low = a.px["Low"].to_numpy(np.float64)
        entry = c[i + 1]
        last = c[i + 1 + hold]
        # sessions after entry up to the exit day: i+2 .. i+1+hold
        W = lambda x: sliding_window_view(x, hold)[i + 2]  # noqa: E731
        o_w, h_w, l_w = W(o), W(h), W(low)
        sig = a.sigma[i]
        d = pd.DataFrame({"ticker": t, "date": dates[keep], "ret": last / entry - 1.0})
        for kind, k in VARIANTS:
            dist = k * sig * np.sqrt(hold)
            ok = np.isfinite(dist) & (dist > 0)
            px, how, _ = exits(o_w, h_w, l_w, entry, np.where(ok, dist, np.inf),
                               PLAN_RR if kind == "plan" else None)
            how = np.where(ok, how, 0)
            name = variant_name(kind, k)
            d[f"ret_{name}"] = np.where(how > 0, px / entry - 1.0, d["ret"].to_numpy())
            d[f"how_{name}"] = how
        rows.append(d)
    return pd.concat(rows, ignore_index=True)


def portfolio(p: pd.DataFrame, mask: pd.Series, ret_col: str = "ret", how_col: str | None = None) -> pd.DataFrame:
    """Per-period net return of an equal-weight portfolio whose positions can
    leave early. A position that left is cash at the next rebalance, so buying
    it again counts as turnover; leaving pays the one-way cost."""
    prev_held: dict[str, float] = {}
    out = []
    for k in np.sort(p.period.unique()):
        g = p[p.period == k]
        sel = g[mask.loc[g.index]]
        if sel.empty:
            sel = g
        w = 1.0 / len(sel)
        names = set(sel.ticker) | set(prev_held)
        turnover = sum(abs((w if t in set(sel.ticker) else 0.0) - prev_held.get(t, 0.0)) for t in names)
        left = (sel[how_col].to_numpy() > 0) if how_col else np.zeros(len(sel), bool)
        gross = float(sel[ret_col].mean())
        net = gross - turnover * R.COST_ONE_WAY - left.mean() * R.COST_ONE_WAY
        prev_held = {t: w for t, gone in zip(sel.ticker, left) if not gone}
        out.append({"period": k, "date": g.date.iloc[0], "n": len(sel), "gross": gross, "net": net,
                    "turnover": turnover, "ibov": float(g.ibov_ret.iloc[0]),
                    "adv_med": float(sel.adv.median()), "left": float(left.mean())})
    return pd.DataFrame(out)


def strategies(p: pd.DataFrame) -> dict[str, tuple[pd.Series, str, str | None]]:
    """name -> (selection, return column, exit column)."""
    top = M.masks(p)["top_12m"]
    allm = pd.Series(True, index=p.index)
    out = {"universo": (allm, "ret", None), "top_12m": (top, "ret", None)}
    for kind, k in VARIANTS:
        n = variant_name(kind, k)
        out[n] = (top, f"ret_{n}", f"how_{n}")
    out["universo_stop10"] = (allm, "ret_stop10", "how_stop10")
    return out


def study(assets: dict, index: pd.Series, cls: str = "equity") -> tuple[pd.DataFrame, pd.DataFrame]:
    """Per-grid summaries of every variant against the universe and against
    the plain top third, plus position-level statistics per grid."""
    prep = M.make_prep(M.momentum_frame(assets, cls))
    rows, pos_rows = [], []
    for off in range(R.HOLD):
        dates = R.rebalance_dates(index, offset=off)
        p = prep(R.panel(assets, cls, index, dates))
        pf = position_frame(assets, dates, cls)
        p = p.merge(pf.drop(columns="ret"), on=["ticker", "date"], how="left")
        strat = strategies(p)
        long = pd.concat([portfolio(p, m, rc, hc).assign(strategy=name) for name, (m, rc, hc) in strat.items()],
                         ignore_index=True)
        base_top = long[long.strategy == "top_12m"].set_index("period").net
        for lab, s, e in R.PERIODS + (FULL,):
            summ = R.summarize(long, s, e).set_index("strategy")
            d = long if s is None else long[long.date >= s]
            d = d if e is None else d[d.date < e]
            for name, g in d.groupby("strategy", sort=False):
                g = g.set_index("period")
                diff = (g.net - base_top.reindex(g.index)).to_numpy()
                r = summ.loc[name]
                rows.append({"offset": off, "period": lab, "strategy": name,
                             "vs": r.vs_universo, "t": r.vs_universo_t,
                             "vs_top": float(diff.mean() * R.PERIODS_PER_YEAR), "t_top": R._t(diff),
                             "cagr": r.cagr, "vol": r.vol, "max_dd": r.max_dd,
                             "worst": float(g.net.min()), "left": float(g.left.mean()),
                             "turnover": r.turnover})
        # position-level: what the stop does to each holding of the top third
        top = p[strat["top_12m"][0]]
        for name in [variant_name(kind, k) for kind, k in VARIANTS]:
            how = top[f"how_{name}"].to_numpy()
            stopped = how == 1
            pos_rows.append({
                "offset": off, "strategy": name, "positions": int(len(top)),
                "stopped": float(stopped.mean()), "target": float((how == 2).mean()),
                "stopped_ret": float(top.loc[stopped, f"ret_{name}"].mean()) if stopped.any() else np.nan,
                "stopped_would_be": float(top.loc[stopped, "ret"].mean()) if stopped.any() else np.nan,
                "recovered": float((top.loc[stopped, "ret"] > top.loc[stopped, f"ret_{name}"]).mean()) if stopped.any() else np.nan,
                "p05": float(top[f"ret_{name}"].quantile(0.05)), "p05_plain": float(top.ret.quantile(0.05)),
                "worst_pos": float(top[f"ret_{name}"].min()), "worst_pos_plain": float(top.ret.min()),
                "mean_pos": float(top[f"ret_{name}"].mean()), "mean_pos_plain": float(top.ret.mean()),
            })
    return pd.DataFrame(rows), pd.DataFrame(pos_rows)


SHOWN = ("top_12m", "stop05", "stop10", "stop15", "plan10", "universo_stop10")


def table(grid: pd.DataFrame) -> pd.DataFrame:
    """Medians (and range) across the 20 grids, per period and variant."""
    g = grid[grid.strategy.isin(SHOWN)].groupby(["period", "strategy"], sort=False)
    out = g.agg(vs_med=("vs", "median"), vs_min=("vs", "min"), vs_max=("vs", "max"), t_med=("t", "median"),
                vs_top_med=("vs_top", "median"), vs_top_min=("vs_top", "min"), vs_top_max=("vs_top", "max"),
                top_pos_share=("vs_top", lambda x: float((x > 0).mean())), t_top_med=("t_top", "median"),
                cagr=("cagr", "median"), vol=("vol", "median"), max_dd=("max_dd", "median"),
                worst=("worst", "median"), left=("left", "median"), turnover=("turnover", "median"),
                grids=("vs", "size")).reset_index()
    out["label"] = out.strategy.map(lambda s: LABELS.get(s, s))
    out["order"] = out.strategy.map({s: k for k, s in enumerate(SHOWN)})
    return out.sort_values(["order", "period"]).drop(columns="order").reset_index(drop=True)


def position_table(pos: pd.DataFrame) -> pd.DataFrame:
    return pos.groupby("strategy", sort=False).median(numeric_only=True).drop(columns="offset").reset_index()
