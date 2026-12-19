import ast
import math
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from analysis.prob_engine.engine import (
    ZS,
    build_pool,
    find_neighbours,
    prepare_asset,
    touch_probs,
    wilson,
)
from analysis.prob_engine.features import (
    build_features,
    clean_ohlcv,
    first_hit_outcome,
    forward_paths,
    minervini_stage_codes,
    STAGE_LABELS,
)

REPO = Path(__file__).resolve().parents[1]


def _load_scalar_stage_fn():
    """Pull `classify_minervini_stage` out of ga_run.py without importing the
    module (it needs Colab, numba, deap...)."""
    src = (REPO / "ga_run.py").read_text()
    tree = ast.parse(src)
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "classify_minervini_stage")
    mod = ast.Module(body=[fn], type_ignores=[])
    ns = {"np": np, "ATR_EPS": 1e-12, "Tuple": tuple}
    exec(compile(mod, "ga_run_stage", "exec"), ns)
    return ns["classify_minervini_stage"]


def _label(stage_num, timing):
    base = {1: "Stage 1 Base", 2: "Stage 2 Alta", 3: "Stage 3 Topo", 4: "Stage 4 Queda", 0: "Indefinido"}[stage_num]
    if stage_num == 2:
        return f"{base} - {timing}"
    return base


def _ohlcv(close, start="2015-01-01", vol=1000.0):
    idx = pd.bdate_range(start, periods=len(close))
    c = pd.Series(close, index=idx, dtype=float)
    return pd.DataFrame({"Open": c, "High": c * 1.01, "Low": c * 0.99, "Close": c, "Volume": vol}, index=idx)


class StageParity(unittest.TestCase):
    def test_vectorised_matches_ga_run(self):
        scalar = _load_scalar_stage_fn()
        rng = np.random.default_rng(0)
        n = 4000
        ma200 = rng.uniform(5, 100, n)
        ma50 = ma200 * rng.uniform(0.9, 1.1, n)
        close = ma50 * rng.uniform(0.8, 1.25, n)
        ma50_prev = ma50 * rng.uniform(0.98, 1.02, n)
        ma200_prev = ma200 * rng.uniform(0.995, 1.005, n)
        ma50_prev[::17] = np.nan
        ma200_prev[::23] = np.nan
        codes = minervini_stage_codes(close, ma50, ma200, ma50_prev, ma200_prev)
        for k in range(n):
            # ga_run's signal path passes numpy floats, its training filter
            # passes Python floats: both must give the same stage.
            num, _, timing, _ = scalar(close[k], ma50[k], ma200[k], ma50_prev[k], ma200_prev[k])
            self.assertEqual(STAGE_LABELS[codes[k]], _label(num, timing), msg=f"row {k}")
            num_py, _, timing_py, _ = scalar(*(float(v) for v in (close[k], ma50[k], ma200[k], ma50_prev[k], ma200_prev[k])))
            self.assertEqual((num_py, timing_py), (num, timing), msg=f"row {k} (python floats)")

    def test_stage3_flat_ma50_far_above_ma200(self):
        """MA50 flat, MA200 not rising, close >5% above MA200 is Stage 3 Topo,
        whatever the input types (the old `is False` test missed it for numpy)."""
        scalar = _load_scalar_stage_fn()
        args = (np.float64(110.0), np.float64(105.0), np.float64(100.0), np.float64(105.0), np.float64(100.0))
        self.assertEqual(scalar(*args)[0], 3)
        self.assertEqual(scalar(*(float(a) for a in args))[0], 3)
        code = minervini_stage_codes(*(np.array([a]) for a in args))[0]
        self.assertEqual(STAGE_LABELS[code], "Stage 3 Topo")
        legacy = minervini_stage_codes(*(np.array([a]) for a in args), legacy_stage3=True)[0]
        self.assertEqual(STAGE_LABELS[legacy], "Stage 1 Base")


class ForwardPaths(unittest.TestCase):
    def test_running_extremes(self):
        px = _ohlcv([10, 11, 9, 12, 10])
        p = forward_paths(px, horizon=3)
        # from t=0 (close 10): highs 11.11, 9.09, 12.12 -> running max
        np.testing.assert_allclose(np.exp(p["up"][0]), [11.11 / 10, 11.11 / 10, 12.12 / 10], rtol=1e-6)
        np.testing.assert_allclose(np.exp(p["down"][0]), [10.89 / 10, 8.91 / 10, 8.91 / 10], rtol=1e-6)
        np.testing.assert_allclose(np.exp(p["ret"][0]), [1.1, 0.9, 1.2], rtol=1e-6)
        # last row has no future
        self.assertTrue(np.isnan(p["up"][4]).all())
        # second-to-last row: only horizon 1 resolved
        self.assertTrue(np.isfinite(p["up"][3, 0]) and np.isnan(p["up"][3, 1]))


class FirstHit(unittest.TestCase):
    def test_orders(self):
        lt, ls = np.log(1.05), np.log(1 / 0.95)
        up = np.array([[0.06, 0.06], [0.0, 0.0], [0.06, 0.06], [0.01, 0.02]])
        dn = np.array([[0.0, -0.1], [-0.06, -0.06], [-0.06, -0.06], [-0.01, -0.02]])
        rt = np.array([[0.0, 0.0], [0.0, 0.0], [0.0, 0.0], [0.005, 0.015]])
        res, code = first_hit_outcome(up, dn, rt, lt, ls, 2)
        self.assertEqual(code.tolist(), [1, -1, -1, 0])  # same bar -> stop (conservative)
        self.assertAlmostEqual(res[0], lt)
        self.assertAlmostEqual(res[1], -ls)
        self.assertAlmostEqual(res[3], 0.015)


class NoLookAhead(unittest.TestCase):
    def test_features_ignore_future(self):
        rng = np.random.default_rng(1)
        close = 50 * np.exp(np.cumsum(rng.normal(0, 0.02, 700)))
        full = _ohlcv(close)
        cut = full.iloc[:500]
        f_full = build_features(full, full["Close"]).iloc[:500]
        f_cut = build_features(cut, cut["Close"])
        cols = [c for c in f_cut.columns]
        pd.testing.assert_frame_equal(f_full[cols], f_cut[cols])

    def test_analogs_resolved_before_asof(self):
        rng = np.random.default_rng(2)
        close = 30 * np.exp(np.cumsum(rng.normal(0.0002, 0.02, 1600)))
        a = prepare_asset("TEST3.SA", _ohlcv(close), {"b3": pd.Series(close, index=_ohlcv(close).index)})
        scale = np.ones(a.X.shape[1])
        pool = build_pool("equity", [a], scale)
        i = 1300
        asof = int(a.day[i])
        q = find_neighbours(pool, "TEST3.SA", a.X[i], float(a.sigma[i]), asof)
        self.assertIsNotNone(q)
        for z in ZS:
            self.assertTrue((pool.res_day[z][q.tk_rows[z]] <= asof).all())
            self.assertTrue((pool.res_day[z][q.pool_rows[z]] <= asof).all())
            self.assertTrue((pool.res_day[z][q.tk_valid[z]] <= asof).all())
        tp = touch_probs(pool, q, 0.05, 20)
        for d in ("up", "down"):
            for k in ("base", "base_vol", "knn_tk", "knn_pool", "blend"):
                self.assertTrue(0.0 <= tp[d][k] <= 1.0)


class Cleaning(unittest.TestCase):
    def test_unit_break_back_adjusted(self):
        close = [100.0] * 30 + [0.1] * 30  # quote unit changed 1000x
        df = _ohlcv(close)
        out, notes = clean_ohlcv(df, "XPTO11.SA", start="2000-01-01")
        self.assertAlmostEqual(out["Close"].iloc[0], 0.1)
        self.assertTrue(any("quebra" in n for n in notes))

    def test_real_crash_kept(self):
        close = [100.0] * 30 + [45.0] * 30  # -55% in one day (26/10/2026-like)
        out, _ = clean_ohlcv(_ohlcv(close), "XPTO3.SA", start="2000-01-01")
        self.assertAlmostEqual(out["Close"].iloc[0], 100.0)


class Wilson(unittest.TestCase):
    def test_bounds(self):
        lo, hi = wilson(0.5, 100)
        self.assertLess(lo, 0.5)
        self.assertGreater(hi, 0.5)
        self.assertAlmostEqual(lo, 0.4038, places=3)
        self.assertEqual(wilson(0.3, 0), (0.0, 1.0))


class StrategySearch13Test(unittest.TestCase):
    def test_order_fills(self):
        import pandas as pd
        from analysis.prob_engine import strategy_search13 as T
        # rows: opens under the limit; low under it; low only touches it (then day 2 goes under); never filled
        h = pd.DataFrame({"sigma": [0.02] * 4, "l0": [-0.01, -0.03, -0.005, -0.001],
                          "o1": [-0.03, 0.0, 0.0, 0.01], "l1": [-0.04, -0.025, -0.02, 0.0], "c1": [0.01, -0.01, 0.005, 0.02],
                          "o2": [0.0, 0.0, -0.005, 0.03], "l2": [0.0, 0.0, -0.03, 0.02], "c2": [0.0, 0.0, -0.01, 0.04],
                          "o3": [0.0] * 4, "l3": [0.0] * 4, "c3": [0.0, 0.0, 0.0, 0.05]})
        f, g = T.order(h, "lim10_rep")
        self.assertEqual(f.tolist(), [True, True, False, False])
        np.testing.assert_allclose(g, [0.04, 0.01, 0.0, 0.0], atol=1e-12)
        f, g = T.order(h, "lim10_2d_rep")
        self.assertEqual(f.tolist(), [True, True, True, False])
        np.testing.assert_allclose(g, [0.04, 0.01, 0.025, 0.02 - 0.04], atol=1e-12)
        f, g = T.order(h, "lim10_so")
        self.assertEqual(f.tolist(), [True, True, False, False])
        f, g = T.order(h, "abertura")
        self.assertTrue(f.all())
        np.testing.assert_allclose(g, [0.04, -0.01, 0.005, 0.01], atol=1e-12)
        f, g = T.order(h, "minima_rep")  # limit at the signal session's low
        self.assertEqual(f.tolist(), [True, False, True, False])  # row 2's low (-2.5%) stays above the signal's (-3%)
        np.testing.assert_allclose(g, [0.04, 0.0, 0.005 + 0.005, 0.0], atol=1e-12)
        self.assertEqual(len(T.ENTRIES), 21)


class StrategySearch14Test(unittest.TestCase):
    def test_rules_and_filters(self):
        import pandas as pd
        from analysis.prob_engine import strategy_search14 as T
        self.assertEqual(len(T.NEW_RULES), 8)
        self.assertEqual(T.plan_of("t24_movel_largo"), "movel15")
        self.assertEqual(T.plan_of("t24_parcial_movel"), "parcial_movel")
        self.assertEqual(T.plan_of("t24_movel_topo"), "movel")
        self.assertEqual(T.PAUSE["t24_movel_tudo"], "code_movel")
        # the trailing stop at 1.5 and 0.75 times the distance: a path that falls 3% after a rise of 1%
        path = np.array([[0.01, -0.02, -0.03, 0.0]])
        res15, code15 = T.S11.trailing(path, 1.5 * np.array([0.03]))
        res075, code075 = T.S11.trailing(path, 0.75 * np.array([0.03]))
        # 4.5% under the high of +1% is never reached: held to the end; 2.25% under it sells at -2%
        self.assertEqual((int(code15[0]), int(code075[0])), (0, -1))
        np.testing.assert_allclose([res15[0], res075[0]], [0.0, -0.02], atol=1e-12)


if __name__ == "__main__":
    unittest.main()


