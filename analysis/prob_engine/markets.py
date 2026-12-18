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


# --- Confirmation pools for the third batch (strategy_search3.py) -----------------------------------
#
# A rule found in Sweden is confirmed on Norway, Denmark and Finland pooled; a rule found on the B3, on
# Mexico and Chile pooled. None of these five markets was used by the probability engine before. The
# Nordic lists come from active_rr/market.py (branch claude/charming-euler-s990es, December 2026), where
# they were written from memory for a cross-market check of two rotation rules; the Mexican and Chilean
# lists were written from memory for this batch (large and mid caps listed today, one class per
# company, no real-estate trusts). Same survivorship bias as every other list here.
#
# The countries of a pool trade in different currencies and pay different interest rates. Every price
# is divided by the value of local cash (rates.py), so returns are returns above local cash, the view
# of an investor who hedges the currency, and the pool's own cash earns zero.

NORDIC_CACHE = REPO_ROOT / "output" / "prob_engine_cache_nordic"
LATAM_CACHE = REPO_ROOT / "output" / "prob_engine_cache_latam"
NO_TICKERS = (
    "EQNR.OL", "AKRBP.OL", "SUBC.OL", "TGS.OL", "AKSO.OL", "DNO.OL", "BWO.OL", "VAR.OL", "DNB.OL", "GJF.OL",
    "STB.OL", "MING.OL", "NONG.OL", "PROT.OL", "ABG.OL", "SB1NO.OL", "TEL.OL", "NHY.OL", "YAR.OL", "ELK.OL",
    "BRG.OL", "NSKOG.OL", "MOWI.OL", "SALM.OL", "LSG.OL", "BAKKA.OL", "AUSS.OL", "GSF.OL", "ORK.OL",
    "KOG.OL", "TOM.OL", "VEI.OL", "AFG.OL", "NEL.OL", "HEX.OL", "MULTI.OL", "WWI.OL", "FRO.OL", "GOGL.OL",
    "BWLPG.OL", "HAFNI.OL", "MPCC.OL", "WAWI.OL", "ODF.OL", "SNI.OL", "SCHA.OL", "KID.OL", "EPR.OL",
    "XXL.OL", "SATS.OL", "NAS.OL", "NOD.OL", "ATEA.OL", "CRAYN.OL", "BOUV.OL", "KIT.OL", "AUTO.OL",
    "RECSI.OL", "ENTRA.OL", "OLT.OL", "AKER.OL", "BONHR.OL", "SCATC.OL",
)
DK_TICKERS = (
    "NOVO-B.CO", "COLO-B.CO", "GMAB.CO", "DEMANT.CO", "AMBU-B.CO", "BAVA.CO", "ALK-B.CO", "ZEAL.CO", "GN.CO",
    "MAERSK-B.CO", "DSV.CO", "VWS.CO", "FLS.CO", "ISS.CO", "NKT.CO", "DFDS.CO", "SCHO.CO", "SOLAR-B.CO",
    "PAAL-B.CO", "NTG.CO", "DNORD.CO", "PER.CO", "CARL-B.CO", "RBREW.CO", "STG.CO", "DANSKE.CO", "JYSK.CO",
    "SYDB.CO", "TRYG.CO", "RILBA.CO", "ALMB.CO", "PNDORA.CO", "MATAS.CO", "BO.CO", "ORSTED.CO", "NSIS-B.CO",
    "ROCK-B.CO", "HH.CO", "NETC.CO",
)
FI_TICKERS = (
    "NOKIA.HE", "TIETO.HE", "QTCOM.HE", "VAIAS.HE", "DIGIA.HE", "ENENTO.HE", "GOFORE.HE", "SAMPO.HE",
    "AKTIA.HE", "CAPMAN.HE", "EQV1V.HE", "KNEBV.HE", "WRT1V.HE", "VALMT.HE", "KCR.HE", "METSO.HE", "YIT.HE",
    "PON1V.HE", "ASPO.HE", "UPM.HE", "STERV.HE", "HUH1V.HE", "OUT1V.HE", "KEMIRA.HE", "METSB.HE",
    "FORTUM.HE", "NESTE.HE", "ELISA.HE", "KESKOB.HE", "OLVAS.HE", "RAIVV.HE", "ORNBV.HE", "TTALO.HE",
    "REG1V.HE", "OKDBV.HE", "TYRES.HE", "FSKRS.HE", "ALMA.HE", "SANOMA.HE", "TOKMAN.HE", "HARVIA.HE",
    "MEKKO.HE", "STOCKA.HE", "PUUILO.HE", "CTY1S.HE", "KOJAMO.HE",
)
MX_TICKERS = (
    "AMXB.MX", "WALMEX.MX", "FEMSAUBD.MX", "GFNORTEO.MX", "GMEXICOB.MX", "CEMEXCPO.MX", "BIMBOA.MX",
    "GRUMAB.MX", "KOFUBL.MX", "AC.MX", "ALFAA.MX", "ALSEA.MX", "ASURB.MX", "GAPB.MX", "OMAB.MX", "KIMBERA.MX",
    "LIVEPOLC-1.MX", "ORBIA.MX", "PE&OLES.MX", "GCARSOA1.MX", "GFINBURO.MX", "BOLSAA.MX", "LABB.MX",
    "MEGACPO.MX", "PINFRA.MX", "Q.MX", "RA.MX", "TLEVISACPO.MX", "VESTA.MX", "GENTERA.MX", "CHDRAUIB.MX",
    "ELEKTRA.MX", "GCC.MX", "CUERVO.MX", "BBAJIOO.MX", "VOLARA.MX", "ICHB.MX", "SIMECB.MX", "LACOMERUBC.MX",
    "SORIANAB.MX", "HERDEZ.MX", "GSANBORB-1.MX", "ARA.MX", "ALPEKA.MX", "FRAGUAB.MX", "KUOB.MX", "LALAB.MX",
    "TRAXIONA.MX", "AGUA.MX", "AXTELCPO.MX", "GISSAA.MX", "VITROA.MX", "CMOCTEZ.MX", "GPH1.MX", "TMMA.MX",
    "AUTLANB.MX", "GMXT.MX", "NEMAKA.MX",
)
CL_TICKERS = (
    "SQM-B.SN", "FALABELLA.SN", "CENCOSUD.SN", "BSANTANDER.SN", "CHILE.SN", "BCI.SN", "ENELAM.SN",
    "ENELCHILE.SN", "COPEC.SN", "CMPC.SN", "LTM.SN", "CCU.SN", "ANDINA-B.SN", "PARAUCO.SN", "AGUAS-A.SN",
    "COLBUN.SN", "ENTEL.SN", "VAPORES.SN", "CAP.SN", "IAM.SN", "MALLPLAZA.SN", "RIPLEY.SN", "SMU.SN",
    "SONDA.SN", "ECL.SN", "CONCHATORO.SN", "QUINENCO.SN", "ITAUCL.SN", "SECURITY.SN", "HITES.SN",
    "SALFACORP.SN", "BESALCO.SN", "SOCOVESA.SN", "FORUS.SN", "ZOFRI.SN", "CAMANCHACA.SN", "EMBONOR-B.SN",
    "AESANDES.SN", "SK.SN", "ILC.SN", "PAZ.SN", "MASISA.SN", "CRISTALES.SN", "INVERCAP.SN", "CINTAC.SN",
    "BLUMAR.SN", "WATTS.SN",
)
POOLS = {  # pool: (price cache, {country: (tickers, cash rate in rates.py)})
    "Nórdicos": (NORDIC_CACHE, {"Noruega": (NO_TICKERS, "norway"), "Dinamarca": (DK_TICKERS, "denmark"),
                                "Finlândia": (FI_TICKERS, "ecb")}),
    "América Latina": (LATAM_CACHE, {"México": (MX_TICKERS, "mexico"), "Chile": (CL_TICKERS, "chile")}),
}
POOL_MIN_COUNTRY = 3   # a country's exchange counts as open on a day when at least this many of its stocks printed
POOL_MIN_NAMES = 20    # the pooled index starts once this many stocks print on the same day


