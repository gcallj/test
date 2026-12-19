"""Eighth pre-registered batch (test 18): building the few-stock portfolio
for more return per unit of risk, on the B3 and in Sweden.

Written and committed before the first run, like strategy_search.py to
strategy_search7.py (tests 10 to 17). Every rule is reported, pass or fail.

Why. The user asked how much each strategy makes a year and to "look for
more alternatives to maximize risk-return". Tests 16 and 17 looked for
better ways to pick 3 or 5 stocks; this batch keeps the orders with the most
evidence and changes how the money is spread: more stocks, weights by risk,
cash while the market is in a downtrend, and exposure scaled to a target
volatility.

What is known already (tests 16 and 17, these years, these stocks). On the
B3 no rule passed in test 17 (bar 2.51); the best were the top 3 by 12-month
momentum (+18.3% a year over the yardstick, t 2.36) and by chance plus the
method's score (+16.9%, t 2.32), most of it in 2016–2020. In Sweden the top
5 by chance plus the method's score passed (+8.4%, t 2.04, bar 2.03), and
the market's score (low correlation) passed as a 35-stock portfolio in
tests 14 and 15 (t about 4). The index filter did not help the top 3 and 5
(test 17); no target and stop beat the current ones (test 17).

Rules, 21 per market, on test 16's trade (stop 1 x sigma x sqrt(20) below
the entry, target twice that above, exit at either or after 20 sessions,
0.55% a round trip), signals and eligible stocks:
  orders  combo   the mean of the percentile ranks of the engine's chance of
                  the target and of the market's score
          mom12   12-month momentum with the last month
          metodo  the market's score: 12-1 momentum on the B3, low
                  correlation with the equal-weight index in Sweden
  <o>_todas_8, <o>_todas_10          the 8 or the 10 best, equal weights   6
  <o>_mm200_10                       the 10 best among the stocks at or
                                     above their 200-session average, equal
                                     weights (the user's protection; in
                                     Sweden the market's score with it had
                                     test 17's best Sharpe ratio)           3
  <o>_todas_5_inv, <o>_todas_10_inv  the 5 or the 10 best, weights in
                                     inverse proportion to sigma (the same
                                     loss at the stop for each stock)       6
  <o>_todas_10_ind                   the 10 best, only when the market's
                                     index closed at or above its
                                     200-session average, else all in cash  3
  <o>_todas_10_vt                    the 10 best, with the share invested
                                     set to min(1, 15% / the annualized
                                     standard deviation of the 10-best
                                     rule's last 12 period returns), the
                                     rest in cash; fully invested until 12
                                     periods exist                          3
  When fewer stocks than slots are eligible, the empty slots are in cash.

  Every other rule takes every eligible stock (no filter).

Measure and pass mark: test 17's. Jensen's alpha of (rule - cash) on
(yardstick - cash), the yardstick being the same trade on every eligible
stock at equal weights, annualized, the median of the 20 grids, with its t.
A positive alpha means the rule raises the Sharpe ratio of money held in
the yardstick: it is the risk-return measure. Per market, one family of 81
(tests 16 and 17's 60 and these 21): Romano and Wolf's stepdown at 5% (one
side) on test 16's stationary bootstrap (mean block 6, 20,000 draws, seed
20261219), and alpha above zero in 2016–2020 and in 2021–2026. Promissor:
Benjamini and Hochberg at 10% and both halves. The 60 earlier rules are
judged again in the bigger family, so an approval of test 17 can be lost.

Reported, never a pass mark: each rule's compounded annual return, annual
volatility, Sharpe ratio over cash and worst fall (strategy_returns.py), for
2016–2026 and its halves, with the same for the yardstick, cash and the
index; the alpha against test 17's reference rule (B3 combo_todas_3, Sweden
combo_todas_5); costs doubled; the probability of backtest overfitting.

The dashboard, fixed now (the user's choice, with the approval of this
list, before the run): the strategy card shows the approved rule with the
highest Sharpe ratio (the median of the grids, 2016–2026); with none
approved, the rule it shows now (test 17's: Sweden the top 5 by chance plus
the method's score, the B3 the buying score above the 200-session average).

Seen before. Everything is in the years and among the stocks of tests 12 to
17, and the orders were chosen for their results there; with more slots the
picks overlap the earlier rules', so the family's bar rises less than with
new orders. A pass is in sample, among companies listed today.

Data: test 16's panels (B3 183,732 rows, 2,701 signal dates, 76 stocks;
Sweden 271,168 rows, 2,731 dates, 106 stocks), signals from 2016-01-04 to
2026-11-17, checked against the prices as in test 17. The code was run end
to end on two made-up markets of 30 stocks of random prices before this file
was committed (plumbing only).
"""