class StageRuleTest(unittest.TestCase):
    """The walk-forward stage pick may only use periods already resolved."""

    @staticmethod
    def _panel(n_periods, ret_of):
        from analysis.prob_engine import stage_rule_test as R
        rows = []
        dates = pd.bdate_range("2015-01-01", periods=n_periods * R.HOLD)[:: R.HOLD]
        for k in range(n_periods):
            for stage in (R.IDEAL, R.ATRASADO):
                for j in range(3):
                    rows.append({"date": dates[k], "period": k, "ticker": f"T{stage}{j}", "stage": stage,
                                 "dist_ma50": 0.0, "ret": ret_of(k, stage), "adv": 1e6, "ibov_ret": 0.0})
        return pd.DataFrame(rows)

    def test_adaptive_ignores_unresolved_period(self):
        from analysis.prob_engine import stage_rule_test as R
        k = 30
        # "atrasado" only wins in period k-1, whose return ends after the signal at k
        p = self._panel(k + 2, lambda m, s: 1.0 if (s == R.ATRASADO and m == k - 1) else (0.01 if s == R.IDEAL else 0.0))
        self.assertEqual(R.adaptive_choice(p, k), R.IDEAL)
        self.assertEqual(R.adaptive_choice(p, k + 1), R.ATRASADO)
        self.assertIsNone(R.adaptive_choice(p, R.MIN_TRAIN_PERIODS))

    def test_empty_rule_holds_universe(self):
        from analysis.prob_engine import stage_rule_test as R
        p = self._panel(3, lambda m, s: 0.02 if s == R.IDEAL else -0.01)
        p = p[p.stage == R.IDEAL].reset_index(drop=True)  # no "atrasado" at all
        long, _ = R.portfolios(p, adaptive=False)
        only = long[long.strategy == "so_atrasado"]
        uni = long[long.strategy == "universo"]
        self.assertTrue((only.n == 0).all())
        np.testing.assert_allclose(only.gross.to_numpy(), uni.gross.to_numpy())
        # first period buys everything: one-way cost on a full turnover
        self.assertAlmostEqual(float(uni.net.iloc[0]), 0.02 - R.COST_ONE_WAY)


class MomentumTest(unittest.TestCase):
    def test_momentum_skips_last_month_and_ignores_future(self):
        from types import SimpleNamespace
        from analysis.prob_engine import momentum_test as M
        rng = np.random.default_rng(1)
        close = 50 * np.exp(np.cumsum(rng.normal(0, 0.02, 400)))
        px = _ohlcv(close)
        m = M.momentum_frame({"X.SA": SimpleNamespace(cls="equity", px=px)})
        i = 300
        self.assertAlmostEqual(m.mom_12m[i], close[i - M.SKIP] / close[i - 252] - 1, places=10)
        self.assertAlmostEqual(m.mom_3m[i], close[i - M.SKIP] / close[i - 63] - 1, places=10)
        # changing the last month, or anything after the signal day, leaves it alone
        later = close.copy()
        later[i - M.SKIP + 1:] *= 3.0
        m2 = M.momentum_frame({"X.SA": SimpleNamespace(cls="equity", px=_ohlcv(later))})
        self.assertAlmostEqual(m2.mom_12m[i], m.mom_12m[i], places=10)

    def test_top_third_by_period(self):
        from analysis.prob_engine import momentum_test as M
        p = pd.DataFrame({"period": [0] * 6 + [1] * 6, "mom_3m": 0.0, "mom_6m": 0.0,
                          "mom_12m": [1, 2, 3, 4, 5, 6, 6, 5, 4, 3, 2, -1]})
        m = M.masks(p)
        self.assertEqual(p[m["top_12m"]].mom_12m.tolist(), [5, 6, 6, 5])
        self.assertEqual(p[m["bot_12m"]].mom_12m.tolist(), [1, 2, 2, -1])
        self.assertEqual(int(m["abs_12m"].sum()), 11)
        self.assertEqual(p[m["mid_12m"]].mom_12m.tolist(), [3, 4, 4, 3])

    def test_years_table_takes_median_per_year_and_leg(self):
        from analysis.prob_engine import momentum_test as M
        extra = pd.DataFrame({
            "grid": [0, 1, 2, 0, 1, 2, 0, 0],
            "metric": ["year_2020"] * 3 + ["ybot_2020"] * 3 + ["ymid_2021", "top_12m_full"],
            "value": [1.0, 3.0, 2.0, -4.0, -1.0, -2.0, 0.5, 9.0],
        })
        t = M.years_table(extra).set_index("year")
        self.assertEqual(t.loc[2020, "superior"], 2.0)
        self.assertEqual(t.loc[2020, "inferior"], -2.0)
        self.assertEqual(t.loc[2021, "meio"], 0.5)
        self.assertNotIn(9.0, t.to_numpy())


class GaFilterTest(unittest.TestCase):
    def test_bottom_third_is_ranked_across_all_stocks(self):
        from analysis.prob_engine import ga_filter_test as G, stage_rule_test as R
        # six stocks in one period; the two lowest-momentum ones are the bottom third
        p = pd.DataFrame({"period": 0, "mom_12m": [-0.5, -0.1, 0.0, 0.1, 0.2, 0.9],
                          "stage": [R.IDEAL, R.STAGE4, R.MOMENTUM, R.STAGE4, R.IDEAL, R.ATRASADO]})
        m = G.masks(p)
        self.assertEqual(m["ga_so_bot"].tolist(), [True, False, False, False, False, False])
        self.assertEqual(m["ga_sem_bot"].tolist(), [False, False, True, False, True, False])
        self.assertEqual(m["sem_bot_12m"].tolist(), [False, False, True, True, True, True])


