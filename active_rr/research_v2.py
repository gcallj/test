"""Cross-market research: try to improve the Brazilian and Swedish rules, checked on markets never used.

    python -m active_rr.research_v2              # training markets: every candidate and the pick
    python -m active_rr.research_v2 --fresh      # adds Norway, Denmark and Finland and applies the decision rule

Why this design. Both home markets have now been seen end to end: Brazil
2006-2026 and Sweden 2009-2026, holdouts included. A rule chosen from them
cannot be tested on them again. Three markets that were never used for
anything (Oslo, Copenhagen, Helsinki; ``market.NORWAY``, ``DENMARK``,
``FINLAND``) are the test.

The protocol below was written and committed before any candidate was run on
the fresh markets. Only their data coverage (which tickers download) was
looked at before that.

1. Candidates, fixed:

   ==  =============================================================
   1   breakout, rate + index regime (Brazil's rule today)
   2   breakout, no regime
   3   rotation, low volatility (Sweden's rule today)
   4   rotation, low volatility, index regime
   5   rotation, dividend yield
   6   rotation, 12-1 momentum
   7   rotation, momentum + low volatility
   8   rotation, momentum + low volatility + dividend yield (new)
   9   rotation, momentum + low volatility + dividend yield, index regime
   ==  =============================================================

   The rotation settings do not change: 10 names, equal weight, sell below
   rank 20, month-end reviews, at most 3 per sector, no stops.
2. Training: Brazil and Sweden, each with its own costs and taxes, 100,000 in
   local money, from each market's start to the last bar. Four stretches:
   Brazil 2006-2019 and 2020-now, Sweden 2009-08..2019 and 2020-now.
3. The pick is the candidate with the highest **worst Sharpe** over the four
   stretches (Sharpe over the market's own cash). A rule has to work in both
   markets and in both halves of each. Ties go to the earlier candidate.
4. Fresh check: Norway from 2006-06, Denmark from 2014 (Yahoo's Danish index
   starts in March 2013), Finland from 2006-06. One cost model for every
   market and candidate: 0.15% courtage and 0.10% slippage per side, no tax,
   100,000 in local money, idle cash at the local 3-month rate floored at 0.
   The measure is the Sharpe over local cash on the whole run, averaged over
   the three markets.
5. Decision, for each home market: the pick replaces the market's current rule
   only if its average fresh Sharpe is higher than the current rule's.
   Otherwise the current rule stays. Where the pick already is the market's
   rule, nothing changes.
6. Every candidate's fresh result is printed for transparency. They are not
   used to choose.

Known limits, stated before the run: every list is today's companies
(survivorship bias), and the fresh lists were written from memory. The
fresh markets resemble Sweden much more than Brazil, so the check says more
about the Swedish rule than about the Brazilian one.
"""

from __future__ import annotations

import argparse
import json

import numpy as np
import pandas as pd

from . import backtest as B
from . import market as M
from . import report as R
from . import rotation as RT
from . import strategy as S
from .data import load_panel

CAPITAL = 100_000.0
TRAINING = {"br": {"2006-2019": ("2006-01-02", "2019-12-31"), "2020-now": ("2020-01-01", None)},
            "se": {"2009-2019": ("2009-08-03", "2019-12-31"), "2020-now": ("2020-01-01", None)}}
FRESH = ("no", "dk", "fi")
CURRENT = {"br": "breakout, rate + index regime", "se": "rotation, low volatility"}
OUT_DIR = R.OUTPUT_DIR / "research_v2"

