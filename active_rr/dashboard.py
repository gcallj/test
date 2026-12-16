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
from . import rotation as RT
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
            "default_capital": m.default_capital, "fund_name": m.fund_name, "fund_from": m.fund_from,
            "variant": m.variant, "variant_label": m.variants.get(m.variant, {}).get("label", "")}


def trip_stats(trips: pd.DataFrame) -> dict:
    """How the reference book's closed positions ended: the context for "no profit target"."""
    t = trips[trips["reason"] != "open"] if len(trips) else trips
    if not len(t):
        return {"n": 0}
    win, loss = t[t["pnl"] > 0], t[t["pnl"] <= 0]
    mean = lambda df, col: _num(float(df[col].mean()), 4) if len(df) else None
    return {"n": int(len(t)), "win_rate": _num(len(win) / len(t), 3), "win_ret": mean(win, "ret"), "win_bars": mean(win, "bars"),
            "loss_ret": mean(loss, "ret"), "loss_bars": mean(loss, "bars"),
            "stop_share": _num(float((t["reason"] == "stop").mean()), 3)}


def build_data(refresh: bool = False) -> dict:
    """Page data of the active market (``market.current()``) and its strategy."""
    m = M.current()
    if refresh:
        refresh_cache()
    panel = load_panel()
    costs = m.costs()
    rotation = m.strategy == "rotation"
    params = m.params()
    rules = m.rules()
    view = daily_view(panel, None if rotation else params, rules, costs, start=m.history_start)
    res: B.Result = view["result"]
    cache = S.FactorCache(panel)
    signals = m.signals(cache)
    last = panel.dates[-1]
    window = panel.dates[-HISTORY:]
    close = panel.close.ffill(limit=5)
    sma50, sma200 = cache.sma(50), cache.sma(200)
    med_tv = panel.traded_value.rolling(60, min_periods=40).median()
    traded_frac = panel.traded.astype(float).rolling(252, min_periods=200).mean()
    trips = B.round_trips(res.trades)
    table = view["table"].set_index("ticker")
    book = res.open_positions.set_index("ticker")
    sectors_held = book["sector"].value_counts().to_dict() if len(book) else {}

    # results by period of the reference run; "no_regime" is the same run with the budget always at 100%, to
    # show what the regime did (not a candidate rule); "fund" only where its dividend history is complete
    bench = benchmark_returns(panel, cache, params, costs, rules.initial_capital, m.history_start).loc[res.equity.index]
    has_regime = (m.rotation_params().regime != "none") if rotation else bool(params.regime)
    no_regime = None
    if has_regime:
        flat = replace(signals, exposure_cap=pd.Series(1.0, index=signals.exposure_cap.index))
        no_regime = B.run_backtest(panel, flat, rules, costs, start=m.history_start).returns
    periods = []
    for name, (a, b) in m.periods.items():
        r = res.returns.loc[a:b]
        if len(r) < 60:
            continue
        st = {"strategy": B.perf_stats(r, panel.cdi_daily)}
        if no_regime is not None:
            st["no_regime"] = B.perf_stats(no_regime.loc[a:b], panel.cdi_daily)
        for col in ("cash_net", "index", "fund"):
            if col in bench and not (col == "fund" and pd.Timestamp(a) < pd.Timestamp(m.fund_from or a)):
                st[col] = B.perf_stats(bench[col].loc[a:b], panel.cdi_daily)
        periods.append({"name": name, "from": str(r.index[0].date()), "to": str(r.index[-1].date()),
                        **{k: _num(v["cagr"]) for k, v in st.items()},
                        **{k + "_dd": _num(v["max_dd"]) for k, v in st.items()}})

    if rotation:
        rp = m.rotation_params()
        score_frame = RT.scores(cache, rp)[rp.score].where(RT.eligible(cache, rp))
        rank_frame = score_frame.rank(axis=1, ascending=False)
        cut = score_frame.apply(lambda row: row.nlargest(rp.n).min() if row.notna().sum() >= rp.n else np.nan, axis=1)
        elig_frame = RT.eligible(cache, rp)
    else:
        opp = S.opportunity_frame(cache, params)
        f = cache.asset
        prior_high = panel.high.shift(1).rolling(20, min_periods=12).max()
        cdi_6m = (1.0 + panel.cdi_daily).rolling(126, min_periods=100).apply(np.prod, raw=True) - 1.0

    stocks = []
    for t in panel.tickers:
        if U.asset_class(t) != "equity":
            continue
        tr = trips[trips["ticker"] == t] if len(trips) else trips
        held = t in book.index
        sig = table.loc[t] if t in table.index else None
        common = {"traded_value": _num(med_tv.at[last, t], 0), "traded_frac": _num(traded_frac.at[last, t], 3),
                  "sector_held": int(sectors_held.get(U.sector(t), 0))}
        if rotation:
            score = float(score_frame.at[last, t])
            rank = float(rank_frame.at[last, t])
            checks = {**common, "eligible": bool(elig_frame.at[last, t]), "score": _num(score, 4), "rank": _num(rank, 0),
                      "cut": _num(cut.loc[last], 4), "in_top": bool(rank <= rp.n), "keep": bool(rank <= rp.hold_n),
                      "exit_flag": bool(signals.exit_flag.at[last, t])}
            extra = {"score": _series(score_frame[t].loc[window], 4)}
        else:
            sd = float(signals.stop_dist.at[last, t]) if t in signals.stop_dist else float("nan")
            score = float(opp["score"].at[last, t])
            checks = {
                **common, "eligible": bool(opp["eligible"].at[last, t]),
                "close": _num(close.at[last, t], 2), "sma50": _num(sma50.at[last, t], 2), "sma200": _num(sma200.at[last, t], 2),
                "trend_ok": bool(opp["trend_ok"].at[last, t]),
                "mom126": _num(f["mom_126"].at[last, t]), "cdi6m": _num(cdi_6m.loc[last]), "cash_ok": bool(opp["cash_ok"].at[last, t]),
                "score": _num(score, 3), "score_ok": bool(score >= params.score_min) if math.isfinite(score) else False,
                "rank": _num(opp["rank"].at[last, t], 0),
                "prior_high": _num(prior_high.at[last, t], 2), "dist_high": _num(f["dist_high_20"].at[last, t]),
                "trigger": bool(f["breakout_20"].at[last, t] > 0),
                "setup": bool(opp["setup"].at[last, t]), "entry": bool(opp["entry"].at[last, t]),
                "exit_flag": bool(signals.exit_flag.at[last, t]),
                "stop_dist": _num(sd), "weight": _num(min(rules.risk_per_trade / sd, rules.max_weight)) if sd > 0 else None,
            }
            extra = {"hi": _series(prior_high[t].loc[window], 3), "score": _series(opp["score"][t].loc[window], 3)}
        stocks.append({
            "t": t.replace(m.suffix, ""), "sector": U.sector(t),
            "price": _num(panel.raw_close[t].ffill().iloc[-1], 2),
            "c": _series(close[t].loc[window], 3), "s50": _series(sma50[t].loc[window], 3),
            "s200": _series(sma200[t].loc[window], 3), **extra,
            "checks": checks,
            "signal": None if sig is None else {"signal": sig["signal"], "stop": _num(sig["stop"], 2), "weight": _num(sig["peso_pct"] / 100.0),
                                                "reason": sig["motivo"]},
            "position": None if not held else {
                "entry_date": str(book.at[t, "entry_date"].date()), "entry_px": _num(book.at[t, "entry_px"], 2),
                "stop_px": None if rotation else _num(book.at[t, "stop_px"], 2), "weight": _num(book.at[t, "weight"]),
                "ret": _num(book.at[t, "ret"]), "r": None if rotation else _num(book.at[t, "r_multiple"], 2),
                "bars": int(book.at[t, "bars"])},
            "trips": [{"in": str(r.entry_date.date()), "out": None if r.reason == "open" else str(r.exit_date.date()),
                       "ret": _num(r.ret), "r": None if rotation else _num(r.r_multiple, 2), "reason": r.reason, "bars": int(r.bars)}
                      for r in tr.itertuples()],
        })

    orders = []
    for r in view["table"].itertuples():
        orders.append({"t": r.ticker.replace(m.suffix, ""), "signal": r.signal, "price": _num(r.entrada, 2), "stop": _num(r.stop, 2),
                       "weight": _num(r.peso_pct / 100.0) if r.peso_pct == r.peso_pct else None,
                       "score": _num(r.score, 4 if rotation else 2), "rank": _num(r.rank, 0), "sector": r.setor,
                       "reason": r.motivo})
    if rotation:
        strategy = {"kind": "rotation", "score": rp.score, "score_label": RT.SCORES[rp.score],
                    **{"score_" + k: v for k, v in RT.SCORE_DISPLAY[rp.score].items()}, "n": rp.n, "hold_n": rp.hold_n,
                    "regime": rp.regime, "regime_label": RT.REGIMES[rp.regime], "review_today": bool(view["review_today"]),
                    "next_review": str(RT.next_review(pd.Timestamp(view["date"])).date()),
                    "cut": _series(cut.loc[window], 4)}
    else:
        strategy = {"kind": "breakout"}
    return {
        "market": market_info(m), "strategy": strategy,
        "date": view["date"], "days": [str(d.date()) for d in window],
        "regime": view["regime"], "equity": _num(view["equity"], 2), "invested": _num(view["invested"]),
        "orders": orders, "stocks": stocks, "periods": periods,
        "rules": {"score_min": params.score_min, "min_traded_value": m.min_traded_value, "risk_per_trade": rules.risk_per_trade,
                  "max_weight": rules.max_weight, "max_positions": rules.max_positions, "sector_cap": rules.max_sector_positions,
                  "drift_cap": rules.drift_cap},
        "n_positions": int(len(book)),
        "trip_stats": trip_stats(trips),
    }