from __future__ import annotations

import argparse
import json
import math
import os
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

HOME = S7.HOME
START = S6.START
Z = S6.Z
COST = S6.COST
SEED = S6.SEED
SPLIT, FULL = S6.SPLIT, S6.FULL
REF = S7.REF
BETTER_T = S7.BETTER_T
ORDERS = ("combo", "mom12", "metodo")
NEW_RULES = (tuple(f"{o}_todas_{n}" for o in ORDERS for n in (8, 10))
             + tuple(f"{o}_mm200_10" for o in ORDERS)
             + tuple(f"{o}_todas_{n}_inv" for o in ORDERS for n in (5, 10))
             + tuple(f"{o}_todas_10_ind" for o in ORDERS)
             + tuple(f"{o}_todas_10_vt" for o in ORDERS))
RULES = S7.RULES + NEW_RULES
VT_TARGET = 0.15
VT_LOOKBACK = 12


def label(rule: str) -> str:
    if rule in S7.RULES:
        return S7.label(rule)
    parts = rule.split("_")
    o, f, n = parts[0], parts[1], parts[2]
    txt = f"{n} primeiras por {S7.SCORE_LABEL[o]}, {S6.FILTER_LABEL[f]}"
    extra = {"inv": ", pesos pelo inverso do risco", "ind": ", só com o índice acima da média de 200",
             "vt": ", exposição para 15% de volatilidade ao ano"}
    return txt + (extra.get(parts[3], "") if len(parts) > 3 else "")


# ---------------------------------------------------------------- rules

def base_picks(g: pd.DataFrame, o: str, n: int, f: str = "todas") -> tuple[pd.DataFrame, int]:
    """The n best of an order after a filter, as tests 16 and 17 pick them."""
    rule = f"{o}_{f}_{n}"
    return S6.picks(g, rule) if o in ("palvo", "ev", "metodo", "combo") else S7.picks(g, rule)


def picks(g: pd.DataFrame, rule: str) -> tuple[pd.DataFrame, int, np.ndarray]:
    """The stocks a rule buys from one date's rows, its number of slots and
    the weight of each stock (the rest of the money in cash). A _vt rule
    picks as its 10-best rule; its exposure is set in evaluate."""
    if rule in S7.RULES:
        h, n = S7.picks(g, rule)
        return h, n, np.full(len(h), 1.0 / n) if n else np.zeros(0)
    parts = rule.split("_")
    o, f, n = parts[0], parts[1], int(parts[2])
    mod = parts[3] if len(parts) > 3 else ""
    if mod == "ind" and not bool(g.idx_up.iloc[0]):
        return g.iloc[:0], n, np.zeros(0)
    h, n = base_picks(g, o, n, f)
    if mod == "inv" and len(h):
        w = 1.0 / h.sigma.to_numpy(float)
        return h, n, w / w.sum() * len(h) / n
    return h, n, np.full(len(h), 1.0 / n) if n else np.zeros(0)


def exposure(r: np.ndarray, target: float = VT_TARGET, look: int = VT_LOOKBACK) -> np.ndarray:
    """The share invested in each period: min(1, target / the annualized
    standard deviation of the previous `look` returns), 1 before that."""
    e = np.ones(len(r))
    for t in range(look, len(r)):
        sd = float(np.std(r[t - look:t], ddof=1)) * math.sqrt(R.PERIODS_PER_YEAR)
        e[t] = min(1.0, target / sd) if sd > 0 else 1.0
    return e


def _mask(dates, s, e) -> np.ndarray:
    m = np.ones(len(dates), bool)
    if s:
        m &= dates >= pd.Timestamp(s)
    if e:
        m &= dates < pd.Timestamp(e)
    return m


