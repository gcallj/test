"""Tenth pre-registered batch (test 20): exits set by the situation of the
moment and more favourable moments to buy, for the few-stock rule, on the
B3 and in Sweden.

Written and committed before the first run, like strategy_search.py to
strategy_search9.py (tests 10 to 19). Every rule is reported, pass or fail.

Why. Looking at the dashboard after test 19, the user wrote that a target
and a stop about 5% away are too close, that how far up and down to sell
should come from the situation of the moment, and asked to evaluate more
methods and more favourable conditions to invest.

What is known already (tests 16 to 18, these years, these stocks). The
Swedish card's rule, the 5 best by the engine's chance of the target plus
the market's score with weights in inverse proportion to sigma
(combo_todas_5_inv), passed in test 18: +11.7% a year in 2016–2026, Sharpe
0.71, t 2.42 against a bar of 2.10. On the B3 none of the 81 rules passed
(bar 2.55). The trade (stop 1 x sigma x sqrt(20) below the entry, target
twice that above, 20 sessions) hit the target in about 7% of the trades and
the stop in about 28%. On the average stock (test 17, against the current
trade) tighter stops were clearly worse and wider ones a little better
without passing: stop 2 x sigma x sqrt(20) and target twice that +1.6
points a year on the B3 (t 0.86) and +1.8 in Sweden (t 1.19); holding the
20 sessions -0.1 and +2.4 (t 0.03 and 1.11). The index above its 200-session
average did not help the top 3 and 5 (test 17); on the B3, switching to
cash when the Ibovespa's 12-month return is below cash's passed (test 19).

Rules, 29 per market. Each buys like the card's rule: among the stocks that
meet the condition, the 5 best by the mean of the percentile ranks of the
engine's chance of the target and of the market's score (ranks among those
stocks), weights in inverse proportion to sigma, 1/5 of the money per slot,
empty slots in cash. Then each trade runs with the plan. Conditions x plans,
5 x 6, without sempre x atual (that is combo_todas_5_inv, already in the
family). Names t20_<condition>_<plan>.
  Conditions, at the signal close, from data up to it:
    sempre     none
    mercado    the market's index (Ibovespa, OMXS30) rose more than cash
               over the last 252 sessions; else all in cash
    acao       the stock rose more than cash over the last 252 sessions
    correcao   the stock at or above its 200-session average and below its
               close 5 sessions back (a pullback in an uptrend)
    motor      the engine's expected return of the current trade, after
               costs, above zero (similar situations ended, on average, with
               a gain)
  Plans (entry at the next close; exit at the first touch of the target or
  the stop on the daily high and low, the stop when both touch on one day,
  else at the close 20 sessions after the entry; 0.55% a round trip; levels
  set at the entry):
    atual          stop 1 x sigma x sqrt(20) below the entry, target twice
                   that above (test 16's)
    largo          stop 2 x sigma x sqrt(20), target twice that
    analogos       from the engine's similar situations, the same ones (and
                   estimator) as its chance of the target: in Sweden the
                   stock's and the market's nearest neighbours, on the B3 the
                   stock's own past at today's volatility. The stop at the
                   fall that 1 in 5 of them exceeded within 20 sessions (the
                   20th percentile of their lowest low), the target at the
                   rise that 1 in 5 reached (the 80th percentile of their
                   highest high); with two sets of analogs, the mean of the
                   two. Each level kept within 0.25 and 4 x sigma x sqrt(20)
    analogos_stop  that stop alone, no target
    suporte        the stop 0.5% below the lowest low of the 20 sessions up
                   to the signal, measured from the entry and kept within
                   0.5 and 3 x sigma x sqrt(20); the target twice the stop
    segurar        neither: the 20 sessions
  Weights stay in inverse proportion to sigma whatever the plan.

Measure and pass mark: test 18's. Jensen's alpha of (rule - cash) on
(yardstick - cash), the yardstick being the current trade on every eligible
stock at equal weights (the same for all rules, so a plan's effect counts),
annualized, the median of the 20 grids, with its t. Per market, one family
of 110 (tests 16 to 18's 81 and these 29): Romano and Wolf's stepdown at 5%
(one side) on test 16's stationary bootstrap (mean block 6, 20,000 draws,
seed 20261219), and alpha above zero in 2016–2020 and in 2021–2026.
Promissor: Benjamini and Hochberg at 10% and both halves. The 81 earlier
rules are judged again in the bigger family, so an approval can be lost;
their t must equal test 18's (checked in the run).

Reported, never a pass mark: each rule's compounded annual return, annual
volatility, Sharpe ratio over cash and worst fall for 2016–2026 and its
halves, with the same for the yardstick, cash and the index; the shares of
its trades at the target and at the stop; for the new rules, the median
distance of the stop and of the target from the entry and the mean share
of the money invested; the alpha of the difference to the card's rule
(combo_todas_5_inv) on the yardstick, with its t; costs doubled; the
probability of backtest overfitting of the 110.

The dashboard, fixed now (with the approval of this list, before the run):
in Sweden the strategy card shows the approved rule with the highest Sharpe
ratio of the 110 (the median of the grids, 2016–2026), as after test 18;
with none approved, the rule it shows now. A rule with a condition or a plan
of this test is shown with them, today's levels computed as here. On the B3
the card stays test 19's allocation rule; an approval of this test on the
B3 is shown with the test.

Seen before. Everything is in the years and among the stocks of tests 12 to
19. The base rule was chosen for its result in test 18; wider plans and
holding were seen on the average stock in test 17; the conditions were
chosen knowing that momentum helps on the B3 and that cash in the B3's
downtrends passed in test 19. A pass is in sample, among companies listed
today; with 5 stocks a period the results are noisy, and the bootstrap
counts that.

Data: test 16's panels (B3 183,732 rows, 2,701 signal dates, 76 stocks;
Sweden 271,168 rows, 2,731 dates, 106 stocks), signals from 2016-01-04 to
2026-11-17, checked against the prices as in test 17. The analogs' levels
are computed only for the stocks some rule with that plan buys (per signal
date, the union of the five conditions' picks), and there the engine's
chance of the target is computed again and must equal the panel's. The code
was run end to end on two made-up markets of 30 stocks of random prices
before this file was committed (plumbing only).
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
from analysis.prob_engine import strategy_returns as SR
from analysis.prob_engine import strategy_search as S
from analysis.prob_engine import strategy_search4 as S4
from analysis.prob_engine import strategy_search6 as S6
from analysis.prob_engine import strategy_search7 as S7
from analysis.prob_engine import strategy_search8 as S8
from analysis.prob_engine.engine import find_neighbours, resolved_masks
from analysis.prob_engine.features import first_hit_outcome

HOME = S8.HOME
START = S8.START
Z = S8.Z
COST = S8.COST
SEED = S8.SEED
SPLIT, FULL = S8.SPLIT, S8.FULL
CARD = "combo_todas_5_inv"  # the Swedish card's rule (test 18)
N = 5
CONDS = ("sempre", "mercado", "acao", "correcao", "motor")
PLANS = ("atual", "largo", "analogos", "analogos_stop", "suporte", "segurar")
NEW_RULES = tuple(f"t20_{c}_{p}" for c in CONDS for p in PLANS if (c, p) != ("sempre", "atual"))
RULES = S8.RULES + NEW_RULES
LOOK12 = 252  # sessions of the 12-month returns
DIP = 5  # sessions of the pullback
Q_AN = 0.80  # the analogs' quantile of both levels
CLAMP_AN = (0.25, 4.0)  # in sigma x sqrt(20)
SUP_LOOK = 20
SUP_PAD = 0.005
CLAMP_SUP = (0.5, 3.0)
# The return and the exit code of each plan's trade in the panel's columns.
COLS = {"atual": ("ret", "code"), "largo": ("ret_k2_rr2", "code_k2_rr2"), "segurar": ("ret_segurar", "code_segurar"),
        "analogos": ("ret_analogos", "code_analogos"), "analogos_stop": ("ret_analogos_stop", "code_analogos_stop"),
        "suporte": ("ret_suporte", "code_suporte")}

COND_LABEL = {"sempre": "sempre", "mercado": "só com o índice rendendo mais que o caixa em 12 meses",
              "acao": "só ações que renderam mais que o caixa em 12 meses",
              "correcao": "só ações acima da média de 200 que caíram nos últimos 5 pregões",
              "motor": "só ações com retorno esperado positivo"}
PLAN_LABEL = {"atual": "stop de 1 desvio, alvo 2× o stop", "largo": "stop de 2 desvios, alvo 2× o stop",
              "analogos": "stop e alvo das situações parecidas (a queda e a alta que 1 em 5 passou)",
              "analogos_stop": "só o stop das situações parecidas, sem alvo",
              "suporte": "stop abaixo da mínima de 20 pregões, alvo 2× o stop", "segurar": "sem stop nem alvo"}


def parts(rule: str) -> tuple[str, str]:
    """(condition, plan) of a rule; the earlier rules buy always, with test
    16's plan."""
    if rule in S8.RULES:
        return "sempre", "atual"
    _, c, p = rule.split("_", 2)
    return c, p


