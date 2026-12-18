"""Cash rates for the strategy tests: what money earns out of the market.

The first search let cash earn zero. On the B3 that is far from true (the CDI
averaged about 10% a year since 2011), and it biases any alpha measured on
raw returns: under the CAPM a portfolio with beta b to the yardstick is
expected to earn (1 - b) times the cash rate on top of b times the
yardstick, so a regression on raw returns books that part as alpha. The
second search (strategy_search2.py) measures alpha on returns in excess of
cash.

Sources, all daily, public and without a key:
  B3      CDI, Banco Central do Brasil, SGS series 12 (% per business day)
  Sweden  Riksbank policy rate, SWEA series SECBREPOEFF (% a year)
  USA     13-week Treasury bill yield, Yahoo Finance ^IRX (% a year)
  Europe  ECB deposit facility rate, ECB data portal FM.D.U2.EUR.4F.KR.DFR.LEV
          (% a year). Before 2008 the overnight rate ran about one point
          above it, so cash is understated there. Also Finland's cash.
  Norway, Denmark, Mexico, Chile (the third batch's confirmation pools):
          3-month interbank rate, OECD Main Economic Indicators via FRED
          (IR3TIB01NOM156N, ...DKM..., ...MXM..., ...CLM...), monthly
          averages (% a year), each used from the first day of its month.
Annual rates accrue per calendar day, actual/360. The CDI accrues per
business day, as published.
"""

from __future__ import annotations

import io
import json
import time
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

from analysis.prob_engine.data import REPO_ROOT, load_prices

RATES_CACHE = REPO_ROOT / "output" / "prob_engine_rates"
FROM = "2000-01-01"
SOURCES = {
    "cdi": "CDI (Banco Central do Brasil, SGS 12)",
    "riksbank": "Taxa básica do Riksbank (SWEA SECBREPOEFF)",
    "tbill": "Letra do Tesouro americano de 13 semanas (Yahoo ^IRX)",
    "ecb": "Taxa de depósito do BCE (FM.D.U2.EUR.4F.KR.DFR.LEV)",
    "norway": "Juro interbancário de 3 meses da Noruega (OCDE via FRED, IR3TIB01NOM156N)",
    "denmark": "Juro interbancário de 3 meses da Dinamarca (OCDE via FRED, IR3TIB01DKM156N)",
    "mexico": "Juro interbancário de 3 meses do México (OCDE via FRED, IR3TIB01MXM156N)",
    "chile": "Juro interbancário de 3 meses do Chile (OCDE via FRED, IR3TIB01CLM156N)",
}
FRED = {"norway": "IR3TIB01NOM156N", "denmark": "IR3TIB01DKM156N", "mexico": "IR3TIB01MXM156N",
        "chile": "IR3TIB01CLM156N"}
PER_DAY = {"cdi"}  # % per business day; the others are % a year


