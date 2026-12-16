"""Market data layer: download, clean and cache everything the strategy needs.

Sources
-------
* Yahoo Finance (``yfinance``) — daily OHLCV, dividends and splits for the
  repo's universe (same source ``stock_etl.py`` uses).
* FRED ``IRSTCI01BRM156N`` — Brazil overnight interbank rate (% p.a., monthly),
  used as the CDI/Selic cash yield. The Central Bank API is not reachable from
  the cloud sandbox, and a monthly rate is exact enough for daily accrual.

Everything is cached as parquet under ``active_rr/cache`` (git-ignored), so
research runs are reproducible offline once the cache exists.

Price conventions
-----------------
``panel.open/high/low/close`` are total-return prices: dividends reinvested,
rebuilt here from raw closes and ex-dividend amounts because Yahoo's own
"Adj Close" is corrupted for several B3 names. Signals and P&L use them.
``panel.raw_close`` is the price as traded, used for order levels and
liquidity. Crypto is converted to BRL.
"""

from __future__ import annotations

import io
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from . import universe as U

CACHE_DIR = Path(__file__).resolve().parent / "cache"     # Brazil; other markets use a subfolder
START_DATE = "2000-01-01"
FRED_CDI_SERIES = "IRSTCI01BRM156N"
FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}"
TRADING_DAYS = 252

_FIELDS = ("Open", "High", "Low", "Close", "Adj Close", "Volume", "Dividends", "Stock Splits")


# --------------------------------------------------------------------------- #
# Download
# --------------------------------------------------------------------------- #
def _download_batch(tickers: list[str], start: str, retries: int = 4) -> pd.DataFrame:
    import yfinance as yf

    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            df = yf.download(
                tickers,
                start=start,
                auto_adjust=False,
                actions=True,
                progress=False,
                threads=True,
                group_by="column",
            )
            if df is not None and len(df):
                if not isinstance(df.columns, pd.MultiIndex):
                    df.columns = pd.MultiIndex.from_product([df.columns, tickers])
                return df
        except Exception as exc:  # network hiccup: back off and retry
            last_err = exc
        time.sleep(2.0 * (2 ** attempt))
    if last_err is not None:
        raise last_err
    return pd.DataFrame()


def download_raw(tickers: list[str] | None = None, start: str = START_DATE,
                 batch_size: int = 40, verbose: bool = True) -> dict[str, pd.DataFrame]:
    """Download raw Yahoo fields for ``tickers``; returns {field: wide frame}."""
    tickers = list(tickers or U.all_tickers())
    parts = []
    for i in range(0, len(tickers), batch_size):
        batch = tickers[i:i + batch_size]
        df = _download_batch(batch, start)
        if verbose:
            got = 0 if df.empty else int(df["Close"].notna().any().sum())
            print(f"[data] batch {i // batch_size + 1}: {got}/{len(batch)} tickers with data")
        if not df.empty:
            parts.append(df)
    if not parts:
        raise RuntimeError("Yahoo returned no data")
    full = pd.concat(parts, axis=1).sort_index()
    full.index = pd.to_datetime(full.index).tz_localize(None).normalize()
    full = full[~full.index.duplicated(keep="last")]
    out = {}
    for field in _FIELDS:
        if field in full.columns.get_level_values(0):
            frame = full[field].copy()
            frame.columns = [str(c) for c in frame.columns]
            out[field] = frame.astype("float64")
    return out


def cache_dir() -> Path:
    """Cache folder of the active market."""
    from . import market
    sub = market.current().cache_subdir
    return CACHE_DIR / sub if sub else CACHE_DIR


def download_cdi() -> pd.Series:
    """Monthly cash rate (% p.a.) of the active market from FRED, indexed by month start."""
    import requests
    from . import market

    resp = requests.get(FRED_URL.format(series=market.current().rate_series), timeout=60)
    resp.raise_for_status()
    df = pd.read_csv(io.StringIO(resp.text))
    df.columns = ["date", "rate"]
    s = pd.Series(pd.to_numeric(df["rate"], errors="coerce").values,
                  index=pd.to_datetime(df["date"]), name="cdi_annual_pct").dropna()
    return s


