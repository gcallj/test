"""Factor library.

Every factor is a wide frame (dates x tickers) whose row ``t`` uses data up to
and including the close of ``t`` only. Nothing here looks forward: orders based
on row ``t`` are executed at the open of ``t+1`` by the backtest engine.

The definitions mirror the features ``stock_etl.py`` already stores in the
database (momentum, SMA distances, Minervini trend template, 52-week range,
volatility, VCP/consolidation, breakout proximity, relative strength vs the
Ibovespa, breadth, VIX percentile) so the research answers "which of the
factors I already collect actually pay?", plus the two things the database
lacks: the CDI hurdle and a cross-asset macro regime.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import universe as U
from .data import Panel, TRADING_DAYS


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def _sma(df: pd.DataFrame, n: int, min_frac: float = 0.8) -> pd.DataFrame:
    return df.rolling(n, min_periods=int(n * min_frac)).mean()


def true_range(panel: Panel) -> pd.DataFrame:
    prev_close = panel.close.ffill().shift(1)
    hl = panel.high - panel.low
    hc = (panel.high - prev_close).abs()
    lc = (panel.low - prev_close).abs()
    return np.maximum(hl, np.maximum(hc, lc))


def atr(panel: Panel, n: int = 20) -> pd.DataFrame:
    """Average true range (simple mean) in price units of the TR-adjusted series."""
    return true_range(panel).rolling(n, min_periods=int(n * 0.6)).mean()


def rsi(close: pd.DataFrame, n: int) -> pd.DataFrame:
    delta = close.diff()
    up = delta.clip(lower=0.0).ewm(alpha=1.0 / n, min_periods=n, adjust=False).mean()
    dn = (-delta.clip(upper=0.0)).ewm(alpha=1.0 / n, min_periods=n, adjust=False).mean()
    rs = up / dn.replace(0.0, np.nan)
    out = 100.0 - 100.0 / (1.0 + rs)
    return out.where(dn > 0, 100.0).where(up.notna())


def liquidity_mask(panel: Panel, min_traded_value: float = 2e6, window: int = 60,
                   min_traded_frac: float = 0.9, history: int = 252) -> pd.DataFrame:
    """Point-in-time tradability: the asset has printed on >=90% of the last year
    and its median daily traded value over ``window`` bars clears the floor."""
    frac = panel.traded.astype(float).rolling(history, min_periods=int(history * 0.8)).mean()
    med = panel.traded_value.rolling(window, min_periods=int(window * 0.66)).median()
    return (frac >= min_traded_frac) & (med >= min_traded_value) & panel.close.notna()


# --------------------------------------------------------------------------- #
# asset-level factors
# --------------------------------------------------------------------------- #
def asset_factors(panel: Panel) -> dict[str, pd.DataFrame]:
    c = panel.close.ffill(limit=5)
    h, l = panel.high, panel.low
    ret = c.pct_change(fill_method=None)
    f: dict[str, pd.DataFrame] = {}

    # --- momentum (database: momentum_roc, roc_voladj_*) -----------------------
    for n in (21, 63, 126, 252):
        f[f"mom_{n}"] = c / c.shift(n) - 1.0
    f["mom_12_1"] = c.shift(21) / c.shift(252) - 1.0
    f["mom_6_1"] = c.shift(21) / c.shift(126) - 1.0
    vol20 = ret.rolling(20, min_periods=15).std()
    vol60 = ret.rolling(60, min_periods=40).std()
    vol126 = ret.rolling(126, min_periods=90).std()
    f["vol_20"] = vol20 * np.sqrt(TRADING_DAYS)
    f["vol_60"] = vol60 * np.sqrt(TRADING_DAYS)
    f["vol_126"] = vol126 * np.sqrt(TRADING_DAYS)
    # risk-adjusted momentum: return per unit of volatility (a Sharpe-like score)
    f["mom_126_voladj"] = f["mom_126"] / (vol126 * np.sqrt(126))
    f["mom_252_voladj"] = f["mom_252"] / (ret.rolling(252, min_periods=180).std() * np.sqrt(252))
    f["mom_63_voladj"] = f["mom_63"] / (vol60 * np.sqrt(63))
    # multi-horizon blend (3, 6 and 12 months), each already in "sigmas"
    f["mom_blend_voladj"] = (f["mom_63_voladj"] + f["mom_126_voladj"] + f["mom_252_voladj"]) / 3.0

    # --- trend (database: price_vs_sma*, sma_dist_*, miner_*) ------------------
    sma20, sma50, sma150, sma200 = (_sma(c, n) for n in (20, 50, 150, 200))
    f["px_vs_sma20"] = c / sma20 - 1.0
    f["px_vs_sma50"] = c / sma50 - 1.0
    f["px_vs_sma200"] = c / sma200 - 1.0
    f["sma50_vs_200"] = sma50 / sma200 - 1.0
    f["sma200_slope_20"] = sma200 / sma200.shift(20) - 1.0
    f["sma50_slope_20"] = sma50 / sma50.shift(20) - 1.0

    high_252 = h.rolling(252, min_periods=126).max()
    low_252 = l.rolling(252, min_periods=126).min()
    f["dist_52w_high"] = c / high_252 - 1.0                 # 0 = at the high
    f["pct_above_52w_low"] = c / low_252 - 1.0

    crit = [
        (c > sma150) & (c > sma200),
        sma150 > sma200,
        sma200 > sma200.shift(20),
        (sma50 > sma150) & (sma50 > sma200),
        c > sma50,
        f["pct_above_52w_low"] >= 0.30,
        f["dist_52w_high"] >= -0.25,
    ]
    count = sum(x.astype(float) for x in crit)
    f["miner_count"] = count.where(sma200.notna())
    f["miner_template"] = (count >= 7).astype(float).where(sma200.notna())

    # --- volatility / range (database: gk_volatility, vcp_*, consolidation_*) --
    a20 = atr(panel, 20)
    f["atr_pct_20"] = a20 / c
    rng10 = h.rolling(10, min_periods=6).max() - l.rolling(10, min_periods=6).min()
    rng_prior = h.shift(10).rolling(10, min_periods=6).max() - l.shift(10).rolling(10, min_periods=6).min()
    f["vcp_contraction_20"] = (rng10 / rng_prior.replace(0, np.nan)).clip(0.1, 3.0)
    f["vol_ratio_20_126"] = vol20 / vol126

    # --- breakout proximity (database: dist_resistance_*, breakout_x_volume) ---
    for n in (20, 55, 126, 252):
        prior_high = h.shift(1).rolling(n, min_periods=int(n * 0.6)).max()
        f[f"breakout_{n}"] = (c > prior_high).astype(float).where(prior_high.notna())
        f[f"dist_high_{n}"] = c / prior_high - 1.0

    # --- mean reversion (database: momentum_rsi, dist_pivot_*, fib_retrace_*) --
    f["rsi_2"] = rsi(c, 2)
    f["rsi_14"] = rsi(c, 14)
    f["ret_5"] = c / c.shift(5) - 1.0
    f["pullback_10"] = c / h.rolling(10, min_periods=6).max() - 1.0   # drawdown from 10d high

    # --- volume (database: vol_relative_20d, volume_surge, amihud) -------------
    tv = panel.traded_value
    f["vol_rel_20"] = tv / tv.rolling(20, min_periods=10).mean()
    f["vol_rel_5_60"] = tv.rolling(5, min_periods=3).mean() / tv.rolling(60, min_periods=40).mean()
    f["amihud_60"] = (ret.abs() / tv.replace(0, np.nan)).rolling(60, min_periods=40).mean() * 1e6

    # --- relative strength vs Ibovespa (database: rel_strength_ibov_20d, beta) -
    ibov = panel.macro[U.IBOV]
    for n in (63, 126):
        f[f"rs_ibov_{n}"] = f[f"mom_{n}"].sub(ibov / ibov.shift(n) - 1.0, axis=0)
    ibov_ret = ibov.pct_change(fill_method=None)
    cov = ret.rolling(126, min_periods=90).cov(ibov_ret)
    f["beta_126"] = cov.div(ibov_ret.rolling(126, min_periods=90).var(), axis=0)
    return f


# --------------------------------------------------------------------------- #
# market-level factors
# --------------------------------------------------------------------------- #
def market_factors(panel: Panel, eligible: pd.DataFrame | None = None) -> pd.DataFrame:
    """Daily context series (index = dates). All known at the close of each day.

    Foreign series are lagged one extra day where their close comes after the
    B3 close (US markets close later in the day), so a B3 decision at the close
    of ``t`` only uses US data up to ``t-1``.
    """
    c = panel.close.ffill(limit=5)
    m = panel.macro
    out = pd.DataFrame(index=panel.dates)

    equity_cols = [t for t in panel.tickers if U.asset_class(t) == "equity"]
    elig = eligible[equity_cols] if eligible is not None else c[equity_cols].notna()
    ce = c[equity_cols]
    n_elig = elig.sum(axis=1).replace(0, np.nan)
    for n in (50, 200):
        above = (ce > _sma(ce, n)) & elig
        out[f"breadth_{n}"] = above.sum(axis=1) / n_elig
    high_252 = panel.high[equity_cols].rolling(252, min_periods=126).max()
    out["breadth_near_high"] = (((ce / high_252 - 1.0) > -0.10) & elig).sum(axis=1) / n_elig
    r = ce.pct_change(fill_method=None).where(elig)
    out["dispersion_20"] = r.std(axis=1).rolling(20, min_periods=10).mean()

    ibov = m[U.IBOV]
    out["ibov_vs_sma200"] = ibov / ibov.rolling(200, min_periods=160).mean() - 1.0
    out["ibov_vs_sma50"] = ibov / ibov.rolling(50, min_periods=40).mean() - 1.0
    out["ibov_mom_126"] = ibov / ibov.shift(126) - 1.0
    out["ibov_mom_63"] = ibov / ibov.shift(63) - 1.0
    out["ibov_vol_20"] = ibov.pct_change(fill_method=None).rolling(20, min_periods=15).std() * np.sqrt(TRADING_DAYS)
    out["ibov_dd_252"] = ibov / ibov.rolling(252, min_periods=126).max() - 1.0

    # --- Brazil-specific macro -------------------------------------------------
    usd = m[U.USDBRL]                                    # FX closes with the B3 session
    out["usdbrl_mom_63"] = usd / usd.shift(63) - 1.0
    out["usdbrl_vs_sma200"] = usd / usd.rolling(200, min_periods=160).mean() - 1.0
    # The rate is a monthly average published after month end, so decisions may
    # only use the previous month's print: lag it one month (21 bars).
    cdi_known = panel.cdi_annual.shift(21)
    out["cdi_annual"] = cdi_known
    for n in (63, 126, 252):
        out[f"cdi_chg_{n}"] = cdi_known - cdi_known.shift(n)   # tightening (+) / easing (-)

    # --- global risk appetite (lagged one day: US closes after B3) --------------
    lag = m.shift(1)
    vix = lag[U.VIX]
    out["vix"] = vix
    out["vix_pctile_252"] = vix.rolling(252, min_periods=126).rank(pct=True)
    spx = lag["^GSPC"]
    out["spx_vs_sma200"] = spx / spx.rolling(200, min_periods=160).mean() - 1.0
    out["spx_mom_126"] = spx / spx.shift(126) - 1.0
    if "^TNX" in lag:
        out["us10y_chg_63"] = lag["^TNX"] - lag["^TNX"].shift(63)
    if "DX-Y.NYB" in lag:
        out["dxy_mom_63"] = lag["DX-Y.NYB"] / lag["DX-Y.NYB"].shift(63) - 1.0
    commodities = [x for x in ("CL=F", "HG=F", "GC=F", "ZS=F", "SB=F") if x in lag]
    if commodities:
        cm = lag[commodities]
        out["commodity_mom_126"] = (cm / cm.shift(126) - 1.0).mean(axis=1)
    return out
