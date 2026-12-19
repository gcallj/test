"""How much each few-stock rule made a year, for the dashboard: the
compounded annual return, its volatility, the Sharpe ratio over cash and the
worst fall, next to buying any stock with the same plan, cash and the
market's index. Descriptive only: no pass mark here, the verdicts are the
tests'. The same functions serve every batch of rules that buys a few stocks
every 20 sessions (tests 16, 17 and later).

Each of the 20 grids is a chain of 20-session periods from 2016 (signal at a
close, entry at the next close, exit at the target, the stop or 20 sessions
later; the money of an early exit waits, earning nothing, for the next
period, as in the tests). A rule's figures are the medians of the grids.
The index is the market's price index, held from each entry to 20 sessions
later: the Ibovespa includes dividends, the OMXS30 does not.

    python -m analysis.prob_engine.strategy_returns   # output/strategy_search7/returns.csv
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path

import numpy as np
import pandas as pd

from analysis.prob_engine import rates
from analysis.prob_engine import stage_rule_test as R
from analysis.prob_engine import strategy_search6 as S6
from analysis.prob_engine import strategy_search7 as S7

PPY = R.PERIODS_PER_YEAR  # periods of 20 sessions a year
INDEX_LABEL = {"B3": "Ibovespa", "Suécia": "OMXS30 (sem dividendos)"}
METRICS = ("cagr", "vol", "sharpe", "maxdd")


def stats(r: np.ndarray, cash: np.ndarray) -> dict:
    """One chain of period returns: compounded annual return, annual
    volatility, Sharpe ratio over cash and the worst fall from a peak."""
    r = np.asarray(r, float)
    curve = np.r_[1.0, np.cumprod(1.0 + r)]
    ex = r - np.asarray(cash, float)
    sd = ex.std(ddof=1) if len(ex) > 1 else 0.0
    return {"cagr": float(curve[-1] ** (PPY / len(r)) - 1.0) if len(r) else np.nan,
            "vol": float(r.std(ddof=1) * math.sqrt(PPY)) if len(r) > 1 else np.nan,
            "sharpe": float(ex.mean() / sd * math.sqrt(PPY)) if sd > 0 else np.nan,
            "maxdd": float((curve / np.maximum.accumulate(curve) - 1.0).min())}


def index_periods(index: pd.Series, dates: pd.DatetimeIndex) -> np.ndarray:
    """The index from each period's entry (the close after the signal) to
    20 sessions later."""
    j = index.index.get_indexer(dates)
    a = index.to_numpy(float)
    return a[j + 1 + S6.Z] / a[j + 1] - 1.0


def grid_series(df: pd.DataFrame, index: pd.Series, cash_index: pd.Series, rules, pick=S7.picks,
                ret=S7.period_return) -> list[tuple[pd.DatetimeIndex, dict]]:
    """Per grid: its signal dates and each rule's period returns, with the
    yardstick ("universo"), cash ("caixa") and the index ("indice")."""
    by_date = {d: g for d, g in df.groupby("date")}
    out = []
    for off in range(R.HOLD):
        dates = R.rebalance_dates(index, start=S6.START, offset=off)
        dates = pd.DatetimeIndex([d for d in dates if d in by_date])
        cash = np.asarray(rates.period_cash(cash_index, index.index, dates, S6.Z), float)
        per = {"universo": np.array([float(by_date[d].ret.mean()) for d in dates]), "caixa": cash,
               "indice": index_periods(index, dates)}
        for rule in rules:
            per[rule] = np.array([ret(*pick(by_date[d], rule), float(c)) for d, c in zip(dates, cash)])
        out.append((dates, per))
    return out


def summary(grids: list, name: str, index: pd.Series) -> pd.DataFrame:
    """The medians of the grids, for the whole span and its halves."""
    rows = []
    last = max(index.index[index.index.get_indexer([d[-1]])[0] + 1 + S6.Z] for d, _ in grids)
    first = min(index.index[index.index.get_indexer([d[0]])[0] + 1] for d, _ in grids)
    for k in grids[0][1]:
        row = {"market": name, "rule": k, "start": str(first.date()), "end": str(last.date())}
        for lab, s, e in ((None, None, None),) + tuple(S6.SPLIT):
            st = []
            for dates, per in grids:
                m = np.ones(len(dates), bool)
                if s:
                    m &= dates >= pd.Timestamp(s)
                if e:
                    m &= dates < pd.Timestamp(e)
                st.append(stats(per[k][m], per["caixa"][m]))
            suffix = "" if lab is None else ("_h1" if lab == S6.SPLIT[0][0] else "_h2")
            for mtr in METRICS if lab is None else ("cagr",):
                row[mtr + suffix] = float(np.median([x[mtr] for x in st]))
            if lab is None:
                row["cagr_min"] = float(min(x["cagr"] for x in st))
                row["cagr_max"] = float(max(x["cagr"] for x in st))
        rows.append(row)
    return pd.DataFrame(rows)


def run(out: Path, workers: int = 8, panel_path: Path = Path("output/strategy_search6/panel.pkl")) -> pd.DataFrame:
    tabs = []
    for name in S7.HOME:
        stocks, pool, scale, index, cash = S6.load(name)
        df = S7.attach(S7.get_panel(name, index, workers, False, panel_path), name, stocks, index)
        tabs.append(summary(grid_series(df, index, cash, S7.RULES), name, index))
        print(f"{name}: {len(S7.RULES)} regras", flush=True)
    tab = pd.concat(tabs, ignore_index=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    tab.to_csv(out, index=False)
    return tab


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="output/strategy_search7/returns.csv")
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()
    tab = run(Path(args.out), args.workers)
    pd.set_option("display.width", 220)
    pd.set_option("display.max_rows", 200)
    print(tab.sort_values(["market", "sharpe"], ascending=[True, False]).round(3).to_string())


if __name__ == "__main__":
    main()
