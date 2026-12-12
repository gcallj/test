"""Signal construction for the active return/risk strategy.

``build_signals`` turns a :class:`~active_rr.data.Panel` and a set of
:class:`Params` into the :class:`~active_rr.backtest.Signals` the simulator
consumes. Everything is a pure function of data available at each close.

The design is intentionally small: one opportunity score, one trend filter, a
cash hurdle, a volatility-based stop and a market regime that scales exposure.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
import pandas as pd

from . import factors as F
from . import universe as U
from .backtest import Signals
from .data import Panel, TRADING_DAYS


@dataclass(frozen=True)
class Params:
    # ---- universe -----------------------------------------------------------
    classes: tuple = ("equity",)
    min_traded_value: float = 2e6        # BRL/day, median of last 60 bars
    exclude: tuple = ()                  # tickers removed from the universe (robustness tests)
    # ---- opportunity score ---------------------------------------------------
    score: str = "mom_126_voladj"        # any key of factors.asset_factors
    score_min: float = 1.0               # absolute hurdle: enter only above this
    score_exit: float = 0.0              # leave when the score decays below this
    top_frac: float = 1.0                # also require top X of the cross-section (1 = off)
    top_n: int = 0                       # also require a rank among the N best scores (0 = off)
    hold_n: int = 0                      # leave when the rank falls below this (0 = off)
    # ---- trend / cash hurdle -------------------------------------------------
    trend_filter: str = "sma200"         # "none" | "sma200" | "stack" | "miner6"
    beat_cash: bool = True               # 6-month return must exceed 6 months of CDI
    max_ext_sma50: float = 0.0           # skip if price is more than X above its SMA50 (0 = off)
    # ---- entry trigger -------------------------------------------------------
    trigger: str = "breakout_20"         # "none" | "breakout_N" | "pullback"
    # ---- risk ----------------------------------------------------------------
    atr_stop: float = 3.0                # initial stop = N x ATR(20) below entry
    stop_min: float = 0.04
    stop_max: float = 0.15
    atr_trail: float = 0.0               # trailing stop from the highest close (0 = off; it hurt in research)
    exit_trend: str = "sma200"           # "none" | "sma50" | "sma100" | "sma150" | "sma200"
    target_r: float = 0.0                # take profit at N x initial risk (0 = let it run)
    # ---- regime --------------------------------------------------------------
    regime: tuple = ("ibov_sma200", "cdi_cycle")
    regime_floor: float = 0.0            # exposure when every component is off
    regime_min_on: int = 1               # components needed before any exposure is allowed
    regime_required: tuple = ("cdi_cycle",)   # components that must be on, or the budget drops to the floor
    regime_local_only: bool = True       # the Brazilian regime caps only equity/FII; others use own trend


REGIME_COMPONENTS = {
    # name -> (description, function of the market-factor frame returning a bool series)
    "ibov_sma200": ("Ibovespa above its 200-day average", lambda m: m["ibov_vs_sma200"] > 0),
    "ibov_sma50": ("Ibovespa above its 50-day average", lambda m: m["ibov_vs_sma50"] > 0),
    "ibov_mom126": ("Ibovespa 6-month return positive", lambda m: m["ibov_mom_126"] > 0),
    "breadth_200": ("more than half of liquid stocks above their 200-day average", lambda m: m["breadth_200"] > 0.5),
    "breadth_50": ("more than half of liquid stocks above their 50-day average", lambda m: m["breadth_50"] > 0.5),
    "cdi_cycle": ("policy rate not rising over the last 6 months", lambda m: m["cdi_chg_126"] <= 0.0025),
    "cdi_cycle_3m": ("policy rate not rising over the last 3 months", lambda m: m["cdi_chg_63"] <= 0.0025),
    "cdi_cycle_12m": ("policy rate not rising over the last 12 months", lambda m: m["cdi_chg_252"] <= 0.0025),
    "brl_stress": ("dollar up less than 5% vs the real in 3 months", lambda m: m["usdbrl_mom_63"] < 0.05),
    "usd_sma200": ("dollar below its 200-day average vs the real", lambda m: m["usdbrl_vs_sma200"] < 0),
}


def regime_table(mf: pd.DataFrame, components: tuple) -> pd.DataFrame:
    """Boolean frame, one column per regime component (NaN inputs count as off)."""
    return pd.DataFrame({name: REGIME_COMPONENTS[name][1](mf).fillna(False) for name in components})


def regime_exposure(mf: pd.DataFrame, params: Params) -> pd.Series:
    if not params.regime:
        return pd.Series(1.0, index=mf.index)
    tab = regime_table(mf, params.regime).astype(float)
    n_on = tab.sum(axis=1)
    frac = n_on / len(params.regime)
    expo = params.regime_floor + (1.0 - params.regime_floor) * frac
    expo = expo.where(n_on >= params.regime_min_on, params.regime_floor)
    for name in params.regime_required:
        expo = expo.where(tab[name] > 0, params.regime_floor)
    return expo


class FactorCache:
    """Computes factors once per panel so parameter sweeps stay fast."""

    def __init__(self, panel: Panel):
        self.panel = panel
        self._asset: dict[str, pd.DataFrame] | None = None
        self._liq: dict[float, pd.DataFrame] = {}
        self._mf: dict[float, pd.DataFrame] = {}
        self._atr: pd.DataFrame | None = None
        self._sma: dict[int, pd.DataFrame] = {}

    @property
    def asset(self) -> dict[str, pd.DataFrame]:
        if self._asset is None:
            self._asset = F.asset_factors(self.panel)
        return self._asset

    def liquidity(self, min_traded_value: float) -> pd.DataFrame:
        if min_traded_value not in self._liq:
            self._liq[min_traded_value] = F.liquidity_mask(self.panel, min_traded_value)
        return self._liq[min_traded_value]

    def market(self, min_traded_value: float) -> pd.DataFrame:
        if min_traded_value not in self._mf:
            self._mf[min_traded_value] = F.market_factors(self.panel, self.liquidity(min_traded_value))
        return self._mf[min_traded_value]

    @property
    def atr_pct(self) -> pd.DataFrame:
        if self._atr is None:
            self._atr = F.atr(self.panel, 20) / self.panel.close.ffill(limit=5)
        return self._atr

    def sma(self, n: int) -> pd.DataFrame:
        if n not in self._sma:
            c = self.panel.close.ffill(limit=5)
            self._sma[n] = c.rolling(n, min_periods=int(n * 0.8)).mean()
        return self._sma[n]


def eligibility(cache: FactorCache, params: Params) -> pd.DataFrame:
    liq = cache.liquidity(params.min_traded_value)
    allowed = [U.asset_class(t) in params.classes and t not in params.exclude for t in liq.columns]
    return liq & np.array(allowed)[None, :]


def opportunity_frame(cache: FactorCache, params: Params) -> dict[str, pd.DataFrame]:
    """All intermediate frames behind the entry decision (also used by the daily report)."""
    panel = cache.panel
    c = panel.close.ffill(limit=5)
    f = cache.asset
    elig = eligibility(cache, params)
    score = f[params.score]

    if params.trend_filter == "none":
        trend_ok = pd.DataFrame(True, index=c.index, columns=c.columns)
    elif params.trend_filter == "sma200":
        trend_ok = (c > cache.sma(200)) & (cache.sma(50) > cache.sma(200))
    elif params.trend_filter == "stack":
        trend_ok = (c > cache.sma(50)) & (cache.sma(50) > cache.sma(150)) & (cache.sma(150) > cache.sma(200))
    elif params.trend_filter == "miner6":
        trend_ok = f["miner_count"] >= 6
    else:
        raise ValueError(params.trend_filter)

    if params.beat_cash:
        cdi_6m = (1.0 + panel.cdi_daily).rolling(126, min_periods=100).apply(np.prod, raw=True) - 1.0
        cash_ok = f["mom_126"].gt(cdi_6m, axis=0)
    else:
        cash_ok = pd.DataFrame(True, index=c.index, columns=c.columns)

    score_ok = score >= params.score_min
    rank = score.where(elig).rank(axis=1, ascending=False)      # 1 = best score among eligible names
    if params.top_frac < 1.0:
        score_ok &= score.where(elig).rank(axis=1, pct=True, ascending=False) <= params.top_frac
    if params.top_n > 0:
        score_ok &= rank <= params.top_n
    if params.max_ext_sma50 > 0:
        score_ok &= (c / cache.sma(50) - 1.0) <= params.max_ext_sma50

    if params.trigger == "none":
        trig = pd.DataFrame(True, index=c.index, columns=c.columns)
    elif params.trigger.startswith("breakout_"):
        trig = f[params.trigger] > 0
    elif params.trigger == "pullback":
        # dip inside an established uptrend: 2-day RSI washed out, still above the 50-day average
        trig = (f["rsi_2"] < 15) & (c > cache.sma(50))
    else:
        raise ValueError(params.trigger)

    setup = elig & trend_ok & cash_ok & score_ok
    return {"eligible": elig, "score": score, "rank": rank, "trend_ok": trend_ok, "cash_ok": cash_ok,
            "score_ok": score_ok, "trigger": trig, "setup": setup, "entry": setup & trig}


def build_signals(cache: FactorCache, params: Params) -> Signals:
    panel = cache.panel
    c = panel.close.ffill(limit=5)
    opp = opportunity_frame(cache, params)
    score = opp["score"]

    entry_score = score.where(opp["entry"])
    atr_pct = cache.atr_pct
    stop_dist = (params.atr_stop * atr_pct).clip(params.stop_min, params.stop_max)
    trail_dist = (params.atr_trail * atr_pct).clip(params.stop_min, 0.30) if params.atr_trail > 0 else None
    target_dist = stop_dist * params.target_r if params.target_r > 0 else None

    exit_flag = score < params.score_exit
    if params.exit_trend != "none":
        n = int(params.exit_trend.replace("sma", ""))
        exit_flag = exit_flag | (c < cache.sma(n))
    if params.hold_n > 0:
        exit_flag = exit_flag | (opp["rank"] > params.hold_n)
    exit_flag = exit_flag | ~opp["eligible"]

    mf = cache.market(params.min_traded_value)
    cap = regime_exposure(mf, params)
    # The Brazilian regime caps Brazilian assets only. Crypto and foreign-asset ETFs are
    # driven by other forces (and tend to rise when the real sells off); their own trend
    # filter and cash hurdle gate them, and they share the total 100% budget.
    local = ("equity", "fii") if params.regime_local_only else ("equity", "fii", "etf", "crypto")
    return Signals(entry_score=entry_score, stop_dist=stop_dist, exit_flag=exit_flag,
                   exposure_cap=cap, trail_dist=trail_dist, target_dist=target_dist, local_classes=local)


def with_params(params: Params, **changes) -> Params:
    return replace(params, **changes)
