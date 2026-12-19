"""Thirteenth pre-registered batch (test 23): the price of the buy order,
tried finely, on the B3 and in Sweden.

Written and committed before the first run, like strategy_search.py to
strategy_search12.py (tests 10 to 22). Every order is reported, pass or fail.

Why. The user asked for the best price to put in the limit order of the
next session and whether more possibilities could have been tried. Test 21
tried six orders (a limit at the signal close, 0.5 or 1 daily deviation
under it, each with or without buying at the close when it is not filled);
the limit 1 deviation under, with the close as fallback, passed in both
markets and is on the Swedish card. Here the distance is tried on a finer
and wider grid, the order is kept for more sessions, and two other anchors
are tried, so the dashboard can show where the best distance lies and how
flat the curve is around it.

The rule. Sweden's card, test 21's t21_movel: among the stocks that rose
more than cash over 252 sessions, the 5 best by the mean of the percentile
ranks of the engine's chance of the target and of the market's score,
weights in inverse proportion to sigma, a stop at the fall that 1 in 5 of
the similar situations exceeded that follows the highest close since the
entry, no target, 20 sessions. On the B3 the same rule, for information (no
rule of that kind passed there; the B3's card is test 22's allocation).

The orders (sigma_d is the engine's daily volatility forecast at the signal
close c; the tests buy at the close of the session after the signal):
  lim{k}_rep   a limit at c x exp(-k sigma_d) for the next session, k in
               0, 0.25, 0.5, 0.75, 1, 1.25, 1.5, 2, 2.5 and 3; if it is not
               filled, bought at that session's close (10 orders)
  lim{k}_{d}d_rep   the limit at k in 0.5, 1 and 1.5, kept for d = 2 or 3
               sessions; if not filled by then, bought at the close of the
               last (6 orders)
  lim{k}_so    k in 0, 0.5 and 1 for one session; if not filled, the slot
               stays in cash for the period (3 orders, as in test 21)
  minima_rep   a limit at the signal session's low, for the next session;
               if not filled, bought at its close
  abertura     bought at the next session's open
  Fill: a session that opens at or below the limit fills at the open; else
  its low going below the limit (touching it is not enough) fills at the
  limit; else not filled that session. A filled trade follows the rule's
  plan as tested (from the close of the session after the signal) with the
  entry gain log(that close / the fill price) added; a fallback adds
  log(that close / the close it was bought at). An order filled on a later
  session keeps the plan's exit (the rare trade stopped out before a late
  fill is not treated apart).
  Measure: Jensen's alpha of (order - cash) on (the rule bought at the close
  - cash), annualized, the median of the 20 grids, with its t; per market,
  one family of 21: Romano and Wolf at 5% (one side), the same bootstrap as
  tests 16 to 22, and alpha above zero in 2016-2020 and in 2021-2026;
  promissor at 10% false discoveries and both halves.
  Reported: each order's annual return, volatility, Sharpe and worst fall;
  the share filled, the mean entry gain when filled, the mean gain per trade
  (fallbacks included) and the mean trade of the missed ones.

The dashboard, fixed now (with the approval of this list, before the run):
the order shown for each stock of the Swedish card is Sweden's approved
order with the highest Sharpe ratio of the 21; the B3's card, when it buys
stocks, shows the B3's. With none approved in a market, its card says to
buy at the close (the closing auction), as tested. Every order's result is
shown as a curve of the distance.

Seen before. Test 21's six orders are 6 of the 21, and its pass of 1
deviation chose this grid around it. Everything is in the years and among
the stocks of tests 16 to 22; a pass is in sample, among companies listed
today. The prices are those of the day of the run, one session more than
test 21's.

Data: test 21's panels (test 16's rows with test 20's and 21's columns and
plans), with the opens, lows and closes of the three sessions after the
signal. The code was run end to end on two made-up markets of 30 stocks of
random prices before this file was committed (plumbing only).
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
from analysis.prob_engine import strategy_search8 as S8
from analysis.prob_engine import strategy_search11 as S11

HOME, START, Z, COST, SEED = S11.HOME, S11.START, S11.Z, S11.COST, S11.SEED
SPLIT, FULL = S11.SPLIT, S11.FULL
BASE = "t21_movel"
DAYS = 3

# order -> (anchor, k, sessions, fallback)
ENTRIES = {
    **{f"lim{n}_rep": ("lim", k, 1, True) for n, k in (("0", 0.0), ("025", 0.25), ("05", 0.5), ("075", 0.75), ("10", 1.0),
                                                       ("125", 1.25), ("15", 1.5), ("20", 2.0), ("25", 2.5), ("30", 3.0))},
    **{f"lim{n}_{d}d_rep": ("lim", k, d, True) for d in (2, 3) for n, k in (("05", 0.5), ("10", 1.0), ("15", 1.5))},
    **{f"lim{n}_so": ("lim", k, 1, False) for n, k in (("0", 0.0), ("05", 0.5), ("10", 1.0))},
    "minima_rep": ("low", None, 1, True),
    "abertura": ("open", None, 1, True),
}


def entry_label(e: str) -> str:
    anchor, k, d, fb = ENTRIES[e]
    if anchor == "open":
        return "compra na abertura do pregão seguinte"
    where = "na mínima do pregão do sinal" if anchor == "low" else (
        "no fechamento do sinal" if k == 0 else f"{('%g' % k).replace('.', ',')} desvio diário abaixo do fechamento")
    keep = "" if d == 1 else f", válida por {d} pregões"
    rest = "sem execução, compra no fechamento" + ("" if d == 1 else " do último") if fb else "sem execução, fica no caixa"
    return f"oferta {where}{keep}; {rest}"


def add_days(df: pd.DataFrame, stocks: dict) -> pd.DataFrame:
    """The opens, lows and closes of the DAYS sessions after the signal and
    the signal session's low, over the signal close, in logs."""
    df = df.copy()
    days = df.date.to_numpy().astype("datetime64[D]").astype(np.int64)
    cols = ["l0"] + [f"{p}{j}" for j in range(1, DAYS + 1) for p in ("o", "l", "c")]
    new = {k: np.full(len(df), np.nan) for k in cols}
    for t, rows in df.groupby("ticker", sort=False).indices.items():
        a = stocks[t]
        i = pd.Index(a.day).get_indexer(days[rows])
        o, lo, c = (a.px[k].to_numpy(float) for k in ("Open", "Low", "Close"))
        n = len(c)
        new["l0"][rows] = np.log(lo[i] / c[i])
        for j in range(1, DAYS + 1):
            ok = i + j < n
            at = np.minimum(i + j, n - 1)
            for p, x in (("o", o), ("l", lo), ("c", c)):
                new[f"{p}{j}"][rows] = np.where(ok, np.log(x[at] / c[i]), np.nan)
    for k, v in new.items():
        df[k] = v
    return df


