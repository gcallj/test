"""Build the interactive simulator page (the strategy replayed day by day in the browser).

    python -m active_rr.simulator        # writes active_rr/output/simulator.html and output/simulator_site/

The page carries its own copy of the backtest engine (JavaScript) plus the
prices and pre-computed signals, so a person can change the starting day, the
capital or the risk settings and watch the book evolve. ``page_equivalent``
returns exactly the numbers the page decodes, so the JavaScript engine can be
checked against :func:`active_rr.backtest.run_backtest` to the cent.
"""

from __future__ import annotations

import argparse
import base64
import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from . import backtest as B
from . import strategy as S
from . import universe as U
from .data import Panel, load_panel
from .report import HISTORY_START, OUTPUT_DIR, PERIODS, benchmark_returns

TEMPLATE = Path(__file__).resolve().parent / "simulator_template.html"
DATA_MARK = "/*__SIM_DATA__*/"
SCORE_DECIMALS, STOP_DECIMALS = 4, 6
RATIO_RANGE = 1.0            # open/low are stored as ln(price / close) in [-1, 1] on 16 bits


def _b64(a: np.ndarray) -> str:
    return base64.b64encode(np.ascontiguousarray(a).tobytes()).decode("ascii")


def _code_ratio(px: np.ndarray, close: np.ndarray) -> np.ndarray:
    with np.errstate(divide="ignore", invalid="ignore"):
        x = np.log(px / close)
    code = np.rint((np.clip(x, -RATIO_RANGE, RATIO_RANGE) + RATIO_RANGE) / (2 * RATIO_RANGE) * 65534.0) + 1.0
    return np.where(np.isfinite(x), code, 0.0).astype("<u2")


def _decode_ratio(code: np.ndarray, close: np.ndarray) -> np.ndarray:
    x = (code.astype(float) - 1.0) / 65534.0 * (2 * RATIO_RANGE) - RATIO_RANGE
    return np.where(code > 0, close * np.exp(x), np.nan)


def page_equivalent(panel: Panel, signals: B.Signals, start: str = HISTORY_START) -> tuple[Panel, B.Signals]:
    """The panel and signals exactly as the page sees them (float32 closes, 16-bit open/low, rounded scores)."""
    i0 = int(panel.dates.searchsorted(pd.Timestamp(start)))
    cut = lambda df: df.iloc[i0:]
    close32 = cut(panel.close).astype("float32").astype(float)
    o = pd.DataFrame(_decode_ratio(_code_ratio(cut(panel.open).values, close32.values), close32.values),
                     index=close32.index, columns=close32.columns)
    low = pd.DataFrame(_decode_ratio(_code_ratio(cut(panel.low).values, close32.values), close32.values),
                       index=close32.index, columns=close32.columns)
    traded = cut(panel.traded) & o.notna() & close32.notna()
    cdi = cut(panel.cdi_daily).astype("float32").astype(float)
    p = replace(panel, open=o, low=low, high=cut(panel.high), close=close32, raw_close=cut(panel.raw_close),
                volume=cut(panel.volume), traded_value=cut(panel.traded_value), traded=traded,
                macro=cut(panel.macro), cdi_daily=cdi, cdi_annual=cut(panel.cdi_annual))
    s = replace(signals, entry_score=cut(signals.entry_score).round(SCORE_DECIMALS),
                stop_dist=cut(signals.stop_dist).round(STOP_DECIMALS), exit_flag=cut(signals.exit_flag),
                exposure_cap=cut(signals.exposure_cap))
    return p, s