class MomentumNowTest(unittest.TestCase):
    def test_today_ranking_matches_the_ga_filter(self):
        from types import SimpleNamespace
        import momentum_filter as MF
        from analysis.prob_engine.report import momentum_now
        rng = np.random.default_rng(3)
        n, k = 300, 18
        assets = {}
        for j in range(k):
            drift = (j - k / 2) * 0.0005
            close = 20 * np.exp(np.cumsum(rng.normal(drift, 0.01, n)))
            assets[f"S{j:02d}.SA"] = SimpleNamespace(cls="equity", px=_ohlcv(close))
        # a FII and the index are left out of the ranking
        assets["F11.SA"] = SimpleNamespace(cls="fii", px=_ohlcv(np.linspace(10, 30, n)))
        assets["^BVSP"] = SimpleNamespace(cls="equity", px=_ohlcv(np.linspace(10, 30, n)))
        rows = momentum_now(assets, class_of=lambda t: assets[t].cls)
        self.assertEqual(len(rows), k)
        self.assertEqual([r["rank"] for r in rows], list(range(1, k + 1)))
        series = {t: (a.px.index, a.px["Close"].to_numpy(float), a.cls) for t, a in assets.items()
                  if not t.startswith("^")}
        pcts = MF.momentum_percentiles(series, last_n=1)
        day = max(pcts)
        for r in rows:
            p = pcts[day][r["ticker"] + ".SA"]
            demoted = MF.demote_low_momentum_buy("buy", p)[0] == "hold"
            self.assertEqual(r["third"] == "inferior", demoted)
            self.assertEqual(r["pct"], int(np.floor(p * 100 + 0.5)))
        self.assertEqual(sum(r["third"] == "inferior" for r in rows), k // 3)
        self.assertEqual(sum(r["third"] == "superior" for r in rows), k // 3)
        mom = [r["mom_12m"] for r in rows]
        self.assertEqual(mom, sorted(mom, reverse=True))

    def test_today_ranking_uses_the_ga_classes(self):
        from types import SimpleNamespace
        from analysis.prob_engine.report import momentum_now
        rng = np.random.default_rng(4)
        assets = {f"S{j:02d}3.SA": SimpleNamespace(cls="equity", px=_ohlcv(20 * np.exp(np.cumsum(rng.normal(0, 0.01, 300)))))
                  for j in range(16)}
        # the engine calls Sanepar units an equity; ticker_metadata (and so ga_run.py) does not
        assets["SAPR11.SA"] = SimpleNamespace(cls="equity", px=_ohlcv(np.linspace(10, 30, 300)))
        tickers = {r["ticker"] for r in momentum_now(assets)}
        self.assertNotIn("SAPR11", tickers)
        self.assertEqual(len(tickers), 16)


class UnfinishedBarTest(unittest.TestCase):
    def _df(self, last):
        idx = pd.bdate_range(end=last, periods=5)
        return pd.DataFrame({"Close": np.arange(5.0)}, index=idx)

    def test_b3_bar_is_kept_only_after_the_close(self):
        from analysis.prob_engine.data import drop_unfinished_bar
        df = self._df("2026-12-18")
        during = pd.Timestamp("2026-12-18 11:53", tz="America/Sao_Paulo")
        after = pd.Timestamp("2026-12-18 19:00", tz="America/Sao_Paulo")
        self.assertEqual(drop_unfinished_bar(df, "PETR4.SA", during).index.max(), pd.Timestamp("2026-12-17"))
        self.assertEqual(drop_unfinished_bar(df, "^BVSP", during).index.max(), pd.Timestamp("2026-12-17"))
        self.assertEqual(drop_unfinished_bar(df, "PETR4.SA", after).index.max(), pd.Timestamp("2026-12-18"))
        # late at night in Sao Paulo it is already the next UTC day: B3 goes by local time
        night = pd.Timestamp("2026-12-18 22:30", tz="America/Sao_Paulo")
        self.assertEqual(drop_unfinished_bar(df, "PETR4.SA", night).index.max(), pd.Timestamp("2026-12-18"))

    def test_crypto_bar_of_the_utc_day_is_dropped(self):
        from analysis.prob_engine.data import drop_unfinished_bar
        df = self._df("2026-12-18")
        self.assertEqual(drop_unfinished_bar(df, "BTC-USD", pd.Timestamp("2026-12-18 23:59", tz="UTC")).index.max(),
                         pd.Timestamp("2026-12-17"))
        self.assertEqual(drop_unfinished_bar(df, "BTC-USD", pd.Timestamp("2026-12-19 00:30", tz="UTC")).index.max(),
                         pd.Timestamp("2026-12-18"))

    def test_unfinished_bar_never_reaches_the_cache(self):
        import tempfile
        from unittest import mock
        from analysis.prob_engine import data as D
        today = pd.Timestamp.now(tz="America/Sao_Paulo").tz_localize(None).normalize()
        df = pd.DataFrame({"Open": 1.0, "High": 1.0, "Low": 1.0, "Close": 1.0, "Volume": 1.0},
                          index=pd.DatetimeIndex([today - pd.Timedelta(days=1), today], name="Date"))
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(D, "_download_one", return_value=df), \
                mock.patch.object(D, "B3_FINAL_AFTER", (24, 0)):
            got = D.load_prices(["X.SA"], Path(tmp), refresh=True)["X.SA"]
            cached = pd.read_csv(Path(tmp) / "X.SA.csv", index_col="Date", parse_dates=True)
        self.assertEqual(got.index.max(), today - pd.Timedelta(days=1))
        self.assertEqual(cached.index.max(), today - pd.Timedelta(days=1))


class StopTest(unittest.TestCase):
    def _exits(self, o, h, low, dist, rr=None):
        from analysis.prob_engine.stop_test import exits
        a = lambda x: np.array([x], dtype=float)  # noqa: E731
        px, kind, j = exits(a(o), a(h), a(low), np.array([100.0]), np.array([dist]), rr)
        return px[0], int(kind[0]), int(j[0])

    def test_stop_exits_at_the_stop_or_at_a_gap_open(self):
        d = 0.1  # stop at 100 * e^-0.1 = 90.48
        stop = 100 * np.exp(-d)
        px, kind, j = self._exits([99, 98, 97], [100, 99, 98], [97, 89, 95], d)
        self.assertEqual((kind, j), (1, 1))
        self.assertAlmostEqual(px, stop)
        px, kind, _ = self._exits([99, 85, 97], [100, 88, 98], [97, 84, 95], d)
        self.assertEqual(kind, 1)
        self.assertEqual(px, 85.0)  # opened below the stop: out at the open

    def test_held_target_and_same_day_rules(self):
        d = 0.1
        px, kind, j = self._exits([99, 98, 97], [100, 99, 98], [97, 96, 95], d)
        self.assertEqual((kind, j), (0, 2))
        self.assertTrue(np.isnan(px))
        target = 100 * np.exp(0.2)
        px, kind, j = self._exits([101, 110, 97], [105, 125, 98], [99, 108, 95], d, rr=2.0)
        self.assertEqual((kind, j), (2, 1))
        self.assertAlmostEqual(px, target)
        # stop and target touched on the same day: counted as the stop
        _, kind, _ = self._exits([101, 100, 97], [105, 125, 98], [99, 80, 95], d, rr=2.0)
        self.assertEqual(kind, 1)

    def test_stopped_name_bought_again_counts_as_turnover(self):
        from analysis.prob_engine import stage_rule_test as R
        from analysis.prob_engine.stop_test import portfolio
        p = pd.DataFrame({
            "period": [0, 0, 1, 1], "date": pd.to_datetime(["2020-01-02"] * 2 + ["2020-02-03"] * 2),
            "ticker": ["A", "B", "A", "B"], "ret": [0.05, 0.02, 0.01, 0.03],
            "ret_s": [-0.04, 0.02, 0.01, 0.03], "how_s": [1, 0, 0, 0],
            "ibov_ret": [0.0, 0.0, 0.0, 0.0], "adv": [1.0, 1.0, 1.0, 1.0]})
        mask = pd.Series(True, index=p.index)
        plain = portfolio(p, mask)
        stopped = portfolio(p, mask, "ret_s", "how_s")
        self.assertAlmostEqual(plain.turnover.iloc[1], 0.0)
        self.assertAlmostEqual(stopped.turnover.iloc[1], 0.5)  # A was cash, bought back
        self.assertAlmostEqual(stopped.left.iloc[0], 0.5)
        self.assertAlmostEqual(stopped.net.iloc[0], (-0.04 + 0.02) / 2 - 1.0 * R.COST_ONE_WAY - 0.5 * R.COST_ONE_WAY)


class StrategySearchTest(unittest.TestCase):
    def test_residual_momentum_matches_a_direct_regression(self):
        from analysis.prob_engine.strategy_search import residual_momentum
        rng = np.random.default_rng(0)
        m = pd.Series(rng.normal(0, 0.01, 1200))
        r = 0.0003 + 1.2 * m + pd.Series(rng.normal(0, 0.015, 1200))
        t = 1100
        x = m.iloc[t - 21 - 756 + 1:t - 21 + 1].to_numpy()
        y = r.iloc[t - 21 - 756 + 1:t - 21 + 1].to_numpy()
        b, a = np.polyfit(x, y, 1)
        e = r.iloc[t - 251:t - 20].to_numpy() - a - b * m.iloc[t - 251:t - 20].to_numpy()
        self.assertAlmostEqual(residual_momentum(r, m).iloc[t], e.sum() / e.std(ddof=1), places=8)

    def test_alpha_t_and_holm(self):
        from scipy import stats
        from analysis.prob_engine.strategy_search import alpha_t, holm
        rng = np.random.default_rng(1)
        u = rng.normal(0.01, 0.05, 300)
        r = 0.002 + 0.7 * u + rng.normal(0, 0.02, 300)
        a, t, b = alpha_t(r, u)
        ref = stats.linregress(u, r)
        self.assertAlmostEqual(a, ref.intercept)
        self.assertAlmostEqual(t, ref.intercept / ref.intercept_stderr)
        self.assertAlmostEqual(b, ref.slope)
        self.assertTrue(np.isnan(alpha_t(u, u)[1]))  # the yardstick against itself has no t
        h = holm({"a": 0.004, "b": 0.03, "c": 0.02})
        self.assertEqual({k: v[1] for k, v in h.items()}, {"a": True, "b": True, "c": True})
        # once one fails, every larger p fails too, even under its own threshold
        h = holm({"a": 0.004, "b": 0.04, "c": 0.03})
        self.assertEqual({k: v[1] for k, v in h.items()}, {"a": True, "b": False, "c": False})
        self.assertAlmostEqual(h["a"][0], 0.05 / 3)
        self.assertAlmostEqual(h["c"][0], 0.05 / 2)
        self.assertAlmostEqual(h["b"][0], 0.05)

    def test_cash_periods_cost_turnover_and_earn_zero(self):
        from analysis.prob_engine import stage_rule_test as R
        from analysis.prob_engine.strategy_search import portfolio
        p = pd.DataFrame({"period": [0, 0, 1, 1, 2, 2], "ticker": ["A", "B"] * 3,
                          "date": pd.to_datetime(["2020-01-02"] * 2 + ["2020-02-03"] * 2 + ["2020-03-02"] * 2),
                          "ret": [0.02, 0.04, -0.10, -0.05, 0.03, 0.01]})
        out = portfolio(p, pd.Series(True, index=p.index), pd.Series({0: True, 1: False, 2: True}))
        self.assertEqual(out.turnover.tolist(), [1.0, 1.0, 1.0])
        self.assertAlmostEqual(out.net.iloc[1], -R.COST_ONE_WAY)
        self.assertAlmostEqual(out.net.iloc[0], 0.03 - R.COST_ONE_WAY)


class CashRateTest(unittest.TestCase):
    def test_cash_index_accrues_per_business_day_or_per_calendar_day(self):
        from analysis.prob_engine.rates import cash_index, period_cash
        days = pd.to_datetime(["2020-01-02", "2020-01-03", "2020-01-06", "2020-01-07"])
        cdi = cash_index(pd.Series([0.05, 0.05, 0.05, 0.05], index=days), per_day=True)
        self.assertAlmostEqual(cdi.loc["2020-01-02"], 1.0)
        self.assertAlmostEqual(cdi.loc["2020-01-06"], 1.0005 ** 2)  # Friday's rate pays once
        yearly = cash_index(pd.Series([3.6, 3.6], index=days[[0, 3]]), per_day=False)
        self.assertAlmostEqual(yearly.loc["2020-01-06"], (1 + 0.036 / 360) ** 4)  # the weekend accrues
        # a period runs from the close after the signal to `hold` sessions later
        cal = pd.DatetimeIndex(days)
        got = period_cash(cdi, cal, cal[:1], hold=2)
        self.assertAlmostEqual(got[0], cdi.loc["2020-01-07"] / cdi.loc["2020-01-03"] - 1)
        with self.assertRaises(ValueError):
            period_cash(cdi, cal, cal[1:2], hold=2)


class StrategySearch2Test(unittest.TestCase):
    def test_jensen_alpha_does_not_count_cash_as_skill(self):
        from analysis.prob_engine.strategy_search2 import metrics
        rng = np.random.default_rng(3)
        u = rng.normal(0.012, 0.06, 400)
        c = np.full(400, 0.008)  # about 10% a year, like the CDI
        mix = 0.6 * u + 0.4 * c  # 60% stocks, 40% cash: no skill at all
        m = metrics(mix, u, c)
        self.assertAlmostEqual(m["alpha"], 0.0, places=10)
        self.assertAlmostEqual(m["beta"], 0.6)
        self.assertAlmostEqual(m["alpha_raw"], 0.4 * 0.008 * 252 / 20)  # what the raw measure books
        same = metrics(mix, u, np.zeros(400))
        self.assertAlmostEqual(same["alpha"], same["alpha_raw"])

    def test_low_beta_momentum_sorts_momentum_within_the_low_beta_third(self):
        from analysis.prob_engine.strategy_search2 import rules
        n = 9
        p = pd.DataFrame({"period": 0, "date": pd.Timestamp("2020-06-01"), "ticker": list("abcdefghi"),
                          "beta": np.arange(n, dtype=float), "mom": [0.1, 0.3, 0.2, 0.9, 0.8, 0.7, 0.6, 0.5, 0.4],
                          "ret": 0.0})
        index = pd.Series(100.0, index=pd.bdate_range("2019-01-01", "2020-06-30"))
        got = rules(p, index)
        self.assertEqual(p.ticker[got["lowbeta"][0]].tolist(), ["a", "b", "c"])
        self.assertEqual(p.ticker[got["lowbeta_mom"][0]].tolist(), ["b"])  # best momentum of a, b, c
        self.assertEqual(p.ticker[got["mom"][0]].tolist(), ["d", "e", "f"])
        self.assertEqual(p.ticker[got["lowbeta_and_mom"][0]].tolist(), [])

    def test_cash_periods_earn_the_cash_rate(self):
        from analysis.prob_engine import stage_rule_test as R
        from analysis.prob_engine.strategy_search2 import portfolio
        p = pd.DataFrame({"period": [0, 0, 1, 1, 2, 2], "ticker": ["A", "B"] * 3,
                          "date": pd.to_datetime(["2020-01-02"] * 2 + ["2020-02-03"] * 2 + ["2020-03-02"] * 2),
                          "ret": [0.02, 0.04, -0.10, -0.05, 0.03, 0.01]})
        cash = pd.Series([0.01, 0.009, 0.008])
        out = portfolio(p, pd.Series(True, index=p.index), pd.Series({0: True, 1: False, 2: True}), cash)
        self.assertEqual(out.turnover.tolist(), [1.0, 1.0, 1.0])
        self.assertAlmostEqual(out.net.iloc[1], 0.009 - R.COST_ONE_WAY)
        self.assertEqual(out.cash.tolist(), [0.01, 0.009, 0.008])

    def test_holm_marks_for_four_candidates(self):
        from statistics import NormalDist
        from analysis.prob_engine.strategy_search import holm
        h = holm({k: 0.001 for k in "abcd"})
        need = sorted(round(NormalDist().inv_cdf(1 - v[0] / 2), 2) for v in h.values())
        self.assertEqual(need, [1.96, 2.24, 2.39, 2.5])


class StrategySearch3Test(unittest.TestCase):
    def test_dividend_column_and_adjusted_close_step_agree(self):
        from analysis.prob_engine.dividends import dividends, dividends_from_prices, trailing_yield
        idx = pd.bdate_range("2020-01-01", periods=6)
        close = pd.Series([100.0, 100, 98, 98, 99, 99], index=idx)
        # a dividend of 2 with ex-day on the third bar: every earlier adjusted close is scaled by 1 - 2/100
        adj = close * np.where(np.arange(6) < 2, 0.98, 1.0)
        df = pd.DataFrame({"close": close, "adj_close": adj, "dividend_yahoo": [0, 0, 2.0, 0, 0, 0]})
        d = dividends_from_prices(df)
        self.assertAlmostEqual(d.iloc[2], 2.0)
        self.assertEqual(float(d.drop(idx[2]).abs().sum()), 0.0)
        self.assertEqual(dividends(df).tolist(), [0, 0, 2.0, 0, 0, 0])
        self.assertAlmostEqual(trailing_yield(df).iloc[-1], 2.0 / 99)

    def test_rotation_keeps_holders_within_the_buffer(self):
        from analysis.prob_engine import strategy_search3 as S3
        tick = np.array([f"s{i:02d}" for i in range(30)])
        mom = np.linspace(1.0, 0.0, 30)  # s00 best ... s29 worst
        rows = np.arange(30)
        first = S3.rotation_pick(mom, tick, rows, set())
        self.assertEqual(tick[first].tolist(), [f"s{i:02d}" for i in range(10)])
        held = {"s15", "s25", "s03"}  # s15 is 16th (kept), s25 is 26th (sold), s03 is 4th
        got = set(tick[S3.rotation_pick(mom, tick, rows, held)])
        self.assertEqual(len(got), 10)
        self.assertIn("s15", got)
        self.assertNotIn("s25", got)
        self.assertEqual(got - {"s15"}, {f"s{i:02d}" for i in range(9)})

    def test_signals_look_only_backwards(self):
        from analysis.prob_engine.strategy_search3 import stock_signals
        idx = pd.bdate_range("2010-01-01", periods=900)
        rng = np.random.default_rng(0)
        c = pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.01, 900))), index=idx)
        lidx = pd.Series(np.cumsum(rng.normal(0, 0.01, 900)), index=idx)
        cash = pd.Series(np.linspace(1.0, 1.2, 900), index=idx)
        full = stock_signals(c, lidx, cash, None)
        cut = stock_signals(c.iloc[:800], lidx.iloc[:800], cash.iloc[:800], None)
        cols = ["beta", "mom", "mom6", "vol", "resid_mom", "ivol", "high52", "maxret", "strev", "ltrev", "season"]
        pd.testing.assert_frame_equal(full[cols].iloc[:800].reset_index(drop=True), cut[cols])
        i = 850
        self.assertAlmostEqual(full.ltrev.iat[i], c.iat[i - 252] / c.iat[i - 756] - 1)
        want = np.mean([c.iat[i - 252 * k + 21] / c.iat[i - 252 * k + 1] - 1 for k in (1, 2, 3)])
        self.assertAlmostEqual(full.season.iat[i], want)

    def test_pool_prices_are_divided_by_local_cash(self):
        from analysis.prob_engine.markets import _excess
        idx = pd.bdate_range("2020-01-01", periods=3)
        raw = pd.DataFrame({"Open": 10.0, "High": 11.0, "Low": 9.0, "Close": [10.0, 10.5, 11.0], "Volume": 5}, index=idx)
        cash = pd.Series([1.0, 1.05], index=[idx[0], idx[1]])  # the last value carries over
        got = _excess(raw, cash)
        self.assertEqual(got.Close.round(10).tolist(), [10.0, 10.0, round(11.0 / 1.05, 10)])
        self.assertEqual(got.Volume.tolist(), [5, 5, 5])


