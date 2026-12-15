"""Evaluate the selected strategy on history and write the evidence files.

    python -m active_rr.report              # needs the cache: python -m active_rr.data
    python -m active_rr.report --market se  # Sweden (cache: python -m active_rr.data --market se)

The Brazilian periods are the research protocol, not a presentation choice:
every rule was designed on 2006-2019 only, 2020-2022 was looked at once to
confirm (and led to one documented fix), and 2023 onward was run a single time
at the very end. Judge the strategy on the unseen years, not on the design
years. On Sweden the frozen rules were run once and every year is unseen.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import backtest as B
from . import market as M
from . import strategy as S
from . import universe as U
from .data import Panel, load_panel

OUTPUT_DIR = Path(__file__).resolve().parent / "output"
# Brazil, the market the rules were designed on (other markets: ``market.current().periods``)
HISTORY_START = M.BRAZIL.history_start
PERIODS = M.BRAZIL.periods
CASH_TAX = 0.15     # a CDI fund pays income tax too: the investable hurdle is CDI net of tax


def cash_net_returns(panel: Panel, costs: B.Costs, capital: float = 100_000.0, start: str | None = None) -> pd.Series:
    """Daily return of an account that only holds cash, after the market's taxes.

    Brazil: the cash rate less 15% income tax. Sweden: the cash rate inside an ISK
    account that pays the yearly wealth tax, so the result depends on the account
    size (the tax-free amount) and on the day it started, like the strategy's.
    """
    r = panel.cdi_daily * costs.cash_yield_frac
    if not costs.wealth_tax:
        return r * (1.0 - costs.cash_tax)
    dates = panel.dates
    i0 = 0 if start is None else int(dates.searchsorted(pd.Timestamp(start)))
    out = np.zeros(len(dates))
    eq, base = float(capital), 0.0
    for i in range(i0, len(dates)):
        prev = eq
        eq *= 1.0 + float(r.iloc[i])          # same order as the backtest: accrue, then settle the tax
        if i > i0:
            base += eq * (dates[i] - dates[i - 1]).days / 365.0
        if i + 1 == len(dates) or dates[i + 1].year != dates[i].year:
            y = dates[i].year
            eq -= max(base - costs.wealth_tax_exempt.get(y, 0.0), 0.0) * costs.wealth_tax.get(y, 0.0)
            base = 0.0
        out[i] = eq / prev - 1.0
    return pd.Series(out, index=dates, name="cash_net")


def benchmark_returns(panel: Panel, cache: S.FactorCache, params: S.Params, costs: B.Costs | None = None,
                      capital: float = 100_000.0, start: str | None = None) -> pd.DataFrame:
    """Daily returns of the yardsticks. None of them pays trading costs; only ``cash_net`` pays taxes.

    cash         the market's cash rate (CDI, or STIBOR floored at zero)
    cash_net     that rate after the taxes an investor would pay on it
    index        the market index (Ibovespa, OMXS30), price only
    universe_ew  equal-weight basket of the same liquid universe the strategy picks from
    fund         the market's index ETF with dividends reinvested, when it has one (Sweden: XACT Sverige)
    """
    costs = costs or M.current().costs()
    ret = panel.returns()
    elig = S.eligibility(cache, params)
    out = pd.DataFrame(index=panel.dates)
    out["cash"] = panel.cdi_daily
    out["cash_net"] = cash_net_returns(panel, costs, capital, start)
    out["index"] = panel.macro[U.IBOV].pct_change(fill_method=None).fillna(0.0)
    # membership known the day before
    out["universe_ew"] = ret.where(elig.shift(1).fillna(False).astype(bool)).mean(axis=1).fillna(0.0)
    fund = M.current().fund
    if fund and fund in panel.macro:
        out["fund"] = panel.macro[fund].pct_change(fill_method=None).fillna(0.0)
    return out


def series_labels(m: M.Market | None = None) -> dict[str, str]:
    m = m or M.current()
    return {"strategy": "strategy", "cash": m.rate_name, "cash_net": f"{m.rate_name} net",
            "index": m.index_name, "universe_ew": "equal weight", "fund": f"{m.fund_name} w/ dividends"}


def _stats(r: pd.Series, cdi: pd.Series, exposure: pd.Series | None = None) -> dict:
    st = B.perf_stats(r, cdi, exposure)
    keep = ("cagr", "vol", "sharpe", "max_dd", "worst_month", "avg_exposure")
    return {k: float(st[k]) for k in keep if k in st and st[k] is not None and np.isfinite(st[k])}


def evaluate(panel: Panel | None = None, params: S.Params | None = None,
             rules: B.PortfolioRules = B.PortfolioRules(), costs: B.Costs | None = None, start: str | None = None,
             periods: dict | None = None) -> dict:
    """Run the strategy from ``start`` to the last bar and compare it with the yardsticks, period by period.

    Anything left as None comes from the active market (``market.current()``), including its strategy:
    with ``params`` given, the breakout rules run whatever the market's strategy is.
    """
    m = M.current()
    explicit_params = params
    params = params or m.params()
    costs = costs or m.costs()
    start = start or m.history_start
    periods = periods or m.periods
    panel = panel or load_panel()
    cache = S.FactorCache(panel)
    if m.strategy == "rotation" and explicit_params is None:
        signals, rules = m.signals(cache), m.rules(rules.initial_capital)
    else:
        signals = S.build_signals(cache, params)
    result = B.run_backtest(panel, signals, rules, costs, start=start)
    bench = benchmark_returns(panel, cache, params, costs, rules.initial_capital, start).loc[result.equity.index]
    trips = B.round_trips(result.trades)
    rows = []
    for name, (a, b) in periods.items():
        r = result.returns.loc[a:b]
        if len(r) < 60:
            continue
        cdi = panel.cdi_daily
        row = {"period": name, "series": "strategy", **_stats(r, cdi, result.exposure.loc[a:b])}
        t = trips[(trips["entry_date"] >= r.index[0]) & (trips["entry_date"] <= r.index[-1]) & (trips["reason"] != "open")]
        row.update(B.trade_stats(result.trades[result.trades["pos_id"].isin(t["pos_id"])]) if len(t) else {"n_trades": 0})
        rows.append(row)
        for col in bench.columns:
            if col == "fund" and pd.Timestamp(a) < pd.Timestamp(m.fund_from or a):
                continue                  # the fund's dividends are incomplete before fund_from
            rows.append({"period": name, "series": col, **_stats(bench[col].loc[a:b], cdi)})
    table = pd.DataFrame(rows)
    return {"panel": panel, "cache": cache, "signals": signals, "result": result, "benchmarks": bench,
            "round_trips": trips, "table": table}


def format_table(table: pd.DataFrame) -> str:
    cols = {"cagr": "return %/yr", "vol": "vol %", "sharpe": "Sharpe", "max_dd": "max DD %",
            "avg_exposure": "invested %", "n_trades": "trades", "win_rate": "win %", "expectancy_r": "avg R"}
    out = table[["period", "series"] + [c for c in cols if c in table]].copy()
    for c in ("cagr", "vol", "max_dd", "avg_exposure", "win_rate"):
        if c in out:
            out[c] = out[c] * 100.0
    out["series"] = out["series"].map(lambda s: series_labels().get(s, s))
    out = out.rename(columns=cols).set_index(["period", "series"])
    return out.to_string(float_format=lambda x: f"{x:,.2f}", na_rep="")


def write_outputs(ev: dict, out_dir: Path = OUTPUT_DIR) -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    res: B.Result = ev["result"]
    curves = (1.0 + ev["benchmarks"]).cumprod() * res.rules.initial_capital
    curves.insert(0, "strategy", res.equity)
    curves["invested"] = res.exposure
    curves["budget"] = ev["signals"].exposure_cap.reindex(res.equity.index)
    curves["positions"] = res.n_positions
    paths = {"equity": out_dir / "equity_curve.csv", "trades": out_dir / "trades.csv", "summary": out_dir / "summary.json"}
    curves.round(6).to_csv(paths["equity"], index_label="date")
    ev["round_trips"].to_csv(paths["trades"], index=False)
    summary = {"last_bar": str(res.equity.index[-1].date()), "periods": json.loads(ev["table"].to_json(orient="records"))}
    paths["summary"].write_text(json.dumps(summary, indent=1))
    return paths


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Backtest the selected strategy and print the evidence by period.")
    ap.add_argument("--market", default="br", choices=sorted(M.MARKETS), help="br = B3, se = Nasdaq Stockholm; no, dk, fi = research-only markets")
    ap.add_argument("--start", default=None, help="first day of the run (default: the market's history start)")
    ap.add_argument("--capital", type=float, default=100_000.0, help="initial capital in local money")
    ap.add_argument("--exempt-20k", action="store_true",
                    help="Brazil: model the tax exemption for months with stock sales up to R$20,000")
    args = ap.parse_args(argv)
    m = M.use(args.market)
    ev = evaluate(rules=B.PortfolioRules(initial_capital=args.capital), costs=m.costs(args.exempt_20k),
                  start=args.start)
    print(f"{m.name} ({m.exchange}), {m.currency}")
    print(format_table(ev["table"]))
    out_dir = OUTPUT_DIR if m.key == "br" else OUTPUT_DIR / m.key
    paths = write_outputs(ev, out_dir)
    lab = series_labels(m)
    print(f"\nSharpe is measured over gross {lab['cash']}. '{lab['cash_net']}' is the cash rate after the taxes "
          "an investor pays on it, the investable hurdle;")
    print("the strategy's numbers are after every trading cost and tax of the market:")
    print(f"  costs: {m.costs_label}\n  taxes: {m.tax_label}")
    print("files:", ", ".join(str(p) for p in paths.values()))


if __name__ == "__main__":
    main()
