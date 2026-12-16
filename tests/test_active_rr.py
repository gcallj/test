"""Tests for the active return/risk package (synthetic data: no network, no cache needed).

Plain functions with asserts, so both runners work from the repository root:

    python -m unittest discover -s tests -p 'test_active_rr.py' -v      # what the CI workflow does
    python -m pytest tests/test_active_rr.py -q
"""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from active_rr import backtest as B          # noqa: E402
from active_rr import data as D              # noqa: E402
from active_rr import factors as F           # noqa: E402
from active_rr import market as M            # noqa: E402
from active_rr import report as R            # noqa: E402
from active_rr import research_se as RS      # noqa: E402
from active_rr import research_v2 as V       # noqa: E402
from active_rr import rotation as RT         # noqa: E402
from active_rr import simulator as SIM       # noqa: E402
from active_rr import strategy as S          # noqa: E402
from active_rr import universe as U          # noqa: E402


class approx:
    """``value == approx(expected)`` within a tolerance: the usual defaults, with no test framework needed."""

    __array_ufunc__ = None                    # numpy scalars defer to __eq__ below
    __hash__ = None

    def __init__(self, expected: float, rel: float = 1e-6, abs: float = 1e-12):
        self.expected, self.tolerance = float(expected), max(rel * np.abs(float(expected)), abs)

    def __eq__(self, other) -> bool:
        return bool(np.abs(float(other) - self.expected) <= self.tolerance)

    def __repr__(self) -> str:
        return f"approx({self.expected!r} ± {self.tolerance:.3g})"

FREE = B.Costs(brokerage=0.0, fee_rate=0.0, slippage=0.0, tax=dict(B.NO_TAX), cash_tax=0.0)
TICKERS = ["AAAA3.SA", "BBBB3.SA", "CCCC3.SA", "DDDD3.SA"]


def make_panel(close: pd.DataFrame, open_: pd.DataFrame | None = None, low: pd.DataFrame | None = None,
               high: pd.DataFrame | None = None, cdi_annual: float | pd.Series = 0.0, ibov: pd.Series | None = None,
               shares_traded: float = 1e6) -> D.Panel:
    idx = close.index
    open_ = close.copy() if open_ is None else open_
    low = np.minimum(open_, close) if low is None else low
    high = np.maximum(open_, close) if high is None else high
    volume = pd.DataFrame(shares_traded, index=idx, columns=close.columns).where(close.notna())
    annual = cdi_annual if isinstance(cdi_annual, pd.Series) else pd.Series(cdi_annual, index=idx)
    daily = (1.0 + annual) ** (1.0 / D.TRADING_DAYS) - 1.0
    ibov = pd.Series(100_000.0, index=idx) if ibov is None else ibov
    macro = pd.DataFrame({U.IBOV: ibov, U.USDBRL: 5.0, U.VIX: 20.0, "^GSPC": 4000.0}, index=idx)
    return D.Panel(open=open_, high=high, low=low, close=close, raw_close=close.copy(), volume=volume,
                   traded_value=close * volume, traded=close.notna(), macro=macro, cdi_daily=daily,
                   cdi_annual=annual, cleaning_log=pd.DataFrame(columns=["ticker", "date", "fix", "value"]))


def flat_prices(n: int = 40, tickers=TICKERS, price: float = 10.0, start: str = "2020-01-01") -> pd.DataFrame:
    return pd.DataFrame(price, index=pd.bdate_range(start, periods=n), columns=list(tickers))


def make_signals(close: pd.DataFrame, entries: dict, stop: float = 0.10, exits: dict | None = None,
                 cap: float | pd.Series = 1.0) -> B.Signals:
    """``entries``: {(row, ticker): score}; ``exits``: {(row, ticker): True}."""
    score = pd.DataFrame(np.nan, index=close.index, columns=close.columns)
    for (i, t), s in entries.items():
        score.loc[close.index[i], t] = s
    flag = pd.DataFrame(False, index=close.index, columns=close.columns)
    for (i, t) in (exits or {}):
        flag.loc[close.index[i], t] = True
    cap = cap if isinstance(cap, pd.Series) else pd.Series(cap, index=close.index)
    return B.Signals(entry_score=score, stop_dist=pd.DataFrame(stop, index=close.index, columns=close.columns),
                     exit_flag=flag, exposure_cap=cap)


RULES = B.PortfolioRules(initial_capital=100_000.0, max_positions=10, risk_per_trade=0.01, max_weight=0.10,
                         drift_cap=0.0, max_sector_positions=0, trim_on_cap=True)


# --------------------------------------------------------------------------- engine
def test_cash_only_compounds_cdi_net_of_tax():
    close = flat_prices(n=252)
    panel = make_panel(close, cdi_annual=0.10)
    res = B.run_backtest(panel, make_signals(close, {}), RULES, B.Costs())
    expected = 100_000.0 * (1.0 + panel.cdi_daily.iloc[0] * 0.85) ** 252
    assert res.equity.iloc[-1] == approx(expected, rel=1e-9)
    assert res.trades.empty and res.exposure.max() == 0.0


def test_entry_fills_at_next_open_and_does_not_see_the_future():
    close = flat_prices()
    open_ = close.copy()
    open_.iloc[6, 0] = 10.5                                   # the bar after the signal opens higher
    sig = make_signals(close, {(5, TICKERS[0]): 1.0})
    res = B.run_backtest(make_panel(close, open_), sig, RULES, B.Costs(tax=dict(B.NO_TAX), cash_tax=0.0))
    pos = res.open_positions.iloc[0]
    assert pos["entry_date"] == close.index[6]
    assert pos["entry_px"] == approx(10.5 * 1.001)     # next open plus slippage, not the signal-day close
    assert res.exposure.iloc[5] == 0.0 and res.exposure.iloc[6] > 0.0
    # prices after the fill must not change the fill
    later, later_open = close.copy(), open_.copy()
    later.iloc[8:, 0] = 20.0
    later_open.iloc[8:, 0] = 20.0
    res2 = B.run_backtest(make_panel(later, later_open), sig, RULES, B.Costs(tax=dict(B.NO_TAX), cash_tax=0.0))
    assert res2.open_positions.iloc[0]["entry_px"] == approx(pos["entry_px"])
    assert res2.open_positions.iloc[0]["shares"] == approx(pos["shares"])