def _get(url: str, retries: int = 3, agent: str = "prob-engine-research") -> bytes:
    last: Exception | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": agent, "Accept": "*/*"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except Exception as exc:  # network hiccups
            last = exc
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"download failed: {url}: {last}")


def _fetch_cdi(end: pd.Timestamp) -> pd.Series:
    """SGS serves at most ten years of a daily series per request."""
    parts = []
    lo = pd.Timestamp(FROM)
    while lo <= end:
        hi = min(lo + pd.DateOffset(years=10) - pd.Timedelta(days=1), end)
        url = ("https://api.bcb.gov.br/dados/serie/bcdata.sgs.12/dados?formato=json"
               f"&dataInicial={lo:%d/%m/%Y}&dataFinal={hi:%d/%m/%Y}")
        rows = json.loads(_get(url))
        parts.append(pd.Series({pd.Timestamp(pd.to_datetime(r["data"], dayfirst=True)): float(r["valor"]) for r in rows}))
        lo = hi + pd.Timedelta(days=1)
    return pd.concat(parts)


def _fetch_riksbank(end: pd.Timestamp) -> pd.Series:
    url = f"https://api.riksbank.se/swea/v1/Observations/SECBREPOEFF/{FROM}/{end:%Y-%m-%d}"
    rows = json.loads(_get(url))
    return pd.Series({pd.Timestamp(r["date"]): float(r["value"]) for r in rows})


def _fetch_ecb(end: pd.Timestamp) -> pd.Series:
    url = ("https://data-api.ecb.europa.eu/service/data/FM/D.U2.EUR.4F.KR.DFR.LEV"
           f"?format=csvdata&detail=dataonly&startPeriod={FROM}&endPeriod={end:%Y-%m-%d}")
    df = pd.read_csv(io.BytesIO(_get(url)), usecols=["TIME_PERIOD", "OBS_VALUE"])
    return pd.Series(df.OBS_VALUE.astype(float).to_numpy(), index=pd.to_datetime(df.TIME_PERIOD))


def _fetch_fred(series: str, end: pd.Timestamp) -> pd.Series:
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}"
    # FRED stalls requests from clients it does not recognise; it answers a plain curl
    df = pd.read_csv(io.BytesIO(_get(url, agent="curl/8.7.1")))
    df.columns = ["date", "value"]
    s = pd.Series(pd.to_numeric(df.value, errors="coerce").to_numpy(), index=pd.to_datetime(df.date))
    return s[(s.index >= FROM) & (s.index <= end)]


def _fetch_tbill(end: pd.Timestamp, refresh: bool) -> pd.Series:
    raw = load_prices(["^IRX"], RATES_CACHE, refresh=refresh)
    if "^IRX" not in raw:
        raise RuntimeError("sem dados de ^IRX no Yahoo Finance")
    s = raw["^IRX"]["Close"].astype(float)
    return s[(s.index >= FROM) & (s.index <= end)]


def load_rate(name: str, refresh: bool = False, cache_dir: Path = RATES_CACHE) -> pd.Series:
    """Daily rate as published (see SOURCES), cached as CSV."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_dir / f"{name}.csv"
    if path.exists() and not refresh:
        df = pd.read_csv(path, index_col="date", parse_dates=True)
        return df["rate"].sort_index()
    end = pd.Timestamp.today().normalize()
    if name == "cdi":
        s = _fetch_cdi(end)
    elif name == "riksbank":
        s = _fetch_riksbank(end)
    elif name == "ecb":
        s = _fetch_ecb(end)
    elif name == "tbill":
        s = _fetch_tbill(end, refresh)
    elif name in FRED:
        s = _fetch_fred(FRED[name], end)
    else:
        raise KeyError(name)
    s = s[~s.index.duplicated(keep="last")].sort_index().dropna()
    s.rename("rate").rename_axis("date").to_frame().to_csv(path)
    return s


def cash_index(rate: pd.Series, per_day: bool) -> pd.Series:
    """Value of 1 kept in cash, by date: C(d) holds the interest of every
    night before d, so C(exit) / C(entry) - 1 is what cash earned between
    two closes. Per-day rates accrue on the dates given; annual rates on
    every calendar day at rate/360, the last published rate carried over
    weekends and holidays."""
    rate = rate.sort_index()
    if per_day:
        f = 1.0 + rate / 100.0
    else:
        days = pd.date_range(rate.index[0], rate.index[-1] + pd.Timedelta(days=7), freq="D")
        f = 1.0 + rate.reindex(days).ffill() / 100.0 / 360.0
    c = f.cumprod().shift(1).fillna(1.0)
    return c.rename("cash")


def load_cash(name: str, refresh: bool = False, extend_to: pd.Timestamp | None = None) -> pd.Series:
    """Value of 1 kept in cash. `extend_to` carries the last published rate
    up to that date (monthly series are published weeks late)."""
    rate = load_rate(name, refresh)
    if extend_to is not None and rate.index[-1] < extend_to:
        rate = pd.concat([rate, pd.Series([rate.iloc[-1]], index=[pd.Timestamp(extend_to)])])
    return cash_index(rate, name in PER_DAY)


def period_cash(cash: pd.Series, calendar: pd.DatetimeIndex, dates: pd.DatetimeIndex, hold: int) -> np.ndarray:
    """Cash return over each holding period of the yardstick: from the close
    after the signal to `hold` sessions later, on the market's calendar."""
    j = calendar.get_indexer(dates)
    if (j < 0).any() or (j + 1 + hold >= len(calendar)).any():
        raise ValueError("signal date outside the calendar or too close to its end")
    entry, exit_ = calendar[j + 1], calendar[j + 1 + hold]
    if entry.min() < cash.index[0] or exit_.max() > cash.index[-1]:
        raise ValueError("cash series does not cover the test")
    level = cash.reindex(cash.index.union(calendar)).ffill()
    return level.reindex(exit_).to_numpy() / level.reindex(entry).to_numpy() - 1.0