def order(h: pd.DataFrame, e: str) -> tuple[np.ndarray, np.ndarray]:
    """(filled, gain) of an order for one date's picks: the gain is log(the
    close of the session after the signal / the price paid), the fallback's
    when not filled (zero when it is that close, nothing paid when the order
    has no fallback)."""
    anchor, k, d, fb = ENTRIES[e]
    c1 = h.c1.to_numpy(float)
    if anchor == "open":
        return np.ones(len(h), bool), c1 - h.o1.to_numpy(float)
    lim = h.l0.to_numpy(float) if anchor == "low" else -k * h.sigma.to_numpy(float)
    filled = np.zeros(len(h), bool)
    gain = np.zeros(len(h))
    for j in range(1, d + 1):
        o, lo = h[f"o{j}"].to_numpy(float), h[f"l{j}"].to_numpy(float)
        at_open = ~filled & (o <= lim)
        at_lim = ~filled & ~at_open & (lo < lim)
        gain = np.where(at_open, c1 - o, np.where(at_lim, c1 - lim, gain))
        filled = filled | at_open | at_lim
    if fb:
        gain = np.where(filled, gain, c1 - h[f"c{d}"].to_numpy(float))
    return filled, gain


def evaluate(df: pd.DataFrame, index: pd.Series, cash_index: pd.Series, name: str):
    """The rule bought at the close and the 21 orders on each grid."""
    by_date = {d: g for d, g in df.groupby("date")}
    ppy = R.PERIODS_PER_YEAR
    rc, _ = S11.COLS[S11.plan_of(BASE)]
    rows, boot, grids, fills = [], [], [], []
    for off in range(R.HOLD):
        dates = R.rebalance_dates(index, start=START, offset=off)
        dates = pd.DatetimeIndex([d for d in dates if d in by_date])
        cash = np.asarray(rates.period_cash(cash_index, index.index, dates, Z), float)
        yard = np.array([float(by_date[d].ret.mean()) for d in dates])
        base, ent = [], {e: [] for e in ENTRIES}
        for d, c in zip(dates, cash):
            h, n, w = S11.picks(by_date[d], BASE)
            inv = float(w.sum())
            x = h[rc].to_numpy(float)
            if not np.isfinite(x).all():
                raise AssertionError(f"{name} {d.date()}: a trade without its plan's result")
            base.append(float((w * x).sum()) + (1.0 - inv) * c)
            for e, (_, _, _, fb) in ENTRIES.items():
                filled, gain = order(h, e)
                if not np.isfinite(gain[filled | fb]).all():
                    raise AssertionError(f"{name} {d.date()} {e}: an order without the sessions' prices")
                y = S11.entry_return(x, gain)
                if fb:
                    ent[e].append(float((w * y).sum()) + (1.0 - inv) * c)
                else:
                    ent[e].append(float((w * np.where(filled, y, 0.0)).sum()) + (1.0 - float(w[filled].sum())) * c)
                if off == 0:
                    fills += [{"market": name, "entry": e, "filled": bool(f), "gain": float(g), "trade": float(b)}
                              for f, g, b in zip(filled, gain, x)]
        base = np.array(base)
        for lab, s, e_ in SPLIT + (FULL,):
            m = S8._mask(dates, s, e_)
            c = cash[m]
            for en in ENTRIES:
                y = np.array(ent[en])[m]
                a, t, _ = S.alpha_t(y - c, base[m] - c)
                rows.append({"market": name, "offset": off, "period": lab, "entry": en, "alpha": a * ppy, "alpha_t": t,
                             "mean": float(y.mean())})
        boot.append({"x": base - cash, "y": np.vstack([np.array(ent[e]) - cash for e in ENTRIES]), "date": dates.to_numpy()})
        grids.append((dates, {"universo": yard, "caixa": cash, "indice": SR.index_periods(index, dates), "base": base,
                              **{f"entrada_{e}": np.array(ent[e]) for e in ENTRIES}}))
    return pd.DataFrame(rows), boot, grids, pd.DataFrame(fills)