def test_position_size_risks_one_percent_at_the_stop():
    close = flat_prices()
    rules = B.PortfolioRules(max_weight=0.50, risk_per_trade=0.01, drift_cap=0.0, max_sector_positions=0)
    res = B.run_backtest(make_panel(close), make_signals(close, {(5, TICKERS[0]): 1.0}, stop=0.05), rules, FREE)
    pos = res.open_positions.iloc[0]
    assert pos["weight"] == approx(0.01 / 0.05, rel=1e-6)          # 20% of the book
    assert (pos["entry_px"] - pos["stop_px"]) * pos["shares"] == approx(1_000.0, rel=1e-6)


def test_stop_fills_at_stop_or_at_the_gap_open():
    for gap_open, expected_fill in [(10.0, 9.0), (8.5, 8.5)]:     # trades through the stop; opens below it
        close = flat_prices()
        open_, low = close.copy(), close.copy()
        open_.iloc[8, 0] = gap_open
        low.iloc[8, 0] = 8.4
        close.iloc[8:, 0] = 8.6
        open_.iloc[9:, 0] = 8.6
        low.iloc[9:, 0] = 8.6
        res = B.run_backtest(make_panel(close, open_, low), make_signals(close, {(5, TICKERS[0]): 1.0}, stop=0.10), RULES, FREE)
        fill = res.trades.iloc[0]
        assert fill["reason"] == "stop" and fill["exit_date"] == close.index[8]
        assert fill["exit_px"] == approx(expected_fill)
        assert fill["r_multiple"] == approx((expected_fill - 10.0) / 1.0)


def test_income_tax_is_paid_at_month_end_with_loss_carry_forward():
    close = flat_prices(n=70)                                 # January to early April 2020
    a, b = TICKERS[0], TICKERS[1]
    close.loc[close.index[4]:, a] = 9.0                       # A is bought at 10 and sold at 9  (loss, January)
    close.loc[close.index[30]:, b] = 12.0                     # B is bought at 10 and sold at 12 (gain, February)
    sig = make_signals(close, {(2, a): 1.0, (25, b): 1.0}, stop=0.50, exits={(6, a): True, (33, b): True})
    costs = B.Costs(brokerage=0.0, fee_rate=0.0, slippage=0.0, cash_tax=0.0)
    res = B.run_backtest(make_panel(close), sig, RULES, costs)
    trips = B.round_trips(res.trades).set_index("ticker")
    loss, gain = trips.loc[a, "pnl"], trips.loc[b, "pnl"]
    assert loss < 0 < gain
    assert list(res.taxes.index.month) == [2]                 # nothing due in the losing month
    assert res.taxes.sum() == approx(0.15 * (gain + loss))
    assert res.equity.iloc[-1] == approx(100_000.0 + gain + loss - res.taxes.sum())


def test_small_account_exemption_removes_the_tax():
    close = flat_prices(n=45)
    close.iloc[10:, 0] = 12.0
    sig = make_signals(close, {(2, TICKERS[0]): 1.0}, stop=0.50, exits={(12, TICKERS[0]): True})
    base = B.Costs(brokerage=0.0, fee_rate=0.0, slippage=0.0, cash_tax=0.0)
    exempt = B.Costs(brokerage=0.0, fee_rate=0.0, slippage=0.0, cash_tax=0.0, equity_exempt_sales=20_000.0)
    taxed = B.run_backtest(make_panel(close), sig, RULES, base)
    free = B.run_backtest(make_panel(close), sig, RULES, exempt)
    assert taxed.taxes.sum() > 0 and free.taxes.sum() == 0.0   # sales of ~R$12k are below the R$20k line


def test_regime_budget_blocks_entries_and_trims_the_weakest():
    close = flat_prices()
    rules = B.PortfolioRules(max_weight=0.40, risk_per_trade=0.10, drift_cap=0.0, max_sector_positions=0)
    cap = pd.Series(1.0, index=close.index)
    cap.iloc[12:] = 0.5
    cap.iloc[25:] = 0.0
    entries = {(5, TICKERS[0]): 2.0, (5, TICKERS[1]): 1.0, (27, TICKERS[2]): 3.0}
    res = B.run_backtest(make_panel(close), make_signals(close, entries, stop=0.10, cap=cap), rules, FREE)
    fills = res.trades.set_index("ticker")
    assert fills.loc[TICKERS[1], "reason"] == "regime"        # lower score goes first when the budget halves
    assert fills.loc[TICKERS[1], "exit_date"] == close.index[13]
    assert fills.loc[TICKERS[0], "exit_date"] == close.index[26]          # budget zero: everything is sold
    assert TICKERS[2] not in fills.index and res.open_positions.empty    # no entries while the budget is zero
    assert res.exposure.iloc[14] == approx(0.40, abs=1e-6)


def test_runaway_winner_is_trimmed_back_and_reported_as_one_round_trip():
    close = flat_prices(n=40)
    close.iloc[10:, 0] = 30.0                                 # triples: 20% of the book becomes 43%
    rules = B.PortfolioRules(max_weight=0.20, risk_per_trade=0.10, drift_cap=0.30, max_sector_positions=0)
    res = B.run_backtest(make_panel(close), make_signals(close, {(5, TICKERS[0]): 1.0}, stop=0.20), rules, FREE)
    assert (res.trades["reason"] == "trim").sum() == 1
    assert res.weights[TICKERS[0]].iloc[-1] == approx(0.20, abs=1e-6)
    trips = B.round_trips(res.trades)
    assert len(trips) == 1 and trips.iloc[0]["fills"] == 2 and trips.iloc[0]["reason"] == "open"
    assert trips.iloc[0]["pnl"] == approx(res.equity.iloc[-1] - 100_000.0)


