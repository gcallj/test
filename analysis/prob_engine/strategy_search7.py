"""Seventh pre-registered batch (test 17): the user's buying score, more ways
to pick a few stocks, and whether the target and the stop are well set, on
the B3 and in Sweden.

Written and committed before the first run, like strategy_search.py to
strategy_search6.py (tests 10 to 16). Every rule and every plan is reported,
pass or fail.

Why. After test 16 the user asked the dashboard's ranking to put first "the
best ticker to buy, with the highest predicted return, the highest success
rate and the lowest risk"; the dashboard does it with a buying score nobody
tested. Then the user asked to test it, to "investigate more methods and
check whether there is a better strategy", and to "check whether the target
and the stop are well defined".

What is known already (test 16, these years, these stocks). Ranking by the
engine's chance of the target alone did not pick better stocks (rank IC
-0.006 on the B3, +0.005 in Sweden), nor did the plan's expected return
alone; the chance together with the market's score passed (B3 top 3 +16.9%
a year, t 2.32; Sweden top 5 +8.4%, t 2.04); the 200-session average and
the stage did not help. The trade (stop 1 x sigma x sqrt(20) below the
entry, target twice that, 20 sessions) hit the target in about 7% of the
trades and the stop in about 27%, made 0.06 (B3) and 0.22 (Sweden) points
less per trade than holding, and the engine's chance of the target ran
above the frequency seen on the B3 (11% predicted, 7% seen).

Part 1. Picking a few stocks
  Everything as in test 16 (strategy_search6): signals every 20 sessions
  from 2016 in 20 grids, entry at the next close, the current trade, the
  yardstick (that trade on every eligible stock at equal weights), Jensen's
  alpha over cash, the eligible stocks and the engine's chances. Test 16's
  panel (output/strategy_search6/panel.pkl) is used as it is when its last
  signal date is the data's; otherwise it is computed again.
  New scores, at the signal close, from data up to it (higher first):
    nota    the dashboard's buying score: the mean of the percentile ranks
            of ev, palvo and minus sigma (the shorter stop) among the stocks
            that pass the filter
    notam   the same with the market's score (metodo) as a fourth part
    evr     ev over sigma (the expected return per unit of the stop)
    risco   minus sigma (the shortest stop first)
    mom12   the close over the close 252 sessions back, minus one (12-month
            momentum with the last month: the B3's strongest in test 14)
    beta    minus the beta of 252 daily log returns (at least 240) on the
            equal-weight index of the list
    outro   the other market's score: minus the correlation with the
            equal-weight index on the B3, 12-1 momentum in Sweden
  New rules, 34 per market (1/n of the money each, the rest in cash):
    nota_<f>_<n>     f in todas, mm200, estagio; n in 3, 5               6
    <s>_<f>_<n>      s in notam, evr, risco, mom12, beta, outro;
                     f in todas, mm200; n in 3, 5                       24
    combo_todas_<n>_ind, nota_mm200_<n>_ind   the same rule, bought only
                     when the market's index (Ibovespa, OMXS30) closed at
                     or above its 200-session average; else all in cash  4
  A stock without the rule's score on the day is not a candidate for it (it
  stays in the yardstick).
  Pass mark, per market, on the family of 60 (test 16's 26 and these 34):
  Romano and Wolf's stepdown at 5% (one side) on test 16's stationary
  bootstrap (mean block 6, 20,000 draws, seed 20261219), and alpha above
  zero in 2016–2020 and in 2021–2026. Promissor: Benjamini and Hochberg at
  10% and both halves. Test 16's rules are judged again in the bigger
  family, so its approved rules can lose the approval.

Part 2. The target and the stop
  The same signals and stocks, with other exits; entry at the next close,
  exit at the first touch of the target or the stop (daily high and low;
  the stop when both touch on one day), else at the close 20 sessions after
  the entry; 0.55% a round trip. 16 plans against the current one (k1_rr2):
    k<K>_rr<RR>    stop K x sigma x sqrt(20) below the entry, target RR
                   times the stop above it; K in 0.5, 1, 1.5, 2 and RR in
                   1, 2, 3, the current one left out                    11
    k1_sem_alvo, k2_sem_alvo    the stop alone                           2
    fixo_5_10, fixo_8_20        fixed: stop -5% and target +10%; stop -8%
                                and target +20%                          2
    segurar                     neither: hold the 20 sessions            1
  Measure: Jensen's alpha of (the plan on every eligible stock - cash) on
  (the current plan on every eligible stock - cash), annualized, the median
  of the 20 grids, with its t. Pass mark, per market, on the family of 16:
  Romano and Wolf at 5% (one side; the same bootstrap) and alpha above zero
  in both halves. Read: the target and the stop are well set if no plan
  passes; a plan that passes did better on the average stock.

Reported, never a pass mark
  * Every rule against test 16's approved rule of its market (B3
    combo_todas_3, Sweden combo_todas_5): the alpha of the difference on the
    yardstick, with its t; as in test 15, "better than the approved" is said
    only of an approved rule with that t at 1.5 or more. Costs doubled. The
    shares of trades at the target and at the stop. The probability of
    backtest overfitting of the 60.
  * For each plan: the shares of trades that hit the target, the stop and
    neither, the mean trade return after costs and its difference to
    holding, over every eligible stock and signal; the same for the picks of
    combo_todas and nota_mm200 (3 and 5), with their alpha on the yardstick
    and the alpha of the difference to the same picks with the current plan.
  * The shares a driftless random walk with the forecast sigma would give
    for each sigma plan (100,000 simulated paths of 20 days in 16 steps a
    day), so a stop hit by noise alone shows.
  * The engine's chances for each plan but segurar, on the signals of grid
    0: the mean predicted chance of the target and of the stop against the
    shares seen, calibration by tenths, and the rank IC of the chance and of
    the expected return with the trade's return.

The dashboard, fixed now
  * Order (the user's choice, before the run): the approved rule of part 1
    with the highest T, its score, filter and, for an _ind rule, the index
    condition; with none approved, the buying score among the stocks above
    their 200-session average, as now.
  * Plan: the approved plan with the highest T, the engine's chances
    computed for it; with none approved, the current one.

Seen before. Everything is in the years and among the stocks of tests 12 to
16; the buying score was written after test 16 (its parts had failed); the
new scores were chosen knowing which families passed before (momentum on
the B3, low risk in Sweden); the plans' grid is centred on the current one.
A pass is in sample, among companies listed today; with 3 or 5 stocks a
period the results are noisy, and the bootstrap counts that.

Data, counted before any return of this batch was computed: test 16's
panels, B3 183,732 rows (2,701 signal dates, 76 stocks) and Sweden 271,168
rows (2,731 dates, 106 stocks), signals from 2016-01-04 to 2026-11-17. The
code was run end to end on two made-up markets of 30 stocks of random prices
before this file was committed (plumbing only): it reproduced test 16's trades
there, no rule passed, and in one market the plans with wider stops did, as
random prices with an upward drift reward; the random walk's shares matched
the made-up prices' (stop 30.2% against 30.1% for the current plan).
"""