class StrategySearch4Test(unittest.TestCase):
    def test_weighted_alpha_with_unit_weights_is_alpha_t(self):
        from analysis.prob_engine import strategy_search as S
        from analysis.prob_engine.strategy_search4 import weighted_alpha
        rng = np.random.default_rng(3)
        X = rng.normal(0.01, 0.05, (2, 40))
        Y = 0.002 + 0.7 * X[:, None, :] + rng.normal(0, 0.02, (2, 3, 40))
        a, se = weighted_alpha(np.ones((40, 1)), X, Y)
        for g in range(2):
            for k in range(3):
                want_a, want_t, _ = S.alpha_t(Y[g, k], X[g])
                self.assertAlmostEqual(a[g, k, 0], want_a, places=12)
                self.assertAlmostEqual(a[g, k, 0] / se[g, k, 0], want_t, places=9)
        # a period drawn twice counts twice
        W = np.ones((40, 1))
        W[5, 0], W[6, 0] = 2.0, 0.0
        a2, _ = weighted_alpha(W, X, Y)
        keep = [i for i in range(40) if i != 6] + [5]
        want, _, _ = S.alpha_t(Y[0, 0, keep], X[0, keep])
        self.assertAlmostEqual(a2[0, 0, 0], want, places=12)

    def test_stationary_bootstrap_draws_n_periods_in_runs(self):
        from analysis.prob_engine.strategy_search4 import stationary_weights
        W = stationary_weights(50, 400, 6, np.random.default_rng(0))
        self.assertTrue((W.sum(0) == 50).all())
        self.assertAlmostEqual(float(W.mean()), 1.0)
        self.assertGreater(float((W == 0).mean()), 0.2)  # periods left out, others repeated

    def test_romano_wolf_rejects_only_the_strong_and_bh_is_monotone(self):
        from analysis.prob_engine.strategy_search4 import benjamini_hochberg, romano_wolf
        rng = np.random.default_rng(1)
        tb = rng.normal(0, 1, (6, 20000))
        t = np.array([5.0, 0.2, -1.0, 1.0, 2.0, 0.0])
        p_adj, bar = romano_wolf(t, tb)
        self.assertLess(p_adj[0], 0.01)
        self.assertTrue((p_adj[1:] > 0.05).all())
        marginal = (1 + (tb >= t[:, None]).sum(1)) / (1 + tb.shape[1])
        self.assertTrue((p_adj >= marginal - 1e-12).all())
        self.assertAlmostEqual(bar[0], np.quantile(tb.max(0), 0.95))
        self.assertAlmostEqual(bar[4], np.quantile(tb[1:].max(0), 0.95))  # the bar where the stepdown stopped
        self.assertEqual(bar[4], bar[1])
        q = benjamini_hochberg(np.array([0.001, 0.04, 0.03, 0.5]))
        self.assertTrue(np.allclose(q, [0.004, 0.04 * 4 / 3, 0.04 * 4 / 3, 0.5]))

    def test_rolling_max_drawdown(self):
        from analysis.prob_engine.strategy_search4 import rolling_max_drawdown
        rng = np.random.default_rng(2)
        c = 100 * np.exp(np.cumsum(rng.normal(0, 0.02, 60)))
        got = rolling_max_drawdown(c, 20)
        self.assertTrue(np.isnan(got[:19]).all())
        for i in (19, 33, 59):
            w = c[i - 19:i + 1]
            self.assertAlmostEqual(got[i], float((w / np.maximum.accumulate(w) - 1).min()))

    def test_new_signals_look_only_backwards(self):
        from analysis.prob_engine.strategy_search4 import stock_signals
        idx = pd.bdate_range("2010-01-01", periods=1400)
        rng = np.random.default_rng(4)
        c = pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.01, 1400))), index=idx)
        v = pd.Series(rng.integers(1000, 5000, 1400).astype(float), index=idx)
        lidx = pd.Series(np.cumsum(rng.normal(0, 0.01, 1400)), index=idx)
        cash = pd.Series(np.linspace(1.0, 1.3, 1400), index=idx)
        divs = pd.DataFrame({"close": c, "adj_close": c, "dividend_yahoo": np.where(np.arange(1400) % 250 == 0, 1.0, 0.0)}, index=idx)
        full = stock_signals(c, v, lidx, cash, divs)
        cut = stock_signals(c.iloc[:1300], v.iloc[:1300], lidx.iloc[:1300], cash.iloc[:1300], divs.iloc[:1300])
        cols = ["mom3", "mom9", "mom12", "mom_int", "fip_id", "clenow", "consist", "vol63", "beta_fp", "dbeta", "skew",
                "maxdd", "corr", "strev5", "season5", "adv20", "vol_ratio", "dist200", "golden", "breakout", "cash_mom",
                "divgrowth", "divyield"]
        pd.testing.assert_frame_equal(full[cols].iloc[:1300].reset_index(drop=True), cut[cols])
        i = 1350
        self.assertAlmostEqual(full.mom_int.iat[i], c.iat[i - 147] / c.iat[i - 252] - 1)
        want = np.mean([c.iat[i - 252 * k + 21] / c.iat[i - 252 * k + 1] - 1 for k in range(1, 6)])
        self.assertAlmostEqual(full.season5.iat[i], want)
        self.assertAlmostEqual(full.cash_mom.iat[i], cash.iat[i - 21] / cash.iat[i - 252] - 1)
        r21 = c / c.shift(21) - 1
        self.assertEqual(full.consist.iat[i], sum(float(r21.iat[i - 21 * k] > 0) for k in range(1, 12)))

    def test_partial_weights_earn_cash_and_pay_turnover(self):
        from analysis.prob_engine.strategy_search4 import run_rule
        p = pd.DataFrame({"period": [0, 0, 0, 1, 1, 1], "ticker": list("abcabc"),
                          "date": pd.to_datetime(["2020-01-01"] * 3 + ["2020-02-01"] * 3),
                          "ret": [0.10, 0.20, 0.30, -0.10, 0.0, 0.10]})
        groups = sorted(p.groupby("period").indices.items())
        rmaps = {k: dict(zip(p.ticker.to_numpy()[r], p.ret.to_numpy()[r])) for k, r in groups}
        picks = {0: {"a": 0.25, "b": 0.25}, 1: {"b": 0.5, "c": 0.5}}
        cash = pd.Series([0.01, 0.02])
        d, held = run_rule(p, groups, lambda k, rows, prev: picks[k], cash, 0.003, rmaps)
        self.assertAlmostEqual(d.gross.iat[0], 0.25 * 0.10 + 0.25 * 0.20 + 0.5 * 0.01)
        self.assertAlmostEqual(d.turnover.iat[0], 0.5)
        self.assertAlmostEqual(d.net.iat[1], 0.5 * 0.0 + 0.5 * 0.10 - (0.25 + 0.25 + 0.5) * 0.003)
        self.assertEqual(held[1], picks[1])

    def test_ridge_sees_only_periods_already_over(self):
        from analysis.prob_engine import strategy_search4 as S4
        rng = np.random.default_rng(5)
        rows = []
        for k in range(60):
            for s in range(12):
                f = rng.normal(size=len(S4.ML_FEATURES))
                rows.append({"period": k, "ticker": f"s{s}", "ret": 0.1 * f[0] + rng.normal(0, 0.05),
                             **dict(zip(S4.ML_FEATURES, f))})
        p = pd.DataFrame(rows)
        got = S4.ridge_scores(p)
        self.assertTrue(np.isnan(got[p.period < 37]).all())  # 36 finished periods are needed: 0..35 by period 37
        self.assertTrue(np.isfinite(got[p.period >= 37]).all())
        q = p.copy()
        q.loc[q.period >= 49, "ret"] = rng.normal(0, 1, int((q.period >= 49).sum()))
        self.assertTrue(np.allclose(S4.ridge_scores(q)[p.period <= 50], got[p.period <= 50], equal_nan=True))
        # it learns the feature that carries the return
        corr = np.corrcoef(got[p.period >= 37], p.mom[p.period >= 37])[0, 1]
        self.assertGreater(corr, 0.8)

    def test_overfitting_probability(self):
        from analysis.prob_engine.strategy_search4 import pbo
        rng = np.random.default_rng(6)
        x = rng.normal(0.01, 0.05, 320)
        noise = [{"x": x, "y": 0.8 * x + rng.normal(0, 0.03, (20, 320))} for _ in range(3)]
        self.assertTrue(0.25 < pbo(noise)["pbo"] < 0.75)
        y = 0.8 * x + rng.normal(0, 0.03, (20, 320))
        y[0] += 0.02  # one rule beats the others in every block
        self.assertLess(pbo([{"x": x, "y": y}])["pbo"], 0.05)


class TrackTest(unittest.TestCase):
    def _market(self):
        from types import SimpleNamespace
        cal = pd.bdate_range("2026-01-01", periods=60)
        a = pd.Series(np.linspace(100, 159, 60), index=cal)  # +1 a day
        b = pd.Series(100.0, index=cal)
        assets = {t: SimpleNamespace(px=pd.DataFrame({"Close": s})) for t, s in (("A.ST", a), ("B.ST", b))}
        return SimpleNamespace(name="Suécia", calendar=cal, assets=assets, cash=pd.Series(1.0, index=cal))

    def test_formations_every_20_sessions_and_never_rewritten(self):
        import tempfile
        from pathlib import Path
        from unittest import mock
        from analysis.prob_engine import track
        m = self._market()
        full = m.calendar
        picks = {"universo": {"A.ST": 0.5, "B.ST": 0.5}, "r1": {"A.ST": 0.5}}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(track.S4, "picks_at", return_value=(None, picks, {})):
            m.calendar = full[:15]
            log = track.update(m, ["r1"], Path(d))
            self.assertEqual(sorted(log.k.unique()), [0])
            self.assertEqual(pd.Timestamp(log.date.iloc[0]), full[14])
            m.calendar = full
            log = track.update(m, ["r1"], Path(d))
            self.assertEqual(sorted(log.k.unique()), [0, 1, 2])  # sessions 14, 34 and 54
            self.assertEqual(pd.Timestamp(log[log.k == 2].date.iloc[0]), full[54])
            again = track.update(m, ["r1"], Path(d))
            self.assertEqual(len(again), len(log))  # nothing new came due
            cash_rows = log[(log.rule == "r1") & (log.ticker == track.CASH)]
            self.assertTrue(np.allclose(cash_rows.weight, 0.5))

    def test_a_new_rule_joins_only_a_formation_whose_entry_is_unknown(self):
        import tempfile
        from pathlib import Path
        from unittest import mock
        from analysis.prob_engine import track
        m = self._market()
        full = m.calendar
        picks = {"universo": {"A.ST": 0.5, "B.ST": 0.5}, "r1": {"A.ST": 1.0}, "r2": {"B.ST": 1.0}}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(track.S4, "picks_at", return_value=(None, picks, {})):
            m.calendar = full[:15]
            track.update(m, ["r1"], Path(d))
            log = track.update(m, ["r1", "r2"], Path(d))  # same last close: r2 joins formation 0
            self.assertEqual(sorted(log[log.k == 0].rule.unique()), ["r1", "r2", "universo"])
            m.calendar = full[:16]
            picks["r3"] = {"A.ST": 1.0}
            log = track.update(m, ["r1", "r2", "r3"], Path(d))  # formation 0's entry is in the data now
            self.assertNotIn("r3", set(log.rule))
            m.calendar = full[:35]
            log = track.update(m, ["r1", "r2", "r3"], Path(d))
            self.assertEqual(sorted(log[log.k == 1].rule.unique()), ["r1", "r2", "r3", "universo"])

    def test_record_buys_at_the_next_close_and_pays_costs(self):
        from analysis.prob_engine import track
        m = self._market()
        cal = m.calendar
        log = pd.DataFrame([{"k": 0, "date": cal[10], "rule": "r1", "ticker": "A.ST", "weight": 1.0},
                            {"k": 1, "date": cal[30], "rule": "r1", "ticker": "B.ST", "weight": 1.0},
                            {"k": 0, "date": cal[10], "rule": "universo", "ticker": "B.ST", "weight": 1.0},
                            {"k": 1, "date": cal[30], "rule": "universo", "ticker": "B.ST", "weight": 1.0}])
        perf = track.performance(m, log).set_index(["rule", "k"])
        a = m.assets["A.ST"].px.Close
        first = perf.loc[("r1", 0)]
        self.assertEqual(first.status, "fechada")
        self.assertEqual(first.entry, cal[11])
        self.assertEqual(first.exit, cal[31])
        self.assertAlmostEqual(first.ret, a.iloc[31] / a.iloc[11] - 1 - 0.00275)
        second = perf.loc[("r1", 1)]
        self.assertEqual(second.status, "em curso")
        self.assertAlmostEqual(second.cost, 2 * 0.00275)  # sold A, bought B
        self.assertAlmostEqual(second.excess, second.ret - perf.loc[("universo", 1)].ret)
        pf, k = track.portfolio_of(log, "r1")
        self.assertEqual(k, 1)
        self.assertEqual(dict(zip(pf.ticker, pf.action)), {"B.ST": "comprar", "A.ST": "vender"})


