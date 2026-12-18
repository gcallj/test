"""Does 3-to-12-month momentum pick better stocks than the whole universe?

Rules fixed before looking at the results, as in the academic literature
(Jegadeesh & Titman, 1993): momentum is the return over the last 3, 6 or 12
months, skipping the most recent month, which tends to reverse. Each
rebalance holds the top third of the eligible stocks by that measure, equal
weight. The bottom third and "12-month momentum above zero" are reported too,
so a result in one direction can be checked against the other.

Same yardstick as stage_rule_test: 20-session holds entered the session after
the signal, 0.55% round trip on turnover, all 20 possible rebalance grids,
judged against the equal-weight portfolio of the same eligible stocks.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from analysis.prob_engine import stage_rule_test as R

SKIP = 21
LOOKBACKS = {"3m": 63, "6m": 126, "12m": 252}
SHOWN = ("ga_comprar", "top_3m", "top_6m", "top_12m", "bot_12m", "abs_12m")
LABELS = {
    "top_3m": "Terço com maior momento de 3 meses",
    "top_6m": "Terço com maior momento de 6 meses",
    "top_12m": "Terço com maior momento de 12 meses",
    "bot_12m": "Terço com menor momento de 12 meses",
    "abs_12m": "Momento de 12 meses acima de zero",
}


def momentum_frame(assets: dict, cls: str = "equity") -> pd.DataFrame:
    """Momentum at every bar of every asset: close SKIP sessions ago over the
    close L sessions ago, minus one. Uses only prices up to the signal day."""
    rows = []
    for t, a in assets.items():
        if a.cls != cls or t.startswith("^"):
            continue
        c = a.px["Close"]
        d = pd.DataFrame({"ticker": t, "date": a.px.index})
        for k, L in LOOKBACKS.items():
            d[f"mom_{k}"] = (c.shift(SKIP) / c.shift(L) - 1.0).to_numpy()
        rows.append(d)
    return pd.concat(rows, ignore_index=True)


def make_prep(mom: pd.DataFrame):
    cols = [f"mom_{k}" for k in LOOKBACKS]

    def prep(p: pd.DataFrame) -> pd.DataFrame:
        q = p.merge(mom, on=["ticker", "date"], how="left")
        q = q[np.isfinite(q[cols]).all(axis=1)]
        return q.reset_index(drop=True)

    return prep


def masks(p: pd.DataFrame) -> dict[str, pd.Series]:
    out = {}
    for k in LOOKBACKS:
        rank = p.groupby("period")[f"mom_{k}"].rank(pct=True)
        out[f"top_{k}"] = rank > 2 / 3
        if k == "12m":
            out["bot_12m"] = rank <= 1 / 3
            out["mid_12m"] = (rank > 1 / 3) & (rank <= 2 / 3)
    out["abs_12m"] = p["mom_12m"] > 0
    return out


FULL = ("2011–2026", None, None)


def study(assets: dict, ibov: pd.Series, cls: str = "equity") -> tuple[pd.DataFrame, pd.DataFrame]:
    """Per-grid summaries of every rule (as stage_rule_test.offset_study), and
    per-grid full-sample figures for the 12-month legs and their spread, plus
    each 12-month third's excess return year by year."""
    prep = make_prep(momentum_frame(assets, cls))
    rows, extra = [], []
    for off in range(R.HOLD):
        p = prep(R.panel(assets, cls, ibov, R.rebalance_dates(ibov, offset=off)))
        long, _ = R.portfolios(p, masks(p), adaptive=False)
        for lab, s, e in R.PERIODS + (FULL,):
            for _, r in R.summarize(long, s, e).iterrows():
                rows.append({"offset": off, "period": lab, "strategy": r.strategy,
                             "vs": r.vs_universo, "t": r.vs_universo_t, "n_med": r.n_med,
                             "empty_share": r.empty_share, "turnover": r.turnover,
                             "alpha": r.alpha_ibov, "beta": r.beta_ibov, "max_dd": r.max_dd})
        w = long.pivot(index="period", columns="strategy", values="net")
        spread = (w.top_12m - w.bot_12m).to_numpy()
        extra.append({"offset": off, "metric": "spread_12m", "value": spread.mean() * R.PERIODS_PER_YEAR,
                      "t": R._t(spread)})
        dates = long[long.strategy == "universo"].set_index("period").date
        for key, leg in (("year", "top_12m"), ("ymid", "mid_12m"), ("ybot", "bot_12m")):
            for y, v in (w[leg] - w.universo).groupby(dates.dt.year):
                extra.append({"offset": off, "metric": f"{key}_{y}", "value": float(v.sum()), "t": np.nan})
    return pd.DataFrame(rows), pd.DataFrame(extra)


def table(grid: pd.DataFrame) -> pd.DataFrame:
    return R.offset_table(grid, shown=SHOWN, labels=LABELS)


def summary(grid: pd.DataFrame, extra: pd.DataFrame) -> list[dict]:
    """Medians across grids of the figures the dashboard quotes."""
    full = grid[grid.period == FULL[0]].groupby("strategy")[["vs", "t"]].median()
    sp = extra[extra.metric == "spread_12m"][["value", "t"]].median()
    years = extra[extra.metric.str.startswith("year_")].groupby("metric").value.median()
    worst = years.idxmin()
    bot_years = extra[extra.metric.str.startswith("ybot_")].groupby("metric").value.median()
    return [
        {"metric": "top_12m_full", "value": float(full.loc["top_12m", "vs"]), "t": float(full.loc["top_12m", "t"])},
        {"metric": "bot_12m_full", "value": float(full.loc["bot_12m", "vs"]), "t": float(full.loc["bot_12m", "t"])},
        {"metric": "mid_12m_full", "value": float(full.loc["mid_12m", "vs"]), "t": float(full.loc["mid_12m", "t"])},
        {"metric": "top_3m_full", "value": float(full.loc["top_3m", "vs"]), "t": float(full.loc["top_3m", "t"])},
        {"metric": "spread_12m_full", "value": float(sp["value"]), "t": float(sp["t"])},
        {"metric": "years_positive", "value": float((years > 0).sum()), "t": None},
        {"metric": "years_total", "value": float(len(years)), "t": None},
        {"metric": "worst_year", "value": float(worst.split("_")[1]), "t": None},
        {"metric": "worst_year_excess", "value": float(years.min()), "t": None},
        {"metric": "years_bottom_negative", "value": float((bot_years < 0).sum()), "t": None},
    ]


def years_table(extra: pd.DataFrame) -> pd.DataFrame:
    """Excess return over the equal-weight universe of each 12-month third,
    year by year, median across the 20 grids."""
    e = extra[extra.metric.str.match(r"^(year|ymid|ybot)_\d{4}$")].copy()
    e["leg"] = e.metric.str.split("_").str[0].map({"year": "superior", "ymid": "meio", "ybot": "inferior"})
    e["year"] = e.metric.str.split("_").str[1].astype(int)
    return e.groupby(["year", "leg"]).value.median().unstack("leg").reset_index()