def label(rule: str) -> str:
    if rule in S8.RULES:
        return S8.label(rule)
    c, p = parts(rule)
    return f"5 primeiras por chance + nota do método, pesos pelo inverso do risco; {COND_LABEL[c]}; {PLAN_LABEL[p]}"


# ---------------------------------------------------------------- the panel's new columns

def market_flags(index: pd.Series, cash: pd.Series) -> pd.DataFrame:
    """Per session of the market's calendar: cash's 12-month return and
    whether the index rose more than it."""
    cal = index.index
    level = cash.reindex(cash.index.union(cal)).ffill().reindex(cal)
    cash12 = level / level.shift(LOOK12) - 1.0
    idx12 = index / index.shift(LOOK12) - 1.0
    up = (idx12 > cash12) & idx12.notna() & cash12.notna()
    return pd.DataFrame({"cash12": cash12, "mkt_up": up.astype(bool)}, index=cal)


def support_levels(close: np.ndarray, low: np.ndarray, sigma: np.ndarray, i: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(target, stop) in log terms from the entry at the close of row i + 1:
    the stop 0.5% below the lowest low of rows i - 19 to i, kept within 0.5
    and 3 x sigma x sqrt(20); the target twice the stop."""
    low20 = pd.Series(low).rolling(SUP_LOOK, min_periods=SUP_LOOK).min().to_numpy()[i]
    s = sigma[i] * math.sqrt(Z)
    dist = np.log(close[i + 1]) - np.log(low20 * (1.0 - SUP_PAD))
    if not np.isfinite(dist).all():
        raise ValueError("a signal without 20 sessions of lows")
    stp = np.clip(dist, CLAMP_SUP[0] * s, CLAMP_SUP[1] * s)
    return 2.0 * stp, stp


def add_columns(df: pd.DataFrame, stocks: dict, index: pd.Series, cash: pd.Series) -> pd.DataFrame:
    """Test 17's panel plus cash12 and mkt_up (per date), dip (the close
    under the close 5 sessions back) and the suporte plan's trade."""
    df = df.copy()
    f = market_flags(index, cash).reindex(df.date)
    df["cash12"] = f.cash12.to_numpy(float)
    df["mkt_up"] = f.mkt_up.fillna(False).astype(bool).to_numpy()
    days = df.date.to_numpy().astype("datetime64[D]").astype(np.int64)
    dip = np.zeros(len(df), bool)
    new = {k: np.full(len(df), np.nan) for k in ("ret_suporte", "tgt_suporte", "stp_suporte")}
    code = np.zeros(len(df), np.int8)
    for t, rows in df.groupby("ticker", sort=False).indices.items():
        a = stocks[t]
        if not np.array_equal(a.px.index.values.astype("datetime64[D]").astype(np.int64), np.asarray(a.day)):
            raise ValueError(f"{t}: prices and rows out of step")
        i = pd.Index(a.day).get_indexer(days[rows])
        c = a.px["Close"].to_numpy(float)
        back = np.where(i >= DIP, c[np.maximum(i - DIP, 0)], np.nan)
        dip[rows] = c[i] < back
        tgt, stp = support_levels(c, a.px["Low"].to_numpy(float), np.asarray(a.sigma, float), i)
        res, cd = first_hit_outcome(a.up[i + 1], a.down[i + 1], a.ret[i + 1], tgt, stp, Z)
        new["ret_suporte"][rows] = np.expm1(res) - COST
        new["tgt_suporte"][rows], new["stp_suporte"][rows] = tgt, stp
        code[rows] = cd
    df["dip"] = dip
    for k, v in new.items():
        df[k] = v
    df["code_suporte"] = code
    s = df.sigma.to_numpy(float) * math.sqrt(Z)
    df["stp_atual"], df["tgt_atual"] = s, 2.0 * s
    df["stp_largo"], df["tgt_largo"] = 2.0 * s, 4.0 * s
    return df