class StrategySearch5Test(unittest.TestCase):
    def _cov(self, n=15, T=252, seed=8):
        from analysis.prob_engine.strategy_search5 import lw_cov
        rng = np.random.default_rng(seed)
        m = rng.normal(0, 0.01, (T, 1))
        X = m * rng.uniform(0.2, 1.5, n) + rng.normal(0, 0.012, (T, n))
        return lw_cov(X)

    def test_family_is_test14_plus_34(self):
        from analysis.prob_engine import strategy_search4 as S4
        from analysis.prob_engine import strategy_search5 as S5
        self.assertEqual(S5.RULES[:68], S4.RULES)
        self.assertEqual(len(S5.NEW), 34)
        self.assertEqual(len(set(S5.RULES)), 102)
        self.assertFalse(set(S5.CHECKS) & set(S5.RULES))
        self.assertEqual(len(S5.BEST5_POOL), 97)
        for r in S5.RULES + S5.CHECKS:
            self.assertIn(r, S5.LABELS)
            self.assertIn(r, S5.DETAIL)
            self.assertIn(r, S5.FAMILY)
            self.assertIn(r, S5.SEEN) if r in S5.RULES else None

    def test_capped_simplex_projection(self):
        from analysis.prob_engine.strategy_search5 import project_capped_simplex
        rng = np.random.default_rng(7)
        for cap in (1.0, 0.3, 0.1):
            for _ in range(50):
                v = rng.normal(0, 0.3, 12)
                w = project_capped_simplex(v, cap)
                c = max(cap, 1 / 12)
                self.assertAlmostEqual(float(w.sum()), 1.0, places=12)
                self.assertTrue((w >= 0).all() and (w <= c + 1e-12).all())
                free = (w > 1e-12) & (w < c - 1e-12)
                if free.any():  # one threshold: w = clip(v - tau, 0, cap)
                    tau = float((v[free] - w[free]).mean())
                    self.assertTrue(np.allclose(w, np.clip(v - tau, 0, c), atol=1e-10))

    def test_min_var_matches_a_general_solver(self):
        from scipy.optimize import minimize
        from analysis.prob_engine.strategy_search5 import min_var
        S_ = self._cov()
        for cap in (1.0, 0.15):
            w = min_var(S_, cap)
            res = minimize(lambda x: x @ S_ @ x, np.full(15, 1 / 15), jac=lambda x: 2 * S_ @ x, method="SLSQP",
                           bounds=[(0, cap)] * 15, constraints=[{"type": "eq", "fun": lambda x: x.sum() - 1}],
                           options={"ftol": 1e-16, "maxiter": 2000})
            self.assertAlmostEqual(float(w.sum()), 1.0, places=10)
            self.assertLessEqual(float(w.max()), cap + 1e-10)
            self.assertLessEqual(float(w @ S_ @ w), float(res.fun) * (1 + 1e-7))

    def test_ledoit_wolf_shrinks_toward_constant_correlation(self):
        from analysis.prob_engine.strategy_search5 import lw_cov
        rng = np.random.default_rng(9)
        X = rng.normal(0, 0.01, (60, 30)) + rng.normal(0, 0.01, (60, 1))
        S_ = lw_cov(X)
        sample = np.cov(X, rowvar=False, ddof=0)
        self.assertTrue(np.allclose(np.diag(S_), np.diag(sample)))
        self.assertTrue(np.allclose(S_, S_.T))
        self.assertGreater(float(np.linalg.eigvalsh(S_)[0]), 0)
        corr = lambda M: (M / np.sqrt(np.outer(np.diag(M), np.diag(M))))[np.triu_indices(30, 1)]
        self.assertLess(float(corr(S_).std()), 0.8 * float(corr(sample).std()))
        Y = rng.normal(0, 0.01, (20000, 5)) + rng.normal(0, 0.01, (20000, 1)) * np.arange(1, 6) / 3
        big = lw_cov(Y)
        self.assertTrue(np.allclose(big, np.cov(Y, rowvar=False, ddof=0), rtol=0.02, atol=1e-8))

    def test_max_div_beats_other_portfolios_and_caps(self):
        from scipy.optimize import minimize
        from analysis.prob_engine.strategy_search5 import cap_weights, max_div
        S_ = self._cov(seed=10)
        sd = np.sqrt(np.diag(S_))
        ratio = lambda w: float(w @ sd) / float(np.sqrt(w @ S_ @ w))
        w = max_div(S_)
        rng = np.random.default_rng(11)
        for _ in range(200):
            self.assertGreaterEqual(ratio(w) + 1e-9, ratio(rng.dirichlet(np.ones(15))))
        res = minimize(lambda x: -ratio(np.abs(x) / np.abs(x).sum()), np.full(15, 1 / 15), method="Nelder-Mead",
                       options={"maxiter": 40000, "xatol": 1e-10, "fatol": 1e-12})
        self.assertGreaterEqual(ratio(w) + 1e-6, -float(res.fun))
        capped = max_div(S_, 0.10)
        self.assertAlmostEqual(float(capped.sum()), 1.0, places=12)
        self.assertLessEqual(float(capped.max()), 0.10 + 1e-12)
        c = cap_weights(np.array([0.5, 0.3, 0.2, 0.0]), 0.4)
        self.assertTrue(np.allclose(c, [0.4, 0.36, 0.24, 0.0]))

    def test_erc_equalizes_risk_contributions(self):
        from analysis.prob_engine.strategy_search5 import erc
        S_ = self._cov(seed=12)
        w = erc(S_)
        rc = w * (S_ @ w)
        self.assertAlmostEqual(float(w.sum()), 1.0, places=12)
        self.assertTrue(np.allclose(rc, rc.mean(), rtol=1e-7))

    def test_hrp_splits_two_unrelated_blocks_in_half(self):
        from analysis.prob_engine.strategy_search5 import hrp
        block = 0.0004 * (0.5 * np.ones((3, 3)) + 0.5 * np.eye(3))
        S_ = np.zeros((6, 6))
        S_[:3, :3], S_[3:, 3:] = block, block
        w = hrp(S_)
        self.assertTrue((w > 0).all())
        self.assertAlmostEqual(float(w[:3].sum()), 0.5)
        self.assertAlmostEqual(float(w.sum()), 1.0)

    def test_one_factor_covariance(self):
        from analysis.prob_engine.strategy_search5 import one_factor_cov
        rng = np.random.default_rng(13)
        m = rng.normal(0, 0.01, 500)
        X = np.outer(m, [0.5, 1.0, 1.5]) + rng.normal(0, 0.01, (500, 3))
        S1 = one_factor_cov(X, m)
        mc, Xc = m - m.mean(), X - X.mean(0)
        vm = float(mc @ mc) / 500
        beta = Xc.T @ mc / 500 / vm
        self.assertTrue(np.allclose(np.diag(S1), (Xc ** 2).mean(0)))
        self.assertAlmostEqual(float(S1[0, 2]), vm * beta[0] * beta[2])

    def test_rotation_with_sizes_matches_test13_and_buffer(self):
        from analysis.prob_engine import strategy_search3 as S3
        from analysis.prob_engine.strategy_search5 import buffer_pick, rotation_pick
        rng = np.random.default_rng(14)
        mom = rng.normal(size=40)
        tick = np.array([f"s{i}" for i in range(40)])
        rows = np.arange(40)
        held = set(tick[rng.choice(40, 10, replace=False)])
        self.assertTrue(np.array_equal(rotation_pick(mom, tick, rows, held, 10, 20), S3.rotation_pick(mom, tick, rows, held)))
        pct = np.array([0.1, 0.3, 0.4, 0.45, 0.6, 0.9])
        t6 = np.array(list("abcdef"))
        got = buffer_pick(pct, t6, np.arange(6), {"c", "e"})
        self.assertEqual(list(t6[got]), ["a", "b", "c"])  # c stays within the half, e leaves, d never entered

    def test_new_signals_look_only_backwards(self):
        from analysis.prob_engine.strategy_search5 import stock_signals
        idx = pd.bdate_range("2010-01-01", periods=1400)
        rng = np.random.default_rng(15)
        c = pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.01, 1400))), index=idx)
        v = pd.Series(rng.integers(1000, 5000, 1400).astype(float), index=idx)
        lidx = pd.Series(np.cumsum(rng.normal(0, 0.01, 1400)), index=idx)
        cash = pd.Series(np.linspace(1.0, 1.3, 1400), index=idx)
        full = stock_signals(c, v, lidx, cash, None)
        cut = stock_signals(c.iloc[:1300], v.iloc[:1300], lidx.iloc[:1300], cash.iloc[:1300], None)
        cols = ["corr3d", "beta_dimson", "dcorr", "semivol", "es", "corr126", "corr504", "corr756"]
        pd.testing.assert_frame_equal(full[cols].iloc[:1300].reset_index(drop=True), cut[cols])
        i = 1350
        r = np.log(c).diff().to_numpy()
        m = lidx.diff().to_numpy()
        w = slice(i - 251, i + 1)
        self.assertAlmostEqual(full.es.iat[i], float(np.sort(r[w])[:13].mean()))
        self.assertAlmostEqual(full.semivol.iat[i], float(np.sqrt((np.minimum(r[w], 0) ** 2).mean())))
        cv = lambda a, b: float(np.cov(a, b, ddof=1)[0, 1])
        want = (cv(r[w], m[i - 252:i]) + cv(r[w], m[w]) + cv(r[i - 252:i], m[w])) / float(np.var(m[w], ddof=1))
        self.assertAlmostEqual(full.beta_dimson.iat[i], want, places=10)

    def test_blend_averages_weights_and_pays_on_their_changes(self):
        from analysis.prob_engine.strategy_search5 import blend
        dates = pd.to_datetime(["2020-01-01", "2020-02-01"])
        frame = lambda g: pd.DataFrame({"date": dates, "gross": g, "cash": [0.01, 0.01]}, index=[0, 1])
        ports = {"universo": frame([0.0, 0.0]), "a": frame([0.10, 0.0]), "b": frame([0.0, 0.20])}
        held = {"a": [{"x": 1.0}, {"x": 1.0}], "b": [{"y": 1.0}, {"x": 0.5}]}
        d, w, chosen = blend(ports, held, lambda i: ("a", "b"))
        self.assertEqual(w[0], {"x": 0.5, "y": 0.5})
        self.assertAlmostEqual(d.net.iat[0], 0.05 - 1.0 * 0.00275)
        self.assertEqual(w[1], {"x": 0.75})
        self.assertAlmostEqual(d.turnover.iat[1], 0.75)
        self.assertAlmostEqual(d.net.iat[1], 0.10 - 0.75 * 0.00275)
        self.assertEqual(chosen[0], "a,b")

    def test_learners_see_only_periods_already_over(self):
        from analysis.prob_engine import strategy_search5 as S5
        rng = np.random.default_rng(16)
        rows = []
        for k in range(60):
            for s in range(12):
                f = rng.normal(size=len(S5.ML_FEATURES))
                rows.append({"period": k, "ticker": f"s{s}", "beta": 1.0, "ret": 0.1 * f[0] + rng.normal(0, 0.05),
                             **dict(zip(S5.ML_FEATURES, f))})
        p = pd.DataFrame(rows)
        for fn in (S5.ridge_resid_scores, S5.ic_scores):
            got = fn(p)
            self.assertTrue(np.isnan(got[p.period < 37]).all())
            self.assertTrue(np.isfinite(got[p.period >= 37]).all())
            q = p.copy()
            q.loc[q.period >= 49, "ret"] = rng.normal(0, 1, int((q.period >= 49).sum()))
            self.assertTrue(np.allclose(fn(q)[p.period <= 50], got[p.period <= 50], equal_nan=True))
            corr = np.corrcoef(got[p.period >= 37], p.mom[p.period >= 37])[0, 1]
            self.assertGreater(corr, 0.6)