def refresh_cache(start: str = START_DATE, verbose: bool = True) -> None:
    cache_dir().mkdir(parents=True, exist_ok=True)
    raw = download_raw(start=start, verbose=verbose)
    for field, frame in raw.items():
        frame.to_parquet(cache_dir() / f"raw_{field.replace(' ', '_').lower()}.parquet")
    cdi = download_cdi()
    cdi.to_frame().to_parquet(cache_dir() / "cdi_monthly.parquet")
    if verbose:
        from . import market
        close = raw["Close"]
        print(f"[data] cached {close.shape[1]} tickers, {close.index.min().date()} -> {close.index.max().date()}")
        print(f"[data] {market.current().rate_name} {cdi.index.min().date()} -> {cdi.index.max().date()} (last {cdi.iloc[-1]:.2f}% p.a.)")


def _load_raw(field: str) -> pd.DataFrame:
    path = cache_dir() / f"raw_{field.replace(' ', '_').lower()}.parquet"
    if not path.exists():
        raise FileNotFoundError(f"{path} missing: run `python -m active_rr.data` first (with --market for other markets)")
    return pd.read_parquet(path)


# --------------------------------------------------------------------------- #
# Cleaning
# --------------------------------------------------------------------------- #
# Yahoo's B3 history has three recurring defects (all verified on this
# universe, see active_rr/README.md):
#   1. bad prints that revert   e.g. SYNE3 printing 115.00 instead of 11.50
#   2. level shifts             e.g. UGPA3 +119% on 2021-06-28, JBSS3->JBSS32
#                               conversion +100%: corporate actions Yahoo did
#                               not back-adjust
#   3. corrupted adjusted close e.g. XPML11: a dividend landing on a bad print
#                               wrecks "Adj Close" for the whole prior history
# Real crashes are NOT touched: a genuine -40% day does not revert and is
# below the stitching thresholds, so losses stay in the data.
REVERT_1BAR_JUMP = 0.40      # one-bar spike larger than this ...
REVERT_1BAR_TOL = 0.10       # ... that comes back within this band is a bad print
REVERT_NBAR_FACTOR = 3.0     # multi-bar bad prints must be absurd (x3 or /3)
REVERT_NBAR_MAXLEN = 5
REVERT_NBAR_TOL = 0.15
STITCH_UP = 0.60             # unexplained one-day gain above +60% = level shift
STITCH_DOWN = -0.80          # unexplained one-day loss below -80% = level shift
MAX_DIVIDEND_YIELD = 0.60    # single ex-date yield above this is a data error
STALE_DIVIDEND_YIELD = 0.20  # ... and above this when the bar did not even trade


def _find_bad_prints(values: np.ndarray) -> np.ndarray:
    """Boolean mask over a dense (no-NaN) price array marking bad prints."""
    n = len(values)
    bad = np.zeros(n, dtype=bool)
    i = 1
    while i < n:
        base = values[i - 1]
        ratio = values[i] / base
        hit = False
        # multi-bar absurd print (x3 or /3) that comes back to the old level
        if ratio > REVERT_NBAR_FACTOR or ratio < 1.0 / REVERT_NBAR_FACTOR:
            for j in range(i + 1, min(n, i + 1 + REVERT_NBAR_MAXLEN)):
                if abs(values[j] / base - 1.0) < REVERT_NBAR_TOL:
                    bad[i:j] = True
                    i = j
                    hit = True
                    break
        # single-bar spike that reverts on the very next bar
        if not hit and abs(ratio - 1.0) > REVERT_1BAR_JUMP and i + 1 < n:
            if abs(values[i + 1] / base - 1.0) < REVERT_1BAR_TOL:
                bad[i] = True
                i += 1
                hit = True
        if not hit:
            i += 1
    return bad


