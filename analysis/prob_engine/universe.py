"""Load + prepare every asset and build the per-class analog pools."""

from __future__ import annotations

import numpy as np

from analysis.prob_engine.data import MARKET_TICKER, default_universe, load_prices
from analysis.prob_engine.engine import (
    MIN_HISTORY,
    Asset,
    Pool,
    build_pool,
    feature_scale,
    prepare_asset,
    usable_rows,
)
from analysis.prob_engine.features import clean_ohlcv

CRYPTO_MARKET = "BTC-USD"


def load_universe(tickers: list[str] | None = None, include_index: bool = True):
    tickers = list(tickers or default_universe())
    extra = [MARKET_TICKER] if MARKET_TICKER not in tickers else []
    if CRYPTO_MARKET not in tickers:
        extra.append(CRYPTO_MARKET)
    raw = load_prices(tickers + extra)
    market = {}
    if MARKET_TICKER in raw:
        market["b3"] = clean_ohlcv(raw[MARKET_TICKER], MARKET_TICKER)[0]["Close"]
    if CRYPTO_MARKET in raw:
        market["crypto"] = clean_ohlcv(raw[CRYPTO_MARKET], CRYPTO_MARKET)[0]["Close"]

    names = tickers + ([MARKET_TICKER] if include_index else [])
    assets: dict[str, Asset] = {}
    skipped: dict[str, str] = {}
    for t in names:
        if t not in raw:
            skipped[t] = "sem dados no Yahoo Finance (provavelmente deslistado/renomeado)"
            continue
        a = prepare_asset(t, raw[t], market)
        if a is None or len(usable_rows(a)) < MIN_HISTORY:
            n = 0 if a is None else len(usable_rows(a))
            skipped[t] = f"histórico insuficiente ({n} pregões úteis; mínimo {MIN_HISTORY})"
            continue
        assets[t] = a
    scale = feature_scale(list(assets.values()))
    pools: dict[str, Pool] = {}
    for cls in sorted({a.cls for a in assets.values()}):
        members = [a for a in assets.values() if a.cls == cls]
        pools[cls] = build_pool(cls, members, scale)
    return assets, pools, scale, skipped, market


def load_universe_se(include_index: bool = True):
    """The same for Nasdaq Stockholm: the Swedish list of sweden.py, every
    stock as class "equity", the OMXS30 as market series (and as an asset)."""
    from analysis.prob_engine.sweden import SE_CACHE, SE_INDEX, SE_TICKERS

    raw = load_prices(list(SE_TICKERS) + [SE_INDEX], SE_CACHE)
    if SE_INDEX not in raw:
        raise RuntimeError("sem dados do índice OMXS30 (^OMX)")
    market = {"b3": clean_ohlcv(raw[SE_INDEX], SE_INDEX)[0]["Close"]}  # the engine's market slot
    names = list(SE_TICKERS) + ([SE_INDEX] if include_index else [])
    assets: dict[str, Asset] = {}
    skipped: dict[str, str] = {}
    for t in names:
        if t not in raw:
            skipped[t] = "sem dados no Yahoo Finance (provavelmente deslistado/renomeado)"
            continue
        a = prepare_asset(t, raw[t], market)
        if a is None or len(usable_rows(a)) < MIN_HISTORY:
            n = 0 if a is None else len(usable_rows(a))
            skipped[t] = f"histórico insuficiente ({n} pregões úteis; mínimo {MIN_HISTORY})"
            continue
        a.cls = "equity"
        assets[t] = a
    scale = feature_scale(list(assets.values()))
    pools = {"equity": build_pool("equity", list(assets.values()), scale)}
    return assets, pools, scale, skipped, market