def build_bundle(panel: Panel | None = None, params: S.Params = S.Params(), rules: B.PortfolioRules = B.PortfolioRules(),
                 costs: B.Costs = B.Costs(), start: str = HISTORY_START) -> list[dict]:
    """One meta record followed by one record per stock that ever produced an entry signal."""
    panel = panel or load_panel()
    cache = S.FactorCache(panel)
    full_signals = S.build_signals(cache, params)
    bench = benchmark_returns(panel, cache, params)
    regime = S.regime_table(cache.market(params.min_traded_value), params.regime)
    p, sig = page_equivalent(panel, full_signals, start)
    dates = p.dates
    i0 = int(panel.dates.searchsorted(dates[0]))
    ibov = panel.macro[U.IBOV]
    meta = {
        "kind": "meta", "version": 1, "last_bar": str(dates[-1].date()),
        "days": [int(d) for d in (dates - pd.Timestamp("1970-01-01")).days],
        "cdi": _b64(p.cdi_daily.values.astype("<f4")),
        "cdi_annual": _b64(cache.market(params.min_traded_value)["cdi_annual"].reindex(dates).values.astype("<f4")),
        "ibov": _b64(ibov.reindex(dates).values.astype("<f4")),
        "ibov_prev": float(ibov.iloc[i0 - 1]) if i0 > 0 else float(ibov.iloc[i0]),
        "ew": _b64(bench["universe_ew"].reindex(dates).values.astype("<f4")),
        "budget": "".join(str(int(round(v * 2))) for v in sig.exposure_cap.values),
        "regime": [{"name": n, "rule": S.REGIME_COMPONENTS[n][0], "required": n in params.regime_required,
                    "on": "".join("1" if v else "0" for v in regime[n].reindex(dates).values)} for n in params.regime],
        "defaults": {
            "capital": rules.initial_capital, "risk_per_trade": rules.risk_per_trade, "max_positions": rules.max_positions,
            "max_weight": rules.max_weight, "drift_cap": rules.drift_cap, "sector_cap": rules.max_sector_positions,
            "min_order": rules.min_order, "min_fill": rules.min_fill, "stale_exit": rules.stale_exit,
            "trim_on_cap": rules.trim_on_cap, "brokerage": costs.brokerage, "fee_rate": costs.fee_rate,
            "slippage": costs.slippage, "tax": costs.tax["equity"], "cash_tax": costs.cash_tax},
        "periods": [{"key": k.split()[0], "from": a, "to": b or str(dates[-1].date())}
                    for k, (a, b) in PERIODS.items() if k.split()[0] in ("design", "validation", "test")],
    }
    records = [meta]
    for t in p.tickers:
        if U.asset_class(t) not in params.classes:
            continue
        score, stop = sig.entry_score[t].values, sig.stop_dist[t].values
        idx = np.flatnonzero(np.isfinite(score) & np.isfinite(stop) & (stop > 0))
        if not len(idx):
            continue
        c = p.close[t].values
        entries: list = []
        for i in idx:
            entries += [int(i), float(score[i]), float(stop[i])]
        records.append({
            "kind": "asset", "t": t.replace(".SA", ""), "sector": U.sector(t),
            "c": _b64(c.astype("<f4")), "o": _b64(_code_ratio(p.open[t].values, c)), "l": _b64(_code_ratio(p.low[t].values, c)),
            "x": _b64(np.packbits(sig.exit_flag[t].values.astype(bool), bitorder="little")),
            "tr": _b64(np.packbits(p.traded[t].values.astype(bool), bitorder="little")),
            "e": entries})
    return records


def dumps(records: list[dict]) -> str:
    """A JSON array with one record per line."""
    return "[\n" + ",\n".join(json.dumps(r, separators=(",", ":"), allow_nan=False) for r in records) + "\n]\n"


def write_page(records: list[dict], out_dir: Path = OUTPUT_DIR) -> dict[str, Path]:
    """Write a single-file page (opens from disk) and a two-file site (page + data.json) for hosting."""
    out_dir.mkdir(parents=True, exist_ok=True)
    template = TEMPLATE.read_text(encoding="utf-8")
    assert template.count(DATA_MARK) == 1, "template must contain the data marker exactly once"
    data = dumps(records)
    single = out_dir / "simulator.html"
    single.write_text(template.replace(DATA_MARK, "window.__SIM_DATA__ = " + data.strip() + ";"), encoding="utf-8")
    site = out_dir / "simulator_site"
    site.mkdir(exist_ok=True)
    (site / "index.html").write_text(template.replace(DATA_MARK, ""), encoding="utf-8")
    (site / "data.json").write_text(data, encoding="utf-8")
    return {"single": single, "site_index": site / "index.html", "site_data": site / "data.json"}


_NODE_RUNNER = r"""
const fs = require("fs");
const html = fs.readFileSync(process.argv[2], "utf8");
const src = html.match(/<script id="engine">([\s\S]*?)<\/script>/)[1];
const SimEngine = new Function(src + "; return SimEngine;")();
const D = SimEngine.decode(JSON.parse(fs.readFileSync(process.argv[3], "utf8")));
const d = D.meta.defaults;
const out = JSON.parse(process.argv[4]).map(c => {
  const only = c.only ? D.assets.findIndex(x => x.name === c.only) : -1, allIn = only >= 0 && c.all_in;
  const r = SimEngine.simulate(D, {
    start: c.start, capital: c.capital, only: only, riskPerTrade: allIn ? 1 : c.risk, maxPositions: allIn ? 1 : c.npos,
    maxWeight: allIn ? 1 : +(1.5 / c.npos).toFixed(4), driftCap: allIn ? 0 : +(2 / c.npos).toFixed(4), sectorCap: d.sector_cap, minOrder: d.min_order, minFill: d.min_fill,
    staleExit: d.stale_exit, trimOnCap: d.trim_on_cap, regimeOn: c.regime, costsOn: c.costs, taxOn: c.tax, exempt: c.exempt,
    brokerage: d.brokerage, feeRate: d.fee_rate, slippage: d.slippage, tax: d.tax, cashTax: d.cash_tax });
  return { equity: Array.from(r.equity.slice(c.start)), trades: r.trips.length, taxes: r.taxes, only: only };
});
process.stdout.write(JSON.stringify(out));
"""