def clean_close(close: pd.DataFrame, no_stitch: frozenset[str] | set[str] = frozenset()
                ) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Return (clean close, stitch scale, log of every fix).

    ``scale`` is the cumulative back-adjustment applied at level shifts; the
    same factor must be applied to open/high/low. Columns in ``no_stitch``
    (crypto, where +60% days are real) only get the bad-print filter.
    """
    clean = close.copy()
    scale = pd.DataFrame(1.0, index=close.index, columns=close.columns)
    log = []
    for col in close.columns:
        s = close[col].dropna()
        if len(s) < 3:
            continue
        v = s.values.astype(float)
        bad = _find_bad_prints(v)
        if bad.any():
            for d, val in zip(s.index[bad], v[bad]):
                log.append({"ticker": col, "date": d, "fix": "bad_print", "value": float(val)})
            clean.loc[s.index[bad], col] = np.nan
            s = s[~bad]
            v = s.values.astype(float)
        ret = v[1:] / v[:-1] - 1.0
        breaks = np.where((ret > STITCH_UP) | (ret < STITCH_DOWN))[0]
        if len(breaks) and col not in no_stitch:
            factor = np.ones(len(v))
            for b in breaks:
                # everything BEFORE the break is rescaled so the break-day return is 0
                factor[: b + 1] *= v[b + 1] / v[b]
                log.append({"ticker": col, "date": s.index[b + 1], "fix": "level_shift",
                            "value": float(ret[b])})
            sc = pd.Series(factor, index=s.index).reindex(close.index).bfill().ffill()
            scale[col] = sc
            clean[col] = clean[col] * sc
    log_df = pd.DataFrame(log, columns=["ticker", "date", "fix", "value"])
    return clean, scale, log_df


def total_return_index(close: pd.DataFrame, dividends: pd.DataFrame, volume: pd.DataFrame,
                       scale: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Build a dividend-reinvested index from clean closes; returns (tr, log)."""
    div = dividends.reindex(index=close.index, columns=close.columns).fillna(0.0) * scale
    prev = close.ffill().shift(1)
    yld = div / prev
    # an impossible yield, or a large payout on a bar that did not trade (fund
    # liquidations, stale quotes), is a data error and is not reinvested
    bad_div = ((yld > MAX_DIVIDEND_YIELD) | ((yld > STALE_DIVIDEND_YIELD) & ~(volume > 0))
               | ((div > 0) & close.isna()))
    rows, cols = np.where(bad_div.values)
    log = [{"ticker": close.columns[j], "date": close.index[i], "fix": "dividend_ignored",
            "value": float(yld.iat[i, j])} for i, j in zip(rows, cols)]
    div = div.where(~bad_div, 0.0)
    gross = ((close + div) / prev).where(close.notna())
    growth = gross.fillna(1.0)
    growth.iloc[0] = 1.0
    tr = growth.cumprod().where(close.notna())
    # anchor so the index equals the raw close on the last valid bar (factor -> 1)
    last_close = close.ffill().iloc[-1]
    last_tr = tr.ffill().iloc[-1]
    tr = tr * (last_close / last_tr)
    return tr, pd.DataFrame(log, columns=["ticker", "date", "fix", "value"])


@dataclass
class Panel:
    """Aligned wide frames (index = B3 trading days, columns = tickers)."""

    open: pd.DataFrame          # total-return adjusted OHLC (use for signals and P&L)
    high: pd.DataFrame
    low: pd.DataFrame
    close: pd.DataFrame
    raw_close: pd.DataFrame     # price as traded (what the user sees on the screen)
    volume: pd.DataFrame
    traded_value: pd.DataFrame  # raw close * volume, in local money (BRL, SEK)
    traded: pd.DataFrame        # bool: the asset actually traded on that bar
    macro: pd.DataFrame         # context series (close), forward-filled to the trading days
    cdi_daily: pd.Series        # daily return of idle cash (CDI; STIBOR floored at 0 for Sweden)
    cdi_annual: pd.Series       # annualised market cash rate (decimal), read by the regime
    cleaning_log: pd.DataFrame  # every bad print / level shift / dividend fix
    price: pd.DataFrame | None = None   # clean close without dividends (close / price = reinvested dividends)

    @property
    def dates(self) -> pd.DatetimeIndex:
        return self.close.index

    @property
    def tickers(self) -> list[str]:
        return list(self.close.columns)

    def returns(self) -> pd.DataFrame:
        """Close-to-close total returns (0 on bars without a print)."""
        return self.close.ffill().pct_change(fill_method=None).where(self.close.notna(), 0.0)