from __future__ import annotations

import argparse
import json
import math
import os
from multiprocessing import get_context
from pathlib import Path

import numpy as np
import pandas as pd

from analysis.prob_engine import rates
from analysis.prob_engine import stage_rule_test as R
from analysis.prob_engine import strategy_search as S
from analysis.prob_engine import strategy_search4 as S4
from analysis.prob_engine import strategy_search6 as S6
from analysis.prob_engine.engine import find_neighbours, resolved_masks
from analysis.prob_engine.features import first_hit_outcome

HOME = S6.HOME
START = S6.START
Z = S6.Z
COST = S6.COST
TOPS = S6.TOPS
SEED = S6.SEED
SPLIT, FULL = S6.SPLIT, S6.FULL
REF = {"B3": "combo_todas_3", "Suécia": "combo_todas_5"}
BETTER_T = 1.5
NEW_SCORES = ("notam", "evr", "risco", "mom12", "beta", "outro")
NEW_RULES = (tuple(f"nota_{f}_{n}" for f in S6.FILTERS for n in TOPS)
             + tuple(f"{s}_{f}_{n}" for s in NEW_SCORES for f in ("todas", "mm200") for n in TOPS)
             + tuple(f"{r}_{n}_ind" for r in ("combo_todas", "nota_mm200") for n in TOPS))
RULES = S6.RULES + NEW_RULES
HEAD = tuple(f"{r}_{n}" for r in ("combo_todas", "nota_mm200") for n in TOPS)
EXTRA = ("mom12", "beta", "outro")

BASE = "k1_rr2"
PLANS = {**{f"k{k:g}_rr{rr:g}": ("sigma", k, rr) for k in (0.5, 1.0, 1.5, 2.0) for rr in (1.0, 2.0, 3.0)},
         "k1_sem_alvo": ("sigma", 1.0, None), "k2_sem_alvo": ("sigma", 2.0, None),
         "fixo_5_10": ("fixo", 0.05, 0.10), "fixo_8_20": ("fixo", 0.08, 0.20),
         "segurar": ("segurar", None, None)}
ALT = tuple(p for p in PLANS if p != BASE)
RW_PATHS, RW_STEPS, RW_CHUNK = 100_000, 16, 20_000

SCORE_LABEL = {**S6.SCORE_LABEL, "nota": "nota de compra (retorno esperado, chance e stop curto)",
               "notam": "nota de compra + nota do método", "evr": "retorno esperado por unidade de stop",
               "risco": "menor risco (stop mais curto)", "mom12": "momento de 12 meses", "beta": "menor beta",
               "outro": "método do outro mercado"}


def label(rule: str) -> str:
    if rule in S6.RULES:
        return S6.label(rule)
    s, f, n = rule.split("_")[:3]
    txt = f"{n} primeiras por {SCORE_LABEL[s]}, {S6.FILTER_LABEL[f]}"
    return txt + ", só com o índice acima da média de 200" if rule.endswith("_ind") else txt


def plan_label(p: str) -> str:
    kind, a, b = PLANS[p]
    if kind == "segurar":
        return "Segurar 20 pregões, sem alvo nem stop"
    if kind == "fixo":
        return f"Stop −{a:.0%}, alvo +{b:.0%}"
    k = f"{a:g}".replace(".", ",") + (" desvio" if a < 2 else " desvios")
    if b is None:
        return f"Só stop, de {k}"
    return f"Stop de {k}, alvo {b:g}× o stop" + (" (o atual)" if p == BASE else "")