# ---------------------------------------------------------------- rules

def candidates(g: pd.DataFrame, cond: str) -> pd.DataFrame:
    """The stocks of one date's rows that meet a condition."""
    if cond == "mercado":
        return g if bool(g.mkt_up.iloc[0]) else g.iloc[:0]
    if cond == "acao":
        return g[(g.mom12.to_numpy(float) > g.cash12.to_numpy(float))]
    if cond == "correcao":
        return g[g.above.astype(bool).to_numpy() & g.dip.astype(bool).to_numpy()]
    if cond == "motor":
        return g[g.ev.to_numpy(float) > 0]
    return g


def picks(g: pd.DataFrame, rule: str) -> tuple[pd.DataFrame, int, np.ndarray]:
    """The stocks a rule buys from one date's rows, its number of slots and
    each stock's weight (the rest in cash); the earlier rules as test 18."""
    if rule in S8.RULES:
        return S8.picks(g, rule)
    c, _ = parts(rule)
    h = candidates(g, c)
    if not len(h):
        return h, N, np.zeros(0)
    return S8.picks(h, CARD)


# ---------------------------------------------------------------- the analogs' levels

_W: dict = {}


def analog_levels(pool, q, est: str, sigma: float) -> tuple[float, float]:
    """(target, stop) in log terms: the 80th percentile of the analogs'
    highest high and minus the 20th of their lowest low within 20 sessions,
    on today's volatility scale; the mean over the estimator's sets."""
    comps = S6.components(pool, q, est, Z)
    tgt = stp = 0.0
    for c in comps:
        up, dn, _ = S6.scaled_paths(pool, c, sigma, Z, raw=(est == "base"))
        tgt += float(np.quantile(up[:, Z - 1], Q_AN)) / len(comps)
        stp -= float(np.quantile(dn[:, Z - 1], 1.0 - Q_AN)) / len(comps)
    return tgt, stp


