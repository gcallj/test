"""Evaluate the selected strategy on history and write the evidence files.

    python -m active_rr.report              # needs the cache: python -m active_rr.data

The periods below are the research protocol, not a presentation choice: every
rule was designed on 2006-2019 only, 2020-2022 was looked at once to confirm
(and led to one documented fix), and 2023 onward was run a single time at the
very end. Judge the strategy on the unseen years, not on the design years.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import backtest as B
from . import strategy as S
from . import universe as U
from .data import Panel, load_panel

OUTPUT_DIR = Path(__file__).resolve().parent / "output"
HISTORY_START = "2006-01-02"
PERIODS = {
    "design 2006-2019": ("2006-01-02", "2019-12-31"),
    "validation 2020-2022": ("2020-01-01", "2022-12-31"),
    "test 2023-now": ("2023-01-01", None),
    "unseen 2020-now": ("2020-01-01", None),
    "full 2006-now": ("2006-01-02", None),
}
CASH_TAX = 0.15     # a CDI fund pays income tax too: the investable hurdle is CDI net of tax


def benchmark_returns(panel: Panel, cache: S.FactorCache, params: S.Params) -> pd.DataFrame:
    """Daily returns of the yardsticks. None of them pays trading costs or taxes except ``cdi_net``."""
    ret = panel.returns()
    elig = S.eligibility(cache, params)
    out = pd.DataFrame(index=panel.dates)
    out["cdi"] = panel.cdi_daily
    out["cdi_net"] = panel.cdi_daily * (1.0 - CASH_TAX)
    out["ibovespa"] = panel.macro[U.IBOV].pct_change(fill_method=None).fillna(0.0)
    # equal-weight basket of the same liquid universe the strategy picks from (membership known the day before)
    out["universe_ew"] = ret.where(elig.shift(1).fillna(False).astype(bool)).mean(axis=1).fillna(0.0)
    return out


def _stats(r: pd.Series, cdi: pd.Series, exposure: pd.Series | None = None) -> dict:
    st = B.perf_stats(r, cdi, exposure)
    keep = ("cagr", "vol", "sharpe", "max_dd", "worst_month", "avg_exposure")
    return {k: float(st[k]) for k in keep if k in st and st[k] is not None and np.isfinite(st[k])}


def evaluate(panel: Panel | None = None, params: S.Params = S.Params(), rules: B.PortfolioRules = B.PortfolioRules(),
             costs: B.Costs = B.Costs(), start: str = HISTORY_START) -> dict:
    """Run the strategy from ``start`` to the last bar and compare it with the yardsticks, period by period."""
    panel = panel or load_panel()
    cache = S.FactorCache(panel)
    signals = S.build_signals(cache, params)
    result = B.run_backtest(panel, signals, rules, costs, start=start)
    bench = benchmark_returns(panel, cache, params).loc[result.equity.index]
    trips = B.round_trips(result.trades)
    rows = []
    for name, (a, b) in PERIODS.items():
        r = result.returns.loc[a:b]
        if len(r) < 60:
            continue
        cdi = panel.cdi_daily
        row = {"period": name, "series": "strategy", **_stats(r, cdi, result.exposure.loc[a:b])}
        t = trips[(trips["entry_date"] >= r.index[0]) & (trips["entry_date"] <= r.index[-1]) & (trips["reason"] != "open")]
        row.update(B.trade_stats(result.trades[result.trades["pos_id"].isin(t["pos_id"])]) if len(t) else {"n_trades": 0})
        rows.append(row)
        for col in bench.columns:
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
    ap.add_argument("--start", default=HISTORY_START)
    ap.add_argument("--capital", type=float, default=100_000.0)
    ap.add_argument("--exempt-20k", action="store_true",
                    help="model the tax exemption for months with stock sales up to R$20,000")
    args = ap.parse_args(argv)
    costs = B.Costs(equity_exempt_sales=20_000.0 if args.exempt_20k else 0.0)
    ev = evaluate(rules=B.PortfolioRules(initial_capital=args.capital), costs=costs, start=args.start)
    print(format_table(ev["table"]))
    paths = write_outputs(ev)
    print("\nSharpe is measured over gross CDI. 'cdi_net' is CDI after 15% income tax, the investable hurdle;")
    print("the strategy's numbers are after brokerage, fees, slippage and income tax.")
    print("files:", ", ".join(str(p) for p in paths.values()))


if __name__ == "__main__":
    main()