# settings the page can be put in; ``at`` is where the run starts, as a fraction of the history
PARITY_CASES = [
    {"at": 0.0, "capital": 100_000, "risk": 0.01, "npos": 10, "regime": True, "costs": True, "tax": True, "exempt": False},
    {"at": 0.675, "capital": 30_000, "risk": 0.02, "npos": 5, "regime": True, "costs": True, "tax": True, "exempt": True},
    {"at": 0.193, "capital": 250_000, "risk": 0.005, "npos": 15, "regime": False, "costs": False, "tax": False, "exempt": False},
    {"at": 0.81, "capital": 100_000, "risk": 0.015, "npos": 8, "regime": False, "costs": True, "tax": True, "exempt": False},
    # one stock alone: with the rule's sizing, and with the whole book on each entry
    {"at": 0.0, "capital": 100_000, "risk": 0.01, "npos": 10, "regime": True, "costs": True, "tax": True, "exempt": False,
     "only": "PETR4"},
    {"at": 0.3, "capital": 50_000, "risk": 0.01, "npos": 10, "regime": False, "costs": True, "tax": True, "exempt": True,
     "only": "VALE3", "all_in": True},
]
PARITY_TOLERANCE = 1e-9


def check_parity(paths: dict[str, Path], panel: Panel | None = None, params: S.Params = S.Params(),
                 start: str = HISTORY_START, cases: list[dict] | None = None) -> list[dict]:
    """Run the page's JavaScript engine in Node and compare it with the Python backtest, day by day."""
    import subprocess

    panel = panel or load_panel()
    p, sig = page_equivalent(panel, S.build_signals(S.FactorCache(panel), params), start)
    cases = [{**c, "start": int(c["at"] * len(p.dates))} for c in (cases or PARITY_CASES)]
    runner = paths["site_index"].parent / "_parity_runner.js"
    runner.write_text(_NODE_RUNNER)
    try:
        raw = subprocess.run(["node", str(runner), str(paths["site_index"]), str(paths["site_data"]), json.dumps(cases)],
                             check=True, capture_output=True, text=True).stdout
    finally:
        runner.unlink(missing_ok=True)
    rows = []
    for case, js in zip(cases, json.loads(raw)):
        n = case["npos"]
        if case.get("only") and js["only"] < 0:
            raise ValueError(f"{case['only']} is not in the simulator's data")
        if case.get("all_in"):
            rules = B.PortfolioRules(initial_capital=case["capital"], risk_per_trade=1.0, max_positions=1, max_weight=1.0,
                                     drift_cap=0.0)
        else:
            rules = B.PortfolioRules(initial_capital=case["capital"], risk_per_trade=case["risk"], max_positions=n,
                                     max_weight=round(1.5 / n, 4), drift_cap=round(2.0 / n, 4))
        base = B.Costs() if case["costs"] else B.Costs(brokerage=0.0, fee_rate=0.0, slippage=0.0)
        costs = replace(base, equity_exempt_sales=20_000.0 if case["exempt"] else 0.0) if case["tax"] \
            else replace(base, tax=dict(B.NO_TAX), cash_tax=0.0)
        s = sig if case["regime"] else replace(sig, exposure_cap=pd.Series(1.0, index=sig.exposure_cap.index))
        if case.get("only"):                     # one stock alone: every other entry signal is dropped
            keep = s.entry_score.columns == case["only"] + ".SA"
            s = replace(s, entry_score=s.entry_score.where(np.broadcast_to(keep, s.entry_score.shape)))
        res = B.run_backtest(p, s, rules, costs, start=str(p.dates[case["start"]].date()))
        diff = np.abs(np.array(js["equity"]) / res.equity.values - 1.0)
        rows.append({"start": str(p.dates[case["start"]].date()), "only": case.get("only", ""), "final_python": float(res.equity.iloc[-1]),
                     "final_page": js["equity"][-1], "max_rel_diff": float(diff.max()),
                     "positions_python": int(B.round_trips(res.trades)["pos_id"].nunique()), "positions_page": js["trades"]})
    return rows


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Build the interactive simulator page.")
    ap.add_argument("--start", default=HISTORY_START)
    ap.add_argument("--check", action="store_true", help="verify the page's engine against the Python backtest (needs node)")
    args = ap.parse_args(argv)
    panel = load_panel()
    records = build_bundle(panel, start=args.start)
    paths = write_page(records)
    size = paths["site_data"].stat().st_size / 1e6
    print(f"{len(records) - 1} stocks, {len(records[0]['days'])} sessions, data {size:.1f} MB")
    for k, v in paths.items():
        print(f"{k}: {v}")
    if args.check:
        rows = check_parity(paths, panel, start=args.start)
        for row in rows:
            print("parity", row)
        if any(r["max_rel_diff"] > PARITY_TOLERANCE or r["positions_python"] != r["positions_page"] for r in rows):
            raise SystemExit("the page's engine and the Python backtest disagree")


if __name__ == "__main__":
    main()