def cdi_daily_from_monthly(monthly_pct: pd.Series, dates: pd.DatetimeIndex) -> tuple[pd.Series, pd.Series]:
    """Convert a monthly % p.a. rate to per-trading-day returns on ``dates``."""
    m = monthly_pct.copy()
    m.index = pd.to_datetime(m.index).to_period("M")
    m = m[~m.index.duplicated(keep="last")]
    per = pd.Series(dates.to_period("M"), index=dates)
    annual = per.map(m)
    annual = annual.ffill().bfill().astype(float) / 100.0
    daily = (1.0 + annual) ** (1.0 / TRADING_DAYS) - 1.0
    return daily.rename("cdi_daily"), annual.rename("cdi_annual")


def build_panel(raw: dict[str, pd.DataFrame], cdi_monthly_pct: pd.Series,
                start: str = "2004-01-01", min_history: int = 300) -> Panel:
    """Clean and align raw Yahoo frames into a :class:`Panel`."""
    close, open_, high, low, vol = raw["Close"], raw["Open"], raw["High"], raw["Low"], raw["Volume"]
    dividends = raw.get("Dividends", pd.DataFrame(index=close.index))

    tradable = [t for t in U.tradable_tickers() if t in close.columns]

    # ---- trading calendar ----------------------------------------------------
    from . import market
    if market.current().calendar == "index":
        # B3: days on which the index printed, plus trailing sessions where Yahoo has the shares but not yet the
        # index (its index close often arrives a day late); the regime reads the last index close until it does
        cal = close[U.IBOV].dropna().index
        equities = [t for t in tradable if U.asset_class(t) == "equity"]
        n = close[equities].notna().sum(axis=1)
        typical = float(n.loc[cal[-250:]].median()) if len(cal) else 0.0
        tail = n.index[(n.index > cal[-1]) & (n >= 0.8 * typical)] if len(cal) and typical > 0 else n.index[:0]
        cal = cal.append(tail)
    else:
        # days on which most listed shares printed (the index history is too short to define the calendar)
        n = close[tradable].notna().sum(axis=1)
        cal = n.index[n >= 0.5 * n.rolling(250, min_periods=1).max()]
    cal = cal[cal >= pd.Timestamp(start)]

    crypto = [t for t in tradable if U.asset_class(t) == "crypto"]

    c, o, h, l, v = (df.reindex(columns=tradable).copy() for df in (close, open_, high, low, vol))
    div = dividends.reindex(columns=tradable).fillna(0.0)

    # ---- crypto: convert USD -> BRL with the same-day USDBRL close -----------
    if crypto:
        fx = close[U.USDBRL].ffill()
        notional_brl = v[crypto].mul(fx, axis=0)          # Yahoo crypto volume is USD notional
        for df in (c, o, h, l):
            df[crypto] = df[crypto].mul(fx, axis=0)
        v[crypto] = notional_brl.div(c[crypto].where(c[crypto] > 0))

    c, o, h, l, v, div = (df.reindex(cal) for df in (c, o, h, l, v, div))
    for df in (c, o, h, l):
        df[df <= 0] = np.nan
    raw_c = c.copy()
    traded_value = raw_c * v
    traded = (v > 0) & raw_c.notna()

    # ---- fix Yahoo defects ---------------------------------------------------
    c, scale, log_px = clean_close(c, no_stitch=frozenset(crypto))
    bad = c.isna()
    o, h, l = (df.mul(scale).where(~bad) for df in (o, h, l))
    o = o.where(o.notna(), c)
    # reject open/high/low prints that are themselves bad ticks
    for df in (o, h, l):
        off = (df / c - 1.0).abs() > 0.5
        df[off] = np.nan
    o = o.where(o.notna(), c)
    h = np.maximum(np.maximum(h.fillna(c), o), c).where(~bad)
    l = np.minimum(np.minimum(l.fillna(c), o), c).where(~bad)
    traded = traded & ~bad

    # ---- total-return adjustment ---------------------------------------------
    tr, log_div = total_return_index(c, div, v, scale)
    factor = tr / c
    o, h, l = o * factor, h * factor, l * factor

    keep = [t for t in tradable if c[t].notna().sum() >= min_history]
    macro_cols = [t for t in U.macro_tickers() if t in close.columns]
    macro = close[macro_cols].ffill().reindex(cal).ffill()
    fund = market.current().fund
    if fund and fund in close.columns:
        # the market's index ETF as an investable yardstick: dividends reinvested, fund fees included
        fc = close[[fund]].reindex(cal)
        fund_tr, _ = total_return_index(fc, dividends.reindex(columns=[fund]).reindex(cal).fillna(0.0),
                                        vol.reindex(columns=[fund]).reindex(cal), pd.DataFrame(1.0, index=cal, columns=[fund]))
        macro[fund] = fund_tr[fund].ffill()
    cdi_daily, cdi_annual = cdi_daily_from_monthly(cdi_monthly_pct, cal)
    floor = market.current().cash_rate_floor
    if floor is not None:
        # what idle cash earns; ``cdi_annual`` keeps the market rate for the regime
        cdi_daily = cdi_daily.clip(lower=(1.0 + floor) ** (1.0 / TRADING_DAYS) - 1.0)
    log = pd.concat([log_px, log_div], ignore_index=True)
    log = log[log["ticker"].isin(keep)].sort_values(["date", "ticker"]).reset_index(drop=True)

    return Panel(open=o[keep], high=h[keep], low=l[keep], close=tr[keep], raw_close=raw_c[keep],
                 volume=v[keep], traded_value=traded_value[keep], traded=traded[keep],
                 macro=macro, cdi_daily=cdi_daily, cdi_annual=cdi_annual, cleaning_log=log, price=c[keep])