def _init(name: str, fake: bool):
    stocks, pool, scale, _, _ = S6.load(name, fake)
    _W.update(S6.prep(name, stocks, pool, scale))


def _worker(items: list) -> list:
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
            tgt, stp = analog_levels(pool, q, est, sigma)
            out.append((pd.Timestamp(D), t, tgt, stp, S6.plan_probs(pool, q, est, sigma)[0]))
    return out


def analog_items(df: pd.DataFrame) -> list:
    """Per signal date, the stocks some rule with the analogs' plan buys."""
    items = []
    for d, g in df.groupby("date"):
        ts = set()
        for c in CONDS:
            ts.update(picks(g, f"t20_{c}_analogos")[0].ticker)
        if ts:
            items.append((d, sorted(ts)))
    return items


def analogs(df: pd.DataFrame, name: str, workers: int, fake: bool) -> pd.DataFrame:
    """The analogs' levels of the rows analog_items names, in `workers`
    processes; the engine's chance of the target there must be the panel's."""
    items = analog_items(df)
    n_chunks = max(1, workers * 6)
    chunks = [items[k::n_chunks] for k in range(n_chunks)]
    if workers <= 1:
        _init(name, fake)
        out = [_worker(c) for c in chunks]
    else:
        with get_context("spawn").Pool(workers, initializer=_init, initargs=(name, fake)) as p:
            out = list(p.imap_unordered(_worker, chunks))
    lv = pd.DataFrame([r for part in out for r in part], columns=["date", "ticker", "an_tgt", "an_stp", "p_alvo_check"])
    j = lv.merge(df[["date", "ticker", "p_alvo"]], on=["date", "ticker"])
    if len(j) != sum(len(t) for _, t in items) or not np.allclose(j.p_alvo_check, j.p_alvo, rtol=0, atol=1e-12):
        raise AssertionError(f"{name}: the engine's analogs moved since the panel")
    return lv.drop(columns="p_alvo_check")


