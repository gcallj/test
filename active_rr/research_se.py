"""Swedish strategy research: choose on 2009-2019 only, then look at 2020 onward once.

    python -m active_rr.research_se              # design years: every candidate and the pick
    python -m active_rr.research_se --holdout    # adds 2020-now (run once, after the pick)

The protocol below was written into this file before any candidate was run.

1. Candidates. The list in ``CANDIDATES`` is fixed: the breakout rules of
   ``strategy.py`` with three regimes, and a monthly rotation (``rotation.py``)
   with five scores and two regimes. The rotation uses textbook settings (10
   names, sell below rank 20, review at month end) and none of them is tuned.
2. Every candidate runs on 100,000 SEK from 2009-08-03 with the Swedish costs
   (Avanza courtage, 0.10% slippage) and the ISK tax.
3. The pick is the candidate with the highest **worse-half Sharpe**: the lower of
   its Sharpe ratios in 2009-08..2015-12 and in 2016..2019. A rule has to work in
   both halves of the design years, not only on their sum.
4. The pick is run once on 2020 onward and the result is recorded, whatever it is.

What was known about 2020 onward before this research: the frozen breakout rules
and the same rules without the regime filter had been run on it (README, Sweden
section). Both are in the candidate list as they were reported; no candidate was
added or dropped because of them, but the reader should know the holdout is not
perfectly clean.

Correction recorded after the first look (December 2026). The first full run,
holdout included, used an engine that sold the weakest whole position when the
year-end ISK tax left a fully invested book with slightly negative cash, and
labelled it a "regime" exit (7 times in 2009-2026). That run picked the
dividend-yield rotation (worse half 0.953 against 0.950 for low volatility),
which made 16.8% a year on 2020 onward. The engine now sells a slice of the
largest holding instead (``PortfolioRules.trim_for_cash``). With that fix the
same rule picks the low-volatility rotation (0.95 against 0.93); the pick
follows the rule, not the earlier holdout. See the README, Sweden section.

Yardsticks: cash after the ISK tax, OMXS30 (price only), the XACT Sverige ETF with
dividends reinvested (its dividends are complete in the data only from 2013, so it
is shown only for periods that start later), and an equal-weight basket of the
liquid universe. The basket uses today's list of companies, so it carries the full
survivorship bias; every candidate picks from the same list.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import backtest as B
from . import market as M
from . import report as R
from . import rotation as RT
from . import strategy as S
from .data import TRADING_DAYS, load_panel

START = "2009-08-03"
HALVES = {"2009-2015": ("2009-08-03", "2015-12-31"), "2016-2019": ("2016-01-01", "2019-12-31")}
DESIGN = ("2009-08-03", "2019-12-31")
HOLDOUT = ("2020-01-01", None)
CAPITAL = 100_000.0
OUT_DIR = R.OUTPUT_DIR / "se"


def _candidates() -> list[dict]:
    floor = M.SWEDEN.min_traded_value
    out = [
        {"name": "breakout: juros + índice (regras congeladas)", "kind": "breakout",
         "params": S.Params(min_traded_value=floor)},
        {"name": "breakout: só índice", "kind": "breakout",
         "params": S.Params(min_traded_value=floor, regime=("ibov_sma200",), regime_required=())},
        {"name": "breakout: sem regime", "kind": "breakout", "params": S.Params(min_traded_value=floor, regime=())},
    ]
    for score in ("mom_12_1", "mom_126_voladj", "lowvol_252", "div_yield_12m", "mom_lowvol"):   # the list as run
        for regime in RT.REGIMES:
            out.append({"name": f"rotação {score}: {'sem regime' if regime == 'none' else 'índice'}", "kind": "rotation",
                        "params": RT.RotationParams(score=score, regime=regime, min_traded_value=floor)})
    return out


CANDIDATES = _candidates()


def run_candidate(c: dict, panel, cache: S.FactorCache, costs: B.Costs, capital: float = CAPITAL) -> B.Result:
    if c["kind"] == "breakout":
        return B.run_backtest(panel, S.build_signals(cache, c["params"]), B.PortfolioRules(initial_capital=capital),
                              costs, start=START)
    p: RT.RotationParams = c["params"]
    return B.run_backtest(panel, RT.build_rotation_signals(cache, p), RT.rotation_rules(p, capital), costs, start=START)


def _stats(r: pd.Series, cash: pd.Series, a: str, b: str | None) -> dict:
    x = r.loc[a:b]
    st = B.perf_stats(x, cash)
    return {"cagr": st["cagr"], "sharpe": st["sharpe"], "max_dd": st["max_dd"], "vol": st["vol"]}


def yardsticks(panel, cache: S.FactorCache, costs: B.Costs) -> pd.DataFrame:
    m = M.current()
    bench = R.benchmark_returns(panel, cache, m.params(), costs, CAPITAL, START)
    out = bench[["cash_net", "index", "universe_ew"]].copy()
    if m.fund and m.fund in panel.macro:
        out["fund"] = panel.macro[m.fund].pct_change(fill_method=None).fillna(0.0)
    return out.loc[START:]


def bootstrap_excess(r: pd.Series, base: pd.Series, n: int = 5000, block: int = 21, seed: int = 7) -> tuple[float, float, float]:
    """Yearly mean excess return of ``r`` over ``base`` and its 95% interval (stationary block bootstrap)."""
    ex = (r - base).dropna().values
    rng = np.random.default_rng(seed)
    T = len(ex)
    means = np.empty(n)
    for k in range(n):
        idx = np.empty(T, dtype=int)
        i = 0
        while i < T:
            start, length = rng.integers(T), rng.geometric(1.0 / block)
            take = min(length, T - i)
            idx[i:i + take] = (start + np.arange(take)) % T
            i += take
        means[k] = ex[idx].mean()
    yearly = means * TRADING_DAYS
    return float(ex.mean() * TRADING_DAYS), float(np.percentile(yearly, 2.5)), float(np.percentile(yearly, 97.5))


def design_table(results: dict[str, B.Result], cash: pd.Series) -> pd.DataFrame:
    rows = []
    for c in CANDIDATES:
        res = results[c["name"]]
        r = res.returns
        row = {"candidate": c["name"], **{f"{k}_design": v for k, v in _stats(r, cash, *DESIGN).items()}}
        for h, (a, b) in HALVES.items():
            row[f"sharpe_{h}"] = _stats(r, cash, a, b)["sharpe"]
        row["worse_half_sharpe"] = min(row[f"sharpe_{h}"] for h in HALVES)
        d = r.loc[DESIGN[0]:DESIGN[1]]
        years = len(d) / TRADING_DAYS
        t = res.trades[(res.trades["entry_date"] >= d.index[0]) & (res.trades["entry_date"] <= d.index[-1])]
        row["trades_per_year"] = t["pos_id"].nunique() / years
        row["costs_pct_year"] = float((res.costs.loc[d.index] / res.equity.shift(1).loc[d.index]).sum() / years)
        row["invested"] = float(res.exposure.loc[d.index].mean())
        rows.append(row)
    return pd.DataFrame(rows)


def pick(table: pd.DataFrame) -> str:
    """Protocol step 3: the highest worse-half Sharpe."""
    return str(table.sort_values("worse_half_sharpe", ascending=False, kind="stable").iloc[0]["candidate"])


def _fmt_pct(x: float) -> str:
    return "" if x is None or not np.isfinite(x) else f"{x * 100:,.1f}"


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Swedish strategy research (design 2009-2019, holdout 2020-now).")
    ap.add_argument("--holdout", action="store_true", help="also show 2020-now: run once, after the pick")
    args = ap.parse_args(argv)
    m = M.use("se")
    panel = load_panel()
    cache = S.FactorCache(panel)
    costs = m.costs()
    cash = panel.cdi_daily
    results = {c["name"]: run_candidate(c, panel, cache, costs) for c in CANDIDATES}
    ys = yardsticks(panel, cache, costs)

    table = design_table(results, cash)
    chosen = pick(table)
    show = table.copy()
    for col in ("cagr_design", "max_dd_design", "costs_pct_year", "invested"):
        show[col] = show[col].map(_fmt_pct)
    for col in [c for c in show if c.startswith("sharpe") or c == "worse_half_sharpe"]:
        show[col] = show[col].map(lambda x: f"{x:.2f}")
    show["trades_per_year"] = show["trades_per_year"].map(lambda x: f"{x:.0f}")
    show = show[["candidate", "cagr_design", "max_dd_design", "sharpe_2009-2015", "sharpe_2016-2019", "worse_half_sharpe",
                 "trades_per_year", "costs_pct_year", "invested"]]
    print(f"Design years {DESIGN[0]} .. {DESIGN[1]}, 100,000 SEK, after courtage, slippage and the ISK tax "
          "(return, fall, costs and invested in %)")
    print(show.to_string(index=False))
    print("\nYardsticks, design years:")
    for col, label in (("cash_net", "cash after ISK tax"), ("index", "OMXS30, price only"),
                       ("universe_ew", "equal-weight basket (survivors, no costs)")):
        st = _stats(ys[col], cash, *DESIGN)
        print(f"  {label:44s} {st['cagr'] * 100:5.1f}% a year, Sharpe {st['sharpe']:.2f}, worst fall {st['max_dd'] * 100:.0f}%")
    if "fund" in ys:
        st = _stats(ys["fund"], cash, "2016-01-01", "2019-12-31")
        print(f"  {m.fund_name + ' with dividends, 2016-2019 only':44s} {st['cagr'] * 100:5.1f}% a year, Sharpe {st['sharpe']:.2f}")
    print(f"\nPick (highest worse-half Sharpe): {chosen}")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    table.to_csv(OUT_DIR / "research_design.csv", index=False)
    summary = {"pick": chosen, "design": json.loads(table.to_json(orient="records"))}

    if args.holdout:
        a, b = HOLDOUT
        r = results[chosen].returns
        rows = []
        for name in [chosen] + [c["name"] for c in CANDIDATES if c["name"] != chosen]:
            st = _stats(results[name].returns, cash, a, b)
            rows.append({"series": name, **st})
        for col, label in (("cash_net", "caixa líquido (ISK)"), ("index", "OMXS30 (só preço)"),
                           ("fund", f"{m.fund_name} com dividendos"), ("universe_ew", "cesta igual (sobreviventes, sem custos)")):
            if col in ys:
                rows.append({"series": label, **_stats(ys[col], cash, a, b)})
        hold = pd.DataFrame(rows)
        boot = {col: bootstrap_excess(r.loc[a:b], ys[col].loc[a:b]) for col in ("fund", "cash_net") if col in ys}
        print(f"\nHoldout {a} .. last bar, run once. The pick first; the other candidates only for transparency:")
        out = hold.copy()
        for col in ("cagr", "max_dd", "vol"):
            out[col] = out[col].map(_fmt_pct)
        out["sharpe"] = out["sharpe"].map(lambda x: f"{x:.2f}")
        print(out.to_string(index=False))
        for col, (mean, lo, hi) in boot.items():
            print(f"  pick minus {col}: {mean * 100:+.1f}% a year (95% interval {lo * 100:+.1f} to {hi * 100:+.1f})")
        hold.to_csv(OUT_DIR / "research_holdout.csv", index=False)
        summary["holdout"] = json.loads(hold.to_json(orient="records"))
        summary["bootstrap"] = {k: {"mean": v[0], "lo": v[1], "hi": v[2]} for k, v in boot.items()}
    (OUT_DIR / "research.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