def test_sector_cap_limits_names_per_sector():
    from ticker_metadata import SECTOR_MAP
    by_sector: dict[str, list[str]] = {}
    for t, s in SECTOR_MAP.items():
        if U.asset_class(t) == "equity":
            by_sector.setdefault(s, []).append(t)
    names = next(v for v in by_sector.values() if len(v) >= 4)[:4]
    close = flat_prices(tickers=names)
    entries = {(5, t): float(k) for k, t in enumerate(names)}
    rules = B.PortfolioRules(max_weight=0.10, risk_per_trade=0.01, drift_cap=0.0, max_sector_positions=3)
    res = B.run_backtest(make_panel(close), make_signals(close, entries), rules, FREE)
    assert sorted(res.open_positions["ticker"]) == sorted(names[1:])     # the three best scores


def test_last_bar_orders_are_reported_for_the_next_session():
    close = flat_prices(n=20)
    last = len(close) - 1
    res = B.run_backtest(make_panel(close), make_signals(close, {(last, TICKERS[0]): 1.0}), RULES, FREE)
    assert res.open_positions.empty
    assert [o["ticker"] for o in res.next_orders["entries"]] == [TICKERS[0]]
    assert res.next_orders["entries"][0]["weight"] == approx(0.10)


# --------------------------------------------------------------------------- signals: no look-ahead
def random_walk_panel(n: int = 620, n_assets: int = 6, seed: int = 3) -> D.Panel:
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2015-01-01", periods=n)
    tickers = [f"T{k}AA3.SA" for k in range(n_assets)]
    rets = rng.normal(0.0008, 0.02, size=(n, n_assets))
    close = pd.DataFrame(20.0 * np.exp(np.cumsum(rets, axis=0)), index=idx, columns=tickers)
    open_ = close.shift(1).fillna(close.iloc[0]) * (1.0 + rng.normal(0, 0.003, size=(n, n_assets)))
    high = np.maximum(open_, close) * 1.005
    low = np.minimum(open_, close) * 0.995
    ibov = pd.Series(100_000.0 * np.exp(np.cumsum(rng.normal(0.0004, 0.012, n))), index=idx)
    cdi = pd.Series(np.where(np.arange(n) < 400, 0.10, 0.13), index=idx)
    return make_panel(close, open_, low, high, cdi_annual=cdi, ibov=ibov)


def truncate(panel: D.Panel, n: int) -> D.Panel:
    cut = lambda x: x.iloc[:n].copy()
    return D.Panel(**{k: cut(getattr(panel, k)) for k in ("open", "high", "low", "close", "raw_close", "volume",
                                                           "traded_value", "traded", "macro", "cdi_daily", "cdi_annual")},
                   cleaning_log=panel.cleaning_log)


def test_factors_and_signals_only_use_the_past():
    full, n = random_walk_panel(), 540
    part = truncate(full, n)
    fa, pa = F.asset_factors(full), F.asset_factors(part)
    for name in fa:
        pd.testing.assert_frame_equal(fa[name].iloc[:n], pa[name], check_freq=False, obj=name)
    pd.testing.assert_frame_equal(F.market_factors(full).iloc[:n], F.market_factors(part), check_freq=False)
    params = S.Params(min_traded_value=1e5)
    sf, sp = S.build_signals(S.FactorCache(full), params), S.build_signals(S.FactorCache(part), params)
    pd.testing.assert_frame_equal(sf.entry_score.iloc[:n], sp.entry_score, check_freq=False)
    pd.testing.assert_frame_equal(sf.exit_flag.iloc[:n], sp.exit_flag, check_freq=False)
    pd.testing.assert_frame_equal(sf.stop_dist.iloc[:n], sp.stop_dist, check_freq=False)
    pd.testing.assert_series_equal(sf.exposure_cap.iloc[:n], sp.exposure_cap, check_freq=False)


def test_rate_regime_waits_for_the_monthly_figure_to_be_published():
    panel = random_walk_panel()                               # the rate steps from 10% to 13% on bar 400
    mf = F.market_factors(panel)
    assert mf["cdi_chg_126"].iloc[400 + 20] == approx(0.0)        # not known yet
    assert mf["cdi_chg_126"].iloc[400 + 21] == approx(0.03)       # one month later it is
    cap = S.regime_exposure(mf, S.Params())
    assert cap.iloc[400 + 21] == 0.0                                      # rising rate: no budget for stocks


def test_selected_configuration_is_the_default():
    p, r = S.Params(), B.PortfolioRules()
    assert (p.score, p.score_min, p.trigger, p.trend_filter, p.exit_trend) == ("mom_126_voladj", 1.0, "breakout_20", "sma200", "sma200")
    assert p.regime == ("ibov_sma200", "cdi_cycle") and p.regime_required == ("cdi_cycle",)
    assert (p.atr_stop, p.stop_min, p.stop_max, p.atr_trail) == (3.0, 0.04, 0.15, 0.0)
    assert (r.max_positions, r.risk_per_trade, r.max_weight, r.drift_cap, r.max_sector_positions, r.trim_on_cap) == (10, 0.01, 0.15, 0.20, 3, True)


def test_daily_view_for_someone_starting_after_the_last_bar_is_an_all_cash_book():
    from active_rr import signals as SG
    panel = random_walk_panel()
    params = S.Params(min_traded_value=1e5)
    view = SG.daily_view(panel, params, start=str((panel.dates[-1] + pd.Timedelta(days=3)).date()))
    assert view["equity"] == approx(100_000.0, rel=1e-3)             # one day of interest at most
    assert not (view["table"]["signal"] == "HOLD").any()