def add_analogs(df: pd.DataFrame, stocks: dict, lv: pd.DataFrame) -> pd.DataFrame:
    """The analogos and analogos_stop trades on the rows with levels (NaN
    elsewhere)."""
    df = df.merge(lv, on=["date", "ticker"], how="left")
    s = df.sigma.to_numpy(float) * math.sqrt(Z)
    tgt = np.clip(df.an_tgt.to_numpy(float), CLAMP_AN[0] * s, CLAMP_AN[1] * s)
    stp = np.clip(df.an_stp.to_numpy(float), CLAMP_AN[0] * s, CLAMP_AN[1] * s)
    df["tgt_analogos"], df["stp_analogos"] = tgt, stp
    df["tgt_analogos_stop"], df["stp_analogos_stop"] = np.inf, stp
    for p in ("analogos", "analogos_stop"):
        df[f"ret_{p}"] = np.nan
        df[f"code_{p}"] = np.zeros(len(df), np.int8)
    have = np.isfinite(stp)
    days = df.date.to_numpy().astype("datetime64[D]").astype(np.int64)
    for t, rows in df[have].groupby("ticker", sort=False).indices.items():
        rows = np.flatnonzero(have)[rows]
        a = stocks[t]
        i = pd.Index(a.day).get_indexer(days[rows])
        for p in ("analogos", "analogos_stop"):
            res, cd = first_hit_outcome(a.up[i + 1], a.down[i + 1], a.ret[i + 1], df[f"tgt_{p}"].to_numpy(float)[rows],
                                        df[f"stp_{p}"].to_numpy(float)[rows], Z)
            df.loc[rows, f"ret_{p}"] = np.expm1(res) - COST
            df.loc[rows, f"code_{p}"] = cd.astype(np.int8)
    return df


# ---------------------------------------------------------------- the test

def evaluate(df: pd.DataFrame, index: pd.Series, cash_index: pd.Series, name: str):
    """Test 18's evaluate with the 110 rules, each trade with its plan."""
    by_date = {d: g for d, g in df.groupby("date")}
    ppy = R.PERIODS_PER_YEAR
    rows, boot, codes, grids, trades = [], [], [], [], []
    for off in range(R.HOLD):
        dates = R.rebalance_dates(index, start=START, offset=off)
        dates = pd.DatetimeIndex([d for d in dates if d in by_date])
        cash = np.asarray(rates.period_cash(cash_index, index.index, dates, Z), float)
        yard = np.array([float(by_date[d].ret.mean()) for d in dates])
        per, per2 = {}, {}
        for rule in RULES:
            if rule.endswith("_vt"):
                continue
            c_, p = parts(rule)
            rc, cc = COLS[p]
            rr, rr2 = [], []
            for d, c in zip(dates, cash):
                h, n, w = picks(by_date[d], rule)
                inv = float(w.sum())
                x = h[rc].to_numpy(float)
                if not np.isfinite(x).all():
                    raise AssertionError(f"{name} {rule} {d.date()}: a trade without its plan's result")
                r = float((w * x).sum()) + (1.0 - inv) * c
                rr.append(r)
                rr2.append(r - inv * COST)
                if off == 0:
                    codes += [{"market": name, "rule": rule, "code": int(v)} for v in h[cc]]
                    if rule in NEW_RULES:  # the levels as shares of the entry price; none without the level
                        none = np.full(len(h), np.nan)
                        tg = h[f"tgt_{p}"].to_numpy(float) if p != "segurar" else none
                        sp = h[f"stp_{p}"].to_numpy(float) if p != "segurar" else none
                        trades.append({"market": name, "rule": rule, "inv": inv,
                                       "stp": [float(-np.expm1(-v)) for v in sp if np.isfinite(v)],
                                       "tgt": [float(np.expm1(v)) for v in tg if np.isfinite(v)]})
            per[rule], per2[rule] = np.array(rr), np.array(rr2)
        for o in S8.ORDERS:
            b = f"{o}_todas_10"
            e = S8.exposure(per[b])
            per[f"{b}_vt"] = e * per[b] + (1.0 - e) * cash
            per2[f"{b}_vt"] = e * per2[b] + (1.0 - e) * cash
            if off == 0:
                codes += [dict(c, rule=f"{b}_vt") for c in codes if c["rule"] == b and c["market"] == name]
        if off == 0:
            codes += [{"market": name, "rule": "universo", "code": int(v)} for d in dates for v in by_date[d].code]
        for lab, s, e in SPLIT + (FULL,):
            m = S8._mask(dates, s, e)
            c, x = cash[m], yard[m]
            ref = per[CARD][m]
            for rule in ("universo",) + RULES:
                y = x if rule == "universo" else per[rule][m]
                y2 = x - COST if rule == "universo" else per2[rule][m]
                a, t, b = S.alpha_t(y - c, x - c)
                a2, t2, _ = S.alpha_t(y2 - c, x - COST - c)
                da, dt, _ = (np.nan, np.nan, np.nan) if rule in ("universo", CARD) else S.alpha_t(y - ref, x - c)
                rows.append({"market": name, "offset": off, "period": lab, "rule": rule, "alpha": a * ppy,
                             "alpha_t": t, "beta": b, "alpha_2x": a2 * ppy, "alpha_2x_t": t2, "vs_card": da * ppy,
                             "vs_card_t": dt, "mean": float(y.mean())})
        boot.append({"x": yard - cash, "y": np.vstack([per[r] - cash for r in RULES]), "date": dates.to_numpy()})
        grids.append((dates, {"universo": yard, "caixa": cash, "indice": SR.index_periods(index, dates), **per}))
    return pd.DataFrame(rows), boot, pd.DataFrame(codes), grids, trades


