"""Eleventh pre-registered batch (test 21): ideas that helped the GA, tried
on the Swedish card's rule, and the price of the buy order for the next
session, on the B3 and in Sweden.

Written and committed before the first run, like strategy_search.py to
strategy_search10.py (tests 10 to 20). Every rule is reported, pass or fail.

Why. The user asked to keep looking for strategies useful in both markets,
"considering in part what was good in everything done in the GA", and which
price to put in the limit order of the next session. The GA (ga_run.py) is
a per-stock genetic search whose own logs report a negative alpha against
holding (-8% a year; -49% in a 90-day holdout) but a higher hit rate and a
smaller drawdown from a few risk controls, the genes promoted most often:
a pause after losses, momentum confirmation days, partial profit taking, a
volatility filter, a trailing stop, the Minervini stage gate and an entry
at a discount below the price. Each is tried here as one change to the
Swedish card's rule.

What is known already (tests 16 to 20, these years, these stocks). The card
in Sweden is test 20's t20_acao_analogos_stop: among the stocks that rose
more than cash over 252 sessions, the 5 best by the mean of the percentile
ranks of the engine's chance of the target and of the market's score,
weights in inverse proportion to sigma, the stop at the fall that 1 in 5 of
the similar situations exceeded, no target, 20 sessions: +16.7% a year in
2016-2026, Sharpe 0.89, t 2.79 against a bar of 2.12. On the B3 none of the
110 rules passed (bar 2.61). Buying on a pullback and the index filter hurt
in test 20; the stage and the 200-session average did not help in tests 16
and 17 (with the old plan).

Part 1. Eight rules per market, each the card's rule with one change:
  t21_confirma   only stocks whose close is above their close 5 sessions
                 back (the GA's momentum confirmation; test 20's pullback,
                 the opposite, hurt)
  t21_pausa      a stock this rule sold at its stop in its previous period
                 (the same grid of dates) is passed over this period: the
                 card's order over all its candidates, the next ones taking
                 its place (the GA's pause after a loss)
  t21_calmas     without the candidates whose sigma is above the 90th
                 percentile of the candidates' (the GA's volatility filter)
  t21_estagio    only stocks in Minervini's Stage 2, ideal or momentum (the
                 GA's buy stages)
  t21_topo       only stocks whose close is at least 75% of the highest high
                 of the last 252 sessions (Minervini's trend template: within
                 25% of the 52-week high)
  t21_rs         ordered by relative strength instead of the card's order:
                 0.4 x the 63-session return + 0.2 x the 126 + 0.2 x the 189
                 + 0.2 x the 252 (the RS rating the GA's stages use); the
                 same condition, weights and plan
  t21_parcial    half of each position sold at the similar situations'
                 target (test 20's analogos: the rise that 1 in 5 reached),
                 the other half held to the 20 sessions; one stop for both
                 (the GA's partial take)
  t21_movel      the stop follows the highest close since the entry at the
                 same distance, checked at the close: sold at the first close
                 at or below it (the GA's trailing stop); no target
  Measure and pass mark: test 20's. The yardstick is test 16's trade on
  every eligible stock; one family per market of 118 (tests 16 to 20's 110
  and these 8): Romano and Wolf at 5% (one side), the same bootstrap, and
  alpha above zero in 2016-2020 and in 2021-2026; promissor at 10% false
  discoveries and both halves. The 110 earlier rules must give test 20's t
  (checked in the run).

Part 2. The buy order, for the card's rule (Sweden's t20_acao_analogos_stop;
on the B3 the same rule, for information). The tests buy at the close after
the signal; here the order is set at the signal close c and sent for the
next session, with sigma_d the engine's daily volatility forecast:
  lim0_rep    limit at c; if not filled in the session, bought at its close
  lim05_rep   limit at c x exp(-0.5 sigma_d), the same fallback
  lim10_rep   limit at c x exp(-1 sigma_d), the same fallback
  lim0_so, lim05_so, lim10_so   the same limits with no fallback: an
              unfilled slot stays in cash for the period
  Fill: the session opens at or below the limit, filled at the open; else
  its low goes below the limit (touching it is not enough: the order may wait
  in the queue), filled at the limit; else not filled. A filled
  trade then follows the rule's plan from the session's close, as in the
  tests, plus the entry gain log(close / fill price) (negative when the
  price kept falling after the fill). Measure: Jensen's alpha of (variant -
  cash) on (the card's rule as tested - cash), annualized, the median of
  the 20 grids, with its t; per market, a family of 6: Romano and Wolf at
  5% (one side) and alpha above zero in both halves.
  Reported: the share filled, the mean entry gain when filled, and the mean
  trade of the missed ones.

Reported, never a pass mark: each rule's annual return, volatility, Sharpe,
worst fall and halves; its shares at the target and at the stop; the alpha
of the difference to the card's rule with its t; the probability of
backtest overfitting of the 118.

The dashboard, fixed now (with the approval of this list, before the run):
the Swedish card shows the approved rule with the highest Sharpe ratio of
the 118 (as after test 20); the B3's card stays test 19's. The order price
shown for each stock of the card is the approved entry with the highest
Sharpe ratio; with none approved, the card says to buy at the close (the
closing auction), as tested.

Seen before. Everything is in the years and among the stocks of tests 12 to
20; the base rule was chosen for its result in test 20, the GA's ideas for
their results in the GA's own in-sample sweeps. A pass is in sample, among
companies listed today.

Data: test 16's panels, test 20's columns and levels; the similar
situations' levels are computed again for every row some rule of tests 20
and 21 buys, and there the engine's chance of the target must equal the
panel's. The code was run end to end on two made-up markets of 30 stocks of
random prices before this file was committed (plumbing only).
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
from analysis.prob_engine import strategy_search10 as S10

HOME, START, Z, COST, SEED = S10.HOME, S10.START, S10.Z, S10.COST, S10.SEED
SPLIT, FULL = S10.SPLIT, S10.FULL
CARD = "t20_acao_analogos_stop"
N = 5
NEW_RULES = ("t21_confirma", "t21_pausa", "t21_calmas", "t21_estagio", "t21_topo", "t21_rs", "t21_parcial", "t21_movel")
RULES = S10.RULES + NEW_RULES
ENTRIES = ("lim0_rep", "lim05_rep", "lim10_rep", "lim0_so", "lim05_so", "lim10_so")
ENTRY_K = {"lim0": 0.0, "lim05": 0.5, "lim10": 1.0}
CALM_Q = 0.90
TOPO = 0.75
RS_W = ((63, 0.4), (126, 0.2), (189, 0.2), (252, 0.2))
COLS = {**S10.COLS, "parcial": ("ret_parcial", "code_analogos"), "movel": ("ret_movel", "code_movel")}

LABEL = {"t21_confirma": "só ações que subiram nos últimos 5 pregões",
         "t21_pausa": "pausa de um período depois de vender uma ação no stop",
         "t21_calmas": "sem o décimo mais volátil das candidatas",
         "t21_estagio": "só no estágio 2 de Minervini (ideal ou momento)",
         "t21_topo": "só ações a menos de 25% da máxima de 12 meses",
         "t21_rs": "ordem pela força relativa (3, 6, 9 e 12 meses)",
         "t21_parcial": "metade vendida no alvo das situações parecidas",
         "t21_movel": "stop móvel: sobe com o maior fechamento"}
ENTRY_LABEL = {"lim0_rep": "oferta no fechamento do sinal; sem execução, compra no fechamento",
               "lim05_rep": "oferta 0,5 desvio diário abaixo; sem execução, compra no fechamento",
               "lim10_rep": "oferta 1 desvio diário abaixo; sem execução, compra no fechamento",
               "lim0_so": "oferta no fechamento do sinal; sem execução, fica no caixa",
               "lim05_so": "oferta 0,5 desvio diário abaixo; sem execução, fica no caixa",
               "lim10_so": "oferta 1 desvio diário abaixo; sem execução, fica no caixa"}


def label(rule: str) -> str:
    if rule in S10.RULES:
        return S10.label(rule)
    return S10.label(CARD) + "; " + LABEL[rule]


def plan_of(rule: str) -> str:
    if rule in S10.RULES:
        return S10.parts(rule)[1]
    return {"t21_parcial": "parcial", "t21_movel": "movel"}.get(rule, "analogos_stop")


# ---------------------------------------------------------------- the panel's new columns

def add_columns(df: pd.DataFrame, stocks: dict) -> pd.DataFrame:
    """up5 (the close above the close 5 sessions back), rs (the relative
    strength), topo (the close over the highest high of 252 sessions), and the
    next session's open, low and close over the signal close, in logs."""
    df = df.copy()
    days = df.date.to_numpy().astype("datetime64[D]").astype(np.int64)
    new = {k: np.full(len(df), np.nan) for k in ("rs", "topo", "o1", "l1", "c1")}
    up5 = np.zeros(len(df), bool)
    for t, rows in df.groupby("ticker", sort=False).indices.items():
        a = stocks[t]
        i = pd.Index(a.day).get_indexer(days[rows])
        px = a.px
        c, h = px["Close"].to_numpy(float), px["High"].to_numpy(float)
        up5[rows] = c[i] > np.where(i >= 5, c[np.maximum(i - 5, 0)], np.inf)
        new["rs"][rows] = sum(w * (c[i] / np.where(i >= k, c[np.maximum(i - k, 0)], np.nan) - 1.0) for k, w in RS_W)
        hi = pd.Series(h).rolling(252, min_periods=252).max().to_numpy()
        new["topo"][rows] = c[i] / hi[i]
        new["o1"][rows] = np.log(px["Open"].to_numpy(float)[i + 1] / c[i])
        new["l1"][rows] = np.log(px["Low"].to_numpy(float)[i + 1] / c[i])
        new["c1"][rows] = np.log(c[i + 1] / c[i])
    df["up5"] = up5
    for k, v in new.items():
        df[k] = v
    return df


