"""Build the interactive simulator page (each market's strategy replayed day by day in the browser).

    python -m active_rr.simulator          # writes active_rr/output/simulator.html and output/simulator_site/
    python -m active_rr.simulator --check  # also runs the page's engine in Node against the Python backtest

The page carries its own copy of the backtest engine (JavaScript) plus the
prices and pre-computed signals of every market with a daily page (Brazil's
breakout rules and Sweden's monthly rotation), so a person can change the
starting day, the capital, the settings or the stock and watch the book
evolve. Each buy carries the values its rules saw and each exit the rule that
fired, so the page can say why every trade happened. ``page_equivalent``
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
from . import market as M
from . import rotation as RT
from . import strategy as S
from . import universe as U
from .data import Panel, load_panel
from .report import OUTPUT_DIR, benchmark_returns

TEMPLATE = Path(__file__).resolve().parent / "simulator_template.html"
DATA_MARK = "/*__SIM_DATA__*/"
SCORE_DECIMALS, STOP_DECIMALS = 4, 6
RATIO_RANGE = 1.0            # open/low are stored as ln(price / close) in [-1, 1] on 16 bits
MARKETS = ("br", "se")       # markets with a simulator (the page's market switch)

# exit codes, one byte per stock and day: which rule set the exit flag (0 = none)
BREAKOUT_EXIT = {"below_sma": 1, "score": 2, "illiquid": 4, "rank": 8}
ROTATION_EXIT = {"rank": 1, "illiquid": 2}

# words of the page that depend on the market (English, like the rest of the simulator)
LABELS = {
    "br": {
        "title": "B3", "cash": "CDI", "cash_net": "CDI after tax", "tax": "Income tax", "regime": "Regime filter",
        "regime_off": "Regime filter off", "lede": (
            "Replays the rule set selected for Brazil, one trading day at a time. Money sits in cash earning CDI. "
            "Stocks are bought only while interest rates are not rising, and only when a liquid stock in a strong "
            "uptrend closes at a new 20-day high. The rules were designed on 2006 to 2019 and most of the gain comes "
            "from those years, so judge them by the shaded years that came after."),
        "rules": (
            "Budget for stocks: 0% while the policy rate has risen over the last six months, 50% when rates are "
            "friendly but the Ibovespa is under its 200-day average, 100% when both are friendly. Buy at the next "
            "open when a liquid stock is above its 200-day average, its 50-day average is above the 200-day, its "
            "six-month return beats CDI, its momentum score is at least 1.0, and it closes above the highest high of "
            "the 20 sessions before. Size each position so a stop-out costs the chosen risk; at most 15% per stock at "
            "entry, trimmed back if it passes 20%; three stocks per sector group. The stop sits 3 ATR(20) under the "
            "entry (between 4% and 15%) and never moves. There is no profit target: sell when the close falls under "
            "the 200-day average, the momentum score turns negative, the stop is hit, the stock loses liquidity, or "
            "the budget shrinks."),
        "costs": (
            "Orders fill at the next session's open with 0.10% slippage, R$7 brokerage and exchange fees; stops that "
            "gap fill at the open. Income tax is 15% of monthly net gains with losses carried forward, and 15% on "
            "the interest earned by idle cash. The CDI line carries the same 15% tax when income tax is on."),
        "limits": (
            "The stock list is today's list, so companies that failed or were delisted are missing; that flatters "
            "every line built from it. Prices come from Yahoo Finance after documented cleaning, and CDI is a monthly "
            "series. Twenty years hold only a handful of interest-rate cycles, which is thin evidence for the regime "
            "rule. Past results do not predict future ones."),
        "selected": ("Read the design years as the rules marking their own homework. The validation years are not "
                     "fully clean either: the first version failed there, which is why the interest-rate rule became "
                     "a hard gate. The test years were looked at once, after everything was frozen."),
    },
    "se": {
        "title": "Nasdaq Stockholm", "cash": "Cash (STIBOR)", "cash_net": "Cash after ISK tax", "tax": "ISK tax",
        "regime": "Protection (index filter)", "regime_off": "Protection off", "lede": (
            "Replays Sweden's monthly rotation, one trading day at a time. On the last session of each month the "
            "liquid Stockholm shares are ranked by their 12-month return without the last month; the ten best are "
            "bought in equal weights at the next open, and a holding is sold only when it falls below 20th place at "
            "a review or loses liquidity. No stop and no profit target. The rule was chosen in December 2026 after "
            "seeing every year shown here, so none of them is out of sample."),
        "rules": (
            "On the last session of each month, rank the liquid shares (median traded value of at least 5 million "
            "SEK a day) by 12-1 momentum. Buy the top 10 not yet held, if a slot is free, at the next open, 10% of "
            "the book each, at most three per sector. Sell at a review when a holding ranks below 20th, or at any "
            "time when it loses liquidity. No stop, no target, no rebalancing between reviews. With protection on, "
            "the whole book goes to cash for the month after OMXS30 closes a month under its 200-day average."),
        "costs": (
            "Orders fill at the next session's open with 0.10% slippage and Avanza courtage (the cheapest class for "
            "each order). The ISK account pays a yearly tax on its average value (about 0.4% to 1.1% a year; "
            "300,000 SEK tax-free from 2026) and no tax on gains; the current year's tax is charged on the last day "
            "of data, so the book can show a small negative cash there. Idle cash earns STIBOR 3m, never below 0%."),
        "limits": (
            "The stock list is today's Large and Mid Cap list, so companies that failed or left are missing; that "
            "flatters every line built from it. OMXS30 is a price index without dividends (about 3% a year). The "
            "rule was picked after a cross-market check (README), by a small margin over a low-volatility rotation. "
            "Past results do not predict future ones."),
        "selected": ("The selected rule is the always-invested version. The protected version is a risk choice: it "
                     "cut the 2008 falls in Oslo and Helsinki by about half and cost return in rising years."),
    },
}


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


def page_equivalent(panel: Panel, signals: B.Signals, start: str | None = None) -> tuple[Panel, B.Signals]:
    """The panel and signals exactly as the page sees them (float32 closes, 16-bit open/low, rounded scores)."""
    i0 = int(panel.dates.searchsorted(pd.Timestamp(start or M.current().history_start)))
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
                macro=cut(panel.macro), cdi_daily=cdi, cdi_annual=cut(panel.cdi_annual),
                price=None if panel.price is None else cut(panel.price))
    s = replace(signals, entry_score=cut(signals.entry_score).round(SCORE_DECIMALS),
                stop_dist=cut(signals.stop_dist).round(STOP_DECIMALS), exit_flag=cut(signals.exit_flag),
                exposure_cap=cut(signals.exposure_cap))
    return p, s


def strategy_inputs(cache: S.FactorCache, params: S.Params | None = None):
    """Signals, rules and parameters of the active market's strategy as the simulator runs it.

    For the rotation the signals carry the index filter (the protected version); the page switches
    it off with the regime box, which gives the always-invested rule."""
    m = M.current()
    if m.strategy == "rotation":
        rp = replace(m.rotation_params(), regime="index_sma200")
        return RT.build_rotation_signals(cache, rp), RT.rotation_rules(rp), rp
    params = params or m.params()
    return S.build_signals(cache, params), B.PortfolioRules(), params


def exit_codes(cache: S.FactorCache, params) -> pd.DataFrame:
    """Which rule set each exit flag: the bits of ``BREAKOUT_EXIT`` or ``ROTATION_EXIT`` (0 = no exit)."""
    panel = cache.panel
    if isinstance(params, RT.RotationParams):
        elig = RT.eligible(cache, params)
        s = RT.scores(cache, params)[params.score].where(elig)
        rank = s.rank(axis=1, ascending=False)
        reb = pd.DataFrame(np.repeat(RT.month_ends(panel.dates)[:, None], len(panel.tickers), axis=1),
                           index=panel.dates, columns=panel.tickers)
        code = ((reb & ((rank > params.hold_n) | s.isna()) & elig).astype(np.uint8) * ROTATION_EXIT["rank"]
                + (~elig).astype(np.uint8) * ROTATION_EXIT["illiquid"])
        return code
    opp = S.opportunity_frame(cache, params)
    code = (opp["score"] < params.score_exit).astype(np.uint8) * BREAKOUT_EXIT["score"]
    if params.exit_trend != "none":
        n = int(params.exit_trend.replace("sma", ""))
        code += (panel.close.ffill(limit=5) < cache.sma(n)).astype(np.uint8) * BREAKOUT_EXIT["below_sma"]
    if params.hold_n > 0:
        code += (opp["rank"] > params.hold_n).astype(np.uint8) * BREAKOUT_EXIT["rank"]
    code += (~opp["eligible"]).astype(np.uint8) * BREAKOUT_EXIT["illiquid"]
    return code


def _periods(m: M.Market, last: str) -> list[dict]:
    if m.key == "br":
        names = {"design": ("Design years", False), "validation": ("Validation years", True), "test": ("Test years", True)}
        return [{"key": k.split()[0], "label": names[k.split()[0]][0], "shade": names[k.split()[0]][1], "from": a,
                 "to": b or last} for k, (a, b) in m.periods.items() if k.split()[0] in names]
    return [{"key": k, "label": k.replace("-now", "-" + last[:4]).replace("-", "–"), "shade": False, "from": a,
             "to": b or last} for k, (a, b) in m.periods.items() if not k.startswith("full")]


def build_bundle(panel: Panel | None = None, params: S.Params | None = None, rules: B.PortfolioRules | None = None,
                 costs: B.Costs | None = None, start: str | None = None) -> list[dict]:
    """One meta record followed by one record per stock that ever produced an entry signal (active market)."""
    m = M.current()
    panel = panel or load_panel()
    start = start or m.history_start
    cache = S.FactorCache(panel)
    full_signals, default_rules, sparams = strategy_inputs(cache, params)
    rules = rules or default_rules
    costs = costs or m.costs()
    rotation = isinstance(sparams, RT.RotationParams)
    bench = benchmark_returns(panel, cache, m.params(), costs, rules.initial_capital, start)
    codes = exit_codes(cache, sparams)
    assert ((codes.values != 0) == full_signals.exit_flag.reindex_like(codes).fillna(True).values.astype(bool)).all(), \
        "exit codes must reproduce the exit flags"
    p, sig = page_equivalent(panel, full_signals, start)
    dates = p.dates
    i0 = int(panel.dates.searchsorted(dates[0]))
    ibov = panel.macro[U.IBOV]
    if rotation:
        on = sig.exposure_cap > 0
        regime = [{"name": "index_sma200", "rule": f"{m.index_name} above its 200-day average at the last month end",
                   "required": True, "on": "".join("1" if v else "0" for v in on.values)}]
        raw_score = RT.scores(cache, sparams)[sparams.score]
        extra = raw_score.where(RT.eligible(cache, sparams)).rank(axis=1, ascending=False)
        raw_score = raw_score.iloc[i0:]
        reviews = np.flatnonzero(RT.month_ends(panel.dates)[i0:])
    else:
        table = S.regime_table(cache.market(sparams.min_traded_value), sparams.regime)
        regime = [{"name": n, "rule": S.REGIME_COMPONENTS[n][0], "required": n in sparams.regime_required,
                   "on": "".join("1" if v else "0" for v in table[n].reindex(dates).values)} for n in sparams.regime]
        extra = panel.high.shift(1).rolling(20, min_periods=12).max()
        reviews = np.array([], dtype=int)
    extra = extra.iloc[i0:]
    labels = LABELS.get(m.key, LABELS["br"])
    meta = {
        "kind": "meta", "version": 2, "last_bar": str(dates[-1].date()),
        "market": {"key": m.key, "name": m.name, "currency": m.currency, "money": m.money,
                   "index_name": m.index_name, "rate_name": m.rate_name, "strategy": "rotation" if rotation else "breakout",
                   "n": getattr(sparams, "n", rules.max_positions), "hold_n": getattr(sparams, "hold_n", 0),
                   "score_name": "12-1 momentum" if rotation else "momentum score", **labels},
        "days": [int(d) for d in (dates - pd.Timestamp("1970-01-01")).days],
        "cdi": _b64(p.cdi_daily.values.astype("<f4")),
        "cdi_annual": _b64(cache.market(m.min_traded_value)["cdi_annual"].reindex(dates).values.astype("<f4")),
        "ibov": _b64(ibov.reindex(dates).values.astype("<f4")),
        "ibov_prev": float(ibov.iloc[i0 - 1]) if i0 > 0 else float(ibov.iloc[i0]),
        "ew": _b64(bench["universe_ew"].reindex(dates).fillna(0.0).values.astype("<f4")),
        "budget": "".join(str(int(round(v * 2))) for v in sig.exposure_cap.values),
        "regime": regime,
        "reviews": [int(r) for r in reviews],
        "extra": "rank" if rotation else "prior_high",
        "defaults": {
            "capital": rules.initial_capital, "risk_per_trade": rules.risk_per_trade, "max_positions": rules.max_positions,
            "max_weight": rules.max_weight, "drift_cap": rules.drift_cap, "sector_cap": rules.max_sector_positions,
            "min_order": rules.min_order, "min_fill": rules.min_fill, "stale_exit": rules.stale_exit,
            "trim_on_cap": rules.trim_on_cap, "trim_for_cash": rules.trim_for_cash, "cash_cushion": rules.cash_cushion,
            "brokerage": costs.brokerage, "fee_rate": costs.fee_rate, "slippage": costs.slippage,
            "courtage": [list(c) for c in costs.courtage], "tax": costs.tax["equity"], "cash_tax": costs.cash_tax,
            "wealth_tax": {str(y): v for y, v in costs.wealth_tax.items()},
            "wealth_exempt": {str(y): v for y, v in costs.wealth_tax_exempt.items()},
            "regime": not rotation, "exempt_available": m.key == "br", "fixed_sizing": rotation,
            "stop_rule": None if rotation else {"atr": sparams.atr_stop, "min": sparams.stop_min, "max": sparams.stop_max}},
        "periods": _periods(m, str(dates[-1].date())),
    }
    records = [meta]
    for t in p.tickers:
        if U.asset_class(t) != "equity" or (not rotation and U.asset_class(t) not in sparams.classes):
            continue
        score, stop = sig.entry_score[t].values, sig.stop_dist[t].values
        idx = np.flatnonzero(np.isfinite(score) & np.isfinite(stop) & (stop > 0))
        if not len(idx):
            continue
        c = p.close[t].values
        ex = extra[t].values
        entries: list = []
        for i in idx:
            entries += [int(i), float(score[i]), float(stop[i]), round(float(ex[i]), 4) if np.isfinite(ex[i]) else None]
        rec = {"kind": "asset", "t": t.replace(m.suffix, ""), "sector": U.sector(t),
               "c": _b64(c.astype("<f4")), "o": _b64(_code_ratio(p.open[t].values, c)), "l": _b64(_code_ratio(p.low[t].values, c)),
               "xr": _b64(codes[t].iloc[i0:].values.astype("<u1")),
               "tr": _b64(np.packbits(p.traded[t].values.astype(bool), bitorder="little")),
               "e": entries}
        if rotation:
            rk = extra[t].values[reviews]
            rec["rk"] = _b64(np.where(np.isfinite(rk), np.minimum(rk, 255), 0).astype("<u1"))
            rs = raw_score[t].values[reviews]
            rec["rs"] = _b64(rs.astype("<f4"))
        records.append(rec)
    return records


def dumps(records: list[dict]) -> str:
    """A JSON array with one record per line."""
    return "[\n" + ",\n".join(json.dumps(r, separators=(",", ":"), allow_nan=False) for r in records) + "\n]\n"


def write_page(bundles: dict[str, list[dict]] | list[dict], out_dir: Path = OUTPUT_DIR) -> dict[str, Path]:
    """Write a single-file page (opens from disk) and a site (page + one data file per market) for hosting."""
    if isinstance(bundles, list):
        bundles = {"br": bundles}
    out_dir.mkdir(parents=True, exist_ok=True)
    template = TEMPLATE.read_text(encoding="utf-8")
    assert template.count(DATA_MARK) == 1, "template must contain the data marker exactly once"
    data = {k: dumps(v) for k, v in bundles.items()}
    single = out_dir / "simulator.html"
    embedded = "{" + ",\n".join(f'"{k}": {v.strip()}' for k, v in data.items()) + "}"
    single.write_text(template.replace(DATA_MARK, "window.__SIM_DATA__ = " + embedded + ";"), encoding="utf-8")
    site = out_dir / "simulator_site"
    site.mkdir(exist_ok=True)
    (site / "index.html").write_text(template.replace(DATA_MARK, ""), encoding="utf-8")
    paths = {"single": single, "site_index": site / "index.html"}
    for k, v in data.items():
        paths[f"data_{k}"] = site / f"data_{k}.json"
        paths[f"data_{k}"].write_text(v, encoding="utf-8")
    listed = [{"key": k, "name": M.MARKETS[k].name if k in M.MARKETS else k, "exchange": M.MARKETS[k].exchange if k in M.MARKETS else ""}
              for k in bundles]
    paths["markets"] = site / "markets.json"
    paths["markets"].write_text(json.dumps(listed, ensure_ascii=False), encoding="utf-8")
    (site / "data.json").unlink(missing_ok=True)           # the Brazil-only file of earlier versions
    return paths


_NODE_RUNNER = r"""
const fs = require("fs");
const html = fs.readFileSync(process.argv[2], "utf8");
const src = html.match(/<script id="engine">([\s\S]*?)<\/script>/)[1];
const SimEngine = new Function(src + "; return SimEngine;")();
const D = SimEngine.decode(JSON.parse(fs.readFileSync(process.argv[3], "utf8")));
const out = JSON.parse(process.argv[4]).map(c => {
  const only = c.only ? D.assets.findIndex(x => x.name === c.only) : -1;
  const opt = SimEngine.options(D, { start: c.start, capital: c.capital, only: only, allIn: only >= 0 && !!c.all_in, risk: c.risk,
    npos: c.npos, regime: c.regime, costs: c.costs, tax: c.tax, exempt: c.exempt });
  const r = SimEngine.simulate(D, opt);
  return { equity: Array.from(r.equity.slice(c.start)), bcash: Array.from(r.bCdi.slice(c.start)), trades: r.trips.length,
           taxes: r.taxes, only: only };
});
process.stdout.write(JSON.stringify(out));
"""

# settings the page can be put in; ``at`` is where the run starts, as a fraction of the history
PARITY_CASES = {
    "br": [
        {"at": 0.0, "capital": 100_000, "risk": 0.01, "npos": 10, "regime": True, "costs": True, "tax": True, "exempt": False},
        {"at": 0.675, "capital": 30_000, "risk": 0.02, "npos": 5, "regime": True, "costs": True, "tax": True, "exempt": True},
        {"at": 0.193, "capital": 250_000, "risk": 0.005, "npos": 15, "regime": False, "costs": False, "tax": False, "exempt": False},
        {"at": 0.81, "capital": 100_000, "risk": 0.015, "npos": 8, "regime": False, "costs": True, "tax": True, "exempt": False},
        # one stock alone: with the rule's sizing, and with the whole book on each entry
        {"at": 0.0, "capital": 100_000, "risk": 0.01, "npos": 10, "regime": True, "costs": True, "tax": True, "exempt": False,
         "only": "PETR4"},
        {"at": 0.3, "capital": 50_000, "risk": 0.01, "npos": 10, "regime": False, "costs": True, "tax": True, "exempt": True,
         "only": "VALE3", "all_in": True},
    ],
    "se": [
        {"at": 0.0, "capital": 100_000, "regime": False, "costs": True, "tax": True},
        {"at": 0.0, "capital": 100_000, "regime": True, "costs": True, "tax": True},
        {"at": 0.55, "capital": 600_000, "regime": False, "costs": True, "tax": True},
        {"at": 0.3, "capital": 20_000, "regime": True, "costs": False, "tax": False},
        {"at": 0.1, "capital": 100_000, "regime": False, "costs": True, "tax": True, "only": "SAAB-B", "all_in": True},
    ],
}
PARITY_TOLERANCE = 1e-9


def _case_inputs(case: dict, sig: B.Signals, rules0: B.PortfolioRules, costs0: B.Costs, m: M.Market):
    """The Python rules, costs and signals of one page setting."""
    rotation = m.strategy == "rotation"
    capital = case["capital"]
    if case.get("all_in"):
        rules = replace(rules0, initial_capital=capital, risk_per_trade=1.0, max_positions=1, max_weight=1.0, drift_cap=0.0)
    elif rotation:
        rules = replace(rules0, initial_capital=capital)
    else:
        n = case["npos"]
        rules = B.PortfolioRules(initial_capital=capital, risk_per_trade=case["risk"], max_positions=n,
                                 max_weight=round(1.5 / n, 4), drift_cap=round(2.0 / n, 4))
    costs = costs0 if case["costs"] else replace(costs0, brokerage=0.0, fee_rate=0.0, slippage=0.0, courtage=())
    if not case["tax"]:
        costs = replace(costs, tax=dict(B.NO_TAX), cash_tax=0.0, wealth_tax={}, wealth_tax_exempt={})
    elif case.get("exempt"):
        costs = replace(costs, equity_exempt_sales=20_000.0)
    s = sig if case["regime"] else replace(sig, exposure_cap=pd.Series(1.0, index=sig.exposure_cap.index))
    if case.get("only"):                     # one stock alone: every other entry signal is dropped
        keep = s.entry_score.columns == case["only"] + m.suffix
        s = replace(s, entry_score=s.entry_score.where(np.broadcast_to(keep, s.entry_score.shape)))
    return rules, costs, s


def check_parity(paths: dict[str, Path], panel: Panel | None = None, params: S.Params | None = None,
                 start: str | None = None, cases: list[dict] | None = None) -> list[dict]:
    """Run the page's JavaScript engine in Node and compare it with the Python backtest, day by day (active market)."""
    import subprocess

    m = M.current()
    panel = panel or load_panel()
    cache = S.FactorCache(panel)
    full, rules0, _ = strategy_inputs(cache, params)
    p, sig = page_equivalent(panel, full, start)
    costs0 = m.costs()
    cases = [{**c, "start": int(c["at"] * len(p.dates))} for c in (cases or PARITY_CASES[m.key])]
    runner = paths["site_index"].parent / "_parity_runner.js"
    runner.write_text(_NODE_RUNNER)
    try:
        raw = subprocess.run(["node", str(runner), str(paths["site_index"]), str(paths[f"data_{m.key}"]), json.dumps(cases)],
                             check=True, capture_output=True, text=True).stdout
    finally:
        runner.unlink(missing_ok=True)
    rows = []
    for case, js in zip(cases, json.loads(raw)):
        if case.get("only") and js["only"] < 0:
            raise ValueError(f"{case['only']} is not in the simulator's data")
        rules, costs, s = _case_inputs(case, sig, rules0, costs0, m)
        day0 = str(p.dates[case["start"]].date())
        res = B.run_backtest(p, s, rules, costs, start=day0)
        diff = np.abs(np.array(js["equity"]) / res.equity.values - 1.0)
        # the cash line: after tax, like the strategy (Sweden: ISK on the cash account's own balance)
        from .report import cash_net_returns
        cash = case["capital"] * (1.0 + cash_net_returns(p, costs, case["capital"], day0).loc[day0:]).cumprod()
        cash_diff = np.abs(np.array(js["bcash"]) / cash.values - 1.0)
        rows.append({"market": m.key, "start": day0, "only": case.get("only", ""), "final_python": float(res.equity.iloc[-1]),
                     "final_page": js["equity"][-1], "max_rel_diff": float(diff.max()), "cash_rel_diff": float(cash_diff.max()),
                     "positions_python": int(B.round_trips(res.trades)["pos_id"].nunique()) if len(res.trades) else 0,
                     "positions_page": js["trades"]})
    return rows


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Build the interactive simulator page.")
    ap.add_argument("--check", action="store_true", help="verify the page's engine against the Python backtest (needs node)")
    args = ap.parse_args(argv)
    bundles, panels = {}, {}
    for key in MARKETS:
        with M.using(key):
            panels[key] = load_panel()
            bundles[key] = build_bundle(panels[key])
    paths = write_page(bundles)
    for key, records in bundles.items():
        size = paths[f"data_{key}"].stat().st_size / 1e6
        print(f"{key}: {len(records) - 1} stocks, {len(records[0]['days'])} sessions, data {size:.1f} MB")
    for k, v in paths.items():
        print(f"{k}: {v}")
    if args.check:
        bad = False
        for key in MARKETS:
            with M.using(key):
                for row in check_parity(paths, panels[key]):
                    print("parity", row)
                    bad |= row["max_rel_diff"] > PARITY_TOLERANCE or row["cash_rel_diff"] > PARITY_TOLERANCE \
                        or row["positions_python"] != row["positions_page"]
        if bad:
            raise SystemExit("the page's engine and the Python backtest disagree")


if __name__ == "__main__":
    main()