def trade_table(trades: list) -> pd.DataFrame:
    """Per new rule (grid 0): the median distance of the stop and of the
    target from the entry, and the mean share of the money invested."""
    rows = []
    for (m, r), g in (pd.DataFrame(trades).groupby(["market", "rule"]) if trades else []):
        stp = [v for x in g.stp for v in x]
        tgt = [v for x in g.tgt for v in x]
        rows.append({"market": m, "rule": r, "dist_stop": float(np.median(stp)) if stp else np.nan,
                     "dist_alvo": float(np.median(tgt)) if tgt else np.nan, "invested": float(g.inv.mean())})
    return pd.DataFrame(rows, columns=["market", "rule", "dist_stop", "dist_alvo", "invested"])


def verdict(grid: pd.DataFrame, inf: dict, codes: pd.DataFrame, ret: pd.DataFrame, tt: pd.DataFrame) -> pd.DataFrame:
    t = grid.groupby(["market", "period", "rule"]).agg(
        alpha=("alpha", "median"), alpha_2x=("alpha_2x", "median"), vs_card=("vs_card", "median"),
        vs_card_t=("vs_card_t", "median"), mean=("mean", "median"))
    rt = ret.set_index(["market", "rule"])
    tx = tt.set_index(["market", "rule"]) if len(tt) else None
    rows = []
    for name, i in inf.items():
        c = codes[codes.market == name]
        rate = lambda rule, v: float((c[c.rule == rule].code == v).mean()) if (c.rule == rule).any() else np.nan
        for j, rule in enumerate(RULES):
            get = lambda p, col: float(t.loc[(name, p, rule), col]) if (name, p, rule) in t.index else np.nan
            halves = [get(lab, "alpha") for lab, _, _ in SPLIT]
            alpha = get(FULL[0], "alpha")
            ok = all(h > 0 for h in halves)
            rw, fdr = bool(i["p_rw"][j] <= S4.FWER), bool(i["q_bh"][j] <= S4.FDR)
            status = "aprovado" if rw and ok else "promissor" if fdr and ok else "não passou"
            reason = "" if status != "não passou" else (
                "abaixo da régua" if not alpha > 0 else "perdeu numa das metades" if (rw or fdr) else "t abaixo do corte")
            r = rt.loc[(name, rule)]
            cond, plan = parts(rule)
            x = tx.loc[(name, rule)] if tx is not None and (name, rule) in tx.index else None
            rows.append({"market": name, "rule": rule,
                         "test": 16 if rule in S6.RULES else 17 if rule in S7.RULES else 18 if rule in S8.RULES else 20,
                         "label": label(rule), "cond": cond, "plan": plan, "alpha": alpha, "t": float(i["T"][j]),
                         "t_needed": float(i["bar"][j]), "p_rw": float(i["p_rw"][j]), "q_bh": float(i["q_bh"][j]),
                         "alpha_h1": halves[0], "alpha_h2": halves[1], "alpha_2x": get(FULL[0], "alpha_2x"),
                         "vs_card": get(FULL[0], "vs_card"), "vs_card_t": get(FULL[0], "vs_card_t"), "mean": get(FULL[0], "mean"),
                         **{k: float(r[k]) for k in ("cagr", "vol", "sharpe", "maxdd", "cagr_h1", "cagr_h2")},
                         "hit": rate(rule, 1), "stop": rate(rule, -1),
                         "dist_stop": float(x.dist_stop) if x is not None else np.nan,
                         "dist_alvo": float(x.dist_alvo) if x is not None else np.nan,
                         "invested": float(x.invested) if x is not None else np.nan, "status": status, "reason": reason})
    v = pd.DataFrame(rows)
    v["basis"] = False
    for name in inf:
        ok = v[(v.market == name) & (v.status == "aprovado")].sort_values("sharpe", ascending=False)
        if len(ok):
            v.loc[ok.index[0], "basis"] = True
    return v