def candidates(g: pd.DataFrame, rule: str) -> pd.DataFrame:
    """The card's candidates (12 months above cash) with the rule's extra
    condition; t21_pausa's skip is applied in evaluate."""
    h = S10.candidates(g, "acao")
    if rule == "t21_confirma":
        return h[h.up5.astype(bool).to_numpy()]
    if rule == "t21_calmas" and len(h):
        return h[h.sigma.to_numpy(float) <= np.quantile(h.sigma.to_numpy(float), CALM_Q)]
    if rule == "t21_estagio":
        return h[h.stage.isin(S6.BUY_STAGES).to_numpy()]
    if rule == "t21_topo":
        return h[h.topo.to_numpy(float) >= TOPO]
    return h


def picks(g: pd.DataFrame, rule: str, skip: frozenset = frozenset()) -> tuple[pd.DataFrame, int, np.ndarray]:
    """The stocks a rule buys from one date's rows, its slots and weights."""
    if rule in S10.RULES:
        return S10.picks(g, rule)
    h = candidates(g, rule)
    if rule == "t21_pausa":  # the card's order over every candidate, the paused ones passed over
        if not len(h):
            return h, N, np.zeros(0)
        o = S6.picks(h, f"combo_todas_{len(h)}")[0]
        o = o[~o.ticker.isin(skip)].head(N)
        w = 1.0 / o.sigma.to_numpy(float)
        return o, N, w / w.sum() * len(o) / N
    if rule == "t21_rs":
        h = h[np.isfinite(h.rs.to_numpy(float))]
        if not len(h):
            return h, N, np.zeros(0)
        h = h.assign(_k=h.rs.to_numpy(float)).sort_values(["_k", "ticker"], ascending=[False, True]).head(N)
        w = 1.0 / h.sigma.to_numpy(float)
        return h, N, w / w.sum() * len(h) / N
    if not len(h):
        return h, N, np.zeros(0)
    return S8.picks(h, "combo_todas_5_inv")