def pool_tickers(name: str) -> list[str]:
    return [t for tickers, _ in POOLS[name][1].values() for t in tickers]


def country_of(name: str) -> dict[str, str]:
    return {t: c for c, (tickers, _) in POOLS[name][1].items() for t in tickers}


def _excess(raw: pd.DataFrame, cash: pd.Series) -> pd.DataFrame:
    """OHLC divided by the value of local cash on the same day (volume unchanged)."""
    c = cash.reindex(cash.index.union(raw.index)).ffill().reindex(raw.index)
    out = raw.copy()
    for col in ("Open", "High", "Low", "Close"):
        out[col] = raw[col] / c.to_numpy()
    return out.dropna(subset=["Close"])


def load_pool(name: str, refresh: bool = False, start: str | None = None):
    """Prepared stocks of a pool in excess-of-local-cash prices, the pooled
    equal-weight index on the sessions every country's exchange traded (the
    calendar and market series), and the skipped tickers."""
    from analysis.prob_engine import rates

    cache, countries = POOLS[name]
    raw, days, skipped = {}, [], {}
    for country, (tickers, rate) in countries.items():
        got = load_prices(list(tickers), cache, refresh=refresh)
        cash = rates.load_cash(rate, refresh, extend_to=pd.Timestamp.today().normalize())
        printed = []
        for t in tickers:
            if t not in got:
                skipped[t] = "sem dados no Yahoo Finance"
                continue
            raw[t] = _excess(got[t], cash)
            printed.append(raw[t].index)
        counts = pd.Series(np.concatenate([np.asarray(i) for i in printed])).value_counts()
        days.append(pd.DatetimeIndex(counts.index[counts >= POOL_MIN_COUNTRY]).sort_values())
    calendar = days[0]
    for d in days[1:]:
        calendar = calendar.intersection(d)
    closes = pd.DataFrame({t: df["Close"] for t, df in raw.items()}).reindex(calendar)
    r = np.log(closes).diff()
    keep = closes.notna().sum(axis=1) >= POOL_MIN_NAMES
    index = (100.0 * np.exp(r[keep].mean(axis=1, skipna=True).fillna(0.0).cumsum())).rename(name)
    if start:
        index = index[index.index >= start]
    assets = {}
    for t, df in raw.items():
        a = prepare_asset(t, df, {"b3": index}, start)
        if a is None:
            skipped[t] = "histórico curto"
            continue
        a.cls = "equity"
        assets[t] = a
    return assets, index, skipped
