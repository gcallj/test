"""Event-driven portfolio simulator.

Timeline for every trading day ``t`` (no look-ahead by construction):

1. **Open** - orders decided after the close of ``t-1`` are filled at the open
   of ``t`` (exits first, then entries), with slippage, fees and brokerage.
2. **Session** - resting stop orders fill if the low trades through the stop;
   a gap below the stop fills at the open, not at the stop.
3. **Close** - positions are marked, cash accrues one day of CDI, trailing
   stops ratchet up, and the strategy's row ``t`` (signals known at the close)
   decides the orders for ``t+1``.
4. **Month end** - income tax on net realised gains is paid from cash, with
   losses carried forward per tax class.

The cost model is the repository's own (README "Custos Modelados"): R$7 per
order, 0.065% exchange fees per round trip, 0.10% slippage per side and 15%
income tax on net gains (20% for FIIs).
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace

import numpy as np
import pandas as pd

from . import universe as U
from .data import Panel, TRADING_DAYS


@dataclass(frozen=True)
class Costs:
    brokerage: float = 7.0            # BRL per order
    fee_rate: float = 0.000325        # exchange fees per side (0.065% round trip)
    slippage: float = 0.001           # per side
    tax: dict = field(default_factory=lambda: {"equity": 0.15, "fii": 0.20, "etf": 0.15, "crypto": 0.15})
    cash_tax: float = 0.15            # income tax on the CDI earned by idle cash
    cash_yield_frac: float = 1.0      # cash earns this fraction of CDI
    equity_exempt_sales: float = 0.0  # 0 = off (repo model: flat 15%). Brazilian individuals pay no tax on
                                      # stock gains in months whose total stock sales stay at or below
                                      # R$20,000; set 20_000 to model that exemption (small accounts)
    courtage: tuple = ()              # broker price list ((rate, minimum fee), ...): each order pays the
                                      # cheapest line, max(minimum, rate * value), on top of brokerage/fees
    wealth_tax: dict = field(default_factory=dict)         # year -> yearly tax on the account value (Swedish ISK)
    wealth_tax_exempt: dict = field(default_factory=dict)  # year -> account value free of that tax

    def order_fee(self, gross: float) -> float:
        """Brokerage, exchange fees and courtage of one order worth ``gross`` (slippage not included)."""
        fee = gross * self.fee_rate + self.brokerage
        if self.courtage:
            fee += min(max(m, r * gross) for r, m in self.courtage)
        return fee

    def scaled(self, k: float) -> "Costs":
        """Same structure with brokerage, fees, courtage and slippage multiplied by ``k``."""
        return replace(self, brokerage=self.brokerage * k, fee_rate=self.fee_rate * k, slippage=self.slippage * k,
                       tax=dict(self.tax), courtage=tuple((r * k, m * k) for r, m in self.courtage))


NO_TAX = {"equity": 0.0, "fii": 0.0, "etf": 0.0, "crypto": 0.0}


@dataclass
class Signals:
    """Strategy output: every frame is indexed like the panel; row ``t`` is known at the close of ``t``."""

    entry_score: pd.DataFrame        # NaN = no entry; higher = better opportunity
    stop_dist: pd.DataFrame          # initial stop distance as a fraction of entry price
    exit_flag: pd.DataFrame          # True = close the position at the next open
    exposure_cap: pd.Series          # Brazilian regime: max exposure to local assets, in [0, 1]
    local_classes: tuple = ("equity", "fii")   # classes the regime cap applies to; others only
                                               # compete for the total (<= 100%) budget
    trail_dist: pd.DataFrame | None = None   # trailing-stop distance from the highest close (fraction)
    target_dist: pd.DataFrame | None = None  # optional take-profit distance (fraction of entry price)


@dataclass(frozen=True)
class PortfolioRules:
    initial_capital: float = 100_000.0
    max_positions: int = 10
    risk_per_trade: float = 0.01      # equity fraction lost if the initial stop is hit
    max_weight: float = 0.15          # cap per position at entry
    drift_cap: float = 0.20           # 0 = off; else a position whose closing weight exceeds this is
                                      # trimmed back to max_weight at the next open (concentration guard)
    max_class_weight: dict = field(default_factory=dict)   # e.g. {"crypto": 0.15}
    max_sector_positions: int = 3     # 0 = no cap; else max names per sector group
    time_stop: int = 0                # 0 = none; else close after N bars
    cooldown: int = 0                 # bars to wait before re-entering a name that stopped out
    min_order: float = 500.0          # skip orders smaller than this (BRL)
    min_fill: float = 0.5             # skip an entry if less than this share of its intended size fits
    trim_on_cap: bool = True          # sell weakest names when the regime budget drops below exposure
    trim_only_when_off: bool = False  # ... but only when the cap is zero (regime fully off)
    stale_exit: int = 10              # force-close after N bars without a print (delisting guard)
    trim_for_cash: bool = False       # if cash goes negative (a year-end wealth tax while fully invested),
                                      # sell a slice of the largest holding instead of the weakest whole name
    cash_cushion: float = 0.005       # ... leaving this much of equity in cash after the slice


@dataclass
class Result:
    equity: pd.Series
    cash: pd.Series
    exposure: pd.Series
    n_positions: pd.Series
    trades: pd.DataFrame
    weights: pd.DataFrame            # end-of-day position weights (sparse: only ever-held tickers)
    taxes: pd.Series                 # tax paid per month
    costs: pd.Series                 # trading costs paid per day (brokerage + fees + slippage)
    rules: PortfolioRules
    cost_model: Costs
    open_positions: pd.DataFrame = None   # positions held after the last bar
    next_orders: dict = None              # orders decided on the last bar, for the next open

    @property
    def returns(self) -> pd.Series:
        return self.equity.pct_change().fillna(self.equity.iloc[0] / self.rules.initial_capital - 1.0)


def run_backtest(panel: Panel, signals: Signals, rules: PortfolioRules = PortfolioRules(),
                 costs: Costs = Costs(), start: str | None = None, end: str | None = None) -> Result:
    dates = panel.dates
    tickers = panel.tickers
    n_assets = len(tickers)
    i0 = 0 if start is None else int(dates.searchsorted(pd.Timestamp(start)))
    i1 = len(dates) if end is None else int(dates.searchsorted(pd.Timestamp(end), side="right"))

    O = panel.open.values
    H = panel.high.values
    L = panel.low.values
    C = panel.close.values
    traded = panel.traded.values & np.isfinite(O) & np.isfinite(C)
    cdi = panel.cdi_daily.values

    def arr(df, fill=np.nan):
        if df is None:
            return None
        return df.reindex(index=dates, columns=tickers).values.astype(float)

    score = arr(signals.entry_score)
    stop_dist = arr(signals.stop_dist)
    exit_flag = signals.exit_flag.reindex(index=dates, columns=tickers).fillna(False).values.astype(bool)
    trail = arr(signals.trail_dist)
    target = arr(signals.target_dist)
    cap = signals.exposure_cap.reindex(dates).fillna(0.0).clip(0.0, 1.0).values

    cls = [U.asset_class(t) for t in tickers]
    sec = [U.sector(t) for t in tickers]
    is_local = np.array([c in signals.local_classes for c in cls])
    tax_rate = np.array([costs.tax.get(c, 0.15) for c in cls])

    cash = float(rules.initial_capital)
    # position state (arrays indexed by asset)
    shares = np.zeros(n_assets)
    entry_px = np.full(n_assets, np.nan)
    entry_i = np.full(n_assets, -1)
    stop_px = np.full(n_assets, np.nan)
    init_risk = np.full(n_assets, np.nan)       # entry - initial stop, per share
    high_close = np.full(n_assets, np.nan)
    target_px = np.full(n_assets, np.nan)
    cost_basis = np.zeros(n_assets)             # cash paid incl. costs
    last_px = np.full(n_assets, np.nan)         # last valid close, for marking
    last_trade_i = np.full(n_assets, -1)
    cooldown_until = np.full(n_assets, -1)
    pos_score = np.full(n_assets, np.nan)
    pos_id = np.full(n_assets, -1)
    next_pos_id = 0

    pending_exit: dict[int, str] = {}
    pending_trim: dict[int, float] = {}           # asset -> weight to trim back to
    pending_entry: list[tuple[int, float]] = []   # (asset, target weight)

    month_pnl: dict[str, float] = {}
    month_sales: dict[str, float] = {}
    loss_carry: dict[str, float] = {}
    eq_hist, cash_hist, expo_hist, npos_hist, cost_hist = [], [], [], [], []
    weights_hist: list[dict[int, float]] = []
    tax_paid: dict[pd.Timestamp, float] = {}
    wealth_base = 0.0
    trades: list[dict] = []
    held_ever: set[int] = set()

    def sell(a: int, px: float, i: int, reason: str, frac: float = 1.0) -> float:
        """Sell ``frac`` of the position in asset ``a`` at ``px``; returns the trading cost paid."""
        nonlocal cash
        full = frac >= 1.0 - 1e-9
        qty = shares[a] if full else shares[a] * frac
        basis = cost_basis[a] if full else cost_basis[a] * frac
        gross = qty * px
        fee = costs.order_fee(gross)
        slip = gross * costs.slippage if reason != "target" else 0.0
        proceeds = gross - fee - slip
        cash += proceeds
        pnl = proceeds - basis
        month_pnl[cls[a]] = month_pnl.get(cls[a], 0.0) + pnl
        month_sales[cls[a]] = month_sales.get(cls[a], 0.0) + gross
        risk_cash = init_risk[a] * qty
        trades.append({
            "pos_id": int(pos_id[a]), "ticker": tickers[a], "class": cls[a], "sector": sec[a],
            "entry_date": dates[entry_i[a]], "exit_date": dates[i],
            "entry_px": entry_px[a], "exit_px": px * (1 - costs.slippage if reason != "target" else 1.0),
            "bars": i - entry_i[a], "pnl": pnl, "ret": pnl / basis,
            "r_multiple": pnl / risk_cash if risk_cash > 0 else np.nan,
            "cost_basis": basis, "risk": risk_cash, "reason": reason, "score": pos_score[a],
        })
        if full:
            shares[a] = 0.0
            entry_px[a] = stop_px[a] = init_risk[a] = high_close[a] = target_px[a] = np.nan
            cost_basis[a] = 0.0
            entry_i[a] = -1
            pos_score[a] = np.nan
            pos_id[a] = -1
        else:
            shares[a] -= qty
            cost_basis[a] -= basis
        return fee + slip

    for i in range(i0, i1):
        day_cost = 0.0
        held = np.flatnonzero(shares > 0)

        # ---- 1. open: exits decided yesterday --------------------------------
        for a in list(pending_exit):
            if shares[a] <= 0:
                pending_exit.pop(a)
                continue
            if traded[i, a]:
                day_cost += sell(a, O[i, a], i, pending_exit.pop(a))
            elif pending_exit[a] == "stale" and np.isfinite(last_px[a]):
                # the asset stopped printing (delisting / tender offer): cash out at the last price
                day_cost += sell(a, last_px[a], i, pending_exit.pop(a))
        # ---- 1a. open: trims decided yesterday (a winner outgrew the concentration cap)
        if pending_trim:
            equity_open = cash + float(np.nansum(shares * np.where(np.isfinite(O[i]), O[i], last_px)))
            for a, w_target in pending_trim.items():
                if shares[a] <= 0 or not traded[i, a]:
                    continue
                value = shares[a] * O[i, a]
                if value > w_target * equity_open:
                    day_cost += sell(a, O[i, a], i, "trim", 1.0 - w_target * equity_open / value)
            pending_trim = {}
        # ---- 1b. open: entries decided yesterday -----------------------------
        if pending_entry:
            equity_open = cash + float(np.nansum(shares * np.where(np.isfinite(O[i]), O[i], last_px)))
            for a, w in pending_entry:
                if shares[a] > 0 or not traded[i, a]:
                    continue
                px = O[i, a] * (1.0 + costs.slippage)
                budget = min(w * equity_open, cash - costs.brokerage)
                if budget < rules.min_order:
                    continue
                if costs.courtage:
                    # the fee grows with the order, so the fee on the whole budget leaves room for it
                    budget -= min(max(m, r * budget) for r, m in costs.courtage)
                qty = (budget - costs.brokerage) / (px * (1.0 + costs.fee_rate))
                if qty <= 0:
                    continue
                paid = qty * px * (1.0 + costs.fee_rate) + costs.brokerage
                if costs.courtage:
                    paid += min(max(m, r * qty * px) for r, m in costs.courtage)
                cash -= paid
                shares[a] = qty
                entry_px[a] = px
                entry_i[a] = i
                cost_basis[a] = paid
                sd = stop_dist[i - 1, a]
                stop_px[a] = px * (1.0 - sd)
                init_risk[a] = px * sd
                high_close[a] = px
                target_px[a] = px * (1.0 + target[i - 1, a]) if target is not None and np.isfinite(target[i - 1, a]) else np.nan
                pos_score[a] = score[i - 1, a]
                pos_id[a] = next_pos_id
                next_pos_id += 1
                held_ever.add(a)
                day_cost += paid - qty * O[i, a]
            pending_entry = []

        # ---- 2. session: resting stops and targets ---------------------------
        for a in np.flatnonzero(shares > 0):
            if not traded[i, a]:
                continue
            if np.isfinite(stop_px[a]) and L[i, a] <= stop_px[a]:
                # a position opened at today's open can still be stopped intraday
                fill = min(O[i, a], stop_px[a]) if entry_i[a] != i else stop_px[a]
                if rules.cooldown:
                    cooldown_until[a] = i + rules.cooldown
                day_cost += sell(a, fill, i, "stop")
            elif np.isfinite(target_px[a]) and H[i, a] >= target_px[a] and entry_i[a] != i:
                day_cost += sell(a, max(O[i, a], target_px[a]), i, "target")

        # ---- 3. close: mark, accrue cash, update stops -----------------------
        valid = np.isfinite(C[i])
        last_px[valid] = C[i][valid]
        last_trade_i[traded[i]] = i
        cash_yield = cash * cdi[i] * costs.cash_yield_frac
        cash += cash_yield * (1.0 - costs.cash_tax) if cash > 0 else cash_yield
        pos_val = shares * np.where(np.isfinite(last_px), last_px, 0.0)
        pos_val_close = pos_val
        equity = cash + float(pos_val.sum())
        held = np.flatnonzero(shares > 0)

        for a in held:
            if valid[a]:
                if C[i, a] > high_close[a]:
                    high_close[a] = C[i, a]
                if trail is not None and np.isfinite(trail[i, a]):
                    new_stop = high_close[a] * (1.0 - trail[i, a])
                    if new_stop > stop_px[a]:
                        stop_px[a] = new_stop

        # ---- 3b. decide tomorrow's orders from today's signals ---------------
        # (also on the last bar: those are the live orders for the next session)
        for a in held:
            if a in pending_exit:
                continue
            if exit_flag[i, a]:
                pending_exit[a] = "signal"
            elif rules.time_stop and i - entry_i[a] >= rules.time_stop:
                pending_exit[a] = "time"
            elif i - last_trade_i[a] >= rules.stale_exit:
                pending_exit[a] = "stale"
        keep = [a for a in held if a not in pending_exit]
        if rules.drift_cap > 0 and equity > 0:
            # concentration guard: a winner that outgrew the cap is cut back to the entry cap
            pos_val = pos_val.copy()
            for a in keep:
                if pos_val[a] > rules.drift_cap * equity:
                    pending_trim[a] = rules.max_weight
                    pos_val[a] = rules.max_weight * equity      # weight after the trim, for sizing below
        if rules.trim_for_cash and keep and equity > 0:
            short = float(pos_val[keep].sum()) - equity         # = -(cash + value of names leaving tomorrow)
            if short > 1e-6 * equity:                            # a real shortfall, not rounding noise around zero cash
                big = max(keep, key=lambda a: pos_val[a])
                keep_val = max(pos_val[big] - short - rules.cash_cushion * equity, 0.0)
                pos_val = pos_val.copy()
                pos_val[big] = keep_val
                pending_trim[big] = keep_val / equity
        local_expo = float(pos_val[[a for a in keep if is_local[a]]].sum()) / equity if keep and equity > 0 else 0.0

        if (rules.trim_on_cap and local_expo > cap[i] + 1e-9 and keep
                and (cap[i] <= 1e-9 or not rules.trim_only_when_off)):
            # regime deteriorated: drop the weakest local names until exposure fits the cap
            order = sorted((a for a in keep if is_local[a]),
                           key=lambda a: (pos_score[a] if np.isfinite(pos_score[a]) else -np.inf))
            for a in order:
                if local_expo <= cap[i] + 1e-9:
                    break
                pending_exit[a] = "regime"
                local_expo -= pos_val[a] / equity
            keep = [a for a in keep if a not in pending_exit]

        kept_expo = float(pos_val[keep].sum()) / equity if keep and equity > 0 else 0.0
        slots = rules.max_positions - len(keep)
        room = 1.0 - kept_expo                     # total budget
        room_local = cap[i] - local_expo           # regime budget for Brazilian assets
        if slots > 0 and room > 1e-6:
            row = score[i]
            cand = np.flatnonzero(np.isfinite(row) & np.isfinite(stop_dist[i]) & (stop_dist[i] > 0))
            if len(cand):
                cand = cand[np.argsort(-row[cand], kind="stable")]
                class_w: dict[str, float] = {}
                sector_n: dict[str, int] = {}
                for a in keep:
                    class_w[cls[a]] = class_w.get(cls[a], 0.0) + pos_val[a] / equity
                    sector_n[sec[a]] = sector_n.get(sec[a], 0) + 1
                for a in cand:
                    if slots <= 0 or room <= 1e-6:
                        break
                    if shares[a] > 0 or cooldown_until[a] > i:
                        continue
                    if rules.max_sector_positions and sector_n.get(sec[a], 0) >= rules.max_sector_positions:
                        continue
                    want = min(rules.risk_per_trade / stop_dist[i, a], rules.max_weight)
                    w = min(want, room, room_local) if is_local[a] else min(want, room)
                    cmax = rules.max_class_weight.get(cls[a])
                    if cmax is not None:
                        w = min(w, cmax - class_w.get(cls[a], 0.0))
                    # never open a stub: a position far below its intended size is not worth the fees
                    if w < rules.min_fill * want or w * equity < rules.min_order:
                        continue
                    pending_entry.append((int(a), float(w)))
                    class_w[cls[a]] = class_w.get(cls[a], 0.0) + w
                    sector_n[sec[a]] = sector_n.get(sec[a], 0) + 1
                    slots -= 1
                    room -= w
                    if is_local[a]:
                        room_local -= w

        # ---- 4. month end: settle income tax (and, in December, the wealth tax) ---
        if costs.wealth_tax:
            # Swedish ISK: the tax base is the average account value over the calendar year (days before
            # the account existed count as zero), minus the tax-free amount; paid at the last bar of the year
            if i > i0:
                wealth_base += equity * (dates[i] - dates[i - 1]).days / 365.0
            last_bar_of_year = (i + 1 >= i1) or (dates[i + 1].year != dates[i].year)
            if last_bar_of_year:
                y = dates[i].year
                due = max(wealth_base - costs.wealth_tax_exempt.get(y, 0.0), 0.0) * costs.wealth_tax.get(y, 0.0)
                if due > 0:
                    cash -= due
                    equity -= due
                    tax_paid[dates[i]] = tax_paid.get(dates[i], 0.0) + due
                wealth_base = 0.0
        last_bar_of_month = (i + 1 >= len(dates)) or (dates[i + 1].month != dates[i].month)
        if last_bar_of_month and month_pnl:
            due = 0.0
            for c, pnl in month_pnl.items():
                if (c == "equity" and pnl > 0 and costs.equity_exempt_sales > 0
                        and month_sales.get(c, 0.0) <= costs.equity_exempt_sales):
                    continue                      # exempt month: no tax, loss carry-forward untouched
                net = pnl + loss_carry.get(c, 0.0)
                if net > 0:
                    due += net * costs.tax.get(c, 0.15)
                    loss_carry[c] = 0.0
                else:
                    loss_carry[c] = net
            if due > 0:
                cash -= due
                equity -= due
                tax_paid[dates[i]] = tax_paid.get(dates[i], 0.0) + due
            month_pnl = {}
            month_sales = {}

        eq_hist.append(equity)
        cash_hist.append(cash)
        expo_hist.append(float(pos_val_close.sum()) / equity if equity > 0 else 0.0)
        npos_hist.append(int((shares > 0).sum()))
        cost_hist.append(day_cost)
        weights_hist.append({int(a): float(pos_val_close[a] / equity) for a in np.flatnonzero(shares > 0)})

    idx = dates[i0:i1]
    held_cols = sorted(held_ever)
    W = np.zeros((len(idx), len(held_cols)))
    col_pos = {a: j for j, a in enumerate(held_cols)}
    for r, wd in enumerate(weights_hist):
        for a, w in wd.items():
            W[r, col_pos[a]] = w
    trades_df = pd.DataFrame(trades)
    if trades_df.empty:
        trades_df = pd.DataFrame(columns=["pos_id", "ticker", "class", "sector", "entry_date", "exit_date", "entry_px",
                                          "exit_px", "bars", "pnl", "ret", "r_multiple", "cost_basis", "risk",
                                          "reason", "score"])
    # open positions at the end are reported as open trades (not realised)
    for a in np.flatnonzero(shares > 0):
        trades_df.loc[len(trades_df)] = {
            "pos_id": int(pos_id[a]), "ticker": tickers[a], "class": cls[a], "sector": sec[a],
            "entry_date": dates[entry_i[a]],
            "exit_date": pd.NaT, "entry_px": entry_px[a], "exit_px": last_px[a], "bars": (i1 - 1) - entry_i[a],
            "pnl": shares[a] * last_px[a] - cost_basis[a], "ret": shares[a] * last_px[a] / cost_basis[a] - 1.0,
            "r_multiple": (shares[a] * last_px[a] - cost_basis[a]) / (init_risk[a] * shares[a]),
            "cost_basis": cost_basis[a], "risk": init_risk[a] * shares[a], "reason": "open", "score": pos_score[a]}
    last_equity = eq_hist[-1] if eq_hist else float(rules.initial_capital)
    open_rows = []
    for a in np.flatnonzero(shares > 0):
        value = shares[a] * last_px[a]
        open_rows.append({
            "ticker": tickers[a], "class": cls[a], "sector": sec[a], "entry_date": dates[entry_i[a]],
            "bars": (i1 - 1) - entry_i[a], "entry_px": entry_px[a], "last_px": last_px[a], "stop_px": stop_px[a],
            "shares": shares[a], "value": value, "weight": value / last_equity,
            "pnl": value - cost_basis[a], "ret": value / cost_basis[a] - 1.0,
            "r_multiple": (value - cost_basis[a]) / (init_risk[a] * shares[a]), "score": pos_score[a]})
    open_df = pd.DataFrame(open_rows, columns=["ticker", "class", "sector", "entry_date", "bars", "entry_px", "last_px",
                                               "stop_px", "shares", "value", "weight", "pnl", "ret", "r_multiple", "score"])
    last = i1 - 1
    next_orders = {
        "exits": [{"ticker": tickers[a], "reason": r} for a, r in pending_exit.items() if shares[a] > 0],
        "trims": [{"ticker": tickers[a], "to_weight": w} for a, w in pending_trim.items()],
        "entries": [{"ticker": tickers[a], "weight": w, "stop_dist": float(stop_dist[last, a]),
                     "score": float(score[last, a])} for a, w in pending_entry],
    }
    return Result(
        open_positions=open_df, next_orders=next_orders,
        equity=pd.Series(eq_hist, index=idx, name="equity"),
        cash=pd.Series(cash_hist, index=idx, name="cash"),
        exposure=pd.Series(expo_hist, index=idx, name="exposure"),
        n_positions=pd.Series(npos_hist, index=idx, name="n_positions"),
        trades=trades_df,
        weights=pd.DataFrame(W, index=idx, columns=[tickers[a] for a in held_cols]),
        taxes=pd.Series(tax_paid, name="tax", dtype=float),
        costs=pd.Series(cost_hist, index=idx, name="costs"),
        rules=rules, cost_model=costs,
    )


# --------------------------------------------------------------------------- #
# performance statistics
# --------------------------------------------------------------------------- #
def perf_stats(returns: pd.Series, cdi_daily: pd.Series, exposure: pd.Series | None = None) -> dict:
    """Return/risk statistics. Sharpe and Sortino are measured over CDI, the true hurdle in Brazil."""
    r = returns.dropna()
    if len(r) < 2:
        return {}
    rf = cdi_daily.reindex(r.index).fillna(0.0)
    years = len(r) / TRADING_DAYS
    eq = (1.0 + r).cumprod()
    cagr = eq.iloc[-1] ** (1.0 / years) - 1.0
    cdi_cagr = (1.0 + rf).prod() ** (1.0 / years) - 1.0
    ex = r - rf
    vol = r.std() * np.sqrt(TRADING_DAYS)
    downside = np.sqrt((np.minimum(ex, 0.0) ** 2).mean()) * np.sqrt(TRADING_DAYS)
    dd = eq / eq.cummax() - 1.0
    mdd = dd.min()
    underwater = (dd < 0).astype(int)
    longest = int(underwater.groupby((underwater == 0).cumsum()).sum().max()) if len(dd) else 0
    monthly = (1.0 + r).groupby([r.index.year, r.index.month]).prod() - 1.0
    out = {
        "cagr": cagr, "cdi_cagr": cdi_cagr, "excess_cagr": (1.0 + cagr) / (1.0 + cdi_cagr) - 1.0,
        "vol": vol, "sharpe": ex.mean() / r.std() * np.sqrt(TRADING_DAYS) if r.std() > 0 else np.nan,
        "sortino": ex.mean() * TRADING_DAYS / downside if downside > 0 else np.nan,
        "max_dd": mdd, "calmar": cagr / abs(mdd) if mdd < 0 else np.nan,
        "longest_dd_days": longest, "worst_month": monthly.min(), "pct_months_up": (monthly > 0).mean(),
        "pct_months_beat_cdi": float((monthly.values > ((1.0 + rf).groupby([rf.index.year, rf.index.month]).prod() - 1.0).values).mean()),
    }
    if exposure is not None:
        out["avg_exposure"] = float(exposure.reindex(r.index).mean())
        out["time_in_market"] = float((exposure.reindex(r.index) > 0.02).mean())
    return out


def round_trips(trades: pd.DataFrame) -> pd.DataFrame:
    """One row per position: a position sold in slices (trims) is aggregated into a single round trip."""
    if not len(trades):
        return trades
    g = trades.sort_values(["pos_id", "bars"], kind="stable").groupby("pos_id", sort=True)
    out = g.agg(**{
        "ticker": ("ticker", "first"), "class": ("class", "first"), "sector": ("sector", "first"),
        "entry_date": ("entry_date", "first"), "exit_date": ("exit_date", "last"),
        "entry_px": ("entry_px", "first"), "exit_px": ("exit_px", "last"), "bars": ("bars", "max"),
        "pnl": ("pnl", "sum"), "cost_basis": ("cost_basis", "sum"), "risk": ("risk", "sum"),
        "reason": ("reason", "last"), "score": ("score", "first"), "fills": ("pnl", "size"),
    })
    out["ret"] = out["pnl"] / out["cost_basis"]
    out["r_multiple"] = out["pnl"] / out["risk"].where(out["risk"] > 0)
    out.loc[out["reason"] == "open", "exit_date"] = pd.NaT
    return out.reset_index()


def trade_stats(trades: pd.DataFrame) -> dict:
    """Statistics of closed round trips (positions still open at the end are excluded)."""
    t = round_trips(trades)
    t = t[t["reason"] != "open"] if len(t) else t
    if not len(t):
        return {"n_trades": 0}
    wins = t[t["pnl"] > 0]
    losses = t[t["pnl"] <= 0]
    gross_win, gross_loss = wins["pnl"].sum(), -losses["pnl"].sum()
    return {
        "n_trades": int(len(t)), "win_rate": len(wins) / len(t),
        "avg_win": wins["ret"].mean() if len(wins) else 0.0,
        "avg_loss": losses["ret"].mean() if len(losses) else 0.0,
        "payoff": (wins["ret"].mean() / abs(losses["ret"].mean())) if len(wins) and len(losses) and losses["ret"].mean() != 0 else np.nan,
        "profit_factor": gross_win / gross_loss if gross_loss > 0 else np.inf,
        "expectancy_r": t["r_multiple"].mean(), "median_r": t["r_multiple"].median(),
        "avg_bars": t["bars"].mean(), "best_r": t["r_multiple"].max(), "worst_r": t["r_multiple"].min(),
    }