# --------------------------------------------------------------------------- data cleaning
def test_bad_print_is_removed_and_a_real_crash_is_kept():
    idx = pd.bdate_range("2021-01-01", periods=30)
    glitch = pd.Series(10.0, index=idx)
    glitch.iloc[10] = 0.10                                    # one bar at 1/100 of the price, then back
    crash = pd.Series(10.0, index=idx)
    crash.iloc[15:] = 4.5                                     # -55% and it stays there: real
    clean, scale, log = D.clean_close(pd.DataFrame({"GLIT3.SA": glitch, "CRSH3.SA": crash}))
    assert np.isnan(clean["GLIT3.SA"].iloc[10]) and clean["GLIT3.SA"].notna().sum() == 29
    assert clean["CRSH3.SA"].equals(crash) and (scale["CRSH3.SA"] == 1.0).all()
    assert list(log["fix"]) == ["bad_print"]


def test_unadjusted_corporate_action_is_stitched_but_not_for_crypto():
    idx = pd.bdate_range("2021-01-01", periods=30)
    s = pd.Series(10.0, index=idx)
    s.iloc[12:] = 22.0                                        # +120% overnight that never reverts
    frame = pd.DataFrame({"SPLT3.SA": s, "COIN-USD": s})
    clean, scale, log = D.clean_close(frame, no_stitch=frozenset({"COIN-USD"}))
    assert clean["SPLT3.SA"].pct_change().abs().max() == approx(0.0)      # history rescaled, no fake jump
    assert scale["SPLT3.SA"].iloc[0] == approx(2.2)
    assert clean["COIN-USD"].equals(s)


def test_total_return_index_reinvests_dividends_and_ignores_absurd_ones():
    idx = pd.bdate_range("2021-01-01", periods=6)
    close = pd.DataFrame({"DIVD3.SA": [10.0, 10.0, 9.5, 9.5, 9.5, 9.5], "ODDD3.SA": [10.0] * 6}, index=idx)
    div = pd.DataFrame(0.0, index=idx, columns=close.columns)
    div.loc[idx[2], "DIVD3.SA"] = 0.5                         # price drops by the dividend: total return is flat
    div.loc[idx[3], "ODDD3.SA"] = 9.0                         # 90% "dividend": a data error
    volume = pd.DataFrame(1e6, index=idx, columns=close.columns)
    scale = pd.DataFrame(1.0, index=idx, columns=close.columns)
    tr, log = D.total_return_index(close, div, volume, scale)
    assert tr["DIVD3.SA"].pct_change().abs().max() == approx(0.0)
    assert tr["DIVD3.SA"].iloc[-1] == approx(9.5)      # anchored to the last traded price
    assert tr["ODDD3.SA"].pct_change().abs().max() == approx(0.0)
    assert list(log["fix"]) == ["dividend_ignored"]


# --------------------------------------------------------------------------- universe
def test_universe_is_read_from_the_etl_lists():
    tradable = U.tradable_tickers()
    assert "PETR4.SA" in tradable and len(tradable) > 100
    assert U.asset_class("PETR4.SA") == "equity" and U.asset_class("BTC-USD") == "crypto"
    assert U.asset_class("HGLG11.SA") == "fii" and U.asset_class("IVVB11.SA") == "etf"
    assert not set(U.macro_tickers()) & set(tradable)
    assert U.IBOV in U.macro_tickers()


# --------------------------------------------------------------------------- simulator page
def simulator_fixture(out_dir: Path):
    panel = random_walk_panel(n=760, n_assets=14, seed=11)
    params = S.Params(min_traded_value=1e5)
    records = SIM.build_bundle(panel, params)
    return panel, params, records, SIM.write_page(records, out_dir)


def test_simulator_data_is_one_record_per_line_and_keeps_prices_within_a_hundredth_of_a_percent():
    with tempfile.TemporaryDirectory() as tmp:
        panel, params, records, paths = simulator_fixture(Path(tmp))
        text = paths["data_br"].read_text(encoding="utf-8")
        lines = text.splitlines()
        assert lines[0] == "[" and lines[-1] == "]" and len(lines) == len(records) + 2
        loaded = json.loads(text)
        assert loaded[0]["kind"] == "meta" and len(loaded[0]["days"]) == len(panel.dates)
        assert {r["kind"] for r in loaded[1:]} == {"asset"} and len(loaded) > 5
        single, index = paths["single"].read_text(encoding="utf-8"), paths["site_index"].read_text(encoding="utf-8")
        assert 'window.__SIM_DATA__ = {"br": [' in single and SIM.DATA_MARK not in single
        assert "window.__SIM_DATA__ = " not in index and SIM.DATA_MARK not in index    # the hosted page fetches data_br.json
        assert json.loads(paths["markets"].read_text(encoding="utf-8"))[0]["key"] == "br"
    page_panel, page_signals = SIM.page_equivalent(panel, S.build_signals(S.FactorCache(panel), params))
    assert float((page_panel.open / panel.open - 1.0).abs().max().max()) < 1e-4            # 16-bit open and low
    assert float((page_panel.low / panel.low - 1.0).abs().max().max()) < 1e-4
    assert float((page_panel.close / panel.close - 1.0).abs().max().max()) < 1e-6          # 32-bit closes


def test_simulator_page_engine_matches_the_python_backtest():
    if shutil.which("node") is None:
        raise unittest.SkipTest("node is needed to run the page's JavaScript engine")
    with tempfile.TemporaryDirectory() as tmp:
        panel, params, records, paths = simulator_fixture(Path(tmp))
        busiest = max(records[1:], key=lambda r: len(r["e"]))["t"]          # one stock alone: the one with most signals
        cases = [c if not c.get("only") else {**c, "only": busiest} for c in SIM.PARITY_CASES["br"]]
        rows = SIM.check_parity(paths, panel, params, cases=cases)
    assert len(rows) == len(SIM.PARITY_CASES["br"])
    for row in rows:
        assert row["max_rel_diff"] < SIM.PARITY_TOLERANCE, row                             # every day's portfolio value
        assert row["positions_python"] == row["positions_page"], row
    assert rows[0]["positions_python"] >= 10                                               # the comparison is not vacuous
    single = [r for r in rows if r["only"]]
    assert len(single) == 2 and all(r["positions_python"] >= 1 for r in single)
    assert single[0]["positions_python"] < rows[0]["positions_python"]                     # really one stock only


