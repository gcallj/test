"""Out-of-sample test of the inverted stage rule.

The pooled stage test found that "Stage 2 - atrasado" (the GA says AGUARDAR)
beat the average and "Stage 2 - ideal" (the GA says COMPRAR) lagged it. That
was seen on the whole 2011-2026 sample, so it is not evidence yet. This module
checks it two ways that do not use the future:

1. Time split: the rule is read off 2011-2018 only and judged on 2019 onwards.
2. Walk-forward: every rebalance, the stage to hold is picked again from
   returns already realised at that date, with no knowledge of which stage
   won over the full sample.

Portfolios are equal-weight, rebalanced every HOLD sessions on the IBOV
calendar, entered at the close of the session after the signal, net of a
one-way cost on turnover. When a rule selects nothing the portfolio holds the
whole universe, so empty months neither help nor hurt it.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from analysis.prob_engine.features import STAGE_LABELS

HOLD = 20
COST_ONE_WAY = 0.00275  # 0.55% round trip
START = "2011-01-01"
SPLIT = "2019-01-01"
PERIODS_PER_YEAR = 252 / HOLD
MIN_TRAIN_PERIODS = 24
MIN_STAGE_OBS = 30

CODE = {label: k for k, label in enumerate(STAGE_LABELS)}
IDEAL = CODE["Stage 2 Alta - ideal"]
MOMENTUM = CODE["Stage 2 Alta - momentum"]
ATRASADO = CODE["Stage 2 Alta - atrasado"]
STAGE4 = CODE["Stage 4 Queda"]
S2_CORE = (IDEAL, MOMENTUM, ATRASADO)

STRATEGIES = {
    "universo": "Todas as ações (referência)",
    "ga_comprar": "Regra do GA: COMPRAR (ideal + momentum)",
    "so_atrasado": "Invertida: só “atrasado”",
    "sem_ideal": "Invertida: tudo menos “ideal”",
    "sem_s4": "Tudo menos Stage 4 (EVITAR)",
    "adaptativa": "Walk-forward: melhor estágio até a data",
}


def rebalance_dates(ibov: pd.Series, start: str = START, hold: int = HOLD, offset: int = 0) -> pd.DatetimeIndex:
    """Every `hold` IBOV sessions from `start`; `offset` shifts the grid so the
    result can be checked against the day of the month the portfolio turns."""
    idx = ibov.index[ibov.index >= start][offset:]
    # entry at the next session, exit `hold` sessions later: need hold + 1 bars after
    last = len(idx) - hold - 2
    return idx[: last + 1 : hold]


def panel(assets: dict, cls: str, ibov: pd.Series, dates: pd.DatetimeIndex, hold: int = HOLD) -> pd.DataFrame:
    """One row per (rebalance date, asset): stage at the signal close and the
    return from the next close to `hold` sessions after it."""
    rows = []
    for t, a in assets.items():
        if a.cls != cls or t.startswith("^"):
            continue
        pos = a.px.index.get_indexer(dates)
        keep = (pos >= 0) & (pos + hold + 1 < a.n)
        i = pos[keep]
        if len(i) == 0:
            continue
        stage = a.feats["stage"].to_numpy()[i]
        # log(c[i+1+hold] / c[i+1]) from the forward-return matrix (column k is k+1 bars ahead)
        r = a.ret[i, hold] - a.ret[i, 0]
        c = a.px["Close"].to_numpy()
        v = a.px["Volume"].to_numpy()
        adv = pd.Series(c * v).rolling(20, min_periods=10).mean().to_numpy()[i]
        rows.append(pd.DataFrame({
            "date": dates[keep],
            "period": np.where(keep)[0],
            "ticker": t,
            "stage": stage,
            "dist_ma50": a.feats["dist_ma50"].to_numpy()[i],
            "ret": np.expm1(r),
            "adv": adv,
        }))
    df = pd.concat(rows, ignore_index=True)
    df = df[(df.stage > 0) & np.isfinite(df.ret)]
    b = ibov.reindex(dates).to_numpy()
    j = ibov.index.get_indexer(dates)
    ib = ibov.to_numpy()
    ibov_ret = ib[j + 1 + hold] / ib[j + 1] - 1
    df["ibov_ret"] = ibov_ret[df.period.to_numpy()]
    assert np.isfinite(b).all()
    return df.reset_index(drop=True)


def _rule_masks(p: pd.DataFrame) -> dict[str, pd.Series]:
    return {
        "universo": pd.Series(True, index=p.index),
        "ga_comprar": p.stage.isin([IDEAL, MOMENTUM]),
        "so_atrasado": p.stage == ATRASADO,
        "sem_ideal": p.stage != IDEAL,
        "sem_s4": p.stage != STAGE4,
    }


def adaptive_choice(p: pd.DataFrame, k: int) -> int | None:
    """Stage to hold at rebalance k, from periods whose returns were known at
    the signal close of period k. A period m return runs to m*HOLD + HOLD + 1
    sessions, i.e. one session past the next rebalance, so only m <= k - 2 is
    resolved."""
    past = p[p.period <= k - 2]
    if past.period.nunique() < MIN_TRAIN_PERIODS:
        return None
    rel = past.ret - past.groupby("period").ret.transform("mean")
    by = rel.groupby(past.stage).agg(["mean", "size"])
    by = by[by["size"] >= MIN_STAGE_OBS]
    if by.empty:
        return None
    return int(by["mean"].idxmax())


def portfolios(p: pd.DataFrame, extra: dict[str, pd.Series] | None = None,
               adaptive: bool = True) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Per-period net returns of every strategy, and what the adaptive rule held."""
    masks = _rule_masks(p)
    masks.update(extra or {})
    periods = np.sort(p.period.unique())
    picks = []
    if adaptive:
        adapt = pd.Series(False, index=p.index)
        for k in periods:
            s = adaptive_choice(p, k)
            picks.append({"period": k, "stage": None if s is None else STAGE_LABELS[s]})
            if s is not None:
                adapt |= (p.period == k) & (p.stage == s)
        masks["adaptativa"] = adapt

    out = {}
    for name, m in masks.items():
        prev_w: dict[str, float] = {}
        rows = []
        for k in periods:
            g = p[p.period == k]
            sel = g[m.loc[g.index]]
            empty = sel.empty
            if empty:
                sel = g
            w = {t: 1 / len(sel) for t in sel.ticker}
            names = set(w) | set(prev_w)
            turnover = sum(abs(w.get(t, 0) - prev_w.get(t, 0)) for t in names)
            prev_w = w
            gross = float(sel.ret.mean())
            rows.append({"period": k, "date": g.date.iloc[0], "n": 0 if empty else len(sel),
                         "gross": gross, "net": gross - turnover * COST_ONE_WAY,
                         "turnover": turnover, "ibov": float(g.ibov_ret.iloc[0]),
                         "adv_med": float(sel.adv.median())})
        out[name] = pd.DataFrame(rows)
    long = pd.concat([d.assign(strategy=k) for k, d in out.items()], ignore_index=True)
    return long, pd.DataFrame(picks)


