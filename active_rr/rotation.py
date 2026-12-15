"""Monthly rotation: hold the N best-ranked liquid stocks, review once a month.

A second strategy family, simpler and slower than the breakout rules in
``strategy.py``. On the last session of each month every liquid stock is ranked
by one score; the book buys the best-ranked names it does not hold (equal
weight, at the next open) and sells a holding only when its rank has fallen
below ``hold_n`` (a buffer, so names near the cut do not churn). There are no
stops and no profit targets. An optional regime, also checked only at month
end, moves the whole book to cash while the index is below its 200-day average.

It plugs into the same engine (``backtest.run_backtest``) through
:class:`~active_rr.backtest.Signals`, so costs, taxes and fills are identical.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from . import universe as U
from .backtest import PortfolioRules, Signals
from .data import TRADING_DAYS
from .strategy import FactorCache

SCORES = {
    "mom_12_1": "retorno de 12 meses, sem o último mês",
    "mom_126_voladj": "retorno de 6 meses dividido pela volatilidade",
    "lowvol_252": "desvio-padrão anualizado dos retornos diários do último ano",
    "div_yield_12m": "dividendos pagos nos últimos 12 meses sobre o preço",
    "mom_lowvol": "média das posições em momentum (12 meses) e em baixa volatilidade",
    "multi3": "média das posições em momentum (12 meses), baixa volatilidade e dividend yield",
}
# how the page shows a score: its name, the sign that turns the score into the number shown (low volatility is
# ranked on minus the volatility), the unit, and whether the book holds the largest or the smallest numbers
SCORE_DISPLAY = {
    "mom_12_1": {"name": "retorno de 12 meses", "sign": 1, "unit": "%", "best": "maior"},
    "mom_126_voladj": {"name": "momentum ajustado ao risco", "sign": 1, "unit": "", "best": "maior"},
    "lowvol_252": {"name": "volatilidade de 1 ano", "sign": -1, "unit": "%", "best": "menor"},
    "div_yield_12m": {"name": "dividend yield", "sign": 1, "unit": "%", "best": "maior"},
    "mom_lowvol": {"name": "nota combinada", "sign": 1, "unit": "", "best": "maior"},
    "multi3": {"name": "nota combinada", "sign": 1, "unit": "", "best": "maior"},
}
REGIMES = {
    "none": "sempre investido",
    "index_sma200": "tudo em caixa enquanto o índice fecha o mês abaixo da média de 200 dias",
}
NO_STOP = 0.99      # stop distance that never triggers: the rotation has no stops


@dataclass(frozen=True)
class RotationParams:
    score: str = "mom_12_1"
    n: int = 10                       # names bought (equal weight, 1/n each)
    hold_n: int = 20                  # a holding is sold when its rank falls below this
    regime: str = "none"              # see REGIMES
    min_traded_value: float = 5e6     # local money per day, median of the last 60 sessions
    max_sector_positions: int = 3


YEAR_END_CLOSED = ((12, 24), (12, 25), (12, 26), (12, 31), (1, 1))   # closed on both exchanges (26/12: Stockholm)


def next_session(day: pd.Timestamp) -> pd.Timestamp:
    """The next weekday that is not a year-end holiday (other holidays rarely fall on a month's last day)."""
    d = day + pd.Timedelta(days=1)
    while d.weekday() >= 5 or (d.month, d.day) in YEAR_END_CLOSED:
        d += pd.Timedelta(days=1)
    return d


def next_review(day: pd.Timestamp) -> pd.Timestamp:
    """The month's last session on or after `day`: the next monthly review."""
    d = pd.Timestamp(day)
    while next_session(d).month == d.month:
        d = next_session(d)
    return d


def month_ends(dates: pd.DatetimeIndex) -> np.ndarray:
    """True on the last session of each calendar month (known at that close: the calendar is public).

    Inside the history the next row tells; the last row is a month end only if the next session falls
    in another month, so a run that ends mid-month does not hold a review on its last day.
    """
    d = pd.Series(dates.to_period("M"), index=dates)
    out = (d != d.shift(-1)).to_numpy(copy=True)
    if len(dates):
        out[-1] = next_session(dates[-1]).month != dates[-1].month
    return out


def scores(cache: FactorCache, p: RotationParams | None = None) -> dict[str, pd.DataFrame]:
    """Every score in ``SCORES``, higher = better, each a pure function of data up to that close."""
    panel = cache.panel
    f = cache.asset
    ret = panel.returns().where(panel.close.notna())
    vol = ret.rolling(TRADING_DAYS, min_periods=200).std() * np.sqrt(TRADING_DAYS)
    out = {"mom_12_1": f["mom_12_1"], "mom_126_voladj": f["mom_126_voladj"], "lowvol_252": -vol}
    if panel.price is not None:
        # close / price grows only by reinvested dividends; its 12-month change is the trailing yield
        div_factor = (panel.close / panel.price).ffill()
        out["div_yield_12m"] = (div_factor / div_factor.shift(TRADING_DAYS) - 1.0).where(panel.close.notna())
    elig = eligible(cache, p or RotationParams())
    m = f["mom_12_1"].where(elig).rank(axis=1, pct=True)
    lv = (-vol).where(elig).rank(axis=1, pct=True)
    out["mom_lowvol"] = (m + lv) / 2.0
    if "div_yield_12m" in out:
        dy = out["div_yield_12m"].where(elig).rank(axis=1, pct=True)
        out["multi3"] = (m + lv + dy) / 3.0
    return out


def eligible(cache: FactorCache, p: RotationParams) -> pd.DataFrame:
    liq = cache.liquidity(p.min_traded_value)
    equity = np.array([U.asset_class(t) == "equity" for t in liq.columns])
    return liq & equity[None, :]


def exposure_cap(cache: FactorCache, p: RotationParams) -> pd.Series:
    dates = cache.panel.dates
    if p.regime == "none":
        return pd.Series(1.0, index=dates)
    if p.regime == "index_sma200":
        on = (cache.market(p.min_traded_value)["ibov_vs_sma200"] > 0).astype(float)
        # decided at month end and kept for the whole next month
        return on.where(month_ends(dates)).ffill().fillna(0.0)
    raise ValueError(p.regime)


def build_rotation_signals(cache: FactorCache, p: RotationParams, score: pd.DataFrame | None = None) -> Signals:
    panel = cache.panel
    elig = eligible(cache, p)
    s = (scores(cache, p)[p.score] if score is None else score).where(elig)
    rank = s.rank(axis=1, ascending=False)
    reb = month_ends(panel.dates)[:, None]
    entry_score = s.where((rank <= p.n) & reb)
    exit_flag = ~elig | (reb & ((rank > p.hold_n) | s.isna()))
    stop = pd.DataFrame(NO_STOP, index=panel.dates, columns=panel.tickers)
    return Signals(entry_score=entry_score, stop_dist=stop, exit_flag=exit_flag.fillna(True),
                   exposure_cap=exposure_cap(cache, p))


def rotation_rules(p: RotationParams, initial_capital: float = 100_000.0) -> PortfolioRules:
    """Equal weight, no stops, no rebalancing: the book only changes at month end (and a slice is sold if a
    year-end tax bill leaves the cash negative)."""
    return PortfolioRules(initial_capital=initial_capital, max_positions=p.n, risk_per_trade=1.0,
                          max_weight=1.0 / p.n, drift_cap=0.0, max_sector_positions=p.max_sector_positions,
                          trim_for_cash=True)
