"""Fourteenth pre-registered batch (test 24): the GA's approved ideas
combined with the trailing stop, and the stop's width, on the B3 and in
Sweden.

Written and committed before the first run, like strategy_search.py to
strategy_search13.py (tests 10 to 23). Every rule is reported, pass or fail.

Why. The user asked to keep looking, until midnight, for strategies useful
in both markets, considering in part what was good in the GA. Test 21 tried
the GA's ideas one at a time on the Swedish card's rule: five passed in
Sweden (the trailing stop, half sold at the target, a pause after a stop,
near the 12-month high, without the most volatile), and the trailing stop
went to the card (t21_movel). Here the others are tried together with the
trailing stop, and the stop at other widths.

The base, t21_movel: among the stocks that rose more than cash over 252
sessions, the 5 best by the mean of the percentile ranks of the engine's
chance of the target and of the market's score, weights in inverse
proportion to sigma, a stop at the fall that 1 in 5 of the similar
situations exceeded that follows the highest close since the entry
(checked at the close), no target, 20 sessions: +16.3% a year in Sweden in
2016-2026, Sharpe 0.91.

The 8 rules (each is t21_movel with the change):
  t24_movel_pausa    a stock this rule sold at its trailing stop in its
                     previous period (the same grid of dates) is passed
                     over this period, the next ones taking its place
  t24_movel_topo     only stocks whose close is at least 75% of the highest
                     high of the last 252 sessions
  t24_movel_calmas   without the candidates whose sigma is above the 90th
                     percentile of the candidates'
  t24_movel_topo_calmas   both conditions
  t24_movel_tudo     both conditions and the pause
  t24_parcial_movel  half of each position sold at the similar situations'
                     target (the rise 1 in 5 reached), the other half held
                     with the trailing stop
  t24_movel_largo    the trailing stop 1.5 times as far
  t24_movel_curto    the trailing stop 0.75 times as far
  Measure and pass mark: test 21's. The yardstick is test 16's trade on
  every eligible stock; one family per market of 126 (tests 16 to 21's 118
  and these 8): Romano and Wolf at 5% (one side), the same bootstrap, and
  alpha above zero in 2016-2020 and in 2021-2026; promissor at 10% false
  discoveries and both halves. The 118 earlier rules are run again on the
  day's prices (one session more than test 21's, and Yahoo's revisions), so
  their t may move a little from test 21's.

Reported, never a pass mark: each rule's annual return, volatility, Sharpe,
worst fall and halves; its shares at the target and at the stop; the alpha
of the difference to t21_movel with its t; the probability of backtest
overfitting of the 126.

The dashboard, fixed now (with the approval of this list, before the run):
the Swedish card shows the approved rule with the highest Sharpe ratio of
the 126, as after tests 20 and 21; the B3's card stays test 22's
allocation. The buy order stays test 23's.

Seen before. Everything is in the years and among the stocks of tests 16 to
23; the ideas were chosen for their results in test 21, so a pass here is
less of a surprise than a pass there. A pass is in sample, among companies
listed today.

Data: test 21's panels (test 16's rows with tests 20's and 21's columns and
plans); the similar situations' levels are computed for every row some rule
of tests 20, 21 and 24 buys. The code was run end to end on two made-up
markets of 30 stocks of random prices before this file was committed
(plumbing only).
"""

from __future__ import annotations

import argparse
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
from analysis.prob_engine import strategy_search8 as S8
from analysis.prob_engine import strategy_search10 as S10
from analysis.prob_engine import strategy_search11 as S11

HOME, START, Z, COST, SEED = S11.HOME, S11.START, S11.Z, S11.COST, S11.SEED
SPLIT, FULL = S11.SPLIT, S11.FULL
BASE = "t21_movel"
N = S11.N
NEW_RULES = ("t24_movel_pausa", "t24_movel_topo", "t24_movel_calmas", "t24_movel_topo_calmas", "t24_movel_tudo",
             "t24_parcial_movel", "t24_movel_largo", "t24_movel_curto")