SITE_DIR = OUTPUT_DIR / "dashboard_site"


def data_name(key: str, variant: str = "") -> str:
    """File name (without .json) of one market's data, or of one version of its strategy."""
    return f"data_{key}" + (f"_{variant}" if variant else "")
PAGE_MARKETS = [k for k, m in M.MARKETS.items() if not m.research_only]


def write_site(datasets: dict[str, dict], out_dir: Path = SITE_DIR) -> dict[str, Path]:
    """Write the page, one data file per market in ``datasets`` and the market list.

    Markets not in ``datasets`` keep the data file already in ``out_dir``, so one
    market can be rebuilt alone.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {"index": out_dir / "index.html"}
    paths["index"].write_text(TEMPLATE.read_text(encoding="utf-8"), encoding="utf-8")
    for key, data in datasets.items():
        paths[key] = out_dir / f"{data_name(*key) if isinstance(key, tuple) else data_name(key)}.json"
        paths[key].write_text(json.dumps(data, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    listed = []
    for m in M.MARKETS.values():
        if m.research_only or not (out_dir / f"{data_name(m.key)}.json").exists():
            continue
        versions = [{"key": v, "name": d["label"]} for v, d in m.variants.items() if (out_dir / f"{data_name(m.key, v)}.json").exists()]
        listed.append({"key": m.key, "name": m.name, "exchange": m.exchange, "currency": m.currency, "variants": versions})
    paths["markets"] = out_dir / "markets.json"
    paths["markets"].write_text(json.dumps(listed, ensure_ascii=False), encoding="utf-8")
    (out_dir / "data.json").unlink(missing_ok=True)      # single-market file of earlier versions
    return paths


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Build the daily strategy page.")
    ap.add_argument("--market", default="all", choices=["all", *PAGE_MARKETS], help="market(s) to rebuild")
    ap.add_argument("--refresh", action="store_true", help="download fresh prices first")
    args = ap.parse_args(argv)
    keys = PAGE_MARKETS if args.market == "all" else [args.market]
    datasets = {}
    for key in keys:
        for k, variant in enumerate(M.MARKETS[key].variants or {"": {}}):
            with M.using(key, variant):
                datasets[(key, variant)] = build_data(refresh=args.refresh and k == 0)
    paths = write_site(datasets)
    for key, data in datasets.items():
        print(f"{data['market']['name']}{' / ' + data['market']['variant_label'] if data['market']['variant'] else ''} {data['date']}: "
              f"{len(data['stocks'])} stocks, {len(data['orders'])} rows; "
              f"data {paths[key].stat().st_size / 1e3:.0f} KB")
    for k, v in paths.items():
        print(f"{k}: {v}")


if __name__ == "__main__":
    main()