def load_panel(start: str = "2004-01-01", min_history: int = 300) -> Panel:
    """Build the cleaned, aligned panel from the on-disk cache."""
    raw = {f: _load_raw(f) for f in ("Close", "Open", "High", "Low", "Volume", "Dividends")}
    cdi_m = pd.read_parquet(cache_dir() / "cdi_monthly.parquet")["cdi_annual_pct"]
    return build_panel(raw, cdi_m, start=start, min_history=min_history)


def coverage_report(panel: Panel) -> pd.DataFrame:
    rows = []
    for t in panel.tickers:
        s = panel.raw_close[t].dropna()
        tv = panel.traded_value[t].dropna()
        rows.append({
            "ticker": t,
            "class": U.asset_class(t),
            "sector": U.sector(t),
            "first": s.index.min().date() if len(s) else None,
            "last": s.index.max().date() if len(s) else None,
            "n_days": len(s),
            "median_traded_value_1y_mBRL": float(tv.tail(252).median() / 1e6) if len(tv) else np.nan,
        })
    return pd.DataFrame(rows).set_index("ticker")


if __name__ == "__main__":
    import argparse

    from . import market as _market

    _ap = argparse.ArgumentParser(description="Download prices and the cash rate into active_rr/cache/ and print the coverage.")
    _ap.add_argument("--start", default=START_DATE, help="first day to download")
    _ap.add_argument("--market", default="br", choices=sorted(_market.MARKETS), help="br = B3, se = Nasdaq Stockholm; no, dk, fi = research-only markets")
    _args = _ap.parse_args()
    _market.use(_args.market)
    refresh_cache(start=_args.start)
    p = load_panel()
    rep = coverage_report(p)
    print(rep.groupby("class").agg(n=("n_days", "size"), first=("first", "min"),
                                   median_days=("n_days", "median")))
    missing = sorted(set(U.tradable_tickers()) - set(p.tickers))
    print(f"[data] tradable requested={len(U.tradable_tickers())} usable={len(p.tickers)} missing={missing}")