# ---------------------------------------------------------------- plans

def plan_levels(p: str, sigma) -> tuple[np.ndarray, np.ndarray]:
    """(target, stop) in log terms for each sigma; inf where the plan has none."""
    sigma = np.asarray(sigma, float)
    kind, a, b = PLANS[p]
    none = np.full(sigma.shape, np.inf)
    if kind == "segurar":
        return none, none
    if kind == "fixo":
        return np.full(sigma.shape, math.log1p(b)), np.full(sigma.shape, -math.log1p(-a))
    stp = a * sigma * math.sqrt(Z)
    return (b * stp if b is not None else none), stp


def outcomes(df: pd.DataFrame, stocks: dict) -> pd.DataFrame:
    """code_<plan> and ret_<plan> (after costs) of every row's trade; the
    rows of the panel, in its order (a RangeIndex)."""
    cols = {}
    for p in PLANS:
        cols[f"code_{p}"] = np.zeros(len(df), np.int8)
        cols[f"ret_{p}"] = np.full(len(df), np.nan)
    days = df.date.to_numpy().astype("datetime64[D]").astype(np.int64)
    for t, rows in df.groupby("ticker", sort=False).indices.items():
        a = stocks[t]
        i = pd.Index(a.day).get_indexer(days[rows])
        if (i < 0).any():
            raise ValueError(f"{t}: panel dates missing from the prices")
        if not np.allclose(a.sigma[i], df.sigma.to_numpy()[rows], rtol=0, atol=1e-12):
            raise ValueError(f"{t}: the volatility forecast moved since the panel")
        up, dn, rt = a.up[i + 1], a.down[i + 1], a.ret[i + 1]
        for p in PLANS:
            tgt, stp = plan_levels(p, a.sigma[i])
            res, code = first_hit_outcome(up, dn, rt, tgt, stp, Z)
            cols[f"code_{p}"][rows] = code
            cols[f"ret_{p}"][rows] = np.expm1(res) - COST
    return pd.DataFrame(cols, index=df.index)


def random_walk(paths: int = RW_PATHS, steps: int = RW_STEPS, seed: int = SEED) -> pd.DataFrame:
    """The shares of target and stop hits of each sigma plan for a driftless
    random walk of one sigma a day, watched `steps` times a day."""
    rng = np.random.default_rng(seed)
    ups, dns, rts = [], [], []
    for s in range(0, paths, RW_CHUNK):
        m = min(RW_CHUNK, paths - s)
        x = np.cumsum(rng.standard_normal((m, Z * steps), dtype=np.float32) / np.float32(math.sqrt(steps)), axis=1)
        x = x.reshape(m, Z, steps)
        ups.append(np.maximum(np.maximum.accumulate(x.max(axis=2), axis=1), 0.0))
        dns.append(np.minimum(np.minimum.accumulate(x.min(axis=2), axis=1), 0.0))
        rts.append(x[:, :, -1])
    up, dn, rt = (np.vstack(v).astype(float) for v in (ups, dns, rts))
    rows = []
    for p, (kind, _, _) in PLANS.items():
        if kind != "sigma":
            continue
        tgt, stp = plan_levels(p, np.ones(len(up)))
        _, code = first_hit_outcome(up, dn, rt, tgt, stp, Z)
        rows.append({"plan": p, "rw_hit": float((code == 1).mean()), "rw_stop": float((code == -1).mean())})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- scores