def test_simulator_page_engine_matches_the_python_backtest_for_the_swedish_rotation():
    if shutil.which("node") is None:
        raise unittest.SkipTest("node is needed to run the page's JavaScript engine")
    names = [t for t in M.SE_STOCKS][:16]
    rng = np.random.default_rng(21)
    idx = pd.bdate_range("2014-01-01", periods=900)
    rets = rng.normal(0.0006, 0.02, size=(len(idx), len(names)))
    close = pd.DataFrame(50.0 * np.exp(np.cumsum(rets, axis=0)), index=idx, columns=names)
    open_ = close.shift(1).fillna(close.iloc[0]) * (1.0 + rng.normal(0, 0.003, size=close.shape))
    with M.using("se"):
        ibov = pd.Series(2000.0 * np.exp(np.cumsum(rng.normal(0.0003, 0.012, len(idx)))), index=idx)
        panel = make_panel(close, open_, np.minimum(open_, close) * 0.995, np.maximum(open_, close) * 1.005, cdi_annual=0.01, ibov=ibov)
        records = SIM.build_bundle(panel)
        assert records[0]["market"]["strategy"] == "rotation" and records[0]["reviews"] and len(records) > 10
        with tempfile.TemporaryDirectory() as tmp:
            paths = SIM.write_page({"se": records}, Path(tmp))
            cases = [{"at": 0.0, "capital": 100_000, "regime": False, "costs": True, "tax": True},
                     {"at": 0.2, "capital": 400_000, "regime": True, "costs": True, "tax": True},
                     {"at": 0.1, "capital": 50_000, "regime": False, "costs": False, "tax": False,
                      "only": records[1]["t"], "all_in": True}]
            rows = SIM.check_parity(paths, panel, cases=cases)
    for row in rows:
        assert row["max_rel_diff"] < SIM.PARITY_TOLERANCE and row["cash_rel_diff"] < SIM.PARITY_TOLERANCE, row
        assert row["positions_python"] == row["positions_page"], row
    assert rows[0]["positions_python"] >= 5                                                # the comparison is not vacuous


def test_exit_codes_say_which_rule_fired_and_reproduce_the_exit_flags():
    panel = random_walk_panel()
    cache = S.FactorCache(panel)
    params = S.Params(min_traded_value=1e5)
    codes = SIM.exit_codes(cache, params)
    flags = S.build_signals(cache, params).exit_flag
    assert ((codes.values != 0) == flags.values).all()
    below = (panel.close.ffill(limit=5) < cache.sma(200)).values
    assert ((codes.values & SIM.BREAKOUT_EXIT["below_sma"]) != 0).sum() == below.sum()
    rp = RT.RotationParams(n=2, hold_n=4, min_traded_value=1e5)
    rcodes = SIM.exit_codes(cache, rp)
    assert ((rcodes.values != 0) == RT.build_rotation_signals(cache, rp).exit_flag.values).all()


# --------------------------------------------------------------------------- markets (Sweden)
def test_brazil_stays_the_default_market_with_the_original_costs():
    assert M.current().key == "br" and U.IBOV == "^BVSP" and U.USDBRL == "BRL=X"
    assert M.BRAZIL.costs() == B.Costs() and M.BRAZIL.params() == S.Params()
    assert R.PERIODS == M.BRAZIL.periods and R.HISTORY_START == "2006-01-02"


def test_market_switch_changes_universe_index_and_cache_and_switches_back():
    with M.using("se") as m:
        assert m.name == "Suécia" and U.IBOV == "^OMX" and U.USDBRL == "SEK=X"
        tickers = U.tradable_tickers()
        assert len(tickers) > 100 and all(t.endswith(".ST") for t in tickers)
        assert U.macro_tickers() == ["^OMX", "SEK=X", "^VIX", "^GSPC", "XACT-SVERIGE.ST"]
        assert U.asset_class("VOLV-B.ST") == "equity" and U.sector("VOLV-B.ST") == "industrials"
        assert U.sector("ERIC-B.ST") == "tech"
        assert D.cache_dir() == D.CACHE_DIR / "se"
        assert m.params().min_traded_value == 5e6 and m.costs().courtage
    assert M.current().key == "br" and U.IBOV == "^BVSP" and D.cache_dir() == D.CACHE_DIR
    assert any(t.endswith(".SA") for t in U.tradable_tickers())


def test_courtage_charges_the_cheapest_broker_class():
    costs = B.Costs(brokerage=0.0, fee_rate=0.0, slippage=0.0, courtage=M.AVANZA_COURTAGE)
    assert costs.order_fee(10_000.0) == approx(25.0)          # 0.25%, above the 1 kr minimum
    assert costs.order_fee(100_000.0) == approx(69.0)         # the 0.069% class is at its 69 kr minimum
    assert costs.order_fee(1_000_000.0) == approx(99.0)       # flat 99 kr is cheapest for big orders
    assert B.Costs().order_fee(10_000.0) == approx(10_000.0 * 0.000325 + 7.0)   # Brazil unchanged
    assert costs.scaled(2.0).order_fee(10_000.0) == approx(50.0)


def test_courtage_is_paid_on_entry_and_exit_and_the_order_fits_the_budget():
    close = flat_prices(n=20)
    costs = B.Costs(brokerage=0.0, fee_rate=0.0, slippage=0.0, tax=dict(B.NO_TAX), cash_tax=0.0,
                    courtage=M.AVANZA_COURTAGE)
    sig = make_signals(close, {(2, TICKERS[0]): 1.0}, stop=0.10, exits={(10, TICKERS[0]): True})
    res = B.run_backtest(make_panel(close), sig, RULES, costs)
    trip = res.trades.iloc[0]
    budget = 0.10 * 100_000.0                                   # 1% risk / 10% stop = 10% weight
    assert trip["cost_basis"] <= budget + 1e-9
    gross = (budget - 25.0)                                     # the fee on the whole budget leaves room for it
    assert trip["cost_basis"] == approx(gross + costs.order_fee(gross))
    assert res.equity.iloc[-1] == approx(100_000.0 - costs.order_fee(gross) - costs.order_fee(gross))


