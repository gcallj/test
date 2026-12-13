"""Active return/risk strategy for the B3 signal pipeline.

Cash (CDI) is the default position. Capital is committed to stocks only when
the regime is favourable and a stock offers a high expected return relative
to its risk; see ``README.md`` in this package for the rules, the research
record and the honest out-of-sample results.

Modules: ``universe`` (tickers, read from ``stock_etl.py``), ``data``
(download, cleaning, cache), ``factors``, ``strategy`` (signals),
``backtest`` (event-driven simulator), ``report`` (evidence by period),
``signals`` (orders for the next session) and ``simulator`` (interactive page).
"""

__all__ = ["universe", "data", "factors", "strategy", "backtest", "report", "signals", "simulator", "dashboard"]