RULES = S11.RULES + NEW_RULES
LABEL = {"t24_movel_pausa": "stop móvel; pula a ação vendida no stop no período anterior",
         "t24_movel_topo": "stop móvel; só ações a até 25% da máxima de 12 meses",
         "t24_movel_calmas": "stop móvel; sem as 10% mais agitadas",
         "t24_movel_topo_calmas": "stop móvel; perto da máxima e sem as mais agitadas",
         "t24_movel_tudo": "stop móvel; perto da máxima, sem as mais agitadas e com pausa",
         "t24_parcial_movel": "metade vendida no alvo das situações parecidas, metade com stop móvel",
         "t24_movel_largo": "stop móvel 1,5 vez mais longe",
         "t24_movel_curto": "stop móvel 0,75 vez a distância"}
PLANS = {"t24_parcial_movel": "parcial_movel", "t24_movel_largo": "movel15", "t24_movel_curto": "movel075"}
COLS = {**S11.COLS, "parcial_movel": ("ret_parcial_movel", "code_movel"), "movel15": ("ret_movel15", "code_movel15"),
        "movel075": ("ret_movel075", "code_movel075")}
PAUSE = {"t21_pausa": "code_analogos_stop", "t24_movel_pausa": "code_movel", "t24_movel_tudo": "code_movel"}


def label(rule: str) -> str:
    if rule in S11.RULES:
        return S11.label(rule)
    return S10.label(S11.CARD).split("; ")[0] + "; " + LABEL[rule]


def plan_of(rule: str) -> str:
    if rule in S11.RULES:
        return S11.plan_of(rule)
    return PLANS.get(rule, "movel")


def candidates(g: pd.DataFrame, rule: str) -> pd.DataFrame:
    h = S10.candidates(g, "acao")
    if not len(h):
        return h
    topo = rule in ("t24_movel_topo", "t24_movel_topo_calmas", "t24_movel_tudo")
    calm = rule in ("t24_movel_calmas", "t24_movel_topo_calmas", "t24_movel_tudo")
    if calm:  # the 90th percentile of all the candidates' sigma, as in test 21
        h = h[h.sigma.to_numpy(float) <= np.quantile(h.sigma.to_numpy(float), S11.CALM_Q)]
    if topo:
        h = h[h.topo.to_numpy(float) >= S11.TOPO]
    return h


def picks(g: pd.DataFrame, rule: str, skip: frozenset = frozenset()) -> tuple[pd.DataFrame, int, np.ndarray]:
    """The stocks a rule buys from one date's rows, its slots and weights."""
    if rule in S11.RULES:
        return S11.picks(g, rule, skip)
    h = candidates(g, rule)
    if not len(h):
        return h, N, np.zeros(0)
    if rule in PAUSE:  # the card's order over every candidate, the paused ones passed over
        o = S6.picks(h, f"combo_todas_{len(h)}")[0]
        o = o[~o.ticker.isin(skip)].head(N)
        w = 1.0 / o.sigma.to_numpy(float)
        return o, N, w / w.sum() * len(o) / N
    return S8.picks(h, "combo_todas_5_inv")


def analog_items(df: pd.DataFrame) -> list:
    """Test 21's rows and every stock a rule of this test may buy (for the
    pauses, the 10 best of its candidates, which hold its 5 after any skip)."""
    t21 = dict(S11.analog_items(df))
    items = []
    for d, g in df.groupby("date"):
        ts = set(t21.get(d, []))
        for rule in NEW_RULES:
            if rule in PAUSE:
                h = candidates(g, rule)
                if len(h):
                    ts.update(S6.picks(h, f"combo_todas_{min(10, len(h))}")[0].ticker)
            else:
                ts.update(picks(g, rule)[0].ticker)
        if ts:
            items.append((d, sorted(ts)))
    return items