def run(out: Path, workers: int = 8, fake: bool = False, draws: int = S4.BOOT,
        panel_path: Path = Path("output/strategy_search6/panel.pkl"), t18: Path | None = None) -> dict[str, pd.DataFrame]:
    grids_all, codes, inf, pbos, rets, trades = [], [], {}, [], [], []
    for name in HOME:
        stocks, pool, scale, index, cash = S6.load(name, fake)
        df = S7.attach(S7.get_panel(name, index, workers, fake, panel_path), name, stocks, index)
        if not (df[f"code_{S7.BASE}"] == df.code).all():
            raise AssertionError(f"{name}: the trades moved since the panel")
        df = add_columns(df, stocks, index, cash)
        lv = analogs(df, name, workers, fake)
        df = add_analogs(df, stocks, lv)
        print(f"{name}: {len(df)} linhas, {df.date.nunique()} datas, {df.ticker.nunique()} ações, "
              f"{len(lv)} com os níveis dos análogos", flush=True)
        grid, boot, cd, grids, tr = evaluate(df, index, cash, name)
        grids_all.append(grid)
        codes.append(cd)
        trades += tr
        inf[name] = S4.inference(boot, draws=draws, seed=SEED)
        pbos.append({"market": name, **S4.pbo(boot), "periods": inf[name]["periods"]})
        rets.append(SR.summary(grids, name, index))
        if t18 is not None and t18.exists():  # the 81 earlier rules must give test 18's t
            old = pd.read_csv(t18)
            old = old[old.market == name].set_index("rule").t
            mine = pd.Series(inf[name]["T"][:len(S8.RULES)], index=list(S8.RULES))
            if not np.allclose(mine.loc[old.index], old, rtol=0, atol=1e-9):
                raise AssertionError(f"{name}: the earlier rules' t differ from test 18's")
        del stocks, pool
    grid = pd.concat(grids_all, ignore_index=True)
    ret = pd.concat(rets, ignore_index=True)
    tt = trade_table(trades)
    tabs = {"verdict": verdict(grid, inf, pd.concat(codes, ignore_index=True), ret, tt), "returns": ret,
            "pbo": pd.DataFrame(pbos)}
    out.mkdir(parents=True, exist_ok=True)
    for k, v in tabs.items():
        v.to_csv(out / f"{k}.csv", index=False)
    return tabs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="output/strategy_search10")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument("--fake", action="store_true", help="made-up markets (dry run of the code only)")
    ap.add_argument("--draws", type=int, default=S4.BOOT)
    args = ap.parse_args()
    t18 = None if args.fake else Path("output/strategy_search8/verdict.csv")
    tabs = run(Path(args.out), args.workers, args.fake, args.draws, t18=t18)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_rows", 300)
    v = tabs["verdict"].sort_values(["market", "t"], ascending=[True, False])
    print(v[["market", "rule", "test", "alpha", "t", "t_needed", "alpha_h1", "alpha_h2", "cagr", "vol", "sharpe", "maxdd",
             "hit", "stop", "dist_stop", "dist_alvo", "invested", "status", "basis"]].round(3).to_string())
    r = tabs["returns"]
    print(r[r.rule.isin(["universo", "caixa", "indice"])].round(3).to_string())
    print(tabs["pbo"].to_string())
    print(json.dumps({"out": args.out}))