class StrategySearch6Test(unittest.TestCase):
    def test_rules_levels_and_labels(self):
        from analysis.prob_engine import strategy_search6 as S6
        self.assertEqual(len(S6.RULES), 26)
        self.assertEqual(len(set(S6.RULES)), 26)
        for r in S6.RULES:
            self.assertTrue(S6.label(r))
        tgt, stp = S6.levels(0.02)
        self.assertAlmostEqual(-np.expm1(-stp), 0.0856, places=4)
        self.assertAlmostEqual(np.expm1(tgt), 0.1959, places=4)

    def test_picks_take_the_top_after_the_filter_and_keep_cash(self):
        from analysis.prob_engine import strategy_search6 as S6
        g = pd.DataFrame({"ticker": list("abcdef"), "p_alvo": [0.9, 0.8, 0.7, 0.6, 0.5, 0.4],
                          "ev": [0.0, 0.1, 0.2, 0.3, 0.4, 0.5], "score": [1, 2, 3, 4, 5, 6],
                          "above": [False, True, True, True, False, True], "stage": [3, 3, 8, 4, 3, 1],
                          "ret": [0.10, 0.20, 0.30, 0.40, 0.50, 0.60], "code": [1, 0, -1, 1, 0, -1]})
        h, n = S6.picks(g, "palvo_todas_3")
        self.assertEqual((list(h.ticker), n), (["a", "b", "c"], 3))
        h, n = S6.picks(g, "palvo_mm200_3")
        self.assertEqual(list(h.ticker), ["b", "c", "d"])
        h, n = S6.picks(g, "ev_estagio_3")  # above and stage 3 or 4: b and d
        self.assertEqual(list(h.ticker), ["d", "b"])
        r, codes = S6.period_return(g, "ev_estagio_3", 0.01)
        self.assertAlmostEqual(r, (0.40 + 0.20) / 3 + 0.01 / 3)
        self.assertEqual(codes, [1, 0])
        h, n = S6.picks(g, "so_mm200")
        self.assertEqual((sorted(h.ticker), n), (["b", "c", "d", "f"], 4))
        h, _ = S6.picks(g, "metodo_todas_5")
        self.assertEqual(list(h.ticker), list("fedcb"))

    def test_trade_enters_at_the_next_close(self):
        from types import SimpleNamespace
        from analysis.prob_engine import strategy_search6 as S6
        from analysis.prob_engine.features import forward_paths
        n = 100  # forward_paths needs more bars than its horizon
        c = np.full(n, 100.0)
        c[12:] = 130.0  # the day after the entry the price jumps 30%
        px = pd.DataFrame({"High": c, "Low": c, "Close": c})
        p = forward_paths(px, 60)
        a = SimpleNamespace(up=p["up"], down=p["down"], ret=p["ret"], sigma=np.full(n, 0.02))
        code, ret, hold = S6.realized(a, 10)  # signal at row 10, entry at row 11 (100), target +19.6% touched
        tgt, _ = S6.levels(0.02)
        self.assertEqual(code, 1)
        self.assertAlmostEqual(ret, np.expm1(tgt) - S6.COST, places=6)
        self.assertAlmostEqual(hold, 0.30 - S6.COST, places=6)

    def test_plan_probs_match_the_report_and_rows_look_back(self):
        from analysis.prob_engine import report as RP
        from analysis.prob_engine import strategy_search6 as S6
        from analysis.prob_engine.engine import find_neighbours
        from analysis.prob_engine.features import first_hit_outcome
        assets, pool, scale, index, cash = S6.fake_market("Suécia", n_stocks=12)
        t, a = sorted(assets.items())[3]
        i = a.n - 400
        q = find_neighbours(pool, t, a.X[i] / scale, float(a.sigma[i]), int(a.day[i]))
        tgt, stp = S6.levels(float(a.sigma[i]))
        want = []
        for c in RP.components(pool, q, "blend", 20):
            up, dn, rt = RP.scaled_paths(pool, c, float(a.sigma[i]), 20)
            want.append(first_hit_outcome(up, dn, rt, tgt, stp, 20)[1])
        p_alvo, p_stop, _ = S6.plan_probs(pool, q, "blend", float(a.sigma[i]))
        self.assertAlmostEqual(p_alvo, np.mean([np.mean(w == 1) for w in want]))
        self.assertAlmostEqual(p_stop, np.mean([np.mean(w == -1) for w in want]))
        w = S6.prep("Suécia", assets, pool, scale)
        D = a.px.index[i]
        rows = S6.rows_for_date(w, D)
        self.assertTrue(rows and all(r[0] == D for r in rows))
        mine = [r for r in rows if r[1] == t][0]
        self.assertAlmostEqual(mine[2], p_alvo)


class StrategySearch7Test(unittest.TestCase):
    def test_rules_plans_and_labels(self):
        from analysis.prob_engine import strategy_search6 as S6
        from analysis.prob_engine import strategy_search7 as S7
        self.assertEqual((len(S7.NEW_RULES), len(S7.RULES), len(set(S7.RULES))), (34, 60, 60))
        self.assertEqual(S7.RULES[:26], S6.RULES)
        self.assertEqual((len(S7.PLANS), len(S7.ALT), S7.BASE in S7.ALT), (17, 16, False))
        for r in S7.RULES:
            self.assertTrue(S7.label(r))
        for p in S7.PLANS:
            self.assertTrue(S7.plan_label(p))
        sig = np.array([0.01, 0.02])
        tgt, stp = S7.plan_levels(S7.BASE, sig)
        for k, s in enumerate(sig):
            self.assertEqual((tgt[k], stp[k]), S6.levels(float(s)))
        tgt, stp = S7.plan_levels("fixo_8_20", sig)
        self.assertAlmostEqual(np.expm1(tgt[0]), 0.20)
        self.assertAlmostEqual(-np.expm1(-stp[1]), 0.08)
        tgt, stp = S7.plan_levels("k2_sem_alvo", sig)
        self.assertTrue(np.isinf(tgt).all() and np.isfinite(stp).all())
        self.assertTrue(all(np.isinf(x).all() for x in S7.plan_levels("segurar", sig)))

    def test_picks_keep_test16_and_add_the_new_scores(self):
        from analysis.prob_engine import strategy_search6 as S6
        from analysis.prob_engine import strategy_search7 as S7
        g = pd.DataFrame({"ticker": list("abcdef"), "p_alvo": [0.9, 0.8, 0.7, 0.6, 0.5, 0.4],
                          "ev": [0.0, 0.1, 0.2, 0.3, 0.4, 0.5], "score": [1, 2, 3, 4, 5, 6],
                          "sigma": [0.03, 0.01, 0.02, 0.04, 0.05, 0.06],
                          "mom12": [0.5, np.nan, 0.1, 0.2, 0.3, 0.4], "beta": [-1.0, -0.5, -0.9, -1.2, -0.7, -0.8],
                          "outro": [6, 5, 4, 3, 2, 1], "idx_up": True,
                          "above": [False, True, True, True, False, True], "stage": [3, 3, 8, 4, 3, 1],
                          "ret": [0.10, 0.20, 0.30, 0.40, 0.50, 0.60], "code": [1, 0, -1, 1, 0, -1]})
        for r in S6.RULES:
            want, n = S6.picks(g, r)
            got, m = S7.picks(g, r)
            self.assertEqual((list(got.ticker), m), (list(want.ticker), n))
        # the buying score: ranks of ev (f best), p_alvo (a best) and the shorter stop (b best)
        nota = ((g.ev.rank(pct=True) + g.p_alvo.rank(pct=True) + (-g.sigma).rank(pct=True)) / 3).to_numpy()
        want = list(g.ticker.to_numpy()[np.argsort(-nota, kind="stable")][:3])
        self.assertEqual(list(S7.picks(g, "nota_todas_3")[0].ticker), want)
        self.assertEqual(list(S7.picks(g, "risco_todas_3")[0].ticker), ["b", "c", "a"])
        self.assertEqual(list(S7.picks(g, "risco_mm200_3")[0].ticker), ["b", "c", "d"])
        self.assertEqual(list(S7.picks(g, "mom12_todas_5")[0].ticker), list("afedc"))  # b has no score
        self.assertEqual(list(S7.picks(g, "beta_todas_3")[0].ticker), ["b", "e", "f"])
        self.assertEqual(list(S7.picks(g, "evr_todas_3")[0].ticker), ["b", "c", "f"])  # b and c tie at 10: by ticker
        self.assertEqual(list(S7.picks(g, "combo_todas_3_ind")[0].ticker), list(S6.picks(g, "combo_todas_3")[0].ticker))
        h, n = S7.picks(g.assign(idx_up=False), "combo_todas_3_ind")
        self.assertEqual((len(h), n, S7.period_return(h, n, 0.01)), (0, 3, 0.01))
        h, n = S7.picks(g, "nota_estagio_5")  # above and stage 3 or 4: b and d
        self.assertAlmostEqual(S7.period_return(h, n, 0.01), (0.20 + 0.40) / 5 + 0.01 * 3 / 5)

    def test_each_plan_exits_where_it_should(self):
        from types import SimpleNamespace
        from analysis.prob_engine import strategy_search6 as S6
        from analysis.prob_engine import strategy_search7 as S7
        from analysis.prob_engine.features import forward_paths
        n = 100
        c = np.full(n, 100.0)
        c[12:] = 130.0  # the day after the entry the price jumps 30%
        px = pd.DataFrame({"High": c, "Low": c, "Close": c})
        p = forward_paths(px, 60)
        a = SimpleNamespace(up=p["up"], down=p["down"], ret=p["ret"], sigma=np.full(n, 0.02), day=np.arange(n) + 19000)
        df = pd.DataFrame({"date": [pd.Timestamp(np.datetime64(19010, "D"))], "ticker": ["x"], "sigma": [0.02]})
        out = S7.outcomes(df, {"x": a}).iloc[0]
        code, ret, hold = S6.realized(a, 10)
        self.assertEqual((out[f"code_{S7.BASE}"], out[f"ret_{S7.BASE}"]), (code, ret))
        self.assertEqual(out["code_segurar"], 0)
        self.assertAlmostEqual(out["ret_segurar"], hold)
        self.assertAlmostEqual(out["ret_k1_sem_alvo"], hold)
        self.assertEqual(out["code_fixo_8_20"], 1)
        self.assertAlmostEqual(out["ret_fixo_8_20"], 0.20 - S6.COST)

    def test_random_walk_and_index_flag(self):
        from analysis.prob_engine import strategy_search7 as S7
        rw = S7.random_walk(paths=20_000).set_index("plan")
        # a driftless walk reaches -1 deviation of 20 days about 30% of the time, +2 deviations about 4%
        self.assertTrue(0.25 < rw.loc["k1_rr2", "rw_stop"] < 0.35)
        self.assertTrue(0.02 < rw.loc["k1_rr2", "rw_hit"] < 0.06)
        self.assertGreater(rw.loc["k0.5_rr1", "rw_hit"], rw.loc["k2_rr3", "rw_hit"])
        idx = pd.Series(np.r_[np.linspace(100, 200, 300), np.linspace(200, 100, 100)],
                        index=pd.bdate_range("2020-01-01", periods=400))
        up = S7.index_up(idx)
        self.assertFalse(up.iloc[150])  # not enough sessions for the average
        self.assertTrue(up.iloc[299])
        self.assertFalse(up.iloc[399])