def add_plans(df: pd.DataFrame, stocks: dict) -> pd.DataFrame:
    """Test 21's plans and this test's: half at the target and half with the
    trailing stop, and the trailing stop at 1.5 and 0.75 times the distance."""
    df = S11.add_plans(df, stocks)
    df["ret_parcial_movel"] = 0.5 * (df.ret_analogos.to_numpy(float) + df.ret_movel.to_numpy(float))
    for k, m in (("movel15", 1.5), ("movel075", 0.75)):
        df[f"ret_{k}"] = np.nan
        df[f"code_{k}"] = np.zeros(len(df), np.int8)
    have = np.isfinite(df.stp_analogos.to_numpy(float))
    days = df.date.to_numpy().astype("datetime64[D]").astype(np.int64)
    for t, rows in df[have].groupby("ticker", sort=False).indices.items():
        rows = np.flatnonzero(have)[rows]
        a = stocks[t]
        i = pd.Index(a.day).get_indexer(days[rows])
        path = np.asarray(a.ret[i + 1], float)[:, :Z]
        for k, m in (("movel15", 1.5), ("movel075", 0.75)):
            res, code = S11.trailing(path, m * df.stp_analogos.to_numpy(float)[rows])
            df.loc[rows, f"ret_{k}"] = np.expm1(res) - COST
            df.loc[rows, f"code_{k}"] = code
    return df


def panel14(name: str, workers: int, fake: bool = False, panel_path: Path = Path("output/strategy_search6/panel.pkl")):
    stocks, pool, scale, index, cash = S6.load(name, fake)
    df = S7.checked_panel(name, stocks, index, workers, fake, panel_path)
    if not (df[f"code_{S7.BASE}"] == df.code).all():
        raise AssertionError(f"{name}: the trades moved since the panel")
    df = S11.add_columns(S10.add_columns(df, stocks, index, cash), stocks)
    items = analog_items(df)
    df = add_plans(S10.add_analogs(df, stocks, S11.analogs(df, items, name, workers, fake)), stocks)
    return df, stocks, index, cash


def evaluate(df: pd.DataFrame, index: pd.Series, cash_index: pd.Series, name: str):
    """Test 21's evaluate with the 126 rules and each pause carried along its grid."""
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
                if rule in PAUSE:
                    skip = frozenset(h.ticker[h[PAUSE[rule]].to_numpy() == -1])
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
            ref = per[BASE][m]
            for rule in ("universo",) + RULES:
                y = x if rule == "universo" else per[rule][m]
                y2 = x - COST if rule == "universo" else per2[rule][m]
                a, t, b = S.alpha_t(y - c, x - c)
                a2, t2, _ = S.alpha_t(y2 - c, x - COST - c)
                da, dt, _ = (np.nan, np.nan, np.nan) if rule in ("universo", BASE) else S.alpha_t(y - ref, x - c)
                rows.append({"market": name, "offset": off, "period": lab, "rule": rule, "alpha": a * ppy, "alpha_t": t,
                             "beta": b, "alpha_2x": a2 * ppy, "alpha_2x_t": t2, "vs_base": da * ppy, "vs_base_t": dt,
                             "mean": float(y.mean())})
        boot.append({"x": yard - cash, "y": np.vstack([per[r] - cash for r in RULES]), "date": dates.to_numpy()})
        grids.append((dates, {"universo": yard, "caixa": cash, "indice": SR.index_periods(index, dates), **per}))
    return pd.DataFrame(rows), boot, pd.DataFrame(codes), grids