def extra_scores(name: str, stocks: dict) -> dict[str, dict[str, np.ndarray]]:
    """mom12, beta and outro of each stock on each of its rows, signed so
    that higher is better."""
    closes = pd.DataFrame({t: a.px["Close"] for t, a in stocks.items()}).sort_index()
    r = np.log(closes).diff()
    keep = closes.notna().sum(axis=1) >= min(20, max(2, closes.shape[1] // 2))
    m = r[keep].mean(axis=1, skipna=True).reindex(closes.index)
    mom12, beta = {}, {}
    for t, a in stocks.items():
        c = a.px["Close"].astype(float)
        mom12[t] = (c / c.shift(252) - 1.0).to_numpy()
        rt = np.log(c).diff()
        mt = m.reindex(rt.index)
        cov = rt.rolling(252, min_periods=240).cov(mt)
        var = mt.where(rt.notna()).rolling(252, min_periods=240).var()
        beta[t] = -(cov / var).to_numpy()
    return {"mom12": mom12, "beta": beta, "outro": S6.method_score("Suécia" if name == "B3" else "B3", stocks)}


def index_up(index: pd.Series) -> pd.Series:
    """The index closed at or above its 200-session average."""
    ma = index.rolling(200, min_periods=200).mean()
    return (index >= ma) & ma.notna()


def attach(df: pd.DataFrame, name: str, stocks: dict, index: pd.Series) -> pd.DataFrame:
    """The panel with the new scores, the index flag and every plan's trade."""
    df = df.reset_index(drop=True).copy()
    sc = extra_scores(name, stocks)
    days = df.date.to_numpy().astype("datetime64[D]").astype(np.int64)
    for k in EXTRA:
        df[k] = np.nan
    for t, rows in df.groupby("ticker", sort=False).indices.items():
        i = pd.Index(stocks[t].day).get_indexer(days[rows])
        for k in EXTRA:
            df.loc[rows, k] = sc[k][t][i]
    df["idx_up"] = index_up(index).reindex(df.date).fillna(False).astype(bool).to_numpy()
    return pd.concat([df, outcomes(df, stocks)], axis=1)


# ---------------------------------------------------------------- rules

def key(h: pd.DataFrame, s: str) -> np.ndarray:
    if s in ("nota", "notam"):
        k = h.ev.rank(pct=True) + h.p_alvo.rank(pct=True) + (-h.sigma).rank(pct=True)
        return (k / 3.0 if s == "nota" else (k + h.score.rank(pct=True)) / 4.0).to_numpy()
    if s == "evr":
        return (h.ev / h.sigma).to_numpy()
    if s == "risco":
        return (-h.sigma).to_numpy()
    return h[s].to_numpy(float)


def picks(g: pd.DataFrame, rule: str) -> tuple[pd.DataFrame, int]:
    """The stocks a rule buys from one date's rows, and its number of slots;
    test 16's rules exactly as test 16 picked them."""
    if rule in S6.RULES:
        return S6.picks(g, rule)
    parts = rule.split("_")
    n = int(parts[2])
    if parts[-1] == "ind":
        if not bool(g.idx_up.iloc[0]):
            return g.iloc[:0], n
        return picks(g, "_".join(parts[:3]))
    s, f = parts[0], parts[1]
    above = g.above.astype(bool)
    h = g if f == "todas" else g[above] if f == "mm200" else g[above & g.stage.isin(S6.BUY_STAGES)]
    if s in EXTRA:
        h = h[np.isfinite(h[s].to_numpy(float))]
    if not len(h):
        return h, n
    order = h.assign(_k=key(h, s)).sort_values(["_k", "ticker"], ascending=[False, True])
    return order.head(n), n


def period_return(h: pd.DataFrame, n: int, cash: float, col: str = "ret") -> float:
    if n == 0:
        return cash
    return float(h[col].sum()) / n + (1.0 - len(h) / n) * cash


def _mask(dates: pd.DatetimeIndex, s, e) -> np.ndarray:
    m = np.ones(len(dates), bool)
    if s:
        m &= dates >= pd.Timestamp(s)
    if e:
        m &= dates < pd.Timestamp(e)
    return m


def evaluate(df: pd.DataFrame, index: pd.Series, cash_index: pd.Series, name: str, progress=None):
    """Per grid and period: each rule's metrics (part 1), each plan's on the
    yardstick (part 2) and on the picks of HEAD; the bootstrap inputs; the
    codes of the trades of grid 0."""
    by_date = {d: g for d, g in df.groupby("date")}
    ppy = R.PERIODS_PER_YEAR
    rows, prows, erows, boot, pboot, codes = [], [], [], [], [], []
    for off in range(R.HOLD):
        dates = R.rebalance_dates(index, start=START, offset=off)
        dates = pd.DatetimeIndex([d for d in dates if d in by_date])
        cash = rates.period_cash(cash_index, index.index, dates, Z)
        yard = {p: np.array([float(by_date[d][f"ret_{p}"].mean()) for d in dates]) for p in PLANS}
        x = yard[BASE]
        per, per2, head = {}, {}, {}
        for rule in RULES:
            rr, rr2, hp = [], [], {p: [] for p in PLANS}
            for d, c in zip(dates, cash):
                h, n = picks(by_date[d], rule)
                r = period_return(h, n, float(c))
                rr.append(r)
                rr2.append(r - (len(h) / n * COST if n else 0.0))
                if rule in HEAD:
                    for p in PLANS:
                        hp[p].append(period_return(h, n, float(c), f"ret_{p}"))
                if off == 0:
                    codes += [{"market": name, "rule": rule, "plan": BASE, "code": int(v)} for v in h.code]
                    if rule in HEAD:
                        codes += [{"market": name, "rule": rule, "plan": p, "code": int(v)}
                                  for p in ALT for v in h[f"code_{p}"]]
            per[rule], per2[rule] = np.array(rr), np.array(rr2)
            if rule in HEAD:
                head[rule] = {p: np.array(v) for p, v in hp.items()}
                if not np.allclose(head[rule][BASE], per[rule], rtol=0, atol=1e-12):
                    raise AssertionError(f"{rule}: the current plan's columns differ from the panel's")
        if off == 0:
            codes += [{"market": name, "rule": "universo", "plan": p, "code": int(v)}
                      for p in PLANS for d in dates for v in by_date[d][f"code_{p}"]]
        for lab, s, e in SPLIT + (FULL,):
            m = _mask(dates, s, e)
            c, xm = cash[m], x[m]
            ref = per[REF[name]][m]
            for rule in ("universo",) + RULES:
                y = xm if rule == "universo" else per[rule][m]
                y2 = xm - COST if rule == "universo" else per2[rule][m]
                a, t, b = S.alpha_t(y - c, xm - c)
                a2, t2, _ = S.alpha_t(y2 - c, xm - COST - c)
                da, dt, _ = (np.nan, np.nan, np.nan) if rule in ("universo", REF[name]) else S.alpha_t(y - ref, xm - c)
                rows.append({"market": name, "offset": off, "period": lab, "rule": rule, "alpha": a * ppy,
                             "alpha_t": t, "beta": b, "alpha_2x": a2 * ppy, "alpha_2x_t": t2, "vs_ref": da * ppy,
                             "vs_ref_t": dt, "mean": float(y.mean()), "yard_mean": float(xm.mean()),
                             "periods": int(m.sum())})
            for p in PLANS:
                a, t, b = S.alpha_t(yard[p][m] - c, xm - c)
                prows.append({"market": name, "offset": off, "period": lab, "plan": p, "alpha": a * ppy,
                              "alpha_t": t, "beta": b, "mean": float(yard[p][m].mean()),
                              "vs_hold": float((yard[p][m] - yard["segurar"][m]).mean())})
            for rule in HEAD:
                for p in PLANS:
                    y = head[rule][p][m]
                    a, t, _ = S.alpha_t(y - c, xm - c)
                    da, dt, _ = (np.nan, np.nan, np.nan) if p == BASE else S.alpha_t(y - head[rule][BASE][m], xm - c)
                    erows.append({"market": name, "offset": off, "period": lab, "rule": rule, "plan": p,
                                  "alpha": a * ppy, "alpha_t": t, "vs_base": da * ppy, "vs_base_t": dt,
                                  "mean": float(y.mean())})
        boot.append({"x": x - cash, "y": np.vstack([per[r] - cash for r in RULES]), "date": dates.to_numpy()})
        pboot.append({"x": x - cash, "y": np.vstack([yard[p] - cash for p in ALT]), "date": dates.to_numpy()})
        if progress:
            progress(f"{name}: grade {off + 1}/{R.HOLD}")
    return pd.DataFrame(rows), pd.DataFrame(prows), pd.DataFrame(erows), boot, pboot, pd.DataFrame(codes)


# ---------------------------------------------------------------- the engine's chances of each plan

_W: dict = {}


def plan_chances(pool, q, est: str, sigma: float, tgt: float, stp: float) -> tuple[float, float, float]:
    """S6.plan_probs for any target and stop (inf for none)."""
    comps = S6.components(pool, q, est, Z)
    p_alvo = p_stop = ev = 0.0
    for c in comps:
        up, dn, rt = S6.scaled_paths(pool, c, sigma, Z, raw=(est == "base"))
        res, code = first_hit_outcome(up, dn, rt, tgt, stp, Z)
        w = 1.0 / len(comps)
        p_alvo += w * float(np.mean(code == 1))
        p_stop += w * float(np.mean(code == -1))
        ev += w * float(np.mean(np.expm1(res)))
    return p_alvo, p_stop, ev - COST


def _cal_init(name: str, fake: bool):
    stocks, pool, scale, _, _ = S6.load(name, fake)
    _W.update(S6.prep(name, stocks, pool, scale))


def _cal_worker(items: list) -> list:
    pool, scale, est = _W["pool"], _W["scale"], _W["est"]
    out = []
    for D, tickers in items:
        dnum = int(np.datetime64(pd.Timestamp(D).date(), "D").astype(np.int64))
        masks = resolved_masks(pool, dnum)
        for t in tickers:
            a = _W["stocks"][t]
            i = _W["pos"][t][dnum]
            sigma = float(a.sigma[i])
            q = find_neighbours(pool, t, a.X[i] / scale, sigma, dnum, masks=masks)
            if q is None:
                continue
            for p, (kind, _, _) in PLANS.items():
                if kind == "segurar":
                    continue
                tgt, stp = plan_levels(p, sigma)
                out.append((pd.Timestamp(D), t, p) + plan_chances(pool, q, est, sigma, float(tgt), float(stp)))
    return out


def chances(df: pd.DataFrame, index: pd.Series, name: str, workers: int, fake: bool) -> pd.DataFrame:
    """The engine's chances of every plan for the rows of grid 0."""
    dates = set(R.rebalance_dates(index, start=START, offset=0))
    g0 = df[df.date.isin(dates)]
    items = [(d, list(g.ticker)) for d, g in g0.groupby("date")]
    chunks = [items[k::max(1, workers * 4)] for k in range(max(1, workers * 4))]
    if workers <= 1:
        _cal_init(name, fake)
        parts = [_cal_worker(c) for c in chunks]
    else:
        with get_context("spawn").Pool(workers, initializer=_cal_init, initargs=(name, fake)) as p:
            parts = list(p.imap_unordered(_cal_worker, chunks))
    ch = pd.DataFrame([r for part in parts for r in part], columns=["date", "ticker", "plan", "p_alvo", "p_stop", "ev"])
    base = ch[ch.plan == BASE].merge(g0[["date", "ticker", "p_alvo"]], on=["date", "ticker"], suffixes=("", "_panel"))
    if len(base) != len(g0) or not np.allclose(base.p_alvo, base.p_alvo_panel, rtol=0, atol=1e-12):
        raise AssertionError(f"{name}: the engine's chances moved since the panel")
    return ch


def chance_tables(ch: pd.DataFrame, df: pd.DataFrame, name: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Per plan: predicted against seen, by tenths and overall, and the rank
    IC of the chance and of the expected return with the trade's return."""
    j = ch.merge(df, on=["date", "ticker"], suffixes=("", "_panel"))
    cal, summ = [], []
    for p, g in j.groupby("plan", sort=False):
        hit = (g[f"code_{p}"] == 1).astype(float)
        stop = (g[f"code_{p}"] == -1).astype(float)
        b = np.minimum((g.p_alvo * 10).astype(int), 9)
        t = pd.DataFrame({"bin": b, "p": g.p_alvo, "hit": hit}).groupby("bin").agg(
            p_mean=("p", "mean"), freq=("hit", "mean"), n=("hit", "size")).reset_index()
        cal.append(t.assign(market=name, plan=p))
        ics = {"p_alvo": [], "ev": []}
        for _, gd in g.groupby("date"):
            if len(gd) >= 10:
                for k in ics:
                    r = gd[k].rank().corr(gd[f"ret_{p}"].rank())
                    if np.isfinite(r):
                        ics[k].append(r)
        row = {"market": name, "plan": p, "rows": len(g), "p_alvo_mean": float(g.p_alvo.mean()),
               "hit": float(hit.mean()), "p_stop_mean": float(g.p_stop.mean()), "stop": float(stop.mean())}
        for k, v in ics.items():
            s = pd.Series(v, dtype=float)
            row[f"ic_{k}"] = float(s.mean()) if len(s) else np.nan
            row[f"ic_{k}_t"] = float(s.mean() / (s.std(ddof=1) / math.sqrt(len(s)))) if len(s) > 2 else np.nan
        summ.append(row)
    return pd.concat(cal, ignore_index=True), pd.DataFrame(summ)


# ---------------------------------------------------------------- tables and verdicts

def _medians(grid: pd.DataFrame, by: list, cols: dict) -> pd.DataFrame:
    return grid.groupby(by, sort=False).agg(**{k: (v, "median") for k, v in cols.items()}).reset_index()


def table(grid: pd.DataFrame) -> pd.DataFrame:
    out = _medians(grid, ["market", "period", "rule"], {
        "alpha_med": "alpha", "alpha_t_med": "alpha_t", "beta": "beta", "alpha_2x": "alpha_2x",
        "alpha_2x_t": "alpha_2x_t", "vs_ref": "vs_ref", "vs_ref_t": "vs_ref_t", "mean": "mean",
        "yard_mean": "yard_mean", "periods": "periods"})
    out["label"] = out.rule.map(lambda r: "Todas as ações (régua)" if r == "universo" else label(r))
    return out


def _status(rw: bool, fdr: bool, halves: list, alpha: float) -> tuple[str, str]:
    ok = all(h > 0 for h in halves)
    status = "aprovado" if rw and ok else "promissor" if fdr and ok else "não passou"
    reason = "" if status != "não passou" else (
        "abaixo da régua" if not alpha > 0 else "perdeu numa das metades" if (rw or fdr) else "t abaixo do corte")
    return status, reason


def verdict(tab: pd.DataFrame, inf: dict, codes: pd.DataFrame) -> pd.DataFrame:
    t = tab.set_index(["market", "period", "rule"])
    rows = []
    for name, i in inf.items():
        c = codes[(codes.market == name) & (codes.plan == BASE)]
        rate = lambda rule, v: float((c[c.rule == rule].code == v).mean()) if (c.rule == rule).any() else np.nan
        for j, rule in enumerate(RULES):
            get = lambda p, col: float(t.loc[(name, p, rule), col]) if (name, p, rule) in t.index else np.nan
            halves = [get(lab, "alpha_med") for lab, _, _ in SPLIT]
            alpha = get(FULL[0], "alpha_med")
            status, reason = _status(bool(i["p_rw"][j] <= S4.FWER), bool(i["q_bh"][j] <= S4.FDR), halves, alpha)
            rows.append({"market": name, "rule": rule, "test": 16 if rule in S6.RULES else 17, "label": label(rule),
                         "alpha": alpha, "t": float(i["T"][j]), "t_needed": float(i["bar"][j]),
                         "p_rw": float(i["p_rw"][j]), "q_bh": float(i["q_bh"][j]), "alpha_h1": halves[0],
                         "alpha_h2": halves[1], "alpha_2x": get(FULL[0], "alpha_2x"), "vs_ref": get(FULL[0], "vs_ref"),
                         "vs_ref_t": get(FULL[0], "vs_ref_t"), "mean": get(FULL[0], "mean"),
                         "hit": rate(rule, 1), "stop": rate(rule, -1), "hit_yard": rate("universo", 1),
                         "stop_yard": rate("universo", -1), "status": status, "reason": reason})
    v = pd.DataFrame(rows)
    v["better"] = (v.status == "aprovado") & (v.vs_ref_t >= BETTER_T)
    v["basis"] = False
    for name in inf:
        ok = v[(v.market == name) & (v.status == "aprovado")].sort_values("t", ascending=False)
        if len(ok):
            v.loc[ok.index[0], "basis"] = True
    return v


def plan_verdict(pgrid: pd.DataFrame, pinf: dict, shares: pd.DataFrame, rw: pd.DataFrame) -> pd.DataFrame:
    t = _medians(pgrid, ["market", "period", "plan"], {"alpha_med": "alpha", "alpha_t_med": "alpha_t",
                                                       "beta": "beta", "mean": "mean", "vs_hold": "vs_hold"})
    t = t.set_index(["market", "period", "plan"])
    rows = []
    for name, i in pinf.items():
        for p in PLANS:
            get = lambda per, col: float(t.loc[(name, per, p), col]) if (name, per, p) in t.index else np.nan
            halves = [get(lab, "alpha_med") for lab, _, _ in SPLIT]
            alpha = get(FULL[0], "alpha_med")
            row = {"market": name, "plan": p, "label": plan_label(p), "alpha": alpha, "t": get(FULL[0], "alpha_t_med"),
                   "beta": get(FULL[0], "beta"), "alpha_h1": halves[0], "alpha_h2": halves[1],
                   "mean": get(FULL[0], "mean"), "vs_hold": get(FULL[0], "vs_hold")}
            if p == BASE:
                row.update({"t_needed": np.nan, "p_rw": np.nan, "q_bh": np.nan, "status": "o atual", "reason": ""})
            else:
                j = ALT.index(p)
                status, reason = _status(bool(i["p_rw"][j] <= S4.FWER), bool(i["q_bh"][j] <= S4.FDR), halves, alpha)
                row.update({"t": float(i["T"][j]), "t_needed": float(i["bar"][j]), "p_rw": float(i["p_rw"][j]),
                            "q_bh": float(i["q_bh"][j]), "status": status, "reason": reason})
            rows.append(row)
    v = pd.DataFrame(rows).merge(shares, on=["market", "plan"], how="left").merge(rw, on="plan", how="left")
    v["basis"] = False
    for name in pinf:
        ok = v[(v.market == name) & (v.status == "aprovado")].sort_values("t", ascending=False)
        if len(ok):
            v.loc[ok.index[0], "basis"] = True
    return v


def plan_shares(df: pd.DataFrame, name: str) -> pd.DataFrame:
    """Over every eligible stock and signal: each plan's shares of target,
    stop and neither, its mean trade and that minus holding."""
    rows = []
    for p in PLANS:
        code, ret = df[f"code_{p}"], df[f"ret_{p}"]
        rows.append({"market": name, "plan": p, "hit_all": float((code == 1).mean()),
                     "stop_all": float((code == -1).mean()), "time_all": float((code == 0).mean()),
                     "trade_all": float(ret.mean()), "trade_vs_hold": float((ret - df["ret_segurar"]).mean())})
    return pd.DataFrame(rows)


def exits_table(egrid: pd.DataFrame, codes: pd.DataFrame) -> pd.DataFrame:
    """The picks of HEAD under every plan: medians of the grids, with the
    shares of grid 0's trades."""
    out = _medians(egrid[egrid.period == FULL[0]], ["market", "rule", "plan"], {
        "alpha": "alpha", "alpha_t": "alpha_t", "vs_base": "vs_base", "vs_base_t": "vs_base_t", "mean": "mean"})
    c = codes[codes.rule.isin(HEAD)].groupby(["market", "rule", "plan"]).code
    sh = pd.DataFrame({"hit": c.apply(lambda s: float((s == 1).mean())),
                       "stop": c.apply(lambda s: float((s == -1).mean()))}).reset_index()
    out = out.merge(sh, on=["market", "rule", "plan"], how="left")
    out["label"] = out.plan.map(plan_label)
    out["rule_label"] = out.rule.map(label)
    return out


# ---------------------------------------------------------------- the run

def get_panel(name: str, index: pd.Series, workers: int, fake: bool, path: Path, progress=print) -> pd.DataFrame:
    """Test 16's panel of a market, computed again if missing or old."""
    last = S6.signal_dates(index)[-1]
    allp = None
    if not fake and path.exists():
        allp = pd.read_pickle(path)
        p = allp[allp.market == name].drop(columns="market")
        if len(p) and p.date.max() == last:
            return p.reset_index(drop=True)
        progress(f"{name}: o painel do teste 16 é de outros dados ({p.date.max() if len(p) else '—'}); refazendo")
    df = S6.panel(name, workers, fake, progress=progress)[0]
    if allp is not None:  # keep the fresh panel, so the next reader of this market does not compute it again
        pd.concat([allp[allp.market != name], df.assign(market=name)], ignore_index=True)[list(allp.columns)].to_pickle(path)
    return df


def checked_panel(name: str, stocks: dict, index: pd.Series, workers: int, fake: bool, path: Path,
                  progress=print) -> pd.DataFrame:
    """attach(get_panel(...)), with the panel computed again (and kept) when
    the prices of its rows moved since it was made (Yahoo revises its history,
    as after a dividend), so the outcomes always match today's prices."""
    try:
        return attach(get_panel(name, index, workers, fake, path, progress), name, stocks, index)
    except ValueError as exc:
        if "moved since the panel" not in str(exc):
            raise
        progress(f"{name}: {exc}; refazendo o painel do teste 16")
    df = S6.panel(name, workers, fake, progress=progress)[0]
    if not fake and path.exists():
        allp = pd.read_pickle(path)
        pd.concat([allp[allp.market != name], df.assign(market=name)], ignore_index=True)[list(allp.columns)].to_pickle(path)
    return attach(df, name, stocks, index)


def run(out: Path, workers: int = 8, fake: bool = False, draws: int = S4.BOOT,
        panel_path: Path = Path("output/strategy_search6/panel.pkl")) -> dict[str, pd.DataFrame]:
    grids, pgrids, egrids, codes, shares, inf, pinf, pbos, cals, summs = [], [], [], [], [], {}, {}, [], [], []
    rw = random_walk()
    for name in HOME:
        stocks, pool, scale, index, cash = S6.load(name, fake)
        df = get_panel(name, index, workers, fake, panel_path)
        df = attach(df, name, stocks, index)
        if not ((df[f"code_{BASE}"] == df.code).all() and np.allclose(df[f"ret_{BASE}"], df.ret, rtol=0, atol=1e-12)
                and np.allclose(df["ret_segurar"], df.hold, rtol=0, atol=1e-6)):  # test 16 held in float32
            raise AssertionError(f"{name}: the trades moved since the panel")
        print(f"{name}: {len(df)} linhas, {df.date.nunique()} datas, {df.ticker.nunique()} ações", flush=True)
        grid, pgrid, egrid, boot, pboot, cd = evaluate(df, index, cash, name)
        grids.append(grid)
        pgrids.append(pgrid)
        egrids.append(egrid)
        codes.append(cd)
        shares.append(plan_shares(df, name))
        inf[name] = S4.inference(boot, draws=draws, seed=SEED)
        pinf[name] = S4.inference(pboot, draws=draws, seed=SEED)
        pbos.append({"market": name, **S4.pbo(boot), "periods": inf[name]["periods"]})
        cal, summ = chance_tables(chances(df, index, name, workers, fake), df, name)
        cals.append(cal)
        summs.append(summ)
        del stocks, pool
    tab = table(pd.concat(grids, ignore_index=True))
    allcodes = pd.concat(codes, ignore_index=True)
    tabs = {"table": tab, "verdict": verdict(tab, inf, allcodes),
            "plans": plan_verdict(pd.concat(pgrids, ignore_index=True), pinf, pd.concat(shares, ignore_index=True), rw),
            "exits": exits_table(pd.concat(egrids, ignore_index=True), allcodes),
            "chances": pd.concat(summs, ignore_index=True), "calibration": pd.concat(cals, ignore_index=True),
            "pbo": pd.DataFrame(pbos)}
    out.mkdir(parents=True, exist_ok=True)
    for k, v in tabs.items():
        v.to_csv(out / f"{k}.csv", index=False)
    return tabs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="output/strategy_search7")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument("--fake", action="store_true", help="made-up markets (dry run of the code only)")
    ap.add_argument("--draws", type=int, default=S4.BOOT)
    args = ap.parse_args()
    tabs = run(Path(args.out), args.workers, args.fake, args.draws)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_rows", 200)
    v = tabs["verdict"].sort_values(["market", "t"], ascending=[True, False])
    print(v[["market", "rule", "test", "alpha", "t", "t_needed", "p_rw", "alpha_h1", "alpha_h2", "vs_ref", "vs_ref_t",
             "hit", "stop", "status"]].round(3).to_string())
    p = tabs["plans"].sort_values(["market", "t"], ascending=[True, False])
    print(p[["market", "plan", "alpha", "t", "t_needed", "alpha_h1", "alpha_h2", "hit_all", "stop_all", "rw_hit",
             "rw_stop", "trade_all", "trade_vs_hold", "status"]].round(4).to_string())
    print(tabs["chances"].round(4).to_string())
    print(tabs["pbo"].to_string())
    print(json.dumps({"out": args.out}))


if __name__ == "__main__":
    main()


# ---------------------------------------------------------------- for the dashboard, not part of the test

def today(name: str, stocks: dict, pool, scale, plan: str = BASE) -> pd.DataFrame:
    """Every stock at the last close with the plan's target and stop, the
    engine's chances for that plan and every score of the test: the
    dashboard's ranking (no outcome yet)."""
    from analysis.prob_engine.features import STAGE_LABELS
    w = S6.prep(name, stocks, pool, scale)
    sc = extra_scores(name, stocks)
    rows = []
    for t, a in stocks.items():
        i = a.n - 1
        s = w["score"][t][i]
        if t not in pool.offsets or not np.isfinite(s) or not np.isfinite(a.X[i]).all() or not a.sigma[i] > 0:
            continue
        sigma = float(a.sigma[i])
        q = find_neighbours(pool, t, a.X[i] / scale, sigma, int(a.day[i]))
        if q is None:
            continue
        tgt, stp = (float(x) for x in plan_levels(plan, sigma))
        p_alvo, p_stop, ev = plan_chances(pool, q, w["est"], sigma, tgt, stp)
        close = float(a.px["Close"].iloc[i])
        d200 = float(w["dist200"][t][i])
        st = int(w["stage"][t][i])
        has_t, has_s = math.isfinite(tgt), math.isfinite(stp)
        rows.append({"ticker": t, "date": a.px.index[i], "close": close, "p_alvo": p_alvo, "p_stop": p_stop,
                     "p_prazo": 1.0 - p_alvo - p_stop, "ev": ev, "sigma": sigma,
                     "alvo": math.expm1(tgt) if has_t else np.nan, "stop": -math.expm1(-stp) if has_s else np.nan,
                     "alvo_price": close * math.exp(tgt) if has_t else np.nan,
                     "stop_price": close * math.exp(-stp) if has_s else np.nan, "score": float(s),
                     **{k: float(sc[k][t][i]) for k in EXTRA}, "stage": st, "stage_label": STAGE_LABELS[st],
                     "above": bool(np.isfinite(d200) and d200 >= 0), "dist200": d200, "buy_stage": st in S6.BUY_STAGES})
    return pd.DataFrame(rows)