# ---------------------------------------------------------------- the analogs and the new plans

def analog_items(df: pd.DataFrame) -> list:
    """Per signal date, every stock some rule of tests 20 and 21 may buy (for
    t21_pausa, the card's 10 best, which hold its 5 after any skip)."""
    t20 = dict(S10.analog_items(df))
    items = []
    for d, g in df.groupby("date"):
        ts = set(t20.get(d, []))
        for rule in NEW_RULES:
            if rule == "t21_pausa":
                h = S10.candidates(g, "acao")
                if len(h):
                    ts.update(S6.picks(h, "combo_todas_10")[0].ticker)
            else:
                ts.update(picks(g, rule)[0].ticker)
        if ts:
            items.append((d, sorted(ts)))
    return items


def analogs(df: pd.DataFrame, items: list, name: str, workers: int, fake: bool) -> pd.DataFrame:
    """S10.analogs for a given list of (date, tickers)."""
    n_chunks = max(1, workers * 6)
    chunks = [items[k::n_chunks] for k in range(n_chunks)]
    if workers <= 1:
        S10._init(name, fake)
        out = [S10._worker(c) for c in chunks]
    else:
        with get_context("spawn").Pool(workers, initializer=S10._init, initargs=(name, fake)) as p:
            out = list(p.imap_unordered(S10._worker, chunks))
    lv = pd.DataFrame([r for part in out for r in part], columns=["date", "ticker", "an_tgt", "an_stp", "p_alvo_check"])
    j = lv.merge(df[["date", "ticker", "p_alvo"]], on=["date", "ticker"])
    if len(j) != sum(len(t) for _, t in items) or not np.allclose(j.p_alvo_check, j.p_alvo, rtol=0, atol=1e-12):
        raise AssertionError(f"{name}: the engine's analogs moved since the panel")
    return lv.drop(columns="p_alvo_check")