def verdict(grid: pd.DataFrame, inf: dict, codes: pd.DataFrame, ret: pd.DataFrame) -> pd.DataFrame:
    t = grid.groupby(["market", "period", "rule"]).agg(alpha=("alpha", "median"), vs_base=("vs_base", "median"),
                                                       vs_base_t=("vs_base_t", "median"))
    rt = ret.set_index(["market", "rule"])
    out = []
    for name, i in inf.items():
        c = codes[codes.market == name]
        rate = lambda rule, v: float((c[c.rule == rule].code == v).mean()) if (c.rule == rule).any() else np.nan
        for j, rule in enumerate(RULES):
            get = lambda p, col: float(t.loc[(name, p, rule), col]) if (name, p, rule) in t.index else np.nan
            halves = [get(lab, "alpha") for lab, _, _ in SPLIT]
            ok = all(h > 0 for h in halves)
            rw, fdr = bool(i["p_rw"][j] <= S4.FWER), bool(i["q_bh"][j] <= S4.FDR)
            r = rt.loc[(name, rule)]
            test = (24 if rule in NEW_RULES else 21 if rule in S11.NEW_RULES else 20 if rule in S10.NEW_RULES
                    else 18 if rule in S8.NEW_RULES else 17 if rule in S7.NEW_RULES else 16)
            out.append({"market": name, "rule": rule, "test": test, "label": label(rule), "plan": plan_of(rule),
                        "alpha": get(FULL[0], "alpha"), "t": float(i["T"][j]), "t_needed": float(i["bar"][j]),
                        "alpha_h1": halves[0], "alpha_h2": halves[1],
                        **{k: float(r[k]) for k in ("cagr", "vol", "sharpe", "maxdd")},
                        "cagr_h1": float(r["cagr_h1"]) if "cagr_h1" in r else np.nan,
                        "cagr_h2": float(r["cagr_h2"]) if "cagr_h2" in r else np.nan,
                        "hit": rate(rule, 1), "stop": rate(rule, -1),
                        "vs_base": get(FULL[0], "vs_base"), "vs_base_t": get(FULL[0], "vs_base_t"),
                        "status": "aprovado" if rw and ok else "promissor" if fdr and ok else "não passou"})
    v = pd.DataFrame(out)
    v["basis"] = False
    for name in inf:
        ok = v[(v.market == name) & (v.status == "aprovado")].sort_values("sharpe", ascending=False)
        if len(ok):
            v.loc[ok.index[0], "basis"] = True
    return v


def run(out: Path, workers: int = 8, fake: bool = False, draws: int = S4.BOOT) -> dict:
    grids_all, codes, inf, pbos, rets = [], [], {}, [], []
    for name in HOME:
        df, stocks, index, cash = panel14(name, workers, fake)
        print(f"{name}: {len(df)} linhas, {df.date.nunique()} datas", flush=True)
        grid, boot, cd, grids = evaluate(df, index, cash, name)
        grids_all.append(grid)
        codes.append(cd)
        inf[name] = S4.inference(boot, draws=draws, seed=SEED)
        pbos.append({"market": name, **S4.pbo(boot), "periods": inf[name]["periods"]})
        rets.append(SR.summary(grids, name, index))
        del stocks, df
    ret = pd.concat(rets, ignore_index=True)
    tabs = {"verdict": verdict(pd.concat(grids_all, ignore_index=True), inf, pd.concat(codes, ignore_index=True), ret),
            "returns": ret, "pbo": pd.DataFrame(pbos)}
    out.mkdir(parents=True, exist_ok=True)
    for k, v in tabs.items():
        v.to_csv(out / f"{k}.csv", index=False)
    return tabs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="output/strategy_search14")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument("--fake", action="store_true", help="made-up markets (dry run of the code only)")
    ap.add_argument("--draws", type=int, default=S4.BOOT)
    args = ap.parse_args()
    tabs = run(Path(args.out), args.workers, args.fake, args.draws)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_rows", 300)
    v = tabs["verdict"]
    v = v[v.rule.isin(NEW_RULES + (BASE,))].sort_values(["market", "t"], ascending=[True, False])
    print(v[["market", "rule", "alpha", "t", "t_needed", "alpha_h1", "alpha_h2", "cagr", "vol", "sharpe", "maxdd", "hit", "stop",
             "vs_base", "vs_base_t", "status", "basis"]].round(3).to_string())


if __name__ == "__main__":
    main()