def evaluate(df: pd.DataFrame, index: pd.Series, cash_index: pd.Series, name: str):
    """Per grid: each rule's period returns (and with costs doubled), the
    yardstick, cash and the index; the alphas per period of the split; the
    bootstrap input; the codes of grid 0's trades."""
    by_date = {d: g for d, g in df.groupby("date")}
    ppy = R.PERIODS_PER_YEAR
    rows, boot, codes, grids = [], [], [], []
    for off in range(R.HOLD):
        dates = R.rebalance_dates(index, start=START, offset=off)
        dates = pd.DatetimeIndex([d for d in dates if d in by_date])
        cash = np.asarray(rates.period_cash(cash_index, index.index, dates, Z), float)
        yard = np.array([float(by_date[d].ret.mean()) for d in dates])
        per, per2 = {}, {}
        for rule in RULES:
            if rule.endswith("_vt"):
                continue
            rr, rr2 = [], []
            for d, c in zip(dates, cash):
                h, n, w = picks(by_date[d], rule)
                inv = float(w.sum())
                r = float((w * h.ret.to_numpy(float)).sum()) + (1.0 - inv) * c
                rr.append(r)
                rr2.append(r - inv * COST)
                if off == 0:
                    codes += [{"market": name, "rule": rule, "code": int(v)} for v in h.code]
            per[rule], per2[rule] = np.array(rr), np.array(rr2)
        for o in ORDERS:
            b = f"{o}_todas_10"
            e = exposure(per[b])
            per[f"{b}_vt"] = e * per[b] + (1.0 - e) * cash
            per2[f"{b}_vt"] = e * per2[b] + (1.0 - e) * cash
            if off == 0:
                codes += [dict(c, rule=f"{b}_vt") for c in codes if c["rule"] == b and c["market"] == name]
        if off == 0:
            codes += [{"market": name, "rule": "universo", "code": int(v)} for d in dates for v in by_date[d].code]
        for lab, s, e in SPLIT + (FULL,):
            m = _mask(dates, s, e)
            c, x = cash[m], yard[m]
            ref = per[REF[name]][m]
            for rule in ("universo",) + RULES:
                y = x if rule == "universo" else per[rule][m]
                y2 = x - COST if rule == "universo" else per2[rule][m]
                a, t, b = S.alpha_t(y - c, x - c)
                a2, t2, _ = S.alpha_t(y2 - c, x - COST - c)
                da, dt, _ = (np.nan, np.nan, np.nan) if rule in ("universo", REF[name]) else S.alpha_t(y - ref, x - c)
                rows.append({"market": name, "offset": off, "period": lab, "rule": rule, "alpha": a * ppy,
                             "alpha_t": t, "beta": b, "alpha_2x": a2 * ppy, "alpha_2x_t": t2, "vs_ref": da * ppy,
                             "vs_ref_t": dt, "mean": float(y.mean())})
        boot.append({"x": yard - cash, "y": np.vstack([per[r] - cash for r in RULES]), "date": dates.to_numpy()})
        grids.append((dates, {"universo": yard, "caixa": cash, "indice": SR.index_periods(index, dates), **per}))
    return pd.DataFrame(rows), boot, pd.DataFrame(codes), grids


def verdict(grid: pd.DataFrame, inf: dict, codes: pd.DataFrame, ret: pd.DataFrame) -> pd.DataFrame:
    t = grid.groupby(["market", "period", "rule"]).agg(
        alpha=("alpha", "median"), alpha_2x=("alpha_2x", "median"), vs_ref=("vs_ref", "median"),
        vs_ref_t=("vs_ref_t", "median"), mean=("mean", "median"))
    rt = ret.set_index(["market", "rule"])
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
            rows.append({"market": name, "rule": rule, "test": 16 if rule in S6.RULES else 17 if rule in S7.RULES else 18,
                         "label": label(rule), "alpha": alpha, "t": float(i["T"][j]), "t_needed": float(i["bar"][j]),
                         "p_rw": float(i["p_rw"][j]), "q_bh": float(i["q_bh"][j]), "alpha_h1": halves[0],
                         "alpha_h2": halves[1], "alpha_2x": get(FULL[0], "alpha_2x"), "vs_ref": get(FULL[0], "vs_ref"),
                         "vs_ref_t": get(FULL[0], "vs_ref_t"), "mean": get(FULL[0], "mean"),
                         **{k: float(r[k]) for k in ("cagr", "vol", "sharpe", "maxdd", "cagr_h1", "cagr_h2")},
                         "hit": rate(rule, 1), "stop": rate(rule, -1), "status": status, "reason": reason})
    v = pd.DataFrame(rows)
    v["better"] = (v.status == "aprovado") & (v.vs_ref_t >= BETTER_T)
    v["basis"] = False
    for name in inf:
        ok = v[(v.market == name) & (v.status == "aprovado")].sort_values("sharpe", ascending=False)
        if len(ok):
            v.loc[ok.index[0], "basis"] = True
    return v