def trailing(ret_path: np.ndarray, stp: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(log result, code) of a stop that follows the highest close since the
    entry at the distance stp, checked at each close; -1 when it sold there,
    0 at the end of the term."""
    run = np.maximum.accumulate(np.maximum(ret_path, 0.0), axis=1)
    hit = ret_path <= run - stp[:, None]
    first = np.where(hit.any(axis=1), hit.argmax(axis=1), ret_path.shape[1] - 1)
    res = ret_path[np.arange(len(ret_path)), first]
    return res, np.where(hit.any(axis=1), -1, 0).astype(np.int8)


def add_plans(df: pd.DataFrame, stocks: dict) -> pd.DataFrame:
    """ret_parcial (half analogos, half analogos_stop) and ret_movel and
    code_movel (the trailing stop) on the rows with the analogs' levels."""
    df = df.copy()
    df["ret_parcial"] = 0.5 * (df.ret_analogos.to_numpy(float) + df.ret_analogos_stop.to_numpy(float))
    df["ret_movel"] = np.nan
    df["code_movel"] = np.zeros(len(df), np.int8)
    have = np.isfinite(df.stp_analogos.to_numpy(float))
    days = df.date.to_numpy().astype("datetime64[D]").astype(np.int64)
    for t, rows in df[have].groupby("ticker", sort=False).indices.items():
        rows = np.flatnonzero(have)[rows]
        a = stocks[t]
        i = pd.Index(a.day).get_indexer(days[rows])
        res, code = trailing(np.asarray(a.ret[i + 1], float)[:, :Z], df.stp_analogos.to_numpy(float)[rows])
        df.loc[rows, "ret_movel"] = np.expm1(res) - COST
        df.loc[rows, "code_movel"] = code
    return df


def entry(row_o1, row_l1, row_c1, sigma, k: float):
    """(filled, gain) of a limit at exp(-k sigma) under the signal close, for
    the next session's open, low and close in logs: filled at the open when it
    opens at or below the limit, else at the limit when the low goes below it;
    the gain is log(close / fill)."""
    lim = -k * np.asarray(sigma, float)
    o1, l1, c1 = (np.asarray(x, float) for x in (row_o1, row_l1, row_c1))
    at_open = o1 <= lim
    filled = at_open | (l1 < lim)
    fill = np.where(at_open, o1, lim)
    return filled, np.where(filled, c1 - fill, 0.0)


def entry_return(ret: np.ndarray, gain: np.ndarray) -> np.ndarray:
    """The trade's return after costs with the entry gain added in logs."""
    return (1.0 + ret + COST) * np.exp(gain) - 1.0 - COST


# ---------------------------------------------------------------- the test

def evaluate(df: pd.DataFrame, index: pd.Series, cash_index: pd.Series, name: str):
    """Test 20's evaluate with the 118 rules, t21_pausa's skip carried along
    each grid, and part 2's six entries of the card's rule."""
    by_date = {d: g for d, g in df.groupby("date")}
    ppy = R.PERIODS_PER_YEAR
    rows, boot, boot2, codes, grids, rows2, fills = [], [], [], [], [], [], []
    for off in range(R.HOLD):
        dates = R.rebalance_dates(index, start=START, offset=off)
        dates = pd.DatetimeIndex([d for d in dates if d in by_date])
        cash = np.asarray(rates.period_cash(cash_index, index.index, dates, Z), float)
        yard = np.array([float(by_date[d].ret.mean()) for d in dates])
        per, per2 = {}, {}
        ent = {e: [] for e in ENTRIES}
        for rule in RULES:
            if rule.endswith("_vt"):
                continue
            rc, cc = COLS[plan_of(rule)]
            rr, rr2, skip = [], [], frozenset()
            for d, c in zip(dates, cash):
                h, n, w = picks(by_date[d], rule, skip)
                inv = float(w.sum())
                x = h[rc].to_numpy(float)
                if not np.isfinite(x).all():
                    raise AssertionError(f"{name} {rule} {d.date()}: a trade without its plan's result")
                r = float((w * x).sum()) + (1.0 - inv) * c
                rr.append(r)
                rr2.append(r - inv * COST)
                if rule == "t21_pausa":
                    skip = frozenset(h.ticker[h.code_analogos_stop.to_numpy() == -1])
                if rule == CARD:
                    base = h.ret_analogos_stop.to_numpy(float)
                    for e in ENTRIES:
                        k, fb = ENTRY_K[e.rsplit("_", 1)[0]], e.endswith("_rep")
                        filled, gain = entry(h.o1, h.l1, h.c1, h.sigma, k)
                        y = entry_return(base, gain)
                        if fb:
                            ent[e].append(float((w * np.where(filled, y, base)).sum()) + (1.0 - inv) * c)
                        else:
                            ent[e].append(float((w * np.where(filled, y, 0.0)).sum()) + (1.0 - float(w[filled].sum())) * c)
                        if off == 0:
                            fills += [{"market": name, "entry": e, "filled": bool(f), "gain": float(g), "trade": float(b)}
                                      for f, g, b in zip(filled, gain, base)]
                if off == 0:
                    codes += [{"market": name, "rule": rule, "code": int(v)} for v in h[cc]]
            per[rule], per2[rule] = np.array(rr), np.array(rr2)
        for o in S8.ORDERS:
            b = f"{o}_todas_10"
            e = S8.exposure(per[b])
            per[f"{b}_vt"] = e * per[b] + (1.0 - e) * cash
            per2[f"{b}_vt"] = e * per2[b] + (1.0 - e) * cash
            if off == 0:
                codes += [dict(c, rule=f"{b}_vt") for c in codes if c["rule"] == b and c["market"] == name]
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
                rows.append({"market": name, "offset": off, "period": lab, "rule": rule, "alpha": a * ppy, "alpha_t": t,
                             "beta": b, "alpha_2x": a2 * ppy, "alpha_2x_t": t2, "vs_card": da * ppy, "vs_card_t": dt,
                             "mean": float(y.mean())})
            for en in ENTRIES:
                y = np.array(ent[en])[m]
                a, t, _ = S.alpha_t(y - c, ref - c)
                rows2.append({"market": name, "offset": off, "period": lab, "entry": en, "alpha": a * ppy, "alpha_t": t,
                              "mean": float(y.mean())})
        boot.append({"x": yard - cash, "y": np.vstack([per[r] - cash for r in RULES]), "date": dates.to_numpy()})
        boot2.append({"x": per[CARD] - cash, "y": np.vstack([np.array(ent[e]) - cash for e in ENTRIES]), "date": dates.to_numpy()})
        grids.append((dates, {"universo": yard, "caixa": cash, "indice": SR.index_periods(index, dates), **per,
                              **{f"entrada_{e}": np.array(ent[e]) for e in ENTRIES}}))
    return pd.DataFrame(rows), boot, pd.DataFrame(codes), grids, pd.DataFrame(rows2), boot2, pd.DataFrame(fills)


def verdict(grid: pd.DataFrame, inf: dict, codes: pd.DataFrame, ret: pd.DataFrame) -> pd.DataFrame:
    t = grid.groupby(["market", "period", "rule"]).agg(alpha=("alpha", "median"), alpha_2x=("alpha_2x", "median"),
                                                       vs_card=("vs_card", "median"), vs_card_t=("vs_card_t", "median"))
    rt = ret.set_index(["market", "rule"])
    out = []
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
            r = rt.loc[(name, rule)]
            test = 21 if rule in NEW_RULES else 20 if rule in S10.NEW_RULES else 18 if rule in S8.NEW_RULES else 17 if rule in S7.NEW_RULES else 16
            out.append({"market": name, "rule": rule, "test": test, "label": label(rule), "plan": plan_of(rule), "alpha": alpha,
                        "t": float(i["T"][j]), "t_needed": float(i["bar"][j]), "p_rw": float(i["p_rw"][j]), "q_bh": float(i["q_bh"][j]),
                        "alpha_h1": halves[0], "alpha_h2": halves[1], "alpha_2x": get(FULL[0], "alpha_2x"),
                        "vs_card": get(FULL[0], "vs_card"), "vs_card_t": get(FULL[0], "vs_card_t"),
                        **{k: float(r[k]) for k in ("cagr", "vol", "sharpe", "maxdd", "cagr_h1", "cagr_h2")},
                        "hit": rate(rule, 1), "stop": rate(rule, -1), "status": status})
    v = pd.DataFrame(out)
    v["basis"] = False
    for name in inf:
        ok = v[(v.market == name) & (v.status == "aprovado")].sort_values("sharpe", ascending=False)
        if len(ok):
            v.loc[ok.index[0], "basis"] = True
    return v


def entry_verdict(grid2: pd.DataFrame, inf2: dict, fills: pd.DataFrame, ret: pd.DataFrame) -> pd.DataFrame:
    t = grid2.groupby(["market", "period", "entry"]).agg(alpha=("alpha", "median"), mean=("mean", "median"))
    rt = ret.set_index(["market", "rule"])
    out = []
    for name, i in inf2.items():
        for j, e in enumerate(ENTRIES):
            get = lambda p: float(t.loc[(name, p, e), "alpha"]) if (name, p, e) in t.index else np.nan
            halves = [get(lab) for lab, _, _ in SPLIT]
            ok = all(h > 0 for h in halves)
            rw, fdr = bool(i["p_rw"][j] <= S4.FWER), bool(i["q_bh"][j] <= S4.FDR)
            f = fills[(fills.market == name) & (fills.entry == e)]
            r = rt.loc[(name, f"entrada_{e}")]
            out.append({"market": name, "entry": e, "label": ENTRY_LABEL[e], "alpha": get(FULL[0]), "t": float(i["T"][j]),
                        "t_needed": float(i["bar"][j]), "alpha_h1": halves[0], "alpha_h2": halves[1],
                        **{k: float(r[k]) for k in ("cagr", "vol", "sharpe", "maxdd")},
                        "filled": float(f.filled.mean()) if len(f) else np.nan,
                        "gain_filled": float(f[f.filled].gain.mean()) if f.filled.any() else np.nan,
                        "missed_trade": float(f[~f.filled].trade.mean()) if (~f.filled).any() else np.nan,
                        "status": "aprovado" if rw and ok else "promissor" if fdr and ok else "não passou"})
    v = pd.DataFrame(out)
    v["basis"] = False
    for name in inf2:
        ok = v[(v.market == name) & (v.status == "aprovado")].sort_values("sharpe", ascending=False)
        if len(ok):
            v.loc[ok.index[0], "basis"] = True
    return v


def panel11(name: str, workers: int, fake: bool = False, panel_path: Path = Path("output/strategy_search6/panel.pkl")):
    stocks, pool, scale, index, cash = S6.load(name, fake)
    df = S7.attach(S7.get_panel(name, index, workers, fake, panel_path), name, stocks, index)
    if not (df[f"code_{S7.BASE}"] == df.code).all():
        raise AssertionError(f"{name}: the trades moved since the panel")
    df = add_columns(S10.add_columns(df, stocks, index, cash), stocks)
    items = analog_items(df)
    df = add_plans(S10.add_analogs(df, stocks, analogs(df, items, name, workers, fake)), stocks)
    return df, stocks, index, cash, sum(len(t) for _, t in items)


def run(out: Path, workers: int = 8, fake: bool = False, draws: int = S4.BOOT, t20: Path | None = None) -> dict:
    grids_all, codes, inf, inf2, pbos, rets, g2s, fills_all = [], [], {}, {}, [], [], [], []
    for name in HOME:
        df, stocks, index, cash, n_lv = panel11(name, workers, fake)
        print(f"{name}: {len(df)} linhas, {df.date.nunique()} datas, {n_lv} com os níveis dos análogos", flush=True)
        grid, boot, cd, grids, g2, boot2, fills = evaluate(df, index, cash, name)
        grids_all.append(grid)
        codes.append(cd)
        g2s.append(g2)
        fills_all.append(fills)
        inf[name] = S4.inference(boot, draws=draws, seed=SEED)
        inf2[name] = S4.inference(boot2, draws=draws, seed=SEED)
        pbos.append({"market": name, **S4.pbo(boot), "periods": inf[name]["periods"]})
        rets.append(SR.summary(grids, name, index))
        if t20 is not None and t20.exists():  # the 110 earlier rules must give test 20's t
            old = pd.read_csv(t20)
            old = old[old.market == name].set_index("rule").t
            mine = pd.Series(inf[name]["T"][:len(S10.RULES)], index=list(S10.RULES))
            if not np.allclose(mine.loc[old.index], old, rtol=0, atol=1e-9):
                raise AssertionError(f"{name}: the earlier rules' t differ from test 20's")
        del stocks, df
    ret = pd.concat(rets, ignore_index=True)
    tabs = {"verdict": verdict(pd.concat(grids_all, ignore_index=True), inf, pd.concat(codes, ignore_index=True), ret),
            "entries": entry_verdict(pd.concat(g2s, ignore_index=True), inf2, pd.concat(fills_all, ignore_index=True), ret),
            "returns": ret, "pbo": pd.DataFrame(pbos)}
    out.mkdir(parents=True, exist_ok=True)
    for k, v in tabs.items():
        v.to_csv(out / f"{k}.csv", index=False)
    return tabs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="output/strategy_search11")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument("--fake", action="store_true", help="made-up markets (dry run of the code only)")
    ap.add_argument("--draws", type=int, default=S4.BOOT)
    args = ap.parse_args()
    t20 = None if args.fake else Path("output/strategy_search10/verdict.csv")
    tabs = run(Path(args.out), args.workers, args.fake, args.draws, t20=t20)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_rows", 300)
    v = tabs["verdict"]
    v = v[v.rule.isin(NEW_RULES + (CARD,))].sort_values(["market", "t"], ascending=[True, False])
    print(v[["market", "rule", "alpha", "t", "t_needed", "alpha_h1", "alpha_h2", "cagr", "vol", "sharpe", "maxdd", "hit", "stop",
             "vs_card", "vs_card_t", "status", "basis"]].round(3).to_string())
    print(tabs["entries"].round(4).to_string())
    print(tabs["pbo"].to_string())
    print(json.dumps({"out": args.out}))