class StrategySearch8Test(unittest.TestCase):
    def test_rules_and_labels(self):
        from analysis.prob_engine import strategy_search7 as S7
        from analysis.prob_engine import strategy_search8 as S8
        self.assertEqual((len(S8.NEW_RULES), len(S8.RULES), len(set(S8.RULES))), (21, 81, 81))
        self.assertEqual(S8.RULES[:60], S7.RULES)
        for r in S8.RULES:
            self.assertTrue(S8.label(r))
        self.assertIn("inverso do risco", S8.label("mom12_todas_5_inv"))

    def test_weights_cash_and_earlier_rules(self):
        from analysis.prob_engine import strategy_search7 as S7
        from analysis.prob_engine import strategy_search8 as S8
        g = pd.DataFrame({"ticker": list("abcdef"), "p_alvo": [0.9, 0.8, 0.7, 0.6, 0.5, 0.4],
                          "ev": [0.0, 0.1, 0.2, 0.3, 0.4, 0.5], "score": [1, 2, 3, 4, 5, 6],
                          "sigma": [0.01, 0.02, 0.04, 0.01, 0.02, 0.04], "mom12": [0.6, 0.5, 0.4, 0.3, 0.2, 0.1],
                          "beta": 0.0, "outro": 0.0, "idx_up": True, "above": True, "stage": 3,
                          "ret": [0.10, 0.20, 0.30, 0.40, 0.50, 0.60], "code": [1, 0, -1, 1, 0, -1]})
        for rule in S7.RULES:  # the earlier rules: equal weights, the same return as test 17
            h, n, w = S8.picks(g, rule)
            got = float((w * h.ret).sum()) + (1 - w.sum()) * 0.01
            self.assertAlmostEqual(got, S7.period_return(*S7.picks(g, rule), 0.01))
        h, n, w = S8.picks(g, "mom12_todas_5_inv")  # a b c d e; weights 1/sigma: 4 2 1 4 2 over 13
        self.assertEqual(list(h.ticker), list("abcde"))
        np.testing.assert_allclose(w, np.array([4, 2, 1, 4, 2]) / 13)
        h, n, w = S8.picks(g, "mom12_todas_8")  # 6 stocks for 8 slots: 2 in cash
        self.assertEqual((len(h), n, round(float(w.sum()), 6)), (6, 8, 0.75))
        h, n, w = S8.picks(g, "mom12_todas_10_inv")
        self.assertAlmostEqual(float(w.sum()), 0.6)
        h, n, w = S8.picks(g.assign(above=[True, False, True, False, True, False]), "mom12_mm200_10")
        self.assertEqual((list(h.ticker), n), (list("ace"), 10))
        h, n, w = S8.picks(g.assign(idx_up=False), "combo_todas_10_ind")
        self.assertEqual((len(h), float(w.sum())), (0, 0.0))

    def test_exposure_scales_down_in_turbulence(self):
        from analysis.prob_engine import strategy_search8 as S8
        from analysis.prob_engine import stage_rule_test as R
        calm = np.tile([0.01, -0.01], 10)  # about 4% a year: fully invested
        wild = np.tile([0.10, -0.10], 10)  # about 37% a year: 15% / 37% invested
        e = S8.exposure(np.r_[calm, wild])
        self.assertTrue((e[:22] == 1).all())
        self.assertAlmostEqual(e[-1], 0.15 / (np.std(wild[-12:], ddof=1) * np.sqrt(R.PERIODS_PER_YEAR)))
        self.assertTrue(np.all(np.diff(e[21:33]) <= 1e-12))  # falls as the wild periods fill the window

    def test_history_per_stock(self):
        from analysis.prob_engine import strategy_search8 as S8
        g = pd.DataFrame({"ticker": list("abcdef"), "p_alvo": 0.5, "ev": 0.0, "score": 1.0, "sigma": 0.02,
                          "mom12": [0.6, 0.5, 0.4, 0.3, 0.2, 0.1], "beta": 0.0, "outro": 0.0, "idx_up": True,
                          "above": True, "stage": 3, "ret": [0.10, 0.20, 0.30, 0.40, 0.50, 0.60],
                          "code": [1, 0, -1, 1, 0, -1]})
        day2 = g.assign(mom12=g.mom12[::-1].values, ret=-g.ret)  # buys f e d c b, all losing
        df = pd.concat([g.assign(date="2020-01-02"), day2.assign(date="2020-01-03")], ignore_index=True)
        h = S8.history(df, "mom12_todas_5").set_index("ticker")
        self.assertEqual(sorted(h.index), list("abcdef"))
        self.assertEqual((int(h.n["a"]), int(h.n["c"]), int(h.n["f"])), (1, 2, 1))
        np.testing.assert_allclose(h.share[["a", "c", "f"]], [0.5, 1.0, 0.5])
        self.assertAlmostEqual(float(h["mean"]["a"]), 0.10)
        self.assertAlmostEqual(float(h["mean"]["c"]), 0.0)
        np.testing.assert_allclose(h.win[["a", "c", "f"]], [1.0, 0.5, 0.0])
        np.testing.assert_allclose(h.hit[["a", "c", "d"]], [1.0, 0.0, 1.0])
        np.testing.assert_allclose(h.stop[["a", "c", "f"]], [0.0, 1.0, 1.0])


class StrategySearch9Test(unittest.TestCase):
    def sg(self, **kw):
        base = {"mom": {"brasil": 0.20, "eua": 0.30, "ouro": 0.05}, "mom6": {"brasil": 0.10, "eua": 0.02, "ouro": 0.01},
                "cmom": 0.10, "cmom6": 0.05, "vol": {"brasil": 0.20, "eua": 0.10, "ouro": 0.20},
                "cov": np.diag([0.04, 0.01, 0.04]), "br63": 0.30, "top": [f"T{k}" for k in range(10)]}
        base.update(kw)
        return base

    def test_every_rule_spends_the_money_once(self):
        from analysis.prob_engine import strategy_search9 as S9
        self.assertEqual(len(S9.RULES), 15)
        for r in S9.RULES + S9.REFS:
            self.assertAlmostEqual(sum(S9.weights(r, self.sg()).values()), 1.0)
            self.assertTrue(S9.LABEL[r])

    def test_the_momentum_rules(self):
        from analysis.prob_engine import strategy_search9 as S9
        sg = self.sg()
        self.assertEqual(S9.weights("abs_br", sg), {"brasil": 1.0})
        self.assertEqual(S9.weights("gem", sg), {"eua": 1.0})
        self.assertEqual(S9.weights("gem3", sg), {"eua": 1.0})
        self.assertEqual(S9.weights("gem3_6m", sg), {"brasil": 1.0})
        w = S9.weights("top2", sg)  # eua and brasil, both above the CDI's 10%
        self.assertEqual(w, {"eua": 0.5, "brasil": 0.5})
        w = S9.weights("ts3", sg)  # gold (5%) under the CDI: its third in cash
        self.assertAlmostEqual(w["cdi"], 1 / 3)
        w = S9.weights("ts3_rp", sg)  # inverse risk 5, 10, 5 over 20; gold's 0.25 in cash
        self.assertAlmostEqual(w["eua"], 0.5)
        self.assertAlmostEqual(w["cdi"], 0.25)
        w = S9.weights("br_vt", sg)
        self.assertAlmostEqual(w["brasil"], 0.5)
        down = self.sg(mom={"brasil": 0.02, "eua": 0.05, "ouro": 0.30})
        self.assertEqual(S9.weights("abs_br", down), {"cdi": 1.0})
        self.assertEqual(S9.weights("gem", down), {"cdi": 1.0})
        self.assertEqual(S9.weights("gem3", down), {"ouro": 1.0})
        self.assertEqual(S9.weights("mom10_abs", down), {"cdi": 1.0})
        self.assertEqual(S9.weights("mom10_gem", sg), {"eua": 1.0})  # eua beats brasil
        up = self.sg(mom={"brasil": 0.40, "eua": 0.30, "ouro": 0.05})
        w = S9.weights("mom10_gem", up)
        self.assertEqual((len(w), w["s:T0"]), (10, 0.1))

    def test_costs_and_splice(self):
        from analysis.prob_engine import strategy_search9 as S9
        fwd = {"brasil": 0.05, "eua": 0.02, "ouro": -0.01, "cdi": 0.01}
        r = S9.period({"brasil": 0.5, "cdi": 0.5}, fwd, {"eua": 1.0})  # 0.5 bought, 1.0 sold
        self.assertAlmostEqual(r, 0.5 * 0.05 + 0.5 * 0.01 - S9.COST1 * 1.5)
        cal = pd.bdate_range("2020-01-01", periods=6)
        proxy = pd.Series([100, 101, 102, 103, 104, 105.0], index=cal)
        etf = pd.Series([50, 50, 50, 60, 66, 66.0], index=cal)
        out = S9.splice(proxy, etf, str(cal[3].date()), 0.0, cal)
        r = out.pct_change().round(6).tolist()
        self.assertAlmostEqual(r[1], 0.01)  # the proxy before the switch
        self.assertAlmostEqual(r[3], 0.2)  # the ETF from it
        self.assertAlmostEqual(r[4], 0.1)

    def test_signals_look_back_only(self):
        from analysis.prob_engine import strategy_search9 as S9
        cal, idx, cdi, stocks = S9.fake_assets()
        j = 2000
        a = S9.signals(cal, idx, cdi, stocks, j)
        idx2 = idx.copy()
        idx2.iloc[j + 1:] *= 3.0  # the future changes nothing
        b = S9.signals(cal, idx2, cdi, stocks, j)
        self.assertEqual(a["mom"], b["mom"])
        self.assertEqual(a["top"], b["top"])
        js = S9.signal_index(cal, 0)
        self.assertTrue((np.diff(js) == S9.Z).all())
        self.assertGreaterEqual(cal[js[0]], pd.Timestamp(S9.START))

    def test_history_counts_the_stock_part(self):
        from analysis.prob_engine import strategy_search9 as S9
        cal, idx, cdi, stocks = S9.fake_assets()
        end = "2009-12-31"
        cal = cal[cal <= end]
        args = (cal, idx.loc[:end], cdi.loc[:end], stocks.loc[:end])
        n_sig = sum(len(S9.signal_index(cal, off)) for off in range(S9.Z))
        always = S9.history(*args, rule="mom10")
        switch = S9.history(*args, rule="mom10_gem")
        for h in (always, switch):
            self.assertTrue(set(h.ticker) <= set(stocks.columns))
            np.testing.assert_allclose(h.share, h.n / n_sig)
            self.assertTrue(h.win.between(0, 1).all())
        self.assertLessEqual(int(always.n.sum()), 10 * n_sig)
        self.assertLess(int(switch.n.sum()), int(always.n.sum()))  # the switch is out of stocks some of the time