CANDIDATES = [
    {"name": "breakout, rate + index regime", "kind": "breakout", "regime": "default"},
    {"name": "breakout, no regime", "kind": "breakout", "regime": "none"},
    {"name": "rotation, low volatility", "kind": "rotation", "score": "lowvol_252", "regime": "none"},
    {"name": "rotation, low volatility, index regime", "kind": "rotation", "score": "lowvol_252", "regime": "index_sma200"},
    {"name": "rotation, dividend yield", "kind": "rotation", "score": "div_yield_12m", "regime": "none"},
    {"name": "rotation, 12-1 momentum", "kind": "rotation", "score": "mom_12_1", "regime": "none"},
    {"name": "rotation, momentum + low volatility", "kind": "rotation", "score": "mom_lowvol", "regime": "none"},
    {"name": "rotation, momentum + low volatility + dividends", "kind": "rotation", "score": "multi3", "regime": "none"},
    {"name": "rotation, momentum + low volatility + dividends, index regime", "kind": "rotation", "score": "multi3",
     "regime": "index_sma200"},
]


def signals_and_rules(c: dict, m: M.Market, cache: S.FactorCache, capital: float = CAPITAL):
    """The candidate's signals and portfolio rules on the active market ``m``."""
    if c["kind"] == "breakout":
        params = S.Params(min_traded_value=m.min_traded_value) if c["regime"] == "default" \
            else S.Params(min_traded_value=m.min_traded_value, regime=())
        return S.build_signals(cache, params), B.PortfolioRules(initial_capital=capital)
    p = RT.RotationParams(score=c["score"], regime=c["regime"], min_traded_value=m.min_traded_value)
    return RT.build_rotation_signals(cache, p), RT.rotation_rules(p, capital)


def run_market(key: str) -> tuple[dict[str, B.Result], pd.Series, pd.DataFrame]:
    """Every candidate on one market; also its cash series and yardsticks."""
    with M.using(key) as m:
        panel = load_panel()
        cache = S.FactorCache(panel)
        costs = m.costs()
        results = {}
        for c in CANDIDATES:
            sig, rules = signals_and_rules(c, m, cache)
            results[c["name"]] = B.run_backtest(panel, sig, rules, costs, start=m.history_start)
        bench = R.benchmark_returns(panel, cache, m.params(), costs, CAPITAL, m.history_start)
        ys = bench[["cash_net", "index", "universe_ew"]].loc[m.history_start:]
        return results, panel.cdi_daily, ys


def stats(r: pd.Series, cash: pd.Series, a: str, b: str | None) -> dict:
    st = B.perf_stats(r.loc[a:b], cash)
    return {"cagr": st["cagr"], "sharpe": st["sharpe"], "max_dd": st["max_dd"], "vol": st["vol"]}


def training_table(runs: dict) -> pd.DataFrame:
    rows = []
    for c in CANDIDATES:
        row = {"candidate": c["name"]}
        for key, stretches in TRAINING.items():
            results, cash, _ = runs[key]
            for label, (a, b) in stretches.items():
                st = stats(results[c["name"]].returns, cash, a, b)
                row[f"{key} {label} cagr"] = st["cagr"]
                row[f"{key} {label} sharpe"] = st["sharpe"]
                row[f"{key} {label} max_dd"] = st["max_dd"]
        row["worst_sharpe"] = min(v for k, v in row.items() if k.endswith("sharpe"))
        rows.append(row)
    return pd.DataFrame(rows)


def pick(table: pd.DataFrame) -> str:
    """Protocol step 3: the highest worst Sharpe; ties go to the earlier candidate."""
    return str(table.sort_values("worst_sharpe", ascending=False, kind="stable").iloc[0]["candidate"])


def fresh_table(runs: dict) -> pd.DataFrame:
    rows = []
    for c in CANDIDATES:
        row = {"candidate": c["name"]}
        for key in FRESH:
            results, cash, _ = runs[key]
            st = stats(results[c["name"]].returns, cash, M.MARKETS[key].history_start, None)
            for k, v in st.items():
                row[f"{key} {k}"] = v
        row["mean_sharpe"] = float(np.mean([row[f"{key} sharpe"] for key in FRESH]))
        rows.append(row)
    return pd.DataFrame(rows)