if __name__ == "__main__":
    main()


# ---------------------------------------------------------------- for the dashboard, not part of the test

def today_extra(stocks: dict) -> pd.DataFrame:
    """At each stock's last close: up5, topo and rs as in add_columns."""
    rows = []
    for t, a in stocks.items():
        c, h = a.px["Close"].to_numpy(float), a.px["High"].to_numpy(float)
        i = len(c) - 1
        if i < 252:
            continue
        rs = sum(w * (c[i] / c[i - k] - 1.0) for k, w in RS_W)
        rows.append({"ticker": t, "up5": bool(c[i] > c[i - 5]), "topo": float(c[i] / np.max(h[i - 251:i + 1])), "rs": float(rs)})
    return pd.DataFrame(rows)


def history(df: pd.DataFrame, rule: str) -> pd.DataFrame:
    """S10.history for the rules of this test (t21_pausa's skip carried along
    the dates of grid 0 is not tracked here: every signal day, as S10)."""
    rc, cc = COLS[plan_of(rule)]
    rows = []
    for d, g in df.groupby("date"):
        h, n, w = picks(g, rule)
        rows += [(r, float(x), int(c)) for r, x, c in zip(h.ticker, h[rc], h[cc])]
    t = pd.DataFrame(rows, columns=["ticker", "ret", "code"])
    out = t.groupby("ticker").agg(n=("ret", "size"), mean=("ret", "mean"), win=("ret", lambda s: float((s > 0).mean())),
                                  hit=("code", lambda s: float((s == 1).mean())),
                                  stop=("code", lambda s: float((s == -1).mean()))).reset_index()
    out["share"] = out.n / df.date.nunique()
    return out