def _t(x: np.ndarray) -> float:
    x = x[np.isfinite(x)]
    if len(x) < 3 or x.std(ddof=1) == 0:
        return np.nan
    return float(x.mean() / (x.std(ddof=1) / np.sqrt(len(x))))


def _max_dd(r: np.ndarray) -> float:
    curve = np.cumprod(1 + r)
    return float((curve / np.maximum.accumulate(curve) - 1).min())


def summarize(long: pd.DataFrame, start: str | None = None, end: str | None = None) -> pd.DataFrame:
    d = long
    if start:
        d = d[d.date >= start]
    if end:
        d = d[d.date < end]
    base = d[d.strategy == "universo"].set_index("period").net
    rows = []
    for name, g in d.groupby("strategy", sort=False):
        g = g.set_index("period")
        r = g.net.to_numpy()
        diff = (g.net - base.reindex(g.index)).to_numpy()
        x = g.ibov.to_numpy()
        beta = float(np.cov(r, x, ddof=1)[0, 1] / np.var(x, ddof=1))
        resid = r - beta * x
        years = len(r) / PERIODS_PER_YEAR
        rows.append({
            "strategy": name,
            "label": STRATEGIES.get(name, name),
            "periods": int(len(r)),
            "cagr": float(np.prod(1 + r) ** (1 / years) - 1),
            "vol": float(r.std(ddof=1) * np.sqrt(PERIODS_PER_YEAR)),
            "max_dd": _max_dd(r),
            "vs_universo": float(diff.mean() * PERIODS_PER_YEAR),
            "vs_universo_t": _t(diff),
            "beat_universo": float((diff > 0).mean()),
            "beta_ibov": beta,
            "alpha_ibov": float(resid.mean() * PERIODS_PER_YEAR),
            "alpha_ibov_t": _t(resid),
            "n_med": float(g.n.median()),
            "empty_share": float((g.n == 0).mean()),
            "turnover": float(g.turnover.mean()),
            "adv_med": float(g.adv_med.median()),
        })
    return pd.DataFrame(rows)