def decide(pick_name: str, fresh: pd.DataFrame) -> dict[str, dict]:
    """Protocol step 5."""
    mean = fresh.set_index("candidate")["mean_sharpe"]
    out = {}
    for key, current in CURRENT.items():
        if pick_name == current:
            out[key] = {"rule": current, "changed": False, "why": "the pick is already this market's rule"}
        elif mean[pick_name] > mean[current]:
            out[key] = {"rule": pick_name, "changed": True,
                        "why": f"fresh Sharpe {mean[pick_name]:.2f} against {mean[current]:.2f} for the current rule"}
        else:
            out[key] = {"rule": current, "changed": False,
                        "why": f"fresh Sharpe {mean[pick_name]:.2f}, not above {mean[current]:.2f} for the current rule"}
    return out


def _pct(x: float) -> str:
    return f"{x * 100:5.1f}" if x is not None and np.isfinite(x) else "  -  "


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Cross-market research (train on Brazil and Sweden, check on Nordic markets).")
    ap.add_argument("--fresh", action="store_true", help="also run Norway, Denmark and Finland and apply the decision rule")
    args = ap.parse_args(argv)
    runs = {key: run_market(key) for key in TRAINING}
    table = training_table(runs)
    chosen = pick(table)
    print("Training: Sharpe over the market's own cash (return a year in brackets), after each market's costs and taxes")
    for _, row in table.iterrows():
        cells = [f"{row[k]:5.2f} ({_pct(row[k.replace('sharpe', 'cagr')])}%)" for k in table if k.endswith("sharpe") and k != "worst_sharpe"]
        print(f"  {row['candidate']:62s} " + "  ".join(cells) + f"   worst {row['worst_sharpe']:5.2f}")
    print("  columns: " + ", ".join(k.replace(" sharpe", "") for k in table if k.endswith("sharpe") and k != "worst_sharpe"))
    print(f"\nPick (highest worst Sharpe): {chosen}")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    table.to_csv(OUT_DIR / "training.csv", index=False)
    summary = {"pick": chosen, "training": json.loads(table.to_json(orient="records"))}

    if args.fresh:
        for key in FRESH:
            runs[key] = run_market(key)
        fresh = fresh_table(runs)
        decision = decide(chosen, fresh)
        print("\nFresh markets, whole run: Sharpe over local cash (return a year, worst fall)")
        for _, row in fresh.iterrows():
            cells = [f"{row[f'{k} sharpe']:5.2f} ({_pct(row[f'{k} cagr'])}%, {_pct(row[f'{k} max_dd'])}%)" for k in FRESH]
            print(f"  {row['candidate']:62s} " + "  ".join(cells) + f"   mean {row['mean_sharpe']:5.2f}")
        print("  columns: " + ", ".join(f"{M.MARKETS[k].name} from {M.MARKETS[k].history_start[:7]}" for k in FRESH))
        print("\nYardsticks on the fresh markets:")
        ys_rows = []
        for key in FRESH:
            _, cash, ys = runs[key]
            for col, label in (("cash_net", "cash"), ("index", M.MARKETS[key].index_name),
                               ("universe_ew", "equal-weight basket (survivors, no costs)")):
                st = stats(ys[col], cash, M.MARKETS[key].history_start, None)
                ys_rows.append({"market": key, "series": label, **st})
                print(f"  {M.MARKETS[key].name:8s} {label:44s} {_pct(st['cagr'])}% a year, Sharpe {st['sharpe']:5.2f}, "
                      f"worst fall {_pct(st['max_dd'])}%")
        print("\nDecision (protocol step 5):")
        for key, d in decision.items():
            print(f"  {M.MARKETS[key].name}: {d['rule']} ({'changed' if d['changed'] else 'unchanged'}; {d['why']})")
        fresh.to_csv(OUT_DIR / "fresh.csv", index=False)
        summary.update({"fresh": json.loads(fresh.to_json(orient="records")), "yardsticks": ys_rows, "decision": decision})
    (OUT_DIR / "research.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