def test_isk_wealth_tax_is_paid_once_a_year_on_the_average_value_above_the_tax_free_amount():
    close = pd.DataFrame(10.0, index=pd.bdate_range("2025-01-01", "2026-12-31"), columns=TICKERS)
    costs = B.Costs(brokerage=0.0, fee_rate=0.0, slippage=0.0, tax=dict(B.NO_TAX), cash_tax=0.0,
                    wealth_tax={2025: 0.01, 2026: 0.01}, wealth_tax_exempt={2025: 0.0, 2026: 300_000.0})
    rules = B.PortfolioRules(initial_capital=1_000_000.0)
    res = B.run_backtest(make_panel(close), make_signals(close, {}), rules, costs)
    days_2025 = (close.loc["2025"].index[-1] - close.index[0]).days / 365.0     # the first bar opens the account
    tax_2025 = 1_000_000.0 * days_2025 * 0.01
    after = 1_000_000.0 - tax_2025
    days_2026 = (close.index[-1] - close.loc["2025"].index[-1]).days / 365.0
    tax_2026 = (after * days_2026 - 300_000.0) * 0.01
    assert list(res.taxes.index) == [close.loc["2025"].index[-1], close.index[-1]]
    assert res.taxes.iloc[0] == approx(tax_2025) and res.taxes.iloc[1] == approx(tax_2026)
    assert res.equity.iloc[-1] == approx(after - tax_2026)


def test_cash_benchmark_under_isk_matches_a_cash_only_backtest():
    close = pd.DataFrame(10.0, index=pd.bdate_range("2024-06-03", "2026-12-31"), columns=TICKERS)
    panel = make_panel(close, cdi_annual=0.03)
    costs = B.Costs(brokerage=0.0, fee_rate=0.0, slippage=0.0, tax=dict(B.NO_TAX), cash_tax=0.0,
                    wealth_tax=dict(M.ISK_TAX), wealth_tax_exempt=dict(M.ISK_EXEMPT))
    res = B.run_backtest(panel, make_signals(close, {}), B.PortfolioRules(initial_capital=400_000.0), costs)
    bench = R.cash_net_returns(panel, costs, capital=400_000.0)
    assert 400_000.0 * float((1.0 + bench).prod()) == approx(res.equity.iloc[-1], rel=1e-12)
    assert len(res.taxes) == 3 and res.taxes.min() > 0                # 2024, 2025 and the part of 2026
    assert float(R.cash_net_returns(panel, B.Costs()).iloc[5]) == approx(panel.cdi_daily.iloc[5] * 0.85)


def test_swedish_calendar_skips_days_most_shares_did_not_trade_and_cash_never_earns_below_zero():
    names = ["VOLV-B.ST", "ERIC-B.ST", "ABB.ST", "SEB-A.ST"]
    idx = pd.bdate_range("2019-01-01", periods=400)
    holiday = idx[350]
    close = pd.DataFrame(100.0, index=idx, columns=names) * np.linspace(1.0, 1.2, len(idx))[:, None]
    close.loc[holiday, names[1:]] = np.nan                  # a stale print from one share on a market holiday
    volume = pd.DataFrame(1e5, index=idx, columns=names).where(close.notna())
    raw = {"Close": close, "Open": close, "High": close, "Low": close, "Volume": volume}
    rate = pd.Series(-0.5, index=pd.date_range("2019-01-01", periods=20, freq="MS"))   # STIBOR below zero
    with M.using("se"):
        panel = D.build_panel(raw, rate, start="2019-01-01", min_history=300)
    assert holiday not in panel.dates and len(panel.dates) == len(idx) - 1
    assert (panel.cdi_daily == 0.0).all()                   # idle cash in a Swedish account earns 0%, not less
    assert (panel.cdi_annual < 0).all()                     # the regime still sees the market rate
    assert sorted(panel.tickers) == sorted(names)


# --------------------------------------------------------------------------- Sweden: monthly rotation
def test_monthly_review_is_the_last_session_and_the_last_bar_counts_only_when_the_month_is_over():
    days = pd.bdate_range("2024-11-01", "2024-12-30")       # 31/12 and 1/1 are closed: 30/12 ends the month
    flags = pd.Series(RT.month_ends(days), index=days)
    assert list(flags[flags].index.strftime("%Y-%m-%d")) == ["2024-11-29", "2024-12-30"]
    mid = pd.bdate_range("2024-11-01", "2024-12-11")        # the panel stops mid-month: no review today
    assert list(pd.Series(RT.month_ends(mid), index=mid)[RT.month_ends(mid)].index.strftime("%Y-%m-%d")) == ["2024-11-29"]
    assert RT.next_review(pd.Timestamp("2026-12-11")) == pd.Timestamp("2026-12-30")
    assert RT.next_review(pd.Timestamp("2026-12-30")) == pd.Timestamp("2026-12-30")
    assert RT.next_review(pd.Timestamp("2026-11-30")) == pd.Timestamp("2026-11-30")


def test_rotation_signals_only_use_the_past():
    full, n = random_walk_panel(), 540
    part = truncate(full, n)
    for score in ("mom_12_1", "lowvol_252", "mom_lowvol"):
        p = RT.RotationParams(score=score, n=2, hold_n=4, min_traded_value=1e5)
        sf, sp = RT.build_rotation_signals(S.FactorCache(full), p), RT.build_rotation_signals(S.FactorCache(part), p)
        pd.testing.assert_frame_equal(sf.entry_score.iloc[:n], sp.entry_score, check_freq=False, obj=score)
        pd.testing.assert_frame_equal(sf.exit_flag.iloc[:n], sp.exit_flag, check_freq=False, obj=score)