class StrategySearch10Test(unittest.TestCase):
    def g(self, **kw):
        g = pd.DataFrame({"ticker": list("abcdef"), "p_alvo": [0.9, 0.8, 0.7, 0.6, 0.5, 0.4], "score": [6, 5, 4, 3, 2, 1],
                          "ev": [0.01, 0.02, -0.02, -0.01, 0.03, -0.04], "sigma": [0.01, 0.02, 0.04, 0.01, 0.02, 0.04],
                          "mom12": [0.30, 0.05, 0.20, 0.01, 0.50, 0.40], "cash12": 0.10, "mkt_up": True,
                          "above": [True, True, False, True, True, True], "dip": [True, False, True, True, False, True],
                          "stage": 3, "ret": 0.0, "code": 0})
        return g.assign(**kw)

    def test_rules_and_labels(self):
        from analysis.prob_engine import strategy_search8 as S8
        from analysis.prob_engine import strategy_search10 as T
        self.assertEqual((len(T.NEW_RULES), len(T.RULES), len(set(T.RULES))), (29, 110, 110))
        self.assertEqual(T.RULES[:81], S8.RULES)
        self.assertNotIn("t20_sempre_atual", T.RULES)
        self.assertIn(T.CARD, S8.RULES)
        for r in T.NEW_RULES:
            c, p = T.parts(r)
            self.assertIn(c, T.CONDS)
            self.assertIn(p, T.PLANS)
            self.assertTrue(T.label(r))
        self.assertEqual(T.parts(T.CARD), ("sempre", "atual"))

    def test_conditions_pick_like_the_card(self):
        from analysis.prob_engine import strategy_search8 as S8
        from analysis.prob_engine import strategy_search10 as T
        g = self.g()
        h0, n0, w0 = S8.picks(g, T.CARD)
        for p in T.PLANS[1:]:  # the plan never changes the picks
            h, n, w = T.picks(g, f"t20_sempre_{p}")
            self.assertEqual((list(h.ticker), n), (list(h0.ticker), n0))
            np.testing.assert_allclose(w, w0)
        self.assertEqual(list(T.picks(g, "t20_mercado_largo")[0].ticker), list(h0.ticker))
        h, n, w = T.picks(g.assign(mkt_up=False), "t20_mercado_largo")
        self.assertEqual((len(h), n, float(w.sum())), (0, 5, 0.0))
        h, n, w = T.picks(g, "t20_acao_largo")  # 12 months above cash's 10%
        self.assertEqual(sorted(h.ticker), list("acef"))
        self.assertAlmostEqual(float(w.sum()), 4 / 5)
        self.assertEqual(sorted(T.picks(g, "t20_correcao_largo")[0].ticker), list("adf"))  # above and down in 5 sessions
        self.assertEqual(sorted(T.picks(g, "t20_motor_largo")[0].ticker), list("abe"))  # expected return above zero

    def test_support_levels(self):
        from analysis.prob_engine import strategy_search10 as T
        close, sigma, i = np.full(40, 100.0), np.full(40, 0.01), np.array([30])
        low = np.full(40, 99.0)
        low[25] = 95.0  # the lowest low of rows 11 to 30
        tgt, stp = T.support_levels(close, low, sigma, i)
        d = math.log(100.0) - math.log(95.0 * 0.995)
        np.testing.assert_allclose([stp[0], tgt[0]], [d, 2 * d])
        s = 0.01 * math.sqrt(20)
        self.assertAlmostEqual(float(T.support_levels(close, np.full(40, 99.9), sigma, i)[1][0]), 0.5 * s)  # floor
        low[20] = 50.0
        self.assertAlmostEqual(float(T.support_levels(close, low, sigma, i)[1][0]), 3.0 * s)  # cap

    def test_analog_levels(self):
        from types import SimpleNamespace as NS
        from analysis.prob_engine import strategy_search10 as T
        k = np.arange(1, 6, dtype=float)  # the analogs' highest highs 1 to 5 and lowest lows -1 to -5, in sigmas
        pool = NS(upn=np.repeat(k[:, None], T.Z, axis=1), downn=-np.repeat(k[:, None], T.Z, axis=1),
                  retn=np.zeros((5, T.Z)), sigma=np.ones(5))
        q = NS(tk_valid={T.Z: np.arange(5)}, tk_rows={T.Z: np.arange(3)}, pool_rows={T.Z: np.arange(2, 5)})
        tgt, stp = T.analog_levels(pool, q, "base_vol", 0.5)
        np.testing.assert_allclose([tgt, stp], [0.5 * np.quantile(k, 0.8)] * 2)
        tgt, stp = T.analog_levels(pool, q, "blend", 0.5)  # the mean of the two sets
        m = 0.5 * (np.quantile(k[:3], 0.8) + np.quantile(k[2:], 0.8)) * 0.5
        np.testing.assert_allclose([tgt, stp], [m, m])

    def test_history_uses_the_plan(self):
        from analysis.prob_engine import strategy_search10 as T
        g = self.g(ret_analogos_stop=[0.05, -0.02, 0.01, 0.03, -0.04, 0.02], code_analogos_stop=[0, -1, 0, 0, -1, 0])
        df = pd.concat([g.assign(date="2020-01-02"), g.assign(date="2020-01-03")], ignore_index=True)
        h = T.history(df, "t20_acao_analogos_stop").set_index("ticker")  # only a c e f beat cash over 12 months
        self.assertEqual(sorted(h.index), list("acef"))
        np.testing.assert_allclose(h["mean"][["a", "e"]], [0.05, -0.04])
        np.testing.assert_allclose(h.stop[["a", "e"]], [0.0, 1.0])
        np.testing.assert_allclose(h.share, 1.0)

    def test_market_flags(self):
        from analysis.prob_engine import strategy_search10 as T
        cal = pd.bdate_range("2020-01-01", periods=300)
        index = pd.Series(np.linspace(100, 130, 300), index=cal)
        cash = pd.Series(np.linspace(1.0, 1.2, 300), index=cal)
        f = T.market_flags(index, cash)
        self.assertFalse(f.mkt_up.iloc[:252].any())  # no 12 months yet
        self.assertTrue(f.mkt_up.iloc[-1])
        self.assertAlmostEqual(float(f.cash12.iloc[-1]), cash.iloc[-1] / cash.iloc[-253] - 1)
        self.assertFalse(T.market_flags(index, pd.Series(np.linspace(1.0, 1.5, 300), index=cal)).mkt_up.iloc[-1])


class StrategySearch11Test(unittest.TestCase):
    def g(self, **kw):
        g = pd.DataFrame({"ticker": list("abcdef"), "p_alvo": [0.9, 0.8, 0.7, 0.6, 0.5, 0.4], "score": [6, 5, 4, 3, 2, 1],
                          "ev": 0.01, "sigma": [0.01, 0.02, 0.04, 0.01, 0.02, 0.09], "mom12": [0.30, 0.25, 0.20, 0.15, 0.50, 0.40],
                          "cash12": 0.10, "mkt_up": True, "above": True, "dip": False, "stage": [3, 4, 3, 7, 4, 1],
                          "up5": [True, False, True, True, False, True], "topo": [0.9, 0.7, 0.8, 0.95, 0.6, 0.99],
                          "rs": [0.1, 0.5, 0.2, 0.3, 0.0, 0.4], "ret": 0.0, "code": 0})
        return g.assign(**kw)

    def test_rules(self):
        from analysis.prob_engine import strategy_search10 as S10
        from analysis.prob_engine import strategy_search11 as T
        self.assertEqual((len(T.NEW_RULES), len(T.RULES), len(set(T.RULES))), (8, 118, 118))
        self.assertEqual(T.RULES[:110], S10.RULES)
        self.assertIn(T.CARD, S10.RULES)
        for r in T.NEW_RULES:
            self.assertTrue(T.label(r))
        self.assertEqual((T.plan_of("t21_parcial"), T.plan_of("t21_movel"), T.plan_of("t21_rs")), ("parcial", "movel", "analogos_stop"))

    def test_conditions_and_skip(self):
        from analysis.prob_engine import strategy_search11 as T
        g = self.g()
        self.assertEqual(sorted(T.candidates(g, "t21_confirma").ticker), list("acdf"))
        self.assertEqual(sorted(T.candidates(g, "t21_estagio").ticker), list("abce"))
        self.assertEqual(sorted(T.candidates(g, "t21_topo").ticker), list("acdf"))
        self.assertNotIn("f", set(T.candidates(g, "t21_calmas").ticker))  # the most volatile tenth
        self.assertEqual(list(T.picks(g, "t21_rs")[0].ticker), list("bfdca"))
        h = T.picks(g, "t21_pausa", frozenset({"a"}))[0]
        self.assertNotIn("a", set(h.ticker))
        self.assertEqual(len(h), 5)

    def test_entry_fills(self):
        from analysis.prob_engine import strategy_search11 as T
        o1, l1, c1 = np.array([-0.03, 0.01, 0.01]), np.array([-0.04, -0.02, 0.0]), np.array([0.0, 0.01, 0.02])
        filled, gain = T.entry(o1, l1, c1, np.full(3, 0.01), 1.0)  # limit 1% under the close
        self.assertEqual(list(filled), [True, True, False])
        np.testing.assert_allclose(gain, [0.03, 0.02, 0.0])  # at the open below the limit; at the limit; not filled
        np.testing.assert_allclose(T.entry_return(np.array([0.0]), np.array([0.0])), [0.0], atol=1e-12)

    def test_trailing_stop(self):
        from analysis.prob_engine import strategy_search11 as T
        path = np.array([[0.02, 0.05, 0.015, 0.06], [-0.01, -0.06, 0.0, 0.0], [0.01, 0.02, 0.03, 0.04]])
        res, code = T.trailing(path, np.full(3, 0.03))
        np.testing.assert_allclose(res, [0.015, -0.06, 0.04])  # 0.05 then 0.015 <= 0.02; -0.06 <= -0.03; never
        self.assertEqual(list(code), [-1, -1, 0])


class StrategySearch12Test(unittest.TestCase):
    def sg(self, **kw):
        base = {"mom": {"brasil": 0.30, "eua": 0.20, "ouro": 0.05}, "cmom": 0.10, "top": [f"T{k}" for k in range(10)],
                "top121": ["T9", "T8", "T7", "T6", "T5"], "top_caixa": ["T0", "T1"],
                "vol5": {"T0": 0.01, "T1": 0.02, "T2": 0.01, "T3": 0.02, "T4": 0.04},
                "vol": {"brasil": 0.2, "eua": 0.1, "ouro": 0.2}}
        base.update(kw)
        return base

    def test_rules_and_switch(self):
        from analysis.prob_engine import strategy_search9 as S9
        from analysis.prob_engine import strategy_search12 as T
        self.assertEqual((len(T.RULES), len(set(T.RULES))), (20, 20))
        self.assertEqual(T.RULES[:15], S9.RULES[:15])
        sg = self.sg()
        self.assertEqual(T.weights("mom5_gem", sg), {f"s:T{k}": 0.2 for k in range(5)})
        self.assertEqual(sorted(T.weights("mom3_gem", sg)), [f"s:T{k}" for k in range(3)])
        self.assertEqual(T.weights("mom5_gem_121", sg), {f"s:T{k}": 0.2 for k in (9, 8, 7, 6, 5)})
        w = T.weights("mom5_gem_caixa", sg)  # two stocks beat the CDI: three fifths in the CDI
        self.assertAlmostEqual(w["cdi"], 0.6)
        w = T.weights("mom5_gem_inv", sg)  # 1/sigma: 100, 50, 100, 50, 25 over 325
        self.assertAlmostEqual(w["s:T0"], 100 / 325)
        self.assertAlmostEqual(sum(w.values()), 1.0)
        self.assertEqual(T.weights("mom5_gem", self.sg(mom={"brasil": 0.1, "eua": 0.3, "ouro": 0.0})), {"eua": 1.0})
        self.assertEqual(T.weights("mom5_gem", self.sg(mom={"brasil": 0.05, "eua": 0.02, "ouro": 0.0})), {"cdi": 1.0})
        self.assertEqual(T.weights("mom10_gem", dict(self.sg(), mom={"brasil": 0.05, "eua": 0.02, "ouro": 0.0})), {"cdi": 1.0})

class SinglePageTest(unittest.TestCase):
    def test_market_blocks_and_words(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("pages", REPO / "analysis/prob_engine/dashboard/pages.py")
        pages = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(pages)
        got = pages.mark('\n<li>a <b>x</b></li>\n<option value="1">u</option><br>\n<div><p>q</p></div>', "SE")
        self.assertEqual(got, '\n<li data-mk="SE" hidden>a <b>x</b></li>\n<option data-mk="SE" hidden value="1">u</option>'
                              '<br data-mk="SE" hidden>\n<div data-mk="SE" hidden><p>q</p></div>')
        page = pages.render('<p data-source="{{s}}_state tickers">{{cash}} e {{na}}</p>\n<!--b3-->\n<p>só B3</p>\n<!--/b3-->')
        self.assertIn("data-source='search4_state search5_state tickers'", page)  # attributes come out in single quotes
        self.assertIn("<span data-mk='B3'>CDI</span><span data-mk='SE' hidden>juro do Riksbank</span>", page)
        self.assertIn("<p data-mk='B3'>só B3</p>", page)
        self.assertNotIn('"', page.split("<script")[0])
        full = pages.render((REPO / "analysis/prob_engine/dashboard/page.html").read_text(encoding="utf-8"))
        self.assertNotIn("{{", full)