def by_year(long: pd.DataFrame, names: tuple[str, ...]) -> pd.DataFrame:
    base = long[long.strategy == "universo"].set_index("period")
    rows = []
    for name in names:
        g = long[long.strategy == name].set_index("period")
        diff = g.net - base.net.reindex(g.index)
        yr = g.date.dt.year
        for y, dd in diff.groupby(yr):
            rows.append({"strategy": name, "year": int(y), "vs_universo": float(dd.sum()),
                         "periods": int(len(dd))})
    return pd.DataFrame(rows)


def threshold_masks(p: pd.DataFrame, cuts=(0.10, 0.15, 0.20, 0.25)) -> dict[str, pd.Series]:
    """'atrasado' redefined at other distances above the MA50, to see whether
    the result hangs on the 15% cut-off."""
    core = p.stage.isin(S2_CORE)
    return {f"atrasado_{int(c * 100)}": core & (p.dist_ma50 > c) for c in cuts}


PERIODS = (("2011–2018", None, SPLIT), ("2019–2026", SPLIT, None))
SHOWN = ("ga_comprar", "so_atrasado", "sem_ideal", "sem_s4",
         "atrasado_10", "atrasado_20", "atrasado_25")
THRESHOLD_LABELS = {f"atrasado_{c}": f"“Atrasado” com corte em {c}% acima da MM50" for c in (10, 20, 25)}


def offset_study(assets: dict, ibov: pd.Series, cls: str = "equity", masks_fn=threshold_masks,
                 prep_fn=None, adaptive: bool = True) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Run every fixed rule on all HOLD possible rebalance grids. One grid can
    be lucky; the spread across grids shows how much of a result is the day
    the portfolio happens to turn. `prep_fn(p)` can add columns or narrow the
    universe before `masks_fn(p)` builds the extra rules. Returns the per-grid
    rows and, from grid 0, what the walk-forward rule picked."""
    rows, picks = [], None
    for off in range(HOLD):
        dates = rebalance_dates(ibov, offset=off)
        p = panel(assets, cls, ibov, dates)
        if prep_fn is not None:
            p = prep_fn(p)
        long, pk = portfolios(p, masks_fn(p), adaptive=adaptive and off == 0)
        if off == 0:
            picks = pk
        for lab, s, e in PERIODS:
            for _, r in summarize(long, s, e).iterrows():
                rows.append({"offset": off, "period": lab, "strategy": r.strategy,
                             "vs": r.vs_universo, "t": r.vs_universo_t, "n_med": r.n_med,
                             "empty_share": r.empty_share, "turnover": r.turnover,
                             "alpha": r.alpha_ibov, "beta": r.beta_ibov, "max_dd": r.max_dd})
    return pd.DataFrame(rows), picks


def offset_table(df: pd.DataFrame, shown=SHOWN, labels: dict | None = None) -> pd.DataFrame:
    labels = {**STRATEGIES, **THRESHOLD_LABELS, **(labels or {})}
    g = df[df.strategy.isin(shown)].groupby(["period", "strategy"], sort=False)
    out = g.agg(vs_med=("vs", "median"), vs_min=("vs", "min"), vs_max=("vs", "max"),
                pos_share=("vs", lambda x: float((x > 0).mean())), t_med=("t", "median"),
                n_med=("n_med", "median"), empty_share=("empty_share", "median"),
                turnover=("turnover", "median"), beta=("beta", "median"),
                max_dd=("max_dd", "median"), grids=("vs", "size")).reset_index()
    out["label"] = out.strategy.map(lambda s: labels.get(s, s))
    out["order"] = out.strategy.map({s: k for k, s in enumerate(shown)})
    return out.sort_values(["order", "period"]).drop(columns="order").reset_index(drop=True)
