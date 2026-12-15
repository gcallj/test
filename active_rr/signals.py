"""Today's view of the strategy: regime, budget, orders for the next session and the watch-list.

    python -m active_rr.signals --capital 100000            # reference book (running since 2006)
    python -m active_rr.signals --start 2026-01-02          # the book of someone who started on that day
    python -m active_rr.signals --refresh                   # download fresh prices first
    python -m active_rr.signals --market se                 # Nasdaq Stockholm (amounts in SEK)

The book is path dependent (which names are held depends on when one started),
so ``--start`` should be the day the user began following the rules. Orders are
for the next session's open; a new position's stop is set from its fill price.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import backtest as B
from . import market as M
from . import rotation as RT
from . import strategy as S
from . import universe as U
from .data import Panel, load_panel, refresh_cache
from .report import HISTORY_START, OUTPUT_DIR  # noqa: F401  (HISTORY_START kept for callers)

COLUMNS = ["date", "ticker", "signal", "entrada", "stop", "stop_pct", "peso_pct", "valor", "qtd",
           "score", "rank", "setor", "motivo"]


def regime_state(cache: S.FactorCache, params: S.Params) -> dict:
    mf = cache.market(params.min_traded_value)
    tab = S.regime_table(mf, params.regime).iloc[-1]
    last = mf.iloc[-1]
    return {
        "date": str(mf.index[-1].date()),
        "budget": float(S.regime_exposure(mf, params).iloc[-1]),
        "components": [{"name": n, "on": bool(tab[n]),
                        "rule": S.REGIME_COMPONENTS[n][0].replace("Ibovespa", M.current().index_name),
                        "required": n in params.regime_required} for n in params.regime],
        "ibov_vs_sma200_pct": float(last["ibov_vs_sma200"] * 100.0),
        "cdi_annual_pct": float(last["cdi_annual"] * 100.0),
        "cdi_change_6m_pp": float(last["cdi_chg_126"] * 100.0),
    }


def daily_view(panel: Panel | None = None, params: S.Params | None = None,
               rules: B.PortfolioRules = B.PortfolioRules(), costs: B.Costs | None = None,
               start: str | None = None) -> dict:
    """Everything a person needs after today's close to place tomorrow's orders.

    Anything left as None comes from the active market (``market.current()``).
    """
    m = M.current()
    costs = costs or m.costs()
    start = start or m.history_start
    panel = panel or load_panel()
    if m.strategy == "rotation" and params is None:
        return rotation_view(panel, m.rotation_params(), rules.initial_capital, costs, start)
    params = params or m.params()
    cache = S.FactorCache(panel)
    signals = S.build_signals(cache, params)
    # someone starting on the next session has an all-cash book today: begin it on the last bar we have
    start = str(min(pd.Timestamp(start), panel.dates[-1]).date())
    res = B.run_backtest(panel, signals, rules, costs, start=start)
    opp = S.opportunity_frame(cache, params)
    last = panel.dates[-1]
    px = panel.raw_close.ffill(limit=5).loc[last]
    score, rank = opp["score"].loc[last], opp["rank"].loc[last]
    stop_dist = signals.stop_dist.loc[last]
    equity = float(res.equity.iloc[-1])
    rows: list[dict] = []

    def row(ticker, signal, weight, reason, stop=np.nan):
        p = float(px.get(ticker, np.nan))
        value = weight * equity if np.isfinite(weight) else np.nan
        rows.append({
            "date": str(last.date()), "ticker": ticker, "signal": signal, "entrada": p, "stop": stop,
            "stop_pct": (stop / p - 1.0) * 100.0 if np.isfinite(stop) and p > 0 else np.nan,
            "peso_pct": weight * 100.0 if np.isfinite(weight) else np.nan, "valor": value,
            "qtd": int(value // p) if np.isfinite(value) and p > 0 else np.nan,
            "score": float(score.get(ticker, np.nan)), "rank": float(rank.get(ticker, np.nan)),
            "setor": U.sector(ticker), "motivo": reason})

    orders = res.next_orders
    exiting = {o["ticker"]: o["reason"] for o in orders["exits"]}
    trimming = {o["ticker"]: o["to_weight"] for o in orders["trims"]}
    for o in orders["entries"]:
        row(o["ticker"], "BUY", o["weight"], "new 20-day closing high in an uptrend, regime budget available",
            stop=float(px[o["ticker"]] * (1.0 - o["stop_dist"])))
    for _, pos in res.open_positions.iterrows():
        t = pos["ticker"]
        if t in exiting:
            why = {"signal": "trend broke (close below the 200-day average or momentum score below zero)",
                   "regime": "regime budget fell: weakest holdings are sold first", "stale": "no trades for 10 sessions",
                   "time": "time stop"}.get(exiting[t], exiting[t])
            row(t, "SELL", pos["weight"], why, stop=pos["stop_px"])
        elif t in trimming:
            row(t, "TRIM", trimming[t], f"position above {rules.drift_cap:.0%} of the book: cut back to {trimming[t]:.0%}",
                stop=pos["stop_px"])
        else:
            row(t, "HOLD", pos["weight"], f"open {int(pos['bars'])} sessions, {pos['ret'] * 100:+.1f}%, {pos['r_multiple']:+.1f}R",
                stop=pos["stop_px"])
    taken = {o["ticker"] for o in orders["entries"]} | set(res.open_positions["ticker"])
    entry_today = opp["entry"].loc[last]
    for t in entry_today.index[entry_today.values]:
        if t not in taken:
            row(t, "SKIP", min(rules.risk_per_trade / stop_dist[t], rules.max_weight),
                "valid entry today but no room (regime budget, position slots or sector cap)",
                stop=float(px[t] * (1.0 - stop_dist[t])))
    setup = opp["setup"].loc[last] & ~entry_today
    dist = cache.asset["dist_high_20"].loc[last] if "dist_high_20" in cache.asset else pd.Series(dtype=float)
    for t in setup.index[setup.values]:
        if t not in taken:
            gap = float(dist.get(t, np.nan))
            row(t, "WATCH", np.nan, "uptrend and strong momentum; waiting for a new 20-day closing high"
                + (f" ({abs(gap) * 100:.1f}% away)" if np.isfinite(gap) else ""))
    table = pd.DataFrame(rows, columns=COLUMNS)
    order = {"SELL": 0, "TRIM": 1, "BUY": 2, "HOLD": 3, "SKIP": 4, "WATCH": 5}
    table = table.sort_values(["signal", "score"], key=lambda s: s.map(order) if s.name == "signal" else -s,
                              kind="stable").reset_index(drop=True)
    return {"date": str(last.date()), "regime": regime_state(cache, params), "equity": equity,
            "invested": float(res.exposure.iloc[-1]), "table": table, "result": res, "strategy": "breakout"}


def rotation_regime_state(cache: S.FactorCache, p: RT.RotationParams) -> dict:
    mf = cache.market(p.min_traded_value)
    last = mf.iloc[-1]
    cap = RT.exposure_cap(cache, p)
    comps = []
    if p.regime == "index_sma200":
        comps.append({"name": "index_sma200", "on": bool(cap.iloc[-1] > 0), "required": True,
                      "rule": f"{M.current().index_name} above its 200-day average at the last month end"})
    return {"date": str(mf.index[-1].date()), "budget": float(cap.iloc[-1]), "components": comps,
            "ibov_vs_sma200_pct": float(last["ibov_vs_sma200"] * 100.0),
            "cdi_annual_pct": float(last["cdi_annual"] * 100.0), "cdi_change_6m_pp": float(last["cdi_chg_126"] * 100.0)}


def rotation_view(panel: Panel, p: RT.RotationParams, capital: float = 100_000.0, costs: B.Costs | None = None,
                  start: str | None = None) -> dict:
    """The daily view of the monthly rotation: orders only on the last session of a month, else the book and the
    names that would be bought at the next review."""
    m = M.current()
    costs = costs or m.costs()
    start = str(min(pd.Timestamp(start or m.history_start), panel.dates[-1]).date())
    cache = S.FactorCache(panel)
    sig = RT.build_rotation_signals(cache, p)
    res = B.run_backtest(panel, sig, RT.rotation_rules(p, capital), costs, start=start)
    last = panel.dates[-1]
    px = panel.raw_close.ffill(limit=5).loc[last]
    score = RT.scores(cache, p)[p.score].where(RT.eligible(cache, p)).loc[last]
    rank = score.rank(ascending=False)
    equity = float(res.equity.iloc[-1])
    review = bool(RT.month_ends(panel.dates)[-1])
    rows: list[dict] = []

    def row(ticker, signal, weight, reason):
        price = float(px.get(ticker, np.nan))
        value = weight * equity if np.isfinite(weight) else np.nan
        rows.append({"date": str(last.date()), "ticker": ticker, "signal": signal, "entrada": price, "stop": np.nan,
                     "stop_pct": np.nan, "peso_pct": weight * 100.0 if np.isfinite(weight) else np.nan, "valor": value,
                     "qtd": int(value // price) if np.isfinite(value) and price > 0 else np.nan,
                     "score": float(score.get(ticker, np.nan)), "rank": float(rank.get(ticker, np.nan)),
                     "setor": U.sector(ticker), "motivo": reason})

    orders = res.next_orders
    exiting = {o["ticker"]: o["reason"] for o in orders["exits"]}
    trimming = {o["ticker"]: o["to_weight"] for o in orders["trims"]}
    for o in orders["entries"]:
        row(o["ticker"], "BUY", o["weight"], f"among the {p.n} best scores at the monthly review")
    for _, pos in res.open_positions.iterrows():
        t = pos["ticker"]
        rk = rank.get(t, np.nan)
        if t in exiting:
            why = {"signal": f"below rank {p.hold_n} at the monthly review, or no longer liquid",
                   "regime": "the index closed the month below its 200-day average",
                   "stale": "no trades for 10 sessions"}.get(exiting[t], exiting[t])
            row(t, "SELL", pos["weight"], why)
        elif t in trimming:
            row(t, "TRIM", trimming[t], f"cash went negative (year-end ISK tax): sell a slice, back to "
                f"{trimming[t]:.0%} of the book")
        else:
            row(t, "HOLD", pos["weight"], f"held {int(pos['bars'])} sessions, {pos['ret'] * 100:+.1f}%; rank "
                + (f"{rk:.0f}" if np.isfinite(rk) else "n/a") + f" today (sold only below {p.hold_n} at a review)")
    taken = {o["ticker"] for o in orders["entries"]} | set(res.open_positions["ticker"])
    for t in rank[rank <= p.n].sort_values().index:
        if t not in taken:
            row(t, "WATCH", np.nan, f"rank {rank[t]:.0f} today: bought at the next monthly review if still in the top "
                f"{p.n} and a slot is free")
    table = pd.DataFrame(rows, columns=COLUMNS)
    order = {"SELL": 0, "TRIM": 1, "BUY": 2, "HOLD": 3, "SKIP": 4, "WATCH": 5}
    table = table.sort_values(["signal", "score"], key=lambda s: s.map(order) if s.name == "signal" else -s,
                              kind="stable").reset_index(drop=True)
    return {"date": str(last.date()), "regime": rotation_regime_state(cache, p), "equity": equity,
            "invested": float(res.exposure.iloc[-1]), "table": table, "result": res, "strategy": "rotation",
            "review_today": review, "params": p}


def format_view(view: dict, capital: float) -> str:
    rg = view["regime"]
    m = M.current()
    lines = [f"Active return/risk strategy - close of {view['date']}", ""]
    if view.get("strategy") == "rotation":
        p = view["params"]
        lines.append(f"Monthly rotation: the {p.n} best by {p.score}, sold below rank {p.hold_n}; "
                     + ("today is a review day: the orders below go to the next open" if view["review_today"]
                        else "orders are placed only on the last session of a month"))
    lines.append(f"Regime budget for stocks: {rg['budget']:.0%}")
    for c in rg["components"]:
        lines.append(f"  [{'x' if c['on'] else ' '}] {c['rule']}" + ("  (required)" if c["required"] else ""))
    lines.append(f"  {m.rate_name} {rg['cdi_annual_pct']:.2f}% a year, {rg['cdi_change_6m_pp']:+.2f} pp in six months; "
                 f"{m.index_name} {rg['ibov_vs_sma200_pct']:+.1f}% vs its 200-day average")
    lines.append(f"Book: {view['invested']:.0%} invested, {1 - view['invested']:.0%} in cash earning {m.rate_name} "
                 f"(values scaled to {m.fmt_money(capital)})")
    lines.append("")
    t = view["table"].copy()
    if len(t):
        scale = capital / view["equity"]
        t["valor"] = t["valor"] * scale
        t["qtd"] = np.floor(t["valor"] / t["entrada"])
        show = t[["ticker", "signal", "entrada", "stop", "stop_pct", "peso_pct", "valor", "qtd", "score", "motivo"]]
        lines.append(show.to_string(index=False, na_rep="", float_format=lambda x: f"{x:,.2f}"))
    else:
        lines.append("No holdings, no orders and nothing on the watch-list: stay in cash.")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Regime, orders for the next session and watch-list.")
    ap.add_argument("--market", default="br", choices=sorted(M.MARKETS), help="br = B3, se = Nasdaq Stockholm; no, dk, fi = research-only markets")
    ap.add_argument("--capital", type=float, default=100_000.0,
                    help="size the orders for this portfolio value (local money: BRL or SEK)")
    ap.add_argument("--start", default=None, help="day the book started following the rules")
    ap.add_argument("--refresh", action="store_true", help="download fresh prices before computing")
    args = ap.parse_args(argv)
    m = M.use(args.market)
    if args.refresh:
        refresh_cache()
    view = daily_view(start=args.start)
    print(f"{m.name} ({m.exchange}), {m.currency}")
    print(format_view(view, args.capital))
    out_dir = OUTPUT_DIR if m.key == "br" else OUTPUT_DIR / m.key
    out_dir.mkdir(parents=True, exist_ok=True)
    scale = args.capital / view["equity"]
    table = view["table"].copy()
    table["valor"] = table["valor"] * scale
    table["qtd"] = np.floor(table["valor"] / table["entrada"])
    csv_path, json_path = out_dir / "signals_latest.csv", out_dir / "signals_latest.json"
    table.to_csv(csv_path, index=False)
    json_path.write_text(json.dumps({"date": view["date"], "regime": view["regime"], "invested": view["invested"],
                                     "orders": json.loads(table.to_json(orient="records"))}, indent=1))
    print(f"\nfiles: {csv_path}, {json_path}")


if __name__ == "__main__":
    main()