def test_rotation_buys_the_top_names_at_month_end_and_sells_only_below_the_keep_rank():
    panel = random_walk_panel()
    days, names = panel.dates, panel.tickers
    p = RT.RotationParams(n=2, hold_n=4, min_traded_value=1e5, max_sector_positions=0)
    cache = S.FactorCache(panel)
    reviews = [i for i in np.flatnonzero(RT.month_ends(days)) if RT.eligible(cache, p).iloc[i].all()]
    a, b, c = reviews[0], reviews[2], reviews[4]
    score = pd.DataFrame(np.tile(np.arange(6, 0, -1.0), (len(days), 1)), index=days, columns=names)
    score.iloc[b - 3:, 0] = 3.5                   # 3rd from review b on: inside the keep rank, still held
    score.iloc[c - 3:, 0] = 0.0                   # last from review c on: sold at the next open
    sig = RT.build_rotation_signals(cache, p, score=score)
    flagged = sig.entry_score.notna().any(axis=1)
    assert set(np.flatnonzero(flagged)) <= set(np.flatnonzero(RT.month_ends(days)))
    assert sorted(sig.entry_score.iloc[a].dropna().index) == names[:2]
    between = sig.exit_flag.iloc[a + 1:c]
    assert not between[~RT.month_ends(days)[a + 1:c]].any().any()      # exits are only decided at reviews ...
    assert not between.iloc[:, 0].any() and sig.exit_flag.iloc[c, 0]   # ... and only below the keep rank
    assert (sig.stop_dist == RT.NO_STOP).all().all()
    res = B.run_backtest(panel, sig, RT.rotation_rules(p), FREE, start=str(days[a].date()))
    t = res.trades.set_index("ticker")
    assert t.loc[names[0], "entry_date"] == days[a + 1] and t.loc[names[0], "exit_date"] == days[c + 1]
    assert t.loc[names[0], "reason"] == "signal"
    assert t.loc[names[1], "entry_date"] == days[a + 1] and t.loc[names[1], "reason"] == "open"
    assert t.loc[names[2], "entry_date"] == days[c + 1]           # the new second name takes the slot
    assert set(res.trades["reason"]) == {"signal", "open"}        # no stops, no trims
    assert res.weights.iloc[a + 1].max() == approx(0.5, abs=0.02)


def test_dividend_yield_score_is_the_growth_of_close_over_price():
    idx = pd.bdate_range("2020-01-01", periods=600)
    price = pd.DataFrame(50.0, index=idx, columns=TICKERS[:2])
    close = price.copy()
    close.iloc[300:, 0] *= 1.04                    # a 4% dividend reinvested on bar 300; the other never pays
    import dataclasses
    panel = dataclasses.replace(make_panel(close), price=price)
    dy = RT.scores(S.FactorCache(panel), RT.RotationParams(min_traded_value=1e5))["div_yield_12m"]
    assert dy.iloc[310, 0] == approx(0.04) and dy.iloc[310, 1] == approx(0.0)
    assert dy.iloc[300 + D.TRADING_DAYS + 5, 0] == approx(0.0)    # a year later the dividend has dropped out
    assert dy.iloc[:D.TRADING_DAYS].isna().all().all()


def test_negative_cash_sells_a_slice_of_the_largest_holding_when_the_rule_asks_for_it():
    idx = pd.bdate_range("2025-11-03", "2026-01-30")
    close = pd.DataFrame(10.0, index=idx, columns=TICKERS[:2])
    close.iloc[10:, 0] = 11.0                      # the first name grows to the larger holding
    costs = B.Costs(brokerage=0.0, fee_rate=0.0, slippage=0.0, tax=dict(B.NO_TAX), cash_tax=0.0,
                    wealth_tax={2025: 0.01, 2026: 0.01}, wealth_tax_exempt={2025: 0.0, 2026: 0.0})
    sig = make_signals(close, {(2, TICKERS[0]): 2.0, (2, TICKERS[1]): 1.0}, stop=RT.NO_STOP)
    rules = B.PortfolioRules(max_positions=2, risk_per_trade=1.0, max_weight=0.5, drift_cap=0.0, max_sector_positions=0)
    year_end = idx.get_loc(close.loc["2025"].index[-1])
    old = B.run_backtest(make_panel(close), sig, rules, costs)                     # default: drop the weakest name
    assert old.trades.set_index("ticker").loc[TICKERS[1], "reason"] == "regime"
    new = B.run_backtest(make_panel(close), sig, replace_rules(rules, trim_for_cash=True), costs)
    assert new.cash.iloc[year_end] < 0                         # the tax bill left the cash negative ...
    trims = new.trades[new.trades["reason"] == "trim"]
    # the tax is booked after the year's last decisions: the slice is decided on the next bar, sold the bar after
    assert list(trims["ticker"]) == [TICKERS[0]] and trims.iloc[0]["exit_date"] == idx[year_end + 2]
    assert new.cash.iloc[year_end + 2] == approx(0.005 * new.equity.iloc[year_end + 2], rel=0.02)   # ... and is back
    assert sorted(new.open_positions["ticker"]) == TICKERS[:2]


def replace_rules(rules: B.PortfolioRules, **kw) -> B.PortfolioRules:
    import dataclasses
    return dataclasses.replace(rules, **kw)


def test_research_pick_is_the_highest_worse_half_sharpe_and_the_first_on_a_tie():
    table = pd.DataFrame({"candidate": ["a", "b", "c", "d"], "worse_half_sharpe": [0.5, 0.93, 0.95, 0.95]})
    assert RS.pick(table) == "c"
    assert len(RS.CANDIDATES) == 13 and len({c["name"] for c in RS.CANDIDATES}) == 13


