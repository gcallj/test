"""Build the daily page: the strategy, today's recommendations, and a checker for any stock.

    python -m active_rr.dashboard            # writes active_rr/output/dashboard_site/ (index.html + data.json)
    python -m active_rr.dashboard --refresh  # download fresh prices first

The page reads ``data.json``: today's regime and orders (the same numbers as
``python -m active_rr.signals``), and for every stock in the universe the last
year of prices, averages and momentum score, plus each rule of the entry test
evaluated on the last close. Nothing is computed in the browser except scaling
the orders to the capital the reader types in.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from . import backtest as B
from . import strategy as S
from . import universe as U
from .data import load_panel, refresh_cache
from .report import HISTORY_START, OUTPUT_DIR, PERIODS, benchmark_returns
from .signals import daily_view

TEMPLATE = Path(__file__).resolve().parent / "dashboard_template.html"
HISTORY = 260                      # sessions of chart history per stock


def _num(x, nd: int = 4):
    x = float(x)
    return round(x, nd) if math.isfinite(x) else None


def _series(s: pd.Series, nd: int = 3) -> list:
    return [_num(v, nd) for v in s.values]


def build_data(refresh: bool = False) -> dict:
    if refresh:
        refresh_cache()
    panel = load_panel()
    params, rules, costs = S.Params(), B.PortfolioRules(), B.Costs()
    view = daily_view(panel, params, rules, costs, start=HISTORY_START)
    res: B.Result = view["result"]
    cache = S.FactorCache(panel)
    signals = S.build_signals(cache, params)
    opp = S.opportunity_frame(cache, params)
    f = cache.asset
    last = panel.dates[-1]
    window = panel.dates[-HISTORY:]
    close = panel.close.ffill(limit=5)
    sma50, sma200 = cache.sma(50), cache.sma(200)
    prior_high = panel.high.shift(1).rolling(20, min_periods=12).max()
    med_tv = panel.traded_value.rolling(60, min_periods=40).median()
    traded_frac = panel.traded.astype(float).rolling(252, min_periods=200).mean()
    cdi_6m = (1.0 + panel.cdi_daily).rolling(126, min_periods=100).apply(np.prod, raw=True) - 1.0
    trips = B.round_trips(res.trades)
    table = view["table"].set_index("ticker")
    book = res.open_positions.set_index("ticker")
    sectors_held = book["sector"].value_counts().to_dict() if len(book) else {}

    # results by period of the reference run, for the strategy panel
    bench = benchmark_returns(panel, cache, params).loc[res.equity.index]
    periods = []
    for name, (a, b) in PERIODS.items():
        r = res.returns.loc[a:b]
        if len(r) < 60:
            continue
        row = {"name": name, "strategy": B.perf_stats(r, panel.cdi_daily)}
        for col in ("cdi_net", "ibovespa"):
            row[col] = B.perf_stats(bench[col].loc[a:b], panel.cdi_daily)
        periods.append({"name": name, "strategy": _num(row["strategy"]["cagr"]), "strategy_dd": _num(row["strategy"]["max_dd"]),
                        "cdi_net": _num(row["cdi_net"]["cagr"]), "ibov": _num(row["ibovespa"]["cagr"]),
                        "ibov_dd": _num(row["ibovespa"]["max_dd"])})

    stocks = []
    for t in panel.tickers:
        if U.asset_class(t) != "equity":
            continue
        sd = float(signals.stop_dist.at[last, t]) if t in signals.stop_dist else float("nan")
        score = float(opp["score"].at[last, t])
        tr = trips[trips["ticker"] == t] if len(trips) else trips
        held = t in book.index
        sig = table.loc[t] if t in table.index else None
        checks = {
            "traded_value": _num(med_tv.at[last, t], 0), "traded_frac": _num(traded_frac.at[last, t], 3),
            "eligible": bool(opp["eligible"].at[last, t]),
            "close": _num(close.at[last, t], 2), "sma50": _num(sma50.at[last, t], 2), "sma200": _num(sma200.at[last, t], 2),
            "trend_ok": bool(opp["trend_ok"].at[last, t]),
            "mom126": _num(f["mom_126"].at[last, t]), "cdi6m": _num(cdi_6m.loc[last]), "cash_ok": bool(opp["cash_ok"].at[last, t]),
            "score": _num(score, 3), "score_ok": bool(opp["score"].at[last, t] >= params.score_min) if math.isfinite(score) else False,
            "rank": _num(opp["rank"].at[last, t], 0),
            "prior_high": _num(prior_high.at[last, t], 2), "dist_high": _num(f["dist_high_20"].at[last, t]),
            "trigger": bool(f["breakout_20"].at[last, t] > 0),
            "setup": bool(opp["setup"].at[last, t]), "entry": bool(opp["entry"].at[last, t]),
            "exit_flag": bool(signals.exit_flag.at[last, t]),
            "stop_dist": _num(sd), "weight": _num(min(rules.risk_per_trade / sd, rules.max_weight)) if sd > 0 else None,
            "sector_held": int(sectors_held.get(U.sector(t), 0)),
        }
        stocks.append({
            "t": t.replace(".SA", ""), "sector": U.sector(t),
            "price": _num(panel.raw_close[t].ffill().iloc[-1], 2),
            "c": _series(close[t].loc[window], 3), "s50": _series(sma50[t].loc[window], 3),
            "s200": _series(sma200[t].loc[window], 3), "hi": _series(prior_high[t].loc[window], 3),
            "score": _series(opp["score"][t].loc[window], 3),
            "checks": checks,
            "signal": None if sig is None else {"signal": sig["signal"], "stop": _num(sig["stop"], 2), "weight": _num(sig["peso_pct"] / 100.0),
                                                "reason": sig["motivo"]},
            "position": None if not held else {
                "entry_date": str(book.at[t, "entry_date"].date()), "entry_px": _num(book.at[t, "entry_px"], 2),
                "stop_px": _num(book.at[t, "stop_px"], 2), "weight": _num(book.at[t, "weight"]), "ret": _num(book.at[t, "ret"]),
                "r": _num(book.at[t, "r_multiple"], 2), "bars": int(book.at[t, "bars"])},
            "trips": [{"in": str(r.entry_date.date()), "out": None if r.reason == "open" else str(r.exit_date.date()),
                       "ret": _num(r.ret), "r": _num(r.r_multiple, 2), "reason": r.reason, "bars": int(r.bars)}
                      for r in tr.itertuples()],
        })

    regime = view["regime"]
    orders = []
    for r in view["table"].itertuples():
        orders.append({"t": r.ticker.replace(".SA", ""), "signal": r.signal, "price": _num(r.entrada, 2), "stop": _num(r.stop, 2),
                       "weight": _num(r.peso_pct / 100.0) if r.peso_pct == r.peso_pct else None,
                       "score": _num(r.score, 2), "sector": r.setor, "reason": r.motivo})
    return {
        "date": view["date"], "days": [str(d.date()) for d in window],
        "regime": regime, "equity": _num(view["equity"], 2), "invested": _num(view["invested"]),
        "orders": orders, "stocks": stocks, "periods": periods,
        "rules": {"score_min": params.score_min, "min_traded_value": params.min_traded_value, "risk_per_trade": rules.risk_per_trade,
                  "max_weight": rules.max_weight, "max_positions": rules.max_positions, "sector_cap": rules.max_sector_positions,
                  "drift_cap": rules.drift_cap},
        "n_positions": int(len(book)),
    }


def write_site(data: dict, out_dir: Path = OUTPUT_DIR / "dashboard_site") -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "index.html").write_text(TEMPLATE.read_text(encoding="utf-8"), encoding="utf-8")
    (out_dir / "data.json").write_text(json.dumps(data, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    return {"index": out_dir / "index.html", "data": out_dir / "data.json"}


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Build the daily strategy page.")
    ap.add_argument("--refresh", action="store_true", help="download fresh prices first")
    args = ap.parse_args(argv)
    data = build_data(refresh=args.refresh)
    paths = write_site(data)
    print(f"{data['date']}: {len(data['stocks'])} stocks, {len(data['orders'])} rows; data {paths['data'].stat().st_size / 1e3:.0f} KB")
    for k, v in paths.items():
        print(f"{k}: {v}")


if __name__ == "__main__":
    main()