def verdict(grid: pd.DataFrame, inf: dict, fills: pd.DataFrame, ret: pd.DataFrame) -> pd.DataFrame:
    t = grid.groupby(["market", "period", "entry"]).agg(alpha=("alpha", "median"))
    rt = ret.set_index(["market", "rule"])
    out = []
    for name, i in inf.items():
        for j, e in enumerate(ENTRIES):
            anchor, k, d, fb = ENTRIES[e]
            get = lambda p: float(t.loc[(name, p, e), "alpha"]) if (name, p, e) in t.index else np.nan
            halves = [get(lab) for lab, _, _ in SPLIT]
            ok = all(x > 0 for x in halves)
            rw, fdr = bool(i["p_rw"][j] <= S4.FWER), bool(i["q_bh"][j] <= S4.FDR)
            f = fills[(fills.market == name) & (fills.entry == e)]
            r = rt.loc[(name, f"entrada_{e}")]
            out.append({"market": name, "entry": e, "label": entry_label(e), "anchor": anchor, "k": k, "days": d,
                        "fallback": fb, "alpha": get(FULL[0]), "t": float(i["T"][j]), "t_needed": float(i["bar"][j]),
                        "alpha_h1": halves[0], "alpha_h2": halves[1],
                        **{c: float(r[c]) for c in ("cagr", "vol", "sharpe", "maxdd")},
                        "filled": float(f.filled.mean()) if len(f) else np.nan,
                        "gain_filled": float(f[f.filled].gain.mean()) if f.filled.any() else np.nan,
                        "gain_trade": float(f.gain.mean()) if fb and len(f) else np.nan,
                        "missed_trade": float(f[~f.filled].trade.mean()) if (~f.filled).any() else np.nan,
                        "status": "aprovado" if rw and ok else "promissor" if fdr and ok else "não passou"})
    v = pd.DataFrame(out)
    v["basis"] = False
    for name in inf:
        ok = v[(v.market == name) & (v.status == "aprovado")].sort_values("sharpe", ascending=False)
        if len(ok):
            v.loc[ok.index[0], "basis"] = True
    return v


def run(out: Path, workers: int = 8, fake: bool = False, draws: int = S4.BOOT) -> dict:
    grids_all, inf, rets, fills_all = [], {}, [], []
    for name in HOME:
        df, stocks, index, cash, n_lv = S11.panel11(name, workers, fake)
        df = add_days(df, stocks)
        print(f"{name}: {len(df)} linhas, {df.date.nunique()} datas", flush=True)
        grid, boot, grids, fills = evaluate(df, index, cash, name)
        grids_all.append(grid)
        fills_all.append(fills)
        inf[name] = S4.inference(boot, draws=draws, seed=SEED)
        rets.append(SR.summary(grids, name, index))
        del stocks, df
    ret = pd.concat(rets, ignore_index=True)
    tabs = {"entries": verdict(pd.concat(grids_all, ignore_index=True), inf, pd.concat(fills_all, ignore_index=True), ret),
            "returns": ret}
    out.mkdir(parents=True, exist_ok=True)
    for k, v in tabs.items():
        v.to_csv(out / f"{k}.csv", index=False)
    return tabs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="output/strategy_search13")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument("--fake", action="store_true", help="made-up markets (dry run of the code only)")
    ap.add_argument("--draws", type=int, default=S4.BOOT)
    args = ap.parse_args()
    tabs = run(Path(args.out), args.workers, args.fake, args.draws)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_rows", 300)
    v = tabs["entries"].sort_values(["market", "t"], ascending=[True, False])
    print(v[["market", "entry", "alpha", "t", "t_needed", "alpha_h1", "alpha_h2", "cagr", "sharpe", "maxdd", "filled",
             "gain_filled", "gain_trade", "missed_trade", "status", "basis"]].round(4).to_string())


if __name__ == "__main__":
    main()
