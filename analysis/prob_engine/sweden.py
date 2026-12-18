"""A second market for the momentum and stop tests: Nasdaq Stockholm.

A rule that only worked on the B3 sample could be luck in that sample. The
same code is run on Swedish stocks, with the OMX Stockholm 30 index as the
calendar and the market series. The list is the large and mid caps listed
today with price history on Yahoo Finance, one share class per company. Like
the B3 test, it has survivorship bias: companies delisted before today
(acquired or bankrupt) are not in it, which flatters every portfolio
similarly, but the comparison between thirds of the same list still holds.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from analysis.prob_engine.data import REPO_ROOT, load_prices
from analysis.prob_engine.engine import prepare_asset
from analysis.prob_engine.features import clean_ohlcv

SE_INDEX = "^OMX"
SE_CACHE = REPO_ROOT / "output" / "prob_engine_cache_se"
SE_TICKERS = (
    "AAK.ST", "ABB.ST", "ADDT-B.ST", "AFRY.ST", "ALFA.ST", "ALIV-SDB.ST", "ARJO-B.ST", "ASSA-B.ST",
    "ATCO-A.ST", "ATRLJ-B.ST", "AXFO.ST", "AZA.ST", "AZN.ST", "BALD-B.ST", "BEIA-B.ST", "BEIJ-B.ST",
    "BETS-B.ST", "BILL.ST", "BIOA-B.ST", "BOL.ST", "BRAV.ST", "BUFAB.ST", "BURE.ST", "CAMX.ST",
    "CAST.ST", "CATE.ST", "CLA-B.ST", "CLAS-B.ST", "COOR.ST", "DIOS.ST", "DOM.ST", "DUNI.ST",
    "EKTA-B.ST", "ELUX-B.ST", "EPI-A.ST", "ERIC-B.ST", "ESSITY-B.ST", "EVO.ST", "FABG.ST", "FING-B.ST",
    "GETI-B.ST", "GRNG.ST", "HEBA-B.ST", "HEXA-B.ST", "HM-B.ST", "HMS.ST", "HOLM-B.ST", "HPOL-B.ST",
    "HUFV-A.ST", "HUM.ST", "HUSQ-B.ST", "INDT.ST", "INDU-C.ST", "INTRUM.ST", "INVE-B.ST", "INWI.ST",
    "JM.ST", "KINV-B.ST", "KNOW.ST", "LAGR-B.ST", "LATO-B.ST", "LIFCO-B.ST", "LOOMIS.ST", "LUMI.ST",
    "LUND-B.ST", "MEKO.ST", "MTRS.ST", "MYCR.ST", "NCC-B.ST", "NDA-SE.ST", "NETI-B.ST", "NIBE-B.ST",
    "NOBI.ST", "NOLA-B.ST", "NYF.ST", "ORES.ST", "PEAB-B.ST", "PLAZ-B.ST", "RATO-B.ST", "RESURS.ST",
    "SAAB-B.ST", "SAGA-B.ST", "SAND.ST", "SAVE.ST", "SBB-B.ST", "SCA-B.ST", "SEB-A.ST", "SECU-B.ST",
    "SHB-A.ST", "SINCH.ST", "SKA-B.ST", "SKF-B.ST", "SKIS-B.ST", "SOBI.ST", "SSAB-A.ST", "STE-R.ST",
    "SWEC-B.ST", "SWED-A.ST", "SYSR.ST", "TEL2-B.ST", "TELIA.ST", "THULE.ST", "TIGO-SDB.ST", "TREL-B.ST",
    "TROAX.ST", "VITR.ST", "VOLV-B.ST", "VPLAY-B.ST", "WALL-B.ST", "WIHL.ST", "XVIVO.ST",
)


def load_sweden(cache_dir: Path = SE_CACHE, refresh: bool = False, start: str | None = None):
    """Prepared Swedish stocks (class "equity", market = OMXS30), the index
    close and the tickers that could not be used, with the reason. `start`
    keeps prices from an earlier date than the engine's default."""
    raw = load_prices(list(SE_TICKERS) + [SE_INDEX], cache_dir, refresh=refresh)
    if SE_INDEX not in raw:
        raise RuntimeError("sem dados do índice OMXS30 (^OMX)")
    omx = clean_ohlcv(raw[SE_INDEX], SE_INDEX)[0]["Close"]
    market = {"b3": omx}  # the engine's market slot; here it holds the Swedish index
    assets, skipped = {}, {}
    for t in SE_TICKERS:
        if t not in raw:
            skipped[t] = "sem dados no Yahoo Finance"
            continue
        a = prepare_asset(t, raw[t], market, start)
        if a is None:
            skipped[t] = "histórico curto"
            continue
        a.cls = "equity"
        assets[t] = a
    return assets, omx, skipped


def equal_weight_index(assets: dict, min_names: int = 20) -> pd.Series:
    """Daily level of the equal-weight average of the stocks' log returns, on
    the days at least `min_names` of them traded. Stands in for the index
    where the OMXS30 has no history (before 2010 on Yahoo Finance)."""
    closes = pd.DataFrame({t: a.px["Close"] for t, a in assets.items()}).sort_index()
    r = np.log(closes).diff()
    keep = closes.notna().sum(axis=1) >= min_names
    mean = r[keep].mean(axis=1, skipna=True).fillna(0.0)
    return (100.0 * np.exp(mean.cumsum())).rename("equal_weight")
