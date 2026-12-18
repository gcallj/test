"""Tests for momentum_filter.py, the 12-month momentum gate on the GA's BUYs."""

import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

import momentum_filter as mf  # noqa: E402


def _walk(seed, n=400, start=50.0):
    rng = np.random.default_rng(seed)
    return start * np.exp(np.cumsum(rng.normal(0, 0.02, n)))


class MomentumValue(unittest.TestCase):
    def test_skips_last_month(self):
        c = _walk(0)
        i = 350
        self.assertAlmostEqual(mf.momentum_12_1(c, i), c[i - 21] / c[i - 252] - 1, places=12)

    def test_needs_a_year_of_history(self):
        c = _walk(1)
        self.assertTrue(np.isnan(mf.momentum_12_1(c, 251)))
        self.assertTrue(np.isfinite(mf.momentum_12_1(c, 252)))


class Percentiles(unittest.TestCase):
    def _series(self, n_eq=20, extra=None):
        dates = pd.bdate_range("2025-01-01", periods=400)
        s = {f"E{k}.SA": (dates, _walk(10 + k), "equity") for k in range(n_eq)}
        s.update(extra or {})
        return dates, s

    def test_only_equities_are_ranked(self):
        dates, s = self._series(extra={
            "HGLG11.SA": (pd.bdate_range("2025-01-01", periods=400), _walk(99), "fii"),
            "BTC-USD": (pd.bdate_range("2025-01-01", periods=400), _walk(98), "crypto"),
        })
        p = mf.momentum_percentiles(s, last_n=5)
        day = p[dates[-1]]
        self.assertEqual(len(day), 20)
        self.assertNotIn("HGLG11.SA", day)
        self.assertNotIn("BTC-USD", day)
        self.assertEqual(len(p), 5)

    def test_too_few_stocks_means_no_ranking(self):
        dates, s = self._series(n_eq=mf.MIN_RANKED - 1)
        self.assertEqual(mf.momentum_percentiles(s, last_n=3), {})

    def test_same_ranking_as_the_study(self):
        """The production percentile must match the one the backtest used
        (analysis/prob_engine/momentum_test.py, pandas rank(pct=True))."""
        from analysis.prob_engine import momentum_test as M
        dates, s = self._series()
        assets = {t: SimpleNamespace(cls="equity", px=pd.DataFrame({"Close": c}, index=d)) for t, (d, c, _) in s.items()}
        study = M.momentum_frame(assets)
        last = study[study.date == dates[-1]].set_index("ticker").mom_12m.rank(pct=True)
        prod = mf.momentum_percentiles(s, last_n=1)[dates[-1]]
        for t, v in last.items():
            self.assertAlmostEqual(prod[t], v, places=12)

    def test_lookup_by_date(self):
        dates, s = self._series()
        p = mf.momentum_percentiles(s, last_n=2)
        self.assertIsNotNone(mf.percentile_for(p, "E3.SA", dates[-1] + pd.Timedelta(hours=18)))
        self.assertIsNone(mf.percentile_for(p, "E3.SA", dates[-10]))
        self.assertIsNone(mf.percentile_for(p, "NOPE.SA", dates[-1]))


class Demote(unittest.TestCase):
    def test_bottom_third_buy_becomes_hold(self):
        sig, why = mf.demote_low_momentum_buy("buy", 0.30)
        self.assertEqual(sig, "hold")
        self.assertIn("percentil 30", why)

    def test_other_cases_are_left_alone(self):
        self.assertEqual(mf.demote_low_momentum_buy("buy", 0.34), ("buy", ""))
        self.assertEqual(mf.demote_low_momentum_buy("buy", None), ("buy", ""))
        self.assertEqual(mf.demote_low_momentum_buy("hold", 0.05), ("hold", ""))
        self.assertEqual(mf.demote_low_momentum_buy("sell", 0.05), ("sell", ""))

    def test_switch_off(self):
        with mock.patch.dict(os.environ, {"GA_MOMENTUM_FILTER": "0"}):
            self.assertFalse(mf.enabled())
            self.assertEqual(mf.demote_low_momentum_buy("buy", 0.10), ("buy", ""))
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("GA_MOMENTUM_FILTER", None)
            self.assertTrue(mf.enabled())


class StoreAdapter(unittest.TestCase):
    def test_reads_store_arrays(self):
        dates = pd.bdate_range("2025-01-01", periods=300)
        # PayloadStore keeps dates as int64 nanoseconds (datetime64[ns] view)
        ns = np.asarray(dates, dtype="datetime64[ns]").view(np.int64)
        arrays = {"A.SA": {"dates": ns, "close": _walk(3, 300).astype(np.float32)}}
        store = SimpleNamespace(get_ticker_arrays=lambda t: arrays[t])
        out = mf.store_series(store, ["A.SA"], lambda t: {"asset_class": "equity"})
        d, c, cls = out["A.SA"]
        self.assertTrue((d == dates).all())
        self.assertEqual(c.dtype, np.float64)
        self.assertEqual(cls, "equity")


class GaRunWiring(unittest.TestCase):
    """ga_run.py cannot be imported here (Colab, numba, deap): check the gate
    sits after the operational gate and before the signal is final."""

    def test_gate_order(self):
        src = (REPO / "ga_run.py").read_text()
        op = src.index("sig, _op_gate_reason = enforce_operational_buy_gate(")
        mom = src.index("momentum_filter.demote_low_momentum_buy(sig, _mom12_pct)")
        final = src.index("final_sig = sig", op)
        self.assertLess(op, mom)
        self.assertLess(mom, final)
        self.assertIn('"momento_12m_pct":', src)


if __name__ == "__main__":
    unittest.main()