if __name__ == "__main__":
    main()


# ---------------------------------------------------------------- for the dashboard, not part of the test

def today(name: str, stocks: dict, pool, scale, index: pd.Series, cash: pd.Series) -> pd.DataFrame:
    """Every stock S7.today ranks, at the last close, with what this test's
    rules need: cash's 12-month return and the index's flag, the fall over 5
    sessions, and each plan's levels in log terms from the close (the next
    close is not known yet): the analogs' target and stop, and the support
    stop."""
    w = S6.prep(name, stocks, pool, scale)
    f = market_flags(index, cash)
    cash12, mkt_up = float(f.cash12.iloc[-1]), bool(f.mkt_up.iloc[-1])
    rows = []
    for t, a in stocks.items():
        i = a.n - 1
        if t not in pool.offsets or not np.isfinite(w["score"][t][i]) or not np.isfinite(a.X[i]).all() or not a.sigma[i] > 0:
            continue
        sigma = float(a.sigma[i])
        q = find_neighbours(pool, t, a.X[i] / scale, sigma, int(a.day[i]))
        if q is None:
            continue
        tgt, stp = analog_levels(pool, q, w["est"], sigma)
        s = sigma * math.sqrt(Z)
        c = a.px["Close"].to_numpy(float)
        low20 = float(np.min(a.px["Low"].to_numpy(float)[i - SUP_LOOK + 1:i + 1]))
        sup = math.log(c[i]) - math.log(low20 * (1.0 - SUP_PAD))
        rows.append({"ticker": t, "an_alvo": float(np.clip(tgt, CLAMP_AN[0] * s, CLAMP_AN[1] * s)),
                     "an_stop": float(np.clip(stp, CLAMP_AN[0] * s, CLAMP_AN[1] * s)),
                     "sup_stop": float(np.clip(sup, CLAMP_SUP[0] * s, CLAMP_SUP[1] * s)), "dip": bool(c[i] < c[i - DIP]),
                     "cash12": cash12, "mkt_up": mkt_up})
    return pd.DataFrame(rows)


def panel10(name: str, workers: int = 8, cache: Path | None = Path("output/strategy_search10")) -> pd.DataFrame:
    """The test's panel of a market with every plan's trade (the analogs'
    where some rule buys), as run(); kept in `cache` as panel_<market>.pkl."""
    f = cache / f"panel_{name}.pkl" if cache is not None else None
    stocks, pool, scale, index, cash = S6.load(name)
    if f is not None and f.exists():
        df = pd.read_pickle(f)
        if df.date.max() == S6.signal_dates(index)[-1]:  # else it is of older prices: computed again
            return df
    df = S7.checked_panel(name, stocks, index, workers, False, Path("output/strategy_search6/panel.pkl"))
    df = add_columns(df, stocks, index, cash)
    df = add_analogs(df, stocks, analogs(df, name, workers, False))
    if f is not None:
        df.to_pickle(f)
    return df


def history(df: pd.DataFrame, rule: str) -> pd.DataFrame:
    """How a rule did with each stock it bought, 2016–2026, as S8.history:
    every signal day, per stock the share of days it was bought, the mean
    trade after costs with the rule's plan, the share that gained and that
    hit the target and the stop."""
    _, p = parts(rule)
    rc, cc = COLS[p]
    rows = []
    for d, g in df.groupby("date"):
        h, n, w = picks(g, rule)
        rows += [(r, float(x), int(c)) for r, x, c in zip(h.ticker, h[rc], h[cc])]
    t = pd.DataFrame(rows, columns=["ticker", "ret", "code"])
    out = t.groupby("ticker").agg(n=("ret", "size"), mean=("ret", "mean"),
                                  win=("ret", lambda s: float((s > 0).mean())),
                                  hit=("code", lambda s: float((s == 1).mean())),
                                  stop=("code", lambda s: float((s == -1).mean()))).reset_index()
    out["share"] = out.n / df.date.nunique()
    return out
