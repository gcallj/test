"""Universe for the active return/risk strategy.

The ticker lists are NOT duplicated here: they are read straight from
``stock_etl.py`` (the repo's single source of truth for what the database
contains) by parsing its source with ``ast``. Importing ``stock_etl`` is
avoided on purpose because it runs the whole ETL.

Asset classes
-------------
equity   B3 common/preferred shares and units
fii      B3 real-estate funds (taxed at 20%, no exemption)
etf      B3-listed ETFs/BDRs of foreign assets (IVVB11, XPBR31)
crypto   Yahoo ``*-USD`` pairs, converted to BRL with ``BRL=X``
macro    indices / FX / commodities: never traded, only used as context

Other markets (see ``market.py``): with ``market.use("se")`` the tradable list
is Nasdaq Stockholm (``market.SE_STOCKS``, all ``equity``), and ``IBOV`` /
``USDBRL`` point to that market's index and USD exchange rate.
"""

from __future__ import annotations

import ast
from functools import lru_cache
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
ETL_SOURCE = REPO_ROOT / "stock_etl.py"

_LIST_NAMES = (
    "ibovespa_tickers",
    "fii_tickers",
    "global_indices",
    "currency_commodity_tickers",
)

# B3-listed wrappers of foreign assets that sit inside ``ibovespa_tickers``.
ETF_TICKERS = frozenset({"IVVB11.SA", "XPBR31.SA"})

# Tickers that were renamed/merged on B3. Yahoo keeps only the new code, so the
# old code in the ETL list returns nothing. Kept for documentation and so the
# coverage audit can explain every gap instead of failing silently.
RENAMED = {
    "TRPL4.SA": "ISAE4.SA",   # ISA CTEEP -> ISA Energia
    "CCRO3.SA": "MOTV3.SA",   # CCR -> Motiva
    "EMBR3.SA": "EMBJ3.SA",   # Embraer ticker change
    "CPLE6.SA": "CPLE3.SA",   # Copel share-class unification
    "BCFF11.SA": "BTHF11.SA", # FoF merged into BTG Pactual hedge FII
}

# Index and USD exchange rate of the active market (``market.use`` rewrites them).
IBOV = "^BVSP"
USDBRL = "BRL=X"
VIX = "^VIX"


def _market():
    from . import market
    return market.current()


@lru_cache(maxsize=1)
def _etl_lists() -> dict[str, list[str]]:
    tree = ast.parse(ETL_SOURCE.read_text(encoding="utf-8"))
    found: dict[str, list[str]] = {}
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign) or len(node.targets) != 1:
            continue
        target = node.targets[0]
        if isinstance(target, ast.Name) and target.id in _LIST_NAMES:
            found[target.id] = [str(t) for t in ast.literal_eval(node.value)]
    missing = [n for n in _LIST_NAMES if n not in found]
    if missing:
        raise RuntimeError(f"could not find ticker lists in stock_etl.py: {missing}")
    return found


def _dedupe(seq):
    seen = set()
    return [x for x in seq if not (x in seen or seen.add(x))]


def macro_tickers() -> list[str]:
    """Context series (never traded): indices, rates, FX, commodities, macro ETFs."""
    m = _market()
    if m.key != "br":
        return [m.index, m.fx, VIX, "^GSPC"] + ([m.fund] if m.fund else [])
    lists = _etl_lists()
    macro = list(lists["global_indices"])
    macro += [t for t in lists["currency_commodity_tickers"] if not t.endswith("-USD")]
    return _dedupe(macro)


def crypto_tickers() -> list[str]:
    return _dedupe(t for t in _etl_lists()["currency_commodity_tickers"] if t.endswith("-USD"))


def tradable_tickers() -> list[str]:
    """Everything the strategy may buy: B3 equities, FIIs, ETFs and crypto (Brazil), or the market's shares."""
    m = _market()
    if m.key != "br":
        from .market import SE_STOCKS
        return list(SE_STOCKS)
    lists = _etl_lists()
    b3 = list(lists["ibovespa_tickers"]) + list(lists["fii_tickers"])
    # Add the successor code of renamed tickers so history is not lost.
    b3 += [new for old, new in RENAMED.items() if old in b3]
    return _dedupe(b3 + crypto_tickers())


def all_tickers() -> list[str]:
    return _dedupe(tradable_tickers() + macro_tickers())


def asset_class(ticker: str) -> str:
    t = ticker.strip().upper()
    lists = _etl_lists()
    if t.endswith("-USD"):
        return "crypto"
    if t.endswith(".ST"):
        return "equity"
    if t in ETF_TICKERS:
        return "etf"
    if t in lists["fii_tickers"] or t in ("BTHF11.SA",):
        return "fii"
    if t.endswith(".SA"):
        return "equity"
    return "macro"


def sector(ticker: str) -> str:
    """Sector from the repo's ``ticker_metadata`` map (falls back to asset class)."""
    cls = asset_class(ticker)
    if cls != "equity":
        return cls
    if ticker.strip().upper().endswith(".ST"):
        from .market import SE_STOCKS
        return SE_STOCKS.get(ticker.strip().upper(), "other_equity")
    try:
        from ticker_metadata import SECTOR_MAP  # repo-level module
    except Exception:  # pragma: no cover - defensive
        return "other_equity"
    return SECTOR_MAP.get(ticker.strip().upper(), "other_equity")