def run(out: Path, workers: int = 8, fake: bool = False, draws: int = S4.BOOT,
        panel_path: Path = Path("output/strategy_search6/panel.pkl"), t17: Path | None = None) -> dict[str, pd.DataFrame]:
    grids_all, codes, inf, pbos, rets = [], [], {}, [], []
    for name in HOME:
        stocks, pool, scale, index, cash = S6.load(name, fake)
        df = S7.attach(S7.get_panel(name, index, workers, fake, panel_path), name, stocks, index)
        if not (df[f"code_{S7.BASE}"] == df.code).all():
            raise AssertionError(f"{name}: the trades moved since the panel")
        print(f"{name}: {len(df)} linhas, {df.date.nunique()} datas, {df.ticker.nunique()} ações", flush=True)
        grid, boot, cd, grids = evaluate(df, index, cash, name)
        grids_all.append(grid)
        codes.append(cd)
        inf[name] = S4.inference(boot, draws=draws, seed=SEED)
        pbos.append({"market": name, **S4.pbo(boot), "periods": inf[name]["periods"]})
        rets.append(SR.summary(grids, name, index))
        if t17 is not None and t17.exists():  # the 60 earlier rules must give test 17's t
            old = pd.read_csv(t17)
            old = old[old.market == name].set_index("rule").t
            mine = pd.Series(inf[name]["T"][:len(S7.RULES)], index=list(S7.RULES))
            if not np.allclose(mine.loc[old.index], old, rtol=0, atol=1e-9):
                raise AssertionError(f"{name}: the earlier rules' t differ from test 17's")
        del stocks, pool
    grid = pd.concat(grids_all, ignore_index=True)
    ret = pd.concat(rets, ignore_index=True)
    tabs = {"verdict": verdict(grid, inf, pd.concat(codes, ignore_index=True), ret), "returns": ret,
            "pbo": pd.DataFrame(pbos)}
    out.mkdir(parents=True, exist_ok=True)
    for k, v in tabs.items():
        v.to_csv(out / f"{k}.csv", index=False)
    return tabs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="output/strategy_search8")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument("--fake", action="store_true", help="made-up markets (dry run of the code only)")
    ap.add_argument("--draws", type=int, default=S4.BOOT)
    args = ap.parse_args()
    t17 = None if args.fake else Path("output/strategy_search7/verdict.csv")
    tabs = run(Path(args.out), args.workers, args.fake, args.draws, t17=t17)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_rows", 200)
    v = tabs["verdict"].sort_values(["market", "t"], ascending=[True, False])
    print(v[["market", "rule", "test", "alpha", "t", "t_needed", "alpha_h1", "alpha_h2", "cagr", "vol", "sharpe", "maxdd",
             "status", "basis"]].round(3).to_string())
    r = tabs["returns"]
    print(r[r.rule.isin(["universo", "caixa", "indice"])].round(3).to_string())
    print(tabs["pbo"].to_string())
    print(json.dumps({"out": args.out}))


if __name__ == "__main__":
    main()


# ---------------------------------------------------------------- for the dashboard, not part of the test

def history(df: pd.DataFrame, rule: str) -> pd.DataFrame:
    """How a rule did with each stock it bought, 2016–2026: every signal day
    of the panel (a day's trade is the 20-session trade bought at the next
    close, with the rule's plan), per stock the share of days it was bought,
    the mean trade after costs, the share that gained and that hit the target
    and the stop."""
    rows = []
    for d, g in df.groupby("date"):
        h, n, w = picks(g, rule)
        rows += [(r.ticker, float(r.ret), int(r.code)) for r in h.itertuples()]
    t = pd.DataFrame(rows, columns=["ticker", "ret", "code"])
    days = df.date.nunique()
    out = t.groupby("ticker").agg(n=("ret", "size"), mean=("ret", "mean"),
                                  win=("ret", lambda s: float((s > 0).mean())),
                                  hit=("code", lambda s: float((s == 1).mean())),
                                  stop=("code", lambda s: float((s == -1).mean()))).reset_index()
    out["share"] = out.n / days
    return out