def test_sweden_runs_the_momentum_rotation_and_brazil_the_breakout():
    assert M.BRAZIL.strategy == "breakout" and M.BRAZIL.rules() == B.PortfolioRules()
    se = M.SWEDEN
    assert se.strategy == "rotation" and se.rotation_params() == RT.RotationParams(score="mom_12_1", n=10, hold_n=20)
    r = se.rules()
    assert (r.max_positions, r.max_weight, r.drift_cap, r.max_sector_positions, r.trim_for_cash) == (10, 0.1, 0.0, 3, True)
    assert set(RT.SCORE_DISPLAY) == set(RT.SCORES) and RT.SCORE_DISPLAY["lowvol_252"]["sign"] == -1


def test_sweden_protected_version_only_adds_the_index_filter_and_switches_back():
    import dataclasses
    from active_rr import dashboard as DB
    base = M.SWEDEN
    with M.using("se", "protect") as m:
        assert (m.key, m.variant) == ("se", "protect") and U.IBOV == "^OMX"
        assert m.rotation_params() == dataclasses.replace(base.rotation_params(), regime="index_sma200")
        assert m.costs() == base.costs() and m.stocks is base.stocks and m.periods == base.periods
        assert m.rules() == base.rules()
    assert (M.current().key, M.current().variant) == ("br", "")
    try:
        M.use("se", "nope")
        raise AssertionError("an unknown version must be refused")
    except ValueError:
        pass
    assert M.current().key == "br"
    assert DB.data_name("se", "protect") == "data_se_protect" and DB.data_name("br") == "data_br"
    assert set(base.variants) == {"", "protect"} and all(v.get("label") for v in base.variants.values())


def test_brazilian_calendar_keeps_trailing_sessions_when_the_index_close_is_late():
    names = ["PETR4.SA", "VALE3.SA", "ITUB4.SA", "BBDC4.SA"]
    idx = pd.bdate_range("2019-01-01", periods=400)
    close = pd.DataFrame(20.0, index=idx, columns=names) * np.linspace(1.0, 1.3, len(idx))[:, None]
    close["^BVSP"] = 100_000.0
    close.loc[idx[-1], "^BVSP"] = np.nan                      # Yahoo has the shares' last close but not the index's
    close.loc[idx[200], "^BVSP"] = np.nan                     # a gap inside the history stays out of the calendar
    volume = pd.DataFrame(1e6, index=idx, columns=close.columns).where(close.notna())
    raw = {"Close": close, "Open": close, "High": close, "Low": close, "Volume": volume}
    rate = pd.Series(10.0, index=pd.date_range("2019-01-01", periods=20, freq="MS"))
    panel = D.build_panel(raw, rate, start="2019-01-01", min_history=300)
    assert panel.dates[-1] == idx[-1] and idx[200] not in panel.dates
    assert panel.macro["^BVSP"].iloc[-1] == 100_000.0         # the regime reads the last index close


# --------------------------------------------------------------------------- cross-market research (v2)
def test_research_v2_picks_the_best_worst_case_and_replaces_a_rule_only_when_fresh_markets_agree():
    table = pd.DataFrame({"candidate": ["a", "b", "c"], "worst_sharpe": [0.1, 0.3, 0.3]})
    assert V.pick(table) == "b"                                            # a tie goes to the earlier candidate
    cur = V.CURRENT
    fresh = pd.DataFrame({"candidate": [cur["br"], cur["se"], "new"], "mean_sharpe": [0.67, 0.59, 0.61]})
    d = V.decide("new", fresh)
    assert not d["br"]["changed"] and d["br"]["rule"] == cur["br"]         # 0.61 is not above 0.67
    assert d["se"]["changed"] and d["se"]["rule"] == "new"                 # 0.61 is above 0.59
    assert not V.decide(cur["se"], fresh)["se"]["changed"]
    assert len(V.CANDIDATES) == 9 and set(V.CURRENT.values()) <= {c["name"] for c in V.CANDIDATES}


def test_fresh_markets_are_research_only_with_their_own_lists_and_one_cost_model():
    from active_rr import dashboard as DB
    assert DB.PAGE_MARKETS == ["br", "se"]
    for key, suffix in (("no", ".OL"), ("dk", ".CO"), ("fi", ".HE")):
        m = M.MARKETS[key]
        assert m.research_only and m.stocks and all(t.endswith(suffix) for t in m.stocks)
        c = m.costs()
        assert c.tax == dict(B.NO_TAX) and c.cash_tax == 0.0 and c.fee_rate == 0.0015 and not c.wealth_tax
        with M.using(key):
            assert U.tradable_tickers() == list(m.stocks) and U.IBOV == m.index
    assert U.sector("EQNR.OL") == "energy" and U.sector("NOVO-B.CO") == "health" and U.sector("NOKIA.HE") == "tech"
    assert U.asset_class("NOKIA.HE") == "equity" and U.sector("VOLV-B.ST") == "industrials"


def test_composite_score_averages_the_three_ranks():
    import dataclasses
    panel = random_walk_panel(n=620, n_assets=6, seed=5)
    panel = dataclasses.replace(panel, price=panel.close * 0.97)            # no dividends: the yield is zero everywhere
    p = RT.RotationParams(min_traded_value=1e5)
    sc = RT.scores(S.FactorCache(panel), p)
    elig = RT.eligible(S.FactorCache(panel), p)
    ranks = [sc[k].where(elig).rank(axis=1, pct=True) for k in ("mom_12_1", "lowvol_252", "div_yield_12m")]
    expected = (ranks[0] + ranks[1] + ranks[2]) / 3.0
    pd.testing.assert_frame_equal(sc["multi3"], expected, check_freq=False)
    assert "multi3" in RT.SCORE_DISPLAY and "multi3" in RT.SCORES


# --------------------------------------------------------------------------- unittest discovery
def load_tests(loader, standard_tests, pattern):
    """Hand the plain test functions above to unittest, in file order."""
    tests = [f for name, f in globals().items() if name.startswith("test_") and callable(f)]
    suite = unittest.TestSuite()
    for f in sorted(tests, key=lambda f: f.__code__.co_firstlineno):
        suite.addTest(unittest.FunctionTestCase(f, description=f.__name__))
    return suite
