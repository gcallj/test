"""Build the daily page: the strategy, today's recommendations, and a checker for any stock.

    python -m active_rr.dashboard               # both markets -> active_rr/output/dashboard_site/
    python -m active_rr.dashboard --market se   # rebuild only Sweden's data file
    python -m active_rr.dashboard --refresh     # download fresh prices first

The page lists the markets in ``markets.json`` and reads ``data_<market>.json``
when the reader switches to it: today's regime and orders (the same numbers as
``python -m active_rr.signals --market ...``), and for every stock in the
universe the last year of prices, averages and momentum score, plus each rule
of the entry test evaluated on the last close. Nothing is computed in the
browser except scaling the orders to the capital the reader types in.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from dataclasses import replace

from . import backtest as B
from . import market as M
from . import strategy as S
from . import universe as U
from .data import load_panel, refresh_cache
from .report import OUTPUT_DIR, benchmark_returns
from .signals import daily_view

TEMPLATE = Path(__file__).resolve().parent / "dashboard_template.html"
HISTORY = 260                      # sessions of chart history per stock


def _num(x, nd: int = 4):
    x = float(x)
    return round(x, nd) if math.isfinite(x) else None


def _series(s: pd.Series, nd: int = 3) -> list:
    return [_num(v, nd) for v in s.values]


def market_info(m: M.Market) -> dict:
    """What the page needs to speak about a market: names, money, labels."""
    return {"key": m.key, "name": m.name, "name_in": m.name_in, "exchange": m.exchange, "currency": m.currency, "money": m.money,
            "index_name": m.index_name, "rate_name": m.rate_name, "policy_name": m.policy_name, "suffix": m.suffix,
            "example": m.example, "headline": m.headline_period, "universe": m.universe_label, "cash": m.cash_label, "after": m.after_label,
            "tax": m.tax_label, "costs": m.costs_label, "note": m.note, "index_note": m.index_note,
            "history_start": m.history_start, "min_traded_value": m.min_traded_value,
            "default_capital": m.default_capital}


def build_data(refresh: bool = False) -> dict:
    """Page data of the active market (``market.current()``)."""
    m = M.current()
    if refresh:
        refresh_cache()
    panel = load_panel()
    params, rules, costs = m.params(), B.PortfolioRules(), m.costs()
    view = daily_view(panel, params, rules, costs, start=m.history_start)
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

    # results by period of the reference run, for the strategy panel; "no_regime" is the same run with the
    # regime budget always at 100%, to show what the filter did (it is not a candidate rule)
    bench = benchmark_returns(panel, cache, params, costs, rules.initial_capital, m.history_start).loc[res.equity.index]
    flat = replace(signals, exposure_cap=pd.Series(1.0, index=signals.exposure_cap.index))
    no_regime = B.run_backtest(panel, flat, rules, costs, start=m.history_start).returns
    periods = []
    for name, (a, b) in m.periods.items():
        r = res.returns.loc[a:b]
        if len(r) < 60:
            continue
        st = {"strategy": B.perf_stats(r, panel.cdi_daily), "no_regime": B.perf_stats(no_regime.loc[a:b], panel.cdi_daily)}
        for col in ("cash_net", "index"):
            st[col] = B.perf_stats(bench[col].loc[a:b], panel.cdi_daily)
        periods.append({"name": name, "from": str(r.index[0].date()), "to": str(r.index[-1].date()),
                        **{k: _num(v["cagr"]) for k, v in st.items()},
                        **{k + "_dd": _num(v["max_dd"]) for k, v in st.items()}})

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
            "t": t.replace(m.suffix, ""), "sector": U.sector(t),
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
        orders.append({"t": r.ticker.replace(m.suffix, ""), "signal": r.signal, "price": _num(r.entrada, 2), "stop": _num(r.stop, 2),
                       "weight": _num(r.peso_pct / 100.0) if r.peso_pct == r.peso_pct else None,
                       "score": _num(r.score, 2), "sector": r.setor, "reason": r.motivo})
    return {
        "market": market_info(m),
        "date": view["date"], "days": [str(d.date()) for d in window],
        "regime": regime, "equity": _num(view["equity"], 2), "invested": _num(view["invested"]),
        "orders": orders, "stocks": stocks, "periods": periods,
        "rules": {"score_min": params.score_min, "min_traded_value": params.min_traded_value, "risk_per_trade": rules.risk_per_trade,
                  "max_weight": rules.max_weight, "max_positions": rules.max_positions, "sector_cap": rules.max_sector_positions,
                  "drift_cap": rules.drift_cap},
        "n_positions": int(len(book)),
    }


SITE_DIR = OUTPUT_DIR / "dashboard_site"


def write_site(datasets: dict[str, dict], out_dir: Path = SITE_DIR) -> dict[str, Path]:
    """Write the page, one data file per market in ``datasets`` and the market list.

    Markets not in ``datasets`` keep the data file already in ``out_dir``, so one
    market can be rebuilt alone.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {"index": out_dir / "index.html"}
    paths["index"].write_text(TEMPLATE.read_text(encoding="utf-8"), encoding="utf-8")
    for key, data in datasets.items():
        paths[key] = out_dir / f"data_{key}.json"
        paths[key].write_text(json.dumps(data, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    listed = [{"key": m.key, "name": m.name, "exchange": m.exchange, "currency": m.currency}
              for m in M.MARKETS.values() if (out_dir / f"data_{m.key}.json").exists()]
    paths["markets"] = out_dir / "markets.json"
    paths["markets"].write_text(json.dumps(listed, ensure_ascii=False), encoding="utf-8")
    (out_dir / "data.json").unlink(missing_ok=True)      # single-market file of earlier versions
    return paths


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Build the daily strategy page.")
    ap.add_argument("--market", default="all", choices=["all", *sorted(M.MARKETS)], help="market(s) to rebuild")
    ap.add_argument("--refresh", action="store_true", help="download fresh prices first")
    args = ap.parse_args(argv)
    keys = list(M.MARKETS) if args.market == "all" else [args.market]
    datasets = {}
    for key in keys:
        with M.using(key):
            datasets[key] = build_data(refresh=args.refresh)
    paths = write_site(datasets)
    for key, data in datasets.items():
        print(f"{data['market']['name']} {data['date']}: {len(data['stocks'])} stocks, {len(data['orders'])} rows; "
              f"data {paths[key].stat().st_size / 1e3:.0f} KB")
    for k, v in paths.items():
        print(f"{k}: {v}")


if __name__ == "__main__":
    main()
