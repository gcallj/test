"""Two more markets for the momentum test: the USA and Germany plus France.

Momentum (the top third by 12-1 return) beat the B3's equal-weight portfolio
by about 10% a year but did not repeat in Sweden. Running it on two more
markets says which of the two is the odd one.

Lists, fixed here and not chosen by results: the S&P 100 (2025) for the USA,
one share class per company; the DAX 40 and the CAC 40 (2025) for Europe,
all quoted in euros, Airbus counted once (Paris). Like the B3 and Swedish
lists these are companies large today, so the past winners that grew into
them are in and the losers that shrank or were delisted are out. That bias
favours buying past winners, i.e. momentum, so a pass here is weaker
evidence than a failure.

Calendars: the S&P 500 (^GSPC) for the USA; for Europe, the sessions on
which both the DAX (^GDAXI) and the CAC 40 (^FCHI) closed, so no rebalance
falls on a day one of the two exchanges was shut.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from analysis.prob_engine.data import REPO_ROOT, load_prices
from analysis.prob_engine.engine import prepare_asset
from analysis.prob_engine.features import clean_ohlcv

US_CACHE = REPO_ROOT / "output" / "prob_engine_cache_us"
EU_CACHE = REPO_ROOT / "output" / "prob_engine_cache_eu"
US_INDEX = "^GSPC"
EU_INDEXES = ("^GDAXI", "^FCHI")
US_TICKERS = (
    "AAPL", "ABBV", "ABT", "ACN", "ADBE", "AIG", "AMD", "AMGN", "AMT", "AMZN", "AVGO", "AXP", "BA", "BAC",
    "BK", "BKNG", "BLK", "BMY", "BRK-B", "C", "CAT", "CHTR", "CL", "CMCSA", "COF", "COP", "COST", "CRM",
    "CSCO", "CVS", "CVX", "DE", "DHR", "DIS", "DUK", "EMR", "F", "FDX", "GD", "GE", "GILD", "GM", "GOOGL",
    "GS", "HD", "HON", "IBM", "INTC", "INTU", "ISRG", "JNJ", "JPM", "KO", "LIN", "LLY", "LMT", "LOW", "MA",
    "MCD", "MDLZ", "MDT", "MET", "META", "MMM", "MO", "MRK", "MS", "MSFT", "NEE", "NFLX", "NKE", "NOW",
    "NVDA", "ORCL", "PEP", "PFE", "PG", "PLTR", "PM", "PYPL", "QCOM", "RTX", "SBUX", "SCHW", "SO", "SPG",
    "T", "TGT", "TMO", "TMUS", "TSLA", "TXN", "UBER", "UNH", "UNP", "UPS", "USB", "V", "VZ", "WFC", "WMT",
    "XOM",
)
EU_TICKERS = (
    # DAX 40
    "ADS.DE", "ALV.DE", "BAS.DE", "BAYN.DE", "BEI.DE", "BMW.DE", "BNR.DE", "CBK.DE", "CON.DE", "1COV.DE",
    "DTG.DE", "DBK.DE", "DB1.DE", "DHL.DE", "DTE.DE", "EOAN.DE", "FRE.DE", "FME.DE", "G1A.DE", "HNR1.DE",
    "HEI.DE", "HEN3.DE", "IFX.DE", "MBG.DE", "MRK.DE", "MTX.DE", "MUV2.DE", "P911.DE", "PAH3.DE", "QIA.DE",
    "RHM.DE", "RWE.DE", "SAP.DE", "SRT3.DE", "SIE.DE", "ENR.DE", "SHL.DE", "SY1.DE", "VOW3.DE", "VNA.DE",
    "ZAL.DE",
    # CAC 40
    "AC.PA", "AI.PA", "AIR.PA", "MT.AS", "CS.PA", "BNP.PA", "EN.PA", "BVI.PA", "CAP.PA", "CA.PA", "ACA.PA",
    "BN.PA", "DSY.PA", "EDEN.PA", "ENGI.PA", "EL.PA", "ERF.PA", "RMS.PA", "KER.PA", "LR.PA", "OR.PA",
    "MC.PA", "ML.PA", "ORA.PA", "RI.PA", "PUB.PA", "RNO.PA", "SAF.PA", "SGO.PA", "SAN.PA", "SU.PA",
    "GLE.PA", "STLAP.PA", "STMPA.PA", "TEP.PA", "HO.PA", "TTE.PA", "URW.PA", "VIE.PA", "DG.PA", "VIV.PA",
)


def _prepare(tickers, raw: dict, index: pd.Series, start: str | None):
    assets, skipped = {}, {}
    for t in tickers:
        if t not in raw:
            skipped[t] = "sem dados no Yahoo Finance"
            continue
        a = prepare_asset(t, raw[t], {"b3": index}, start)  # the engine's market slot
        if a is None:
            skipped[t] = "histórico curto"
            continue
        a.cls = "equity"
        assets[t] = a
    return assets, skipped


def load_us(cache_dir: Path = US_CACHE, refresh: bool = False, start: str | None = None):
    """Prepared US stocks, the S&P 500 close (calendar) and the skipped tickers."""
    raw = load_prices(list(US_TICKERS) + [US_INDEX], cache_dir, refresh=refresh)
    if US_INDEX not in raw:
        raise RuntimeError("sem dados do S&P 500 (^GSPC)")
    spx = clean_ohlcv(raw[US_INDEX], US_INDEX, start or "2000-01-01")[0]["Close"]
    assets, skipped = _prepare(US_TICKERS, raw, spx, start)
    return assets, spx, skipped


def europe_calendar(dax: pd.Series, cac: pd.Series) -> pd.Series:
    """Average of the two indices rebased to 100, on the sessions both closed."""
    both = pd.concat([dax, cac], axis=1, join="inner").dropna()
    both = both[(both > 0).all(axis=1)]
    return (100.0 * np.exp(np.log(both / both.iloc[0]).mean(axis=1))).rename("dax_cac")


def load_eu(cache_dir: Path = EU_CACHE, refresh: bool = False, start: str | None = None):
    """Prepared German and French stocks, the DAX/CAC calendar series and the
    skipped tickers."""
    raw = load_prices(list(EU_TICKERS) + list(EU_INDEXES), cache_dir, refresh=refresh)
    missing = [i for i in EU_INDEXES if i not in raw]
    if missing:
        raise RuntimeError(f"sem dados dos índices {missing}")
    s = start or "2000-01-01"
    idx = europe_calendar(*(clean_ohlcv(raw[i], i, s)[0]["Close"] for i in EU_INDEXES))
    assets, skipped = _prepare(EU_TICKERS, raw, idx, start)
    return assets, idx, skipped
