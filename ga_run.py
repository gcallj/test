# -*- coding: utf-8 -*-
"""
GA + Walk-Forward ML (OOS) + Intraday (OHLC) Backtest  â€” v2 (fixed outputs)
============================================================================

Fixes vs previous version:
1) APPLY "best buy" / "best sell" now uses **next-day OHLC** (i+1) as intended.
   - Signal is computed at end of day i (close), and the suggested order is for day i+1.
   - Columns:
        signal_eod          : signal decided at close(i)
        next_day_filled     : whether the limit would be filled on day i+1
        best_buy_value      : filled price (NaN if not filled)
        best_sell_value     : filled price (NaN if not filled)
        entry_ref_price     : best_* if filled else open(i+1) (optional reference)
        stop/take levels are computed from entry_ref_price.

2) "Score & signal in Excel not working" (all holds / all best_buy == close):
   - We compute suggested entry for next day and keep fallback values for rows without next-day data.

3) Too many tickers with 0 trades (TEret=0):
   - GA fitness penalizes strategies with very low trades/exposure (prevents "do nothing" winning).
   - GA search ranges for enter_abs are made more permissive (lower thresholds).

4) Cleaner & richer metrics:
   - WF: AUC mean/std, ACC mean, PR-AUC mean, logloss, brier.
   - Trading: return/mdd/sharpe/trades/exposure/win_rate/avg_trade for GA and TEST.
   - Period print per ticker: train/test date ranges.

Expected columns in HISTORY_CSV:
- Date, ticker, open, high, low, close
- plus numeric feature columns.

Outputs:
- CSV: apply_last_{APPLY_DAYS}d__H{FWD_H}.csv
- XLSX: summary_latest + apply_last_{APPLY_DAYS}d

NOTE
- This is research/backtest code. Not financial advice.

Author: ChatGPT (generated)
"""

import sys
import types

# Mock google.colab to avoid errors in Codespaces
if 'google.colab' not in sys.modules:
    mock_colab = types.ModuleType('google.colab')
    mock_drive = types.ModuleType('google.colab.drive')
    mock_drive.mount = lambda *args, **kwargs: print("[INFO] google.colab drive.mount ignorado no Codespaces")
    mock_colab.drive = mock_drive
    sys.modules['google.colab'] = mock_colab
    sys.modules['google.colab.drive'] = mock_drive

from google.colab import drive
drive.mount("/content/drive")

import math
import random
import time
from collections import defaultdict
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
import pandas as pd

try:
    from ticker_metadata import get_ticker_meta, get_segment_for_tickers
except ImportError:
    def get_ticker_meta(ticker):
        t = ticker.strip().upper()
        if t.endswith("-USD"): return {"asset_class": "crypto", "sector": "crypto", "segment_key": "crypto"}
        if t.endswith("11.SA"): return {"asset_class": "fii", "sector": "fii", "segment_key": "fii"}
        return {"asset_class": "equity", "sector": "other_equity", "segment_key": "other_equity"}
    def get_segment_for_tickers(tickers):
        return {t: get_ticker_meta(t)["segment_key"] for t in tickers}
import os
import json
import gc
import multiprocessing
from concurrent.futures import ProcessPoolExecutor
import matplotlib.pyplot as plt

# --- Modular GA pipeline imports ---
from payload_store import PayloadStore, build_window_plans
import momentum_filter
from ga_run_modular_final import run_global_ga_two_stage
from auto_tune import AutoTuner

try:
    from deap import base, creator, tools, algorithms
except ImportError:
    base = creator = tools = algorithms = None

from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.model_selection import TimeSeriesSplit
from sklearn.metrics import roc_auc_score, accuracy_score, log_loss, brier_score_loss
from scipy.stats import spearmanr, pointbiserialr
from sklearn.feature_selection import mutual_info_classif
from numba import njit


# ==============================================================================
# 0) CONFIG
# ==============================================================================
HISTORY_CSV_PATH = "./output/history_consolidated.parquet"
ETL_PARQUET_PATH = "./output/data/expanded_stock_reduced.parquet"
MERGE_ETL_FEATURES = True
OUTPUT_DIR       = "./"

DATE_COL   = "Date"
TICKER_COL = "ticker"

OPEN_COL  = "open"
HIGH_COL  = "high"
LOW_COL   = "low"
CLOSE_COL = "close"

ONLY_SA    = False  # replaced by ALLOWED_SUFFIXES
ALLOWED_SUFFIXES = (".SA", "-USD")  # .SA = Brasil equities/FIIs, -USD = crypto
LONG_ONLY  = True

APPLY_DAYS = 5
FWD_H = 5
TARGET_RET_THRESHOLD = 0.015  # classify only meaningful +1.5% moves
TARGET_ATR_MULT = 0.75        # optional ATR-scaled threshold (effective threshold = max(ret, ATR*mult))

# Regime filter (MA200)
MA_WINDOW = 200
USE_MA_SLOPE_FILTER = False
MA_SLOPE_LOOKBACK = 10  # shorter lookback for more responsive regime detection
MA_SLOPE_EPS = 0.0
REQUIRE_MA_FOR_ENTRY = False
REQUIRE_MA_FOR_SELL_MA = False

# Z-score (normalizes score_full)
EV_CLIP = 5.0
EV_EMA_SPAN = 3

# Probability-to-direction scaling (higher = sharper separation near 0.5)
PROB_DIRECTION_SCALE = 4.0

# ATR
ATR_WINDOW = 14
ATR_MIN_PERIODS = 14
ATR_EPS = 1e-12

# GA ranges
ATR_MULT_RANGE = (1.5, 3.5)
RR_MULT_RANGE  = (1.5, 4.0)  # wider RR to pursue larger trend-following payoffs

# Volume / liquidity filter (v5)
MIN_VOL_FIN_DAILY = 200_000  # R$200k/dia — focus on liquid tickers to save memory during GA

# Apply output constraints
MIN_STOP_PCT = 0.02       # 2% minimum stop (avoids unrealistic tight stops)
MIN_RR_RATIO = 1.5        # Minimum risk-reward ratio

# Minervini Stage gate (opcional, via env var)
# "off"       = no gate (default, backward compatible)
# "soft"      = attenuate score_matrix by 50% in Stage 3/4/2atrasado bars
# "aggressive"= zero score_matrix in bars not in Stage 2 ideal/momentum/pullback
# "negative"  = zero score_matrix in Stage 4 Queda bars only
GA_STAGE_GATE = os.environ.get("GA_STAGE_GATE", "off").lower()

# Fitness alpha-focus mode (opcional, via env var)
# "off" (default) = pesos da fitness como antes (1.8 excess, clip -1.0)
# "on"            = aumenta peso excess para 2.5x, afrouxa clip para -2.5
# Objetivo: forcar o GA a buscar genoma que reduz underperformance vs B&H
GA_ALPHA_FOCUS = os.environ.get("GA_ALPHA_FOCUS", "off").lower() == "on"
MIN_BUY_CONFIDENCE = 38.0 # Lowered from 50 to allow more buy signals while maintaining quality gate

# Friction — custos realistas Brasil
# Corretagem: R$7.00 por ordem (compra + venda = R$14 round-trip)
BROKERAGE_PER_ORDER = 7.00     # R$ por ordem
DEFAULT_POSITION_SIZE = 5000.0 # R$ posicao tipica para calculo de custo %
# B3 fees: emolumentos + liquidacao ≈ 0.0325% por operacao (compra+venda)
B3_FEES_PCT = 0.000325 * 2    # 0.065% round-trip
# Slippage estimado
SLIPPAGE_BPS = 10.0           # 0.10% por lado
# IR: 15% sobre lucro liquido (swing trade), 20% day trade
IR_SWING_PCT = 0.15
# Custo total por trade (round-trip):
#   corretagem: 2*7/5000 = 0.28%
#   B3: 0.065%
#   slippage: 0.20%
#   total: ~0.55% (sem IR)
COST_PER_TRADE_PCT = (2 * BROKERAGE_PER_ORDER / DEFAULT_POSITION_SIZE) + B3_FEES_PCT + (2 * SLIPPAGE_BPS / 10000)

MIN_PRICE     = 0.01
CAP_DAILY_RET = 0.30
CAP_TRADE_RET = 3.00

ONE_YEAR_DAYS = 252
GA_WF_TRAIN_YEARS = 3
GA_WF_TEST_DAYS = 126
GA_WF_STEP_DAYS = 126
LAMBDA_MDD_1Y = 0.70
MAX_EXPOSURE_1Y = 0.70

# GA hyperparams (reduce for speed)
RANDOM_SEED = 42
GA_POP_SIZE = 100
GA_NGEN     = 40
GA_CX_PB    = 0.70
GA_MUT_PB   = 0.40
GA_TOURN    = 3
EARLY_STOP  = 10
GA_WF_SPLITS = 3
GA_MUT_SIGMA_START = 0.14
GA_MUT_SIGMA_END = 0.04
GA_GENE_MUT_PB_START = 0.25
GA_GENE_MUT_PB_END = 0.08
GA_HOF_SIZE = 5
GA_MIN_TRADES_PER_FOLD = 15
GA_OVERTRADING_TRADES_PER_FOLD = 150
GA_FOLD_STABILITY_PENALTY = 2.8
GA_MIN_TRADES_FOR_SIGNIFICANCE = 15

# ML (walk-forward)
WF_SPLITS = 5
ML_RECENCY_HALF_LIFE = 252
ML_RET_CAP = 0.30          # cap fwd return before ATR-normalization
ML_MIN_TRAIN = 260
SCORE_LOOKBACK = 504

# Calibrate score_ev using realized forward-return feedback (per ticker)
USE_RETURN_FEEDBACK_CALIBRATION = True
RETURN_FEEDBACK_BLEND = 0.70
RETURN_FEEDBACK_BLEND_MAX = 0.10
RETURN_FEEDBACK_MIN_ROWS = 300
RETURN_FEEDBACK_BINS = 10
RETURN_FEEDBACK_MIN_IC = 0.04
RETURN_FEEDBACK_TARGET_IC = 0.08
RETURN_FEEDBACK_BIN_SHRINK = 80.0

# Feature selection
MIN_ROWS_TICKER = 220  # reduced from 350 to include newer/crypto tickers (MA200 needs ~200)
MIN_FEAT_NONNA_FRAC = 0.60
MIN_FEAT_STD = 1e-12
MIN_VALID_SAMPLES_FOR_CORRELATION = 30
MAX_FEATURES = 60  # per-ticker Spearman-ranked features; increased from 40 to leverage richer ETL feature pool (~189 candidates)
FEAT_DEDUP_CORR_THRESH = 0.80  # max pairwise |r| allowed between selected features (greedy dedup)
BINARY_NUNIQUE_THRESH = 3      # features with <=3 unique non-null values treated as binary
MI_TOP_K_PREFILTER = 150       # pre-filter continuous features before MI (speed)

# Intraday entry (limit) based on signal strength
ENTRY_DISCOUNT_RANGE = (0.0, 0.4)
FAST_PERIOD_RANGE = (10, 30)
SLOW_PERIOD_RANGE = (40, 100)
SCORE_CROSS_MIN_ABS = 0.05
ENTRY_SCORE_TRIGGER_ABS = 0.005
ML_STRONG_SCORE_ABS = 0.08

# Avoid "do nothing" strategies
GA_MIN_TRADES = 25
GA_TARGET_TRADES = 40
GA_MIN_EXPOSURE = 0.05
GA_TRADE_BONUS_PER = 0.015
MAX_TRADES_PER_YEAR = 60
OVERTRADING_PENALTY_PER_TRADE = 0.03
GA_MIN_WF_AUC_TO_RUN = 0.53
GA_MIN_WF_AP_TO_RUN = 0.52
GA_MIN_WF_QUALITY_TO_RUN = 0.30
GA_INTERNAL_EXTRA_TRADE_COST_BPS = 30.0

# Prints
PRINT_EVERY = 1
PRINT_FOLD_DETAILS = False
PRINT_TOP_N = 12
PRINT_TAIL_DETAILS = False
PRINT_ML_METRICS = False
TIME_STOP_BARS = 10
ENTRY_VOL_LOOKBACK = 60
ENTRY_ATR_MAX_MULT = 1.8
TEST_ONLY_PREFIX_C_TICKERS = False
TEST_TICKER_PREFIX = "C"
EVAL_ONLY_TICKER = ""
GA_VERBOSE_PER_GENERATION = False
GA_VERBOSE_MAX_TRADES_PER_GEN = 120
GA_PLOT_BEST_GENERATION_TRADES = False
USE_MONTE_CARLO_REALITY_CHECK = True
MC_SHUFFLES_MAX = 16
MC_SHUFFLES_BLOCK = 4
MC_PVALUE_MAX = 0.20
GA_SELECT_ROBUST_FROM_HOF = True
GA_RUN_MC_EVERY_WINDOW = False
# On Windows, ProcessPoolExecutor with large payload initargs causes deadlocks.
# Force single-threaded evaluation on Windows; use multiprocessing on Linux/Mac.
import platform as _platform
GA_EVAL_WORKERS = int(os.getenv("GA_EVAL_WORKERS", "1"))  # 1 worker (sequential) to avoid OOM on 16GB
GA_TWO_STAGE = True
RUN_MODE = os.getenv("GA_RUN_MODE", "train")  # "train" retrains, "load" skips GA (daily use)
SLOW_STEP_PRINT_SEC = 2.0  # print only timings above this per-step threshold
GA_STAGE1_TOP_N = 6
GA_STAGE2_PADDING_RATIO = 0.60
GA_STAGE2_MIN_SPAN_RATIO = 0.18

# -- Fast / Full mode --------------------------------------------------------
# Set FAST_MODE = True for quick validation; False for full production run.
FAST_MODE = os.getenv("GA_FAST_MODE", "false").lower() == "true"  # env var or default False

if FAST_MODE:
    # Small population, moderate gens, 4 uniformly-sampled windows from full history
    # (uniform sampling covers crises: 2008, 2015, 2020, plus recent)
    # Target: ~20-30 min total on single-thread Windows
    GA_STAGE1_POP_SIZE = 20
    GA_STAGE1_NGEN     = 20
    GA_STAGE2_POP_SIZE = 30
    GA_STAGE2_NGEN     = 15
    GA_MAX_WINDOWS     = 4   # 4 uniformly-sampled windows: covers crisis periods
    GA_MAX_WINDOWS_STAGE2 = 5
else:
    # FULL production mode v6 — tuned for GitHub Actions (2 cores, 7GB RAM, 6h timeout)
    # FULL production mode — try larger config, falls back if OOM
    GA_STAGE1_POP_SIZE = 30
    GA_STAGE1_NGEN     = 10    # run in stages of 10 to avoid OOM (re-run from checkpoint)
    GA_STAGE2_POP_SIZE = 40
    GA_STAGE2_NGEN     = 15
    GA_MAX_WINDOWS     = 4     # max stable on 16GB
    GA_MAX_WINDOWS_STAGE2 = 4

# --- Modular pipeline config ---
GA_AUTO_TUNE = int(os.environ.get("GA_AUTO_TUNE", "1"))
GA_TIME_BUDGET_HOURS = float(os.environ.get("GA_TIME_BUDGET_HOURS", "6.0"))
GA_RAM_RESERVE_GB = float(os.environ.get("GA_RAM_RESERVE_GB", "2.0"))
GA_MEMMAP_DIR = os.environ.get("GA_MEMMAP_DIR", "./output/ga_memmap")
GA_WORKERS_OVERRIDE = os.environ.get("GA_WORKERS_OVERRIDE", None)

# ==============================================================================
# 1) DEAP SETUP
# ==============================================================================
def setup_global_deap():
    if base is None or creator is None or not hasattr(base, "Fitness"):
        return
    if not hasattr(creator, "FitnessMax_PT"):
        creator.create("FitnessMax_PT", base.Fitness, weights=(1.0,))
    if not hasattr(creator, "Individual_PT"):
        creator.create("Individual_PT", list, fitness=creator.FitnessMax_PT)

setup_global_deap()

# ==============================================================================
# 2) DATA CLASSES
# ==============================================================================
@dataclass
class Params:
    fast_period: float
    slow_period: float
    atr_mult: float
    rr_mult: float
    entry_discount: float
    rule_cols: Tuple[int, ...] = ()
    rule_ops: Tuple[int, ...] = ()
    rule_thrs: Tuple[float, ...] = ()

    @property
    def has_rule_genome(self) -> bool:
        return len(self.rule_cols) > 0 and len(self.rule_cols) == len(self.rule_ops) == len(self.rule_thrs)

def sanitize_params(p: Params) -> Params:
    fast_period = int(np.clip(round(float(p.fast_period)), FAST_PERIOD_RANGE[0], FAST_PERIOD_RANGE[1]))
    slow_period = int(np.clip(round(float(p.slow_period)), SLOW_PERIOD_RANGE[0], SLOW_PERIOD_RANGE[1]))
    if slow_period <= fast_period:
        slow_period = min(SLOW_PERIOD_RANGE[1], fast_period + 1)
        if slow_period <= fast_period:
            fast_period = max(FAST_PERIOD_RANGE[0], slow_period - 1)
    atr_mult = round(float(np.clip(p.atr_mult, ATR_MULT_RANGE[0], ATR_MULT_RANGE[1])) / 0.25) * 0.25
    rr_mult  = round(float(np.clip(p.rr_mult,  RR_MULT_RANGE[0],  RR_MULT_RANGE[1])) / 0.25) * 0.25
    entry_discount = round(float(np.clip(p.entry_discount, ENTRY_DISCOUNT_RANGE[0], ENTRY_DISCOUNT_RANGE[1])) / 0.1) * 0.1
    return Params(float(fast_period), float(slow_period), atr_mult, rr_mult, entry_discount)


# ==============================================================================
# 2.1) GLOBAL GA (20 parÃ¢metros)
# ==============================================================================

GLOBAL_PARAM_SPECS = [
    ("vote_threshold_long", 0.15, 0.55, 0.05, False),
    ("vote_threshold_short", 0.10, 0.55, 0.05, False),
    ("z_threshold", 0.15, 0.80, 0.05, False),
    ("signal_ema_span", 2.0, 12.0, 1.0, True),
    ("entry_confirmation_days", 1.0, 3.0, 1.0, True),
    ("score_percentile_trigger", 0.35, 0.80, 0.05, False),
    ("stop_atr_mult", 1.0, 2.5, 0.25, False),
    ("stop_tighten_after_bars", 3.0, 15.0, 1.0, True),
    ("stop_tighten_factor", 0.40, 0.85, 0.05, False),
    ("max_loss_per_trade_pct", 0.02, 0.10, 0.01, False),
    ("reward_risk_ratio", 1.0, 5.0, 0.25, False),
    ("partial_take_pct", 0.0, 0.60, 0.10, False),
    ("partial_take_level", 0.5, 1.5, 0.25, False),
    ("time_stop_bars", 5.0, 25.0, 1.0, True),
    ("entry_discount_atr_frac", 0.0, 0.5, 0.05, False),
    ("volatility_filter_percentile", 0.0, 0.40, 0.05, False),
    ("score_strength_scaling", 0.0, 1.0, 0.1, False),
    ("ma_filter_period", 100.0, 300.0, 50.0, True),
    ("ma_filter_mode", 0.0, 2.0, 1.0, True),
    ("consecutive_loss_cooldown", 5.0, 20.0, 1.0, True),
    ("equity_drawdown_stop_pct", 0.08, 0.22, 0.02, False),
    ("vol_regime_mode", 0.0, 2.0, 1.0, True),
    ("partial_take_pct_2", 0.0, 0.40, 0.10, False),
    ("partial_take_level_2", 1.0, 3.0, 0.25, False),
    ("min_signal_strength", 0.0, 0.40, 0.05, False),
    ("trailing_stop_mode", 0.0, 2.0, 1.0, True),
    ("volume_confirm_mode", 0.0, 2.0, 1.0, True),
    ("momentum_confirm_days", 0.0, 5.0, 1.0, True),
    ("entry_score_threshold", 0.0, 0.50, 0.05, False),
    ("regime_threshold", 0.20, 0.70, 0.05, False),
    # -- NEW v5 gene: pivot-vs-pullback tradeoff (PR #134 deferred) --
    # 0.0 = strict pivot gate (block buy se close < pivot do bar anterior)
    # 1.0 = lenient (block apenas se close < pivot - ATR — current behavior ~eq)
    # Default 1.0 para migracoes de checkpoints antigos (preserva comportamento).
    ("entry_aggressiveness", 0.0, 1.0, 0.1, False),
    # -- NEW v7 genes: Woodie pivot R1/S1 gates (Fase 2 resistance/support) --
    # ATR-based (coerente com v5 entry_aggressiveness). gene = multiplo de ATR.
    # resistance_overext_gate: bloqueia buy se close[i-1] > R1_prev + gene*ATR[i-1]
    #   (evita comprar quando ja ultrapassou resistencia por >gene*ATR)
    # support_broken_gate: bloqueia buy se close[i-1] < S1_prev - gene*ATR[i-1]
    #   (evita comprar em suporte rompido por >gene*ATR)
    # Range [0.0, 2.0] step 0.25. Ambos default=0.0 (off via > 1e-9 check).
    # Com ATR~2% de close: gene=0.5 bloqueia ~1% acima de R1 (realista).
    # Valor anterior [0.0, 0.20] era percentual de R1 — nunca acionava.
    ("resistance_overext_gate", 0.0, 2.0, 0.25, False),
    ("support_broken_gate", 0.0, 2.0, 0.25, False),
    # -- NEW v10 genes: swing holding controls (3-10 pregões target) --
    # min_hold_bars: diagnostic/guardrail floor for soft exits.
    # early_exit_block_bars: blocks trailing/time exits before the trade has had
    #   time to develop; hard_loss and original stop remain always active.
    # profit_take_min_bars: blocks full/partial take-profit before the swing window.
    ("min_hold_bars", 0.0, 5.0, 1.0, True),
    ("early_exit_block_bars", 0.0, 5.0, 1.0, True),
    ("profit_take_min_bars", 0.0, 5.0, 1.0, True),
    # Conditional early take-profit hold: if profit_take_min_bars is active,
    # defer early target exits only while score/trend/support remain healthy.
    ("early_take_quality_gate", 0.0, 1.0, 0.10, False),
    ("early_take_score_decay_max", 0.0, 1.0, 0.05, False),
]

# Backward-compat default para genomas antigos (30 genes, sem entry_aggressiveness).
# entry_aggressiveness=1.0 desativa o pivot gate (= comportamento pre-v5).
# resistance_overext_gate=0.0 e support_broken_gate=0.0 desativam os gates v7.
# Sem esse dict, checkpoints legados seriam defaulted ao `lo` do spec.
_LEGACY_GENE_DEFAULTS: Dict[str, float] = {
    "entry_aggressiveness": 1.0,
    "resistance_overext_gate": 0.0,
    "support_broken_gate": 0.0,
    "min_hold_bars": 0.0,
    "early_exit_block_bars": 0.0,
    "profit_take_min_bars": 0.0,
    "early_take_quality_gate": 0.0,
    "early_take_score_decay_max": 0.35,
}


@dataclass
class GlobalParams:
    vote_threshold_long: float
    vote_threshold_short: float
    z_threshold: float
    signal_ema_span: int
    entry_confirmation_days: int
    score_percentile_trigger: float
    stop_atr_mult: float
    stop_tighten_after_bars: int
    stop_tighten_factor: float
    max_loss_per_trade_pct: float
    reward_risk_ratio: float
    partial_take_pct: float
    partial_take_level: float
    time_stop_bars: int
    entry_discount_atr_frac: float
    volatility_filter_percentile: float
    score_strength_scaling: float
    ma_filter_period: int
    ma_filter_mode: int
    consecutive_loss_cooldown: int
    equity_drawdown_stop_pct: float
    # -- NEW v3 genes --
    vol_regime_mode: int  # 0=off, 1=conservative(widen stops high vol), 2=skip high vol
    partial_take_pct_2: float  # 2nd partial take percentage
    partial_take_level_2: float  # 2nd partial take at this RR multiple
    min_signal_strength: float  # min |score_ev|/score95 to enter trade
    trailing_stop_mode: int  # 0=off, 1=breakeven after 1x stop, 2=trail at 50% after 2x
    # -- NEW v4 genes (signal precision + regime) --
    volume_confirm_mode: int  # 0=off, 1=vol>MA20, 2=vol>MA50
    momentum_confirm_days: int  # 0=off, 1-5=require positive return over N days
    entry_score_threshold: float  # min score_ev/score95 to enter
    regime_threshold: float  # min regime_score to allow long entries
    # -- NEW v5 gene (entrega deferida do PR #134) --
    entry_aggressiveness: float  # 0.0=strict pivot gate, 1.0=lenient (default current)
    # -- NEW v7 genes (Fase 2: Woodie R1/S1 gates) --
    resistance_overext_gate: float  # 0.0=off, 0.20=bloqueia se close>R1*1.20
    support_broken_gate: float      # 0.0=off, 0.20=bloqueia se close<S1*0.80
    # -- NEW v10 genes (swing holding controls) --
    min_hold_bars: int
    early_exit_block_bars: int
    profit_take_min_bars: int
    early_take_quality_gate: float
    early_take_score_decay_max: float


def sanitize_global_genome(genome: List[float]) -> List[float]:
    """Sanitiza genome: clipa ao range, snap ao step, cast int se necessario.

    Backward-compat: aceita genomas mais curtos que GLOBAL_PARAM_SPECS (legado
    pre-v5). Genes ausentes usam _LEGACY_GENE_DEFAULTS OU `lo` do spec se nao
    mapeado. Importante: entry_aggressiveness default=1.0 (neutro), garantindo
    que checkpoints pre-v5 migrados mantenham comportamento atual e nao
    percam fit/metrics.
    """
    out = []
    for i, spec in enumerate(GLOBAL_PARAM_SPECS):
        name, lo, hi, step, is_int = spec
        if i < len(genome):
            g = genome[i]
        else:
            g = _LEGACY_GENE_DEFAULTS.get(name, lo)
        v = float(np.clip(float(g), lo, hi))
        v = round(v / step) * step
        if is_int:
            v = int(round(v))
        out.append(v)
    return out


def decode_global_params(genome: List[float]) -> GlobalParams:
    gg = sanitize_global_genome(genome)
    return GlobalParams(**{spec[0]: gg[i] for i, spec in enumerate(GLOBAL_PARAM_SPECS)})


def rolling_mean_np(x: np.ndarray, window: int, min_periods: int) -> np.ndarray:
    arr = np.asarray(x, dtype=np.float64)
    n = len(arr)
    out = np.full(n, np.nan, dtype=np.float64)
    if n == 0:
        return out
    window = max(1, int(window))
    min_periods = max(1, int(min_periods))
    csum = np.zeros(n + 1, dtype=np.float64)
    ccount = np.zeros(n + 1, dtype=np.int32)
    finite = np.isfinite(arr)
    csum[1:] = np.cumsum(np.where(finite, arr, 0.0))
    ccount[1:] = np.cumsum(finite.astype(np.int32))
    for i in range(n):
        j0 = max(0, i - window + 1)
        cnt = ccount[i + 1] - ccount[j0]
        if cnt >= min_periods:
            out[i] = (csum[i + 1] - csum[j0]) / float(cnt)
    return out


def ewm_mean_np(x: np.ndarray, span: int) -> np.ndarray:
    arr = np.asarray(x, dtype=np.float64)
    n = len(arr)
    out = np.full(n, np.nan, dtype=np.float64)
    if n == 0:
        return out
    span = max(1, int(span))
    alpha = 2.0 / (span + 1.0)
    prev = np.nan
    for i in range(n):
        xi = arr[i]
        if not np.isfinite(xi):
            out[i] = prev
            continue
        if np.isfinite(prev):
            prev = alpha * xi + (1.0 - alpha) * prev
        else:
            prev = xi
        out[i] = prev
    return out


@njit(cache=True)
def _rolling_percentile_rank_numba(x, valid, n, window):
    """Numba-accelerated rolling percentile rank. O(n*w) but in native code."""
    out = np.full(n, np.nan, dtype=np.float64)
    for i in range(n):
        if not valid[i]:
            continue
        start = max(0, i - window + 1)
        count = 0
        rank = 0
        xi = x[i]
        for j in range(start, i + 1):
            if valid[j]:
                count += 1
                if x[j] <= xi:
                    rank += 1
        if count >= 20:
            out[i] = rank / count
    return out


def rolling_percentile_rank(arr: np.ndarray, window: int = 252) -> np.ndarray:
    x = np.asarray(arr, dtype=np.float64)
    n = len(x)
    if n == 0:
        return np.full(0, np.nan)
    valid = np.isfinite(x)
    return _rolling_percentile_rank_numba(x, valid, n, window)


@njit(cache=True)
def _rolling_quantile_trigger_numba(x, valid, n, window, q):
    """Numba-accelerated rolling quantile trigger."""
    out = np.full(n, np.nan, dtype=np.float64)
    for i in range(n):
        if not valid[i]:
            continue
        start = max(0, i - window + 1)
        # Collect valid values in window
        count = 0
        for j in range(start, i + 1):
            if valid[j]:
                count += 1
        if count < 20:
            continue
        # Extract window values
        vals = np.empty(count, dtype=np.float64)
        k = 0
        for j in range(start, i + 1):
            if valid[j]:
                vals[k] = x[j]
                k += 1
        vals.sort()
        idx = min(max(int(np.ceil(q * count)) - 1, 0), count - 1)
        out[i] = vals[idx]
    return out


def rolling_quantile_trigger(arr: np.ndarray, q: float, window: int = SCORE_LOOKBACK) -> np.ndarray:
    x = np.asarray(arr, dtype=np.float64)
    n = len(x)
    if n == 0:
        return np.full(0, np.nan)
    valid = np.isfinite(x)
    return _rolling_quantile_trigger_numba(x, valid, n, window, q)


def precompute_global_payloads(
    windows: List[Tuple[pd.Timestamp, pd.Timestamp, pd.Timestamp, pd.Timestamp]],
    ticker_payloads: Dict[str, Dict[str, Any]],
) -> List[Tuple[Dict[str, Dict[str, np.ndarray]], Dict[str, Dict[str, np.ndarray]]]]:
    """Build GA evaluation payloads from per-ticker payloads (consistent with Phase 3).

    Uses the same score_matrix (per-ticker Spearman-ranked & direction-directed z-scores)
    that Phase 3 applies, eliminating any train/apply feature mismatch.
    """
    payloads_by_window = []

    for tr_start, tr_end, te_start, te_end in windows:
        tr_start_np = np.datetime64(pd.Timestamp(tr_start))
        tr_end_np   = np.datetime64(pd.Timestamp(tr_end))
        te_start_np = np.datetime64(pd.Timestamp(te_start))
        te_end_np   = np.datetime64(pd.Timestamp(te_end))

        def _slice_payload(tkr_payload, start_np, end_np):
            dates = tkr_payload["dates"]
            mask = (dates >= start_np) & (dates <= end_np)
            if mask.sum() < 30:
                return None
            sliced = {}
            for k, v in tkr_payload.items():
                if isinstance(v, np.ndarray) and len(v) == len(dates):
                    sliced[k] = v[mask]
                else:
                    sliced[k] = v  # scalars, lists (feat_cols)
            # Pre-compute vol_rank on the slice
            c_sl = sliced["close"]
            atr_sl = sliced["atr"]
            sliced["vol_rank"] = rolling_percentile_rank(atr_sl / np.maximum(c_sl, ATR_EPS), 252)
            return sliced

        tr_payloads, te_payloads = {}, {}
        for tkr, payload in ticker_payloads.items():
            sl_tr = _slice_payload(payload, tr_start_np, tr_end_np)
            sl_te = _slice_payload(payload, te_start_np, te_end_np)
            if sl_tr is not None:
                tr_payloads[tkr] = sl_tr
            if sl_te is not None:
                te_payloads[tkr] = sl_te

        payloads_by_window.append((tr_payloads, te_payloads))

    return payloads_by_window

def compute_regime_score(c: np.ndarray, ma200: np.ndarray, vol_rank: np.ndarray) -> np.ndarray:
    """Score de 0 (bear) a 1 (bull) para cada barra.
    Combina: tendência longa (close>MA200), tendência média (MA50),
    slope da MA200, e volatilidade baixa."""
    n = len(c)
    regime = np.full(n, 0.5, dtype=np.float64)

    # Tendência longa: close > MA200
    trend_long = np.where(np.isfinite(ma200) & (c > ma200), 0.30, 0.0)

    # Tendência média: close > MA50 (rolling)
    ma50 = rolling_mean_np(c, 50, 10)
    trend_med = np.where(np.isfinite(ma50) & (c > ma50), 0.20, 0.0)

    # Slope da MA200 (positiva = uptrend)
    ma200_shift = np.roll(ma200, 20)
    ma200_shift[:20] = np.nan
    ma200_slope = np.where(
        np.isfinite(ma200) & np.isfinite(ma200_shift) & (ma200 > 1e-6),
        (ma200 - ma200_shift) / np.maximum(ma200, 1e-6),
        0.0
    )
    slope_score = np.clip((ma200_slope + 0.05) * 5.0, 0.0, 0.25)

    # Volatilidade baixa = favorável
    vol_score = np.where(np.isfinite(vol_rank), np.clip((1.0 - vol_rank) * 0.15, 0.0, 0.15), 0.075)

    # RSI zone (não oversold nem overbought) — approximate via price momentum
    # Use 14-day ROC as RSI proxy to avoid recomputing
    roc14 = np.empty(n, dtype=np.float64)
    roc14[:14] = 0.0
    roc14[14:] = (c[14:] / np.maximum(c[:-14], 1e-8)) - 1.0
    # Map: moderate momentum [−5%, +10%] → bonus, extremes → 0
    rsi_proxy = np.where((roc14 > -0.05) & (roc14 < 0.10), 0.10, 0.0)

    regime = np.clip(trend_long + trend_med + slope_score + vol_score + rsi_proxy, 0.0, 1.0)
    return regime


def dist_ma_disp(close: float, ma: float) -> str:
    """Retorna string com % de distancia do preco ate a MA (para display)."""
    if not (np.isfinite(close) and np.isfinite(ma)) or ma <= 0:
        return "?"
    pct = (close - ma) / ma * 100.0
    return f"{pct:+.1f}"


def compute_final_signal_and_acao(
    ga_sig: str,
    stage_num: int,
    sub_timing: str,
    regime_str: str,
    confidence: float = 50.0,
    score_strength: float = 0.0,
) -> Tuple[str, str]:
    """
    Combina o sinal bruto do GA com a classificacao Minervini para gerar
    um sinal final COERENTE com a acao e condicao.

    Regras de override:
      - GA buy + stage ruim (3/4) -> hold/sell (GA nao viu o topo)
      - GA hold + Stage 2 ideal/momentum + confidence alta + score positivo -> buy
        (GA foi conservador demais em momentum claro)

    Input:
      - ga_sig: "buy" / "hold" / "sell" (output do GA)
      - stage_num: 0-4
      - sub_timing: "ideal" / "momentum" / "cedo" / "pullback" / "atrasado" / ...
      - regime_str: "favoravel" / "neutro" / "desfavoravel"
      - confidence: 0-100
      - score_strength: |score_ev| / score95 (0-1, usado p/ promover hold -> buy)

    Returns: (final_signal, final_acao)
    """
    # ===== STAGE 4: Queda confirmada -> SEMPRE sell =====
    if stage_num == 4:
        return ("sell", "VENDER")

    # ===== STAGE 3: Topo (distribuicao) =====
    if stage_num == 3:
        if regime_str == "desfavoravel":
            return ("sell", "VENDER")
        return ("hold", "AGUARDAR")

    # ===== STAGE 2: Alta (uptrend confirmado) =====
    if stage_num == 2:
        if sub_timing == "atrasado":
            return ("hold", "AGUARDAR pullback")

        if sub_timing == "ideal":
            if ga_sig == "buy":
                return ("buy", "COMPRAR")
            # Promover GA hold -> buy em Stage 2 ideal: exigir condicoes mais
            # restritivas (antes: confidence>=65, agora: >=75 + regime favoravel)
            # para evitar excesso de promocoes (19/20 BUYs eram hold promovidos)
            if confidence >= 75.0 and score_strength > 0.2 and regime_str == "favoravel":
                return ("buy", "COMPRAR (promovido)")
            return ("hold", "AGUARDAR setup")

        if sub_timing == "momentum":
            if ga_sig == "buy":
                return ("buy", "COMPRAR")
            # Promover em momentum: mesmos criterios restritivos
            if confidence >= 75.0 and score_strength > 0.2 and regime_str == "favoravel":
                return ("buy", "COMPRAR (promovido)")
            return ("hold", "AGUARDAR setup")

        if sub_timing == "cedo":
            if ga_sig == "buy":
                return ("buy", "COMPRAR cautela")
            # Stage 2 cedo: nao promover (cruzamento recente exige confirmacao)
            return ("hold", "OBSERVAR")

        if sub_timing == "pullback":
            if ga_sig == "buy":
                return ("buy", "COMPRAR cautela")
            # Stage 2 pullback: promover apenas com confidence muito alta
            if confidence >= 70.0 and score_strength > 0.0 and regime_str == "favoravel":
                return ("buy", "COMPRAR cautela")
            return ("hold", "AGUARDAR suporte")

    # ===== STAGE 1: Base lateral =====
    if stage_num == 1:
        return ("hold", "OBSERVAR")

    # ===== INDEFINIDO =====
    return ("hold", "OBSERVAR")


def classify_minervini_stage(
    close: float,
    ma50: float,
    ma200: float,
    ma50_prev: float,
    ma200_prev: float,
    high_20: float = None,
) -> Tuple[int, str, str, str]:
    """
    Classifica o estagio da acao segundo Minervini Stage Analysis.

    Retorna (stage_num, stage_label, timing_sub, action_hint):
      - stage_num: 1, 2, 3, 4 ou 0 (indefinido)
      - stage_label: "Stage 1 Base", "Stage 2 Alta", "Stage 3 Topo", "Stage 4 Queda"
      - timing_sub: "ideal" / "cedo" / "atrasado" / "pullback" / "breakout" / "evitar" / "-"
      - action_hint: "COMPRAR" / "COMPRAR cautela" / "OBSERVAR" / "AGUARDAR" / "EVITAR"

    Stage 2 (Alta) com varias micro-posicoes:
      - "ideal": preco entre MA50 e 10% acima, MA50 subindo firme
      - "cedo": MA50 cruzou MA200 ha pouco (cruzamento recente)
      - "atrasado": preco >15% acima da MA50 (esticado, aguardar pullback)
      - "pullback": preco abaixo do MA50 mas ainda acima do MA200
      - "breakout": Stage 1->2 transicao, preco rompendo topo 20d
    """
    # Check data availability
    if not (np.isfinite(close) and np.isfinite(ma50) and np.isfinite(ma200)):
        return (0, "Indefinido", "-", "OBSERVAR")

    # Usar >= para incluir igualdade (evitar perder casos borderline)
    above_50 = close >= ma50 * 0.999     # tolerancia 0.1%
    below_50 = close < ma50 * 0.999
    above_200 = close >= ma200 * 0.999
    below_200 = close < ma200 * 0.999
    ma_aligned_up = ma50 >= ma200 * 1.001   # MA50 claramente acima
    ma_aligned_down = ma50 < ma200 * 0.999  # MA50 claramente abaixo

    # MA slopes (previous vs current) - tolerancia 0.1%
    # bool(...) em volta da expressao inteira: com floats do numpy a comparacao
    # devolve numpy.bool_, e um teste de identidade (`is False`) nunca casaria.
    ma50_rising = bool(np.isfinite(ma50_prev) and ma50 > ma50_prev * 1.001)
    ma50_flat = bool(np.isfinite(ma50_prev) and abs(ma50 - ma50_prev) / max(ma50_prev, ATR_EPS) <= 0.001)
    ma50_falling = bool(np.isfinite(ma50_prev) and ma50 < ma50_prev * 0.999)
    ma200_rising = bool(np.isfinite(ma200_prev) and ma200 > ma200_prev * 1.001)
    ma200_falling = bool(np.isfinite(ma200_prev) and ma200 < ma200_prev * 0.999)

    dist_ma50 = (close - ma50) / max(ma50, ATR_EPS) if ma50 > 0 else 0.0
    dist_ma200 = (close - ma200) / max(ma200, ATR_EPS) if ma200 > 0 else 0.0

    # ========== STAGE 4: Queda (downtrend confirmado) ==========
    # Criterios fortes: close < MA200 AND MA50 < MA200 (ou MA200 caindo)
    if below_200 and (ma_aligned_down or ma200_falling):
        return (4, "Stage 4 Queda", "evitar", "EVITAR")

    # ========== STAGE 4 leve: close abaixo MA200 mas MA50 ainda alinhada ==========
    if below_200:
        return (4, "Stage 4 Queda", "evitar", "EVITAR")

    # --- A partir daqui: close >= MA200 ---

    # ========== STAGE 3: Topo (distribuicao, acima MA200 mas MA50 caindo) ==========
    # Checar ANTES do Stage 2 porque MA50 caindo descarta uptrend
    if ma50_falling or (not ma200_rising and ma50_flat and dist_ma200 > 0.05):
        return (3, "Stage 3 Topo", "evitar", "AGUARDAR")

    # ========== STAGE 1: Base (consolidacao lateral) ==========
    # MA50 plana (+/-0.1%) e MA200 nao subindo forte = lateralidade
    if ma50_flat and not ma200_rising:
        return (1, "Stage 1 Base", "consolidacao", "OBSERVAR")

    # --- A partir daqui: MA50 subindo e close > MA200 ---

    # ========== STAGE 2 CEDO (checar ANTES de ideal): ==========
    # MA50 cruzou MA200 ha pouco (diff MA50-MA200 < 3%) + MA50 subindo
    # Isso indica transicao Stage 1->2, ainda nao confirmado
    if above_50 and ma50_rising and above_200:
        ma50_above_ma200_pct = (ma50 - ma200) / max(ma200, ATR_EPS)
        if 0 <= ma50_above_ma200_pct < 0.03:
            return (2, "Stage 2 Alta", "cedo", "COMPRAR cautela")

    # ========== STAGE 2: Alta com MA50 subindo firme (cruzamento ja consolidado) ==========
    if above_50 and ma_aligned_up and ma50_rising:
        # Sub-classificacao por distancia da MA50:
        if dist_ma50 > 0.15:
            # Preco muito esticado da MA50 (>15%)
            return (2, "Stage 2 Alta", "atrasado", "AGUARDAR")
        elif abs(dist_ma50) <= 0.03:
            # Preco colado a MA50 (+/-3%) = ideal para entrar
            return (2, "Stage 2 Alta", "ideal", "COMPRAR")
        elif dist_ma50 > 0.03:
            # Entre +3% e +15% = momentum
            return (2, "Stage 2 Alta", "momentum", "COMPRAR")

    # ========== STAGE 2 PULLBACK: close abaixo MA50 mas Stage 2 ainda valido ==========
    # above_200 + below_50 + MA50 ainda subindo ou MA200 subindo
    if below_50 and above_200 and (ma50_rising or ma200_rising or ma_aligned_up):
        return (2, "Stage 2 Alta", "pullback", "COMPRAR cautela")

    # ========== STAGE 1 fallback: acima MA200 mas sem forca ==========
    if above_200:
        return (1, "Stage 1 Base", "consolidacao", "OBSERVAR")

    # Fallback geral: indefinido
    return (0, "Indefinido", "-", "OBSERVAR")


def compute_weighted_votes(x: np.ndarray, z_threshold: float, feat_n: int):
    """Votação ponderada por magnitude: combina contagem binária com peso contínuo."""
    binary_long = (x > z_threshold).sum(axis=1) / feat_n
    binary_short = (x < -z_threshold).sum(axis=1) / feat_n

    # Peso contínuo: magnitude do excesso sobre threshold
    z_excess_long = np.maximum(x - z_threshold, 0.0)
    z_excess_short = np.maximum(-x - z_threshold, 0.0)
    weighted_long = np.nanmean(z_excess_long, axis=1)
    weighted_short = np.nanmean(z_excess_short, axis=1)

    # Mix 50% binário + 50% ponderado (normalizado)
    votes_long = 0.5 * binary_long + 0.5 * np.clip(weighted_long / 1.5, 0.0, 1.0)
    votes_short = 0.5 * binary_short + 0.5 * np.clip(weighted_short / 1.5, 0.0, 1.0)

    return votes_long, votes_short


def _apply_stage_gate_to_score_matrix(
    x: np.ndarray, c: np.ndarray, mode: str
) -> np.ndarray:
    """
    Pre-processa score_matrix aplicando filtro Minervini Stage.

    Modos:
      - "soft":      atenua 50% em Stage 3/4/Stage 2 atrasado
      - "aggressive": zera em bars fora de Stage 2 ideal/momentum/pullback
      - "negative":  zera em Stage 4 Queda apenas
      - "off" ou outro: retorna x inalterado

    Para performance, computa ma50/ma200 uma vez e classifica todos os bars
    em um loop Python (~50ms por ticker). Retorna copia modificada.
    """
    if mode == "off" or mode not in ("soft", "aggressive", "negative"):
        return x

    n = len(c)
    if n < 50:  # nao tem MA50
        return x

    ma50 = rolling_mean_np(c, 50, 10)
    ma200 = rolling_mean_np(c, 200, 50)

    x_out = x.copy()
    for i in range(n):
        if not (np.isfinite(ma50[i]) and np.isfinite(ma200[i])):
            continue
        ma50_prev = ma50[i - 20] if i >= 20 else np.nan
        ma200_prev = ma200[i - 20] if i >= 20 else np.nan
        stage_num, _, timing_sub, _ = classify_minervini_stage(
            close=float(c[i]),
            ma50=float(ma50[i]),
            ma200=float(ma200[i]),
            ma50_prev=float(ma50_prev) if np.isfinite(ma50_prev) else np.nan,
            ma200_prev=float(ma200_prev) if np.isfinite(ma200_prev) else np.nan,
        )

        if mode == "aggressive":
            allowed = stage_num == 2 and timing_sub in ("ideal", "momentum", "pullback")
            if not allowed:
                x_out[i, :] = 0.0
        elif mode == "negative":
            if stage_num == 4:
                x_out[i, :] = 0.0
        elif mode == "soft":
            bad = (
                stage_num == 4
                or stage_num == 3
                or (stage_num == 2 and timing_sub == "atrasado")
            )
            if bad:
                x_out[i, :] *= 0.5

    return x_out


# ---------------------------------------------------------------------------
# Swing-trade metric utilities (codex/revise-binreg infrastructure)
# These standalone helpers compute additional per-ticker statistics that are
# attached to the backtest stats dict. They do NOT change existing behavior:
# all original keys (win_rate, total_return, mdd, sharpe, etc.) keep producing
# the same values; the helpers ADD new keys (sortino, profit_factor,
# expectancy, payoff_ratio, max_drawdown_duration, cagr, alpha_ann,
# avg_hold_bars, median_hold_bars, max_hold_bars, buy_hold_cagr).
# ---------------------------------------------------------------------------
def _safe_metric_ratio(numerator: float, denominator: float, cap: float = 10.0) -> float:
    num = float(numerator) if np.isfinite(numerator) else 0.0
    den = float(denominator) if np.isfinite(denominator) else 0.0
    if abs(den) < 1e-12:
        if num > 0:
            return float(cap)
        if num < 0:
            return float(-cap)
        return 0.0
    return float(np.clip(num / den, -cap, cap))


# T3: magnitude under which a trade is treated as coin-flip after costs.
# Default ~1.1% based on README cost model: brokerage R$7 + B3 0.065% + slippage
# 0.10%/side + 15% IR ~= 0.55% per trade gross + ~0.55% IR drag on profitable
# trades. Override via GA_BREAKEVEN_MAGNITUDE env (e.g. "0.015" for tighter).
_BREAKEVEN_MAGNITUDE = float(os.environ.get("GA_BREAKEVEN_MAGNITUDE", "0.011") or 0.011)


def _safe_positive_ratio(numerator: float, denominator: float, cap: float = 10.0) -> float:
    num = float(numerator) if np.isfinite(numerator) else 0.0
    den = float(denominator) if np.isfinite(denominator) else 0.0
    if num <= 0:
        return 0.0
    if abs(den) < 1e-12:
        return float(cap)
    return float(np.clip(num / den, 0.0, cap))


def _rolling_mad(arr: np.ndarray, n: int) -> np.ndarray:
    # Matches Series.rolling(n, min_periods=1).apply(
    #     lambda w: np.mean(np.abs(w - w.mean())), raw=True
    # ) but avoids the per-window Python lambda call, ~50x faster for n=20.
    arr = np.asarray(arr, dtype=np.float64)
    L = arr.shape[0]
    out = np.empty(L, dtype=np.float64)
    if L == 0:
        return out
    limit = min(n - 1, L - 1)
    for k in range(limit + 1):
        win = arr[: k + 1]
        m = win.mean()
        out[k] = np.abs(win - m).mean()
    if L >= n:
        sw = sliding_window_view(arr, window_shape=n)
        m_full = sw.mean(axis=1, keepdims=True)
        out[n - 1 :] = np.abs(sw - m_full).mean(axis=1)
    return out


def _annualize_returns_vec(arr_like, n_years: float) -> pd.Series:
    # Vectorized equivalent of:
    #   def _annualize_scalar(r, n):
    #       if not np.isfinite(r): return 0.0
    #       return max(1.0 + r, 0.001) ** (1.0 / n) - 1.0
    r = pd.to_numeric(arr_like, errors="coerce")
    finite = np.isfinite(r.to_numpy()) if hasattr(r, "to_numpy") else np.isfinite(np.asarray(r))
    ratio = np.maximum(1.0 + r, 0.001)
    annualized = ratio ** (1.0 / float(n_years)) - 1.0
    return annualized.where(finite, 0.0)


def _max_consecutive(mask: np.ndarray) -> int:
    # Longest run of True in a 1-D boolean array (O(n), vectorized).
    if mask.size == 0:
        return 0
    m = mask.astype(np.int8)
    # Mark boundaries by diff
    padded = np.concatenate([[0], m, [0]])
    diff = np.diff(padded)
    starts = np.flatnonzero(diff == 1)
    ends = np.flatnonzero(diff == -1)
    if starts.size == 0:
        return 0
    return int((ends - starts).max())


def _compute_cagr(total_return: float, n_bars: int) -> float:
    n_years = max(float(n_bars) / 252.0, 1.0 / 252.0)
    equity = 1.0 + float(total_return)
    if not np.isfinite(equity):
        return 0.0
    if equity <= 0:
        return -1.0
    return float(np.clip(equity ** (1.0 / n_years) - 1.0, -1.0, 10.0))


def _extract_alpha_ann(stat: Dict[str, float]) -> float:
    alpha_ann = stat.get("alpha_ann", None)
    if alpha_ann is not None and np.isfinite(alpha_ann):
        return float(alpha_ann)
    if "buy_hold_cagr" in stat:
        return float(stat.get("cagr", 0.0) - stat.get("buy_hold_cagr", 0.0))
    return float(stat.get("excess_return", stat.get("total_return", 0.0)))


def classify_operational_universe_tier(
    win_rate: float,
    win_rate_target: float,
    alpha_ann: float,
    mdd_abs: float,
    n_trades: int,
) -> str:
    """Classify the current model/ticker into the live-trading universe tier."""
    wr = float(win_rate or 0.0)
    wr_tgt = float(win_rate_target or 0.0)
    alpha = float(alpha_ann or 0.0)
    mdd = abs(float(mdd_abs or 0.0))
    trades = int(n_trades or 0)
    if (
        trades >= 30
        and wr >= 0.74
        and wr_tgt >= 0.72
        and alpha >= -0.12
        and mdd <= 0.13
    ):
        return "PREMIUM"
    if (
        trades >= 20
        and wr >= 0.67
        and wr_tgt >= 0.65
        and alpha >= -0.20
        and mdd <= 0.16
    ):
        return "HIGH_QUAL"
    return "REGULAR"


def is_operational_stat(stat: Dict[str, float]) -> bool:
    """True when a per-ticker backtest stat belongs to the operable universe."""
    tier = classify_operational_universe_tier(
        stat.get("win_rate", 0.0),
        stat.get("win_rate_target", 0.0),
        _extract_alpha_ann(stat),
        abs(float(stat.get("mdd", 0.0) or 0.0)),
        int(stat.get("n_trades", 0) or 0),
    )
    return tier in ("PREMIUM", "HIGH_QUAL")


def expected_hold_score_from_stat(stat: Dict[str, float]) -> float:
    """0-100 score for whether a ticker's edge survives a 3+ day swing hold."""
    wr3 = float(stat.get("wr_after_3_bars", stat.get("win_rate", 0.0)) or 0.0)
    tgt3 = float(stat.get("target_wr_after_3_bars", stat.get("win_rate_target", 0.0)) or 0.0)
    survival = float(stat.get("swing_survival_3d", 0.0) or 0.0)
    if "swing_survival_3d" not in stat:
        survival = 1.0 if float(stat.get("median_hold_bars", 0.0) or 0.0) >= 3.0 else 0.0
    early_dep = float(stat.get("early_take_dependency", stat.get("pct_early_exit_take", 0.0)) or 0.0)
    alpha3 = float(stat.get("alpha_after_3_bars", stat.get("alpha_ann", 0.0)) or 0.0)
    hold_med = float(stat.get("median_hold_bars", 0.0) or 0.0)
    hold_fit = 1.0 - min(abs(hold_med - 6.5) / 6.5, 1.0) if hold_med > 0.0 else 0.0
    alpha_component = float(np.clip((alpha3 + 0.08) / 0.16, 0.0, 1.0))
    score = (
        32.0 * np.clip(wr3, 0.0, 1.0)
        + 18.0 * np.clip(tgt3, 0.0, 1.0)
        + 18.0 * np.clip(survival, 0.0, 1.0)
        + 14.0 * (1.0 - np.clip(early_dep, 0.0, 1.0))
        + 10.0 * alpha_component
        + 8.0 * hold_fit
    )
    return float(np.clip(score, 0.0, 100.0))


def operational_metrics_from_stats(per_ticker_stats: List[Dict[str, float]]) -> Dict[str, float]:
    """Aggregate metrics only for tickers that are eligible for live operation.

    Backtest trade returns are already net of modeled round-trip costs and taxes
    where applicable, so `expectancy_net_med_operable` intentionally uses the
    existing net expectancy field.
    """
    operable = [s for s in per_ticker_stats if is_operational_stat(s)]
    if not operable:
        return {
            "wr_med_operable": 0.0,
            "wr_target_med_operable": 0.0,
            "alpha_ann_mean_operable": 0.0,
            "expectancy_net_med_operable": 0.0,
            "mdd_med_operable": 1.0,
            "hold_med_operable": 0.0,
            "max_hold_bars_p75_operable": 0.0,
            "expected_hold_score_med_operable": 0.0,
            "early_take_dependency_med_operable": 1.0,
            "swing_survival_3d_med_operable": 0.0,
            "wr_after_3_bars_med_operable": 0.0,
            "target_wr_after_3_bars_med_operable": 0.0,
            "n_buy_operable": 0,
            # T3 + D1 aggregates (v6.0+): zeros when no operable ticker.
            "pct_trades_below_breakeven_med_operable": 0.0,
            "max_consec_losses_p75_operable": 0.0,
            "max_consec_wins_med_operable": 0.0,
        }

    wr = np.asarray([s.get("win_rate", 0.0) for s in operable], dtype=np.float64)
    wr_tgt = np.asarray([s.get("win_rate_target", 0.0) for s in operable], dtype=np.float64)
    alpha = np.asarray([_extract_alpha_ann(s) for s in operable], dtype=np.float64)
    exp = np.asarray([s.get("expectancy", 0.0) for s in operable], dtype=np.float64)
    mdd = np.asarray([abs(float(s.get("mdd", 0.0) or 0.0)) for s in operable], dtype=np.float64)
    hold = np.asarray([s.get("median_hold_bars", 0.0) for s in operable], dtype=np.float64)
    max_hold = np.asarray([s.get("max_hold_bars", 0.0) for s in operable], dtype=np.float64)
    hold_score = np.asarray([expected_hold_score_from_stat(s) for s in operable], dtype=np.float64)
    early_dep = np.asarray([s.get("early_take_dependency", 1.0) for s in operable], dtype=np.float64)
    survival_3d = np.asarray([s.get("swing_survival_3d", 0.0) for s in operable], dtype=np.float64)
    wr_after_3 = np.asarray([s.get("wr_after_3_bars", 0.0) for s in operable], dtype=np.float64)
    tgt_after_3 = np.asarray([s.get("target_wr_after_3_bars", 0.0) for s in operable], dtype=np.float64)
    # T3 + D1 aggregates (v6.0). Per-ticker fields emitted from
    # _finalize_backtest_stats need to reach the sweep snapshot here.
    pct_below = np.asarray([s.get("pct_trades_below_breakeven", 0.0) for s in operable], dtype=np.float64)
    consec_loss = np.asarray([s.get("max_consec_losses", 0.0) for s in operable], dtype=np.float64)
    consec_win = np.asarray([s.get("max_consec_wins", 0.0) for s in operable], dtype=np.float64)
    return {
        "wr_med_operable": float(np.median(wr)),
        "wr_target_med_operable": float(np.median(wr_tgt)),
        "alpha_ann_mean_operable": float(np.mean(alpha)),
        "expectancy_net_med_operable": float(np.median(exp)),
        "mdd_med_operable": float(np.median(mdd)),
        "hold_med_operable": float(np.median(hold)),
        "max_hold_bars_p75_operable": float(np.percentile(max_hold, 75)),
        "expected_hold_score_med_operable": float(np.median(hold_score)),
        "early_take_dependency_med_operable": float(np.median(early_dep)),
        "swing_survival_3d_med_operable": float(np.median(survival_3d)),
        "wr_after_3_bars_med_operable": float(np.median(wr_after_3)),
        "target_wr_after_3_bars_med_operable": float(np.median(tgt_after_3)),
        "n_buy_operable": int(len(operable)),
        "pct_trades_below_breakeven_med_operable": float(np.median(pct_below)),
        "max_consec_losses_p75_operable": float(np.percentile(consec_loss, 75)) if consec_loss.size else 0.0,
        "max_consec_wins_med_operable": float(np.median(consec_win)),
    }


def enforce_operational_buy_gate(
    sig: str,
    *,
    operable: bool,
    stage_num: int,
    timing_sub: str,
    estagio: str,
    entry_score: float,
    confidence: float,
    rank_score: float,
    net_potential_pct: float,
    close_val: float,
    pivot: float,
    s1: float,
    r1: float,
    expected_hold_score: float = 100.0,
    early_take_dependency: float = 0.0,
    alpha_ann: float = 0.0,
) -> Tuple[str, str]:
    """Demote BUYs that are not executable under the Premium/HQ swing policy."""
    if sig != "buy":
        return sig, ""
    if net_potential_pct < 0.05:
        return "hold", f"Potencial liquido {net_potential_pct*100:.1f}% < 5% (nao compensa custos)"
    if not operable:
        return "hold", "REGULAR: fora do universo operacional Premium/HQ"
    if not (stage_num == 2 and timing_sub in ("ideal", "momentum", "pullback")):
        return "hold", f"Timing {estagio}: aguardar Stage 2 ideal/momentum/pullback"
    if entry_score < 75.0:
        return "hold", f"Entry score {entry_score:.1f} < 75"
    if expected_hold_score < 70.0:
        return "hold", f"Expected hold score {expected_hold_score:.1f} < 70"
    if early_take_dependency > 0.45:
        return "hold", f"Fast-edge: early take dependency {early_take_dependency*100:.0f}% > 45%"
    if alpha_ann < -0.10 and expected_hold_score < 80.0:
        return "hold", f"Alpha operacional {alpha_ann*100:.1f}% e holdability insuficiente"
    if confidence < 75.0:
        return "hold", f"Confidence {confidence:.1f} < 75"
    if rank_score < 80.0:
        return "hold", f"Rank {rank_score:.1f} < 80"
    if np.isfinite(pivot) and close_val < pivot:
        return "hold", f"Abaixo do Pivot @{pivot:.2f}: aguardar confirmacao"
    if np.isfinite(s1) and close_val <= s1:
        return "hold", f"Suporte S1 @{s1:.2f} rompido/nao intacto"
    if np.isfinite(r1) and close_val > r1:
        return "hold", f"Esticado acima de R1 @{r1:.2f}: aguardar pullback"
    return sig, ""


def _attach_benchmark_stats(stats: Dict[str, float], close: np.ndarray) -> Dict[str, float]:
    buy_hold_return = buyhold_capped(close)
    buy_hold_cagr = _compute_cagr(buy_hold_return, len(close))
    stats["buy_hold_return"] = float(buy_hold_return)
    stats["buy_hold_cagr"] = float(buy_hold_cagr)
    stats["alpha_ann"] = float(stats.get("cagr", _compute_cagr(stats.get("total_return", 0.0), len(close))) - buy_hold_cagr)
    if "alpha_after_3_bars" in stats:
        stats["alpha_after_3_bars"] = float(stats.get("alpha_after_3_bars", 0.0) - buy_hold_cagr)
        stats["expected_hold_score"] = expected_hold_score_from_stat(stats)
    return stats


def _finalize_backtest_stats(
    trade_rets: List[float],
    trade_exit_types: List[str],
    trade_hold_bars: List[float],
    exposure: float,
    total_return: float,
    mdd: float,
    n_bars: int,
    max_drawdown_duration: int,
    early_take_deferred_events: int = 0,
    trade_rets_after_3: Optional[List[float]] = None,
    trade_target_after_3: Optional[List[bool]] = None,
    early_take_events: int = 0,
    early_take_dependency_events: int = 0,
) -> Dict[str, float]:
    base_stats = {
        "total_return": float(total_return),
        "mdd": float(mdd),
        "sharpe": 0.0,
        "sortino": 0.0,
        "profit_factor": 0.0,
        "expectancy": 0.0,
        "payoff_ratio": 0.0,
        "max_drawdown_duration": float(max_drawdown_duration),
        "cagr": _compute_cagr(total_return, n_bars),
        "n_trades": 0.0,
        "win_rate": 0.0,
        "win_rate_target": 0.0,
        "win_rate_target_robust": 0.0,
        "pct_exit_take": 0.0,
        "pct_exit_stop": 0.0,
        "pct_exit_trailing": 0.0,
        "pct_exit_time": 0.0,
        "pct_exit_hard_loss": 0.0,
        "pct_exit_early": 0.0,
        "pct_early_exit_take": 0.0,
        "pct_early_exit_stop": 0.0,
        "pct_early_exit_trailing": 0.0,
        "pct_early_exit_time": 0.0,
        "pct_early_exit_hard_loss": 0.0,
        "early_take_deferred_events": float(early_take_deferred_events),
        "early_take_defer_per_trade": 0.0,
        "wr_after_3_bars": 0.0,
        "target_wr_after_3_bars": 0.0,
        "expectancy_after_3_bars": 0.0,
        "alpha_after_3_bars": 0.0,
        "early_take_events": float(early_take_events),
        "early_take_dependency": 0.0,
        "swing_survival_3d": 0.0,
        "expected_hold_score": 0.0,
        "avg_trade": 0.0,
        "trade_std": 0.0,
        "avg_hold_bars": 0.0,
        "median_hold_bars": 0.0,
        "max_hold_bars": 0.0,
        "exposure": float(exposure),
        "pct_gt15": 0.0,
        "pct_10_15": 0.0,
        "pct_5_10": 0.0,
        "pct_2_5": 0.0,
        "pct_0_2": 0.0,
        "pct_n2_0": 0.0,
        "pct_n5_n2": 0.0,
        "pct_n10_n5": 0.0,
        "pct_lt_n10": 0.0,
        "dist_quality": 0.0,
        "big_wins_pct": 0.0,
        "big_losses_pct": 0.0,
        "max_consec_losses": 0.0,
        "max_consec_wins": 0.0,
        "current_streak": 0.0,
        # T3 diagnostics — share of trades whose magnitude is below the
        # roundtrip-cost break-even (default ~1.1% mirrors README cost model
        # ~0.55% + IR allowance). Configurable via GA_BREAKEVEN_MAGNITUDE.
        "pct_trades_below_breakeven": 0.0,
        "breakeven_magnitude": float(_BREAKEVEN_MAGNITUDE),
    }
    if len(trade_rets) == 0:
        return base_stats

    tr = np.asarray(trade_rets, dtype=np.float64)
    exit_arr = np.asarray(trade_exit_types)
    hold_arr = np.asarray(trade_hold_bars, dtype=np.float64) if len(trade_hold_bars) > 0 else np.zeros(len(tr), dtype=np.float64)
    if hold_arr.shape[0] != tr.shape[0]:
        hold_arr = np.resize(hold_arr, tr.shape[0])
    after3_arr = np.asarray(trade_rets_after_3 or [], dtype=np.float64)
    after3_arr = after3_arr[np.isfinite(after3_arr)]
    target3_arr = np.asarray(trade_target_after_3 or [], dtype=bool)
    n_years = max(float(n_bars) / 252.0, 0.1)
    trades_per_year = len(tr) / n_years
    ann_factor = np.sqrt(min(trades_per_year, 252.0))
    mean_tr = float(np.mean(tr))
    std_tr = float(np.std(tr))
    downside = np.minimum(tr, 0.0)
    downside_dev = float(np.sqrt(np.mean(np.square(downside)))) if len(downside) > 0 else 0.0

    pct_exit_take = float((exit_arr == "take").mean()) if len(exit_arr) > 0 else 0.0
    pct_exit_stop = float(((exit_arr == "stop") | (exit_arr == "hard_loss")).mean()) if len(exit_arr) > 0 else 0.0
    pct_exit_trailing = float((exit_arr == "trailing").mean()) if len(exit_arr) > 0 else 0.0
    pct_exit_time = float((exit_arr == "time").mean()) if len(exit_arr) > 0 else 0.0
    pct_exit_hard_loss = float((exit_arr == "hard_loss").mean()) if len(exit_arr) > 0 else 0.0
    early_exit_mask = hold_arr < 3.0
    swing_survival_3d = float((hold_arr >= 3.0).mean()) if len(hold_arr) > 0 else 0.0
    pct_exit_early = float(early_exit_mask.mean()) if len(hold_arr) > 0 else 0.0
    pct_early_exit_take = float(((exit_arr == "take") & early_exit_mask).mean()) if len(exit_arr) > 0 else 0.0
    pct_early_exit_stop = float((((exit_arr == "stop") | (exit_arr == "hard_loss")) & early_exit_mask).mean()) if len(exit_arr) > 0 else 0.0
    pct_early_exit_trailing = float(((exit_arr == "trailing") & early_exit_mask).mean()) if len(exit_arr) > 0 else 0.0
    pct_early_exit_time = float(((exit_arr == "time") & early_exit_mask).mean()) if len(exit_arr) > 0 else 0.0
    pct_early_exit_hard_loss = float(((exit_arr == "hard_loss") & early_exit_mask).mean()) if len(exit_arr) > 0 else 0.0
    take_mask = (exit_arr == "take")
    time_pos_mask = (exit_arr == "time") & (tr > 0)
    wr_target_robust = float((take_mask | time_pos_mask).mean()) if len(exit_arr) > 0 else 0.0
    wr_after_3 = float((after3_arr > 0.0).mean()) if len(after3_arr) > 0 else 0.0
    target_wr_after_3 = float(target3_arr.mean()) if len(target3_arr) > 0 else 0.0
    expectancy_after_3 = float(np.mean(after3_arr)) if len(after3_arr) > 0 else 0.0
    alpha_after_3 = float(np.clip(expectancy_after_3 * (252.0 / 3.0), -1.0, 1.0))
    early_take_dependency = (
        float(early_take_dependency_events) / max(1.0, float(early_take_events))
        if early_take_events > 0 else 0.0
    )

    wins = tr[tr > 0]
    losses = tr[tr < 0]
    avg_win = float(np.mean(wins)) if len(wins) > 0 else 0.0
    avg_loss = abs(float(np.mean(losses))) if len(losses) > 0 else 0.0
    gross_profit = float(np.sum(wins)) if len(wins) > 0 else 0.0
    gross_loss = abs(float(np.sum(losses))) if len(losses) > 0 else 0.0
    win_rate = float((tr > 0).mean())
    expectancy = float(np.clip(win_rate * avg_win - (1.0 - win_rate) * avg_loss, -1.0, 1.0))
    ann_sharpe = float(np.clip(_safe_metric_ratio(mean_tr, std_tr, cap=10.0) * ann_factor, -10.0, 10.0))
    ann_sortino = float(np.clip(_safe_metric_ratio(mean_tr, downside_dev, cap=10.0) * ann_factor, -10.0, 10.0))
    profit_factor = _safe_positive_ratio(gross_profit, gross_loss, cap=10.0)
    payoff_ratio = _safe_positive_ratio(avg_win, avg_loss, cap=10.0)

    pct_gt15 = float((tr > 0.15).mean())
    pct_10_15 = float(((tr > 0.10) & (tr <= 0.15)).mean())
    pct_5_10 = float(((tr > 0.05) & (tr <= 0.10)).mean())
    pct_2_5 = float(((tr > 0.02) & (tr <= 0.05)).mean())
    pct_0_2 = float(((tr > 0.00) & (tr <= 0.02)).mean())
    pct_n2_0 = float(((tr > -0.02) & (tr <= 0.00)).mean())
    pct_n5_n2 = float(((tr > -0.05) & (tr <= -0.02)).mean())
    pct_n10_n5 = float(((tr > -0.10) & (tr <= -0.05)).mean())
    pct_lt_n10 = float((tr <= -0.10).mean())
    big_wins = pct_gt15 + pct_10_15 + pct_5_10
    big_losses = pct_lt_n10 + pct_n10_n5 + pct_n5_n2
    dist_quality = float(np.clip((big_wins - big_losses + 0.5), 0.0, 1.0))

    loss_mask = tr < 0
    win_mask = tr > 0
    max_consec_losses = _max_consecutive(loss_mask)
    max_consec_wins = _max_consecutive(win_mask)
    signs = np.sign(tr).astype(np.int8)
    last_sign = int(signs[-1])
    if last_sign == 0:
        current_streak = 0
    else:
        # Trailing run of the same sign at the tail.
        diff_from_end = np.flatnonzero(signs[::-1] != last_sign)
        streak_len = int(diff_from_end[0]) if diff_from_end.size else int(signs.size)
        current_streak = last_sign * streak_len

    # T3: fraction of trades that didn't move enough to clear costs (coin flips).
    pct_trades_below_breakeven = float((np.abs(tr) < _BREAKEVEN_MAGNITUDE).mean())

    base_stats.update({
        "sharpe": ann_sharpe,
        "sortino": ann_sortino,
        "profit_factor": profit_factor,
        "expectancy": expectancy,
        "payoff_ratio": payoff_ratio,
        "n_trades": float(len(tr)),
        "win_rate": win_rate,
        "win_rate_target": pct_exit_take,
        "win_rate_target_robust": wr_target_robust,
        "pct_exit_take": pct_exit_take,
        "pct_exit_stop": pct_exit_stop,
        "pct_exit_trailing": pct_exit_trailing,
        "pct_exit_time": pct_exit_time,
        "pct_exit_hard_loss": pct_exit_hard_loss,
        "pct_exit_early": pct_exit_early,
        "pct_early_exit_take": pct_early_exit_take,
        "pct_early_exit_stop": pct_early_exit_stop,
        "pct_early_exit_trailing": pct_early_exit_trailing,
        "pct_early_exit_time": pct_early_exit_time,
        "pct_early_exit_hard_loss": pct_early_exit_hard_loss,
        "early_take_deferred_events": float(early_take_deferred_events),
        "early_take_defer_per_trade": float(early_take_deferred_events) / max(1.0, float(len(tr))),
        "wr_after_3_bars": wr_after_3,
        "target_wr_after_3_bars": target_wr_after_3,
        "expectancy_after_3_bars": expectancy_after_3,
        "alpha_after_3_bars": alpha_after_3,
        "early_take_events": float(early_take_events),
        "early_take_dependency": early_take_dependency,
        "swing_survival_3d": swing_survival_3d,
        "avg_trade": mean_tr,
        "trade_std": std_tr,
        "avg_hold_bars": float(np.mean(hold_arr)) if len(hold_arr) > 0 else 0.0,
        "median_hold_bars": float(np.median(hold_arr)) if len(hold_arr) > 0 else 0.0,
        "max_hold_bars": float(np.max(hold_arr)) if len(hold_arr) > 0 else 0.0,
        "pct_gt15": pct_gt15,
        "pct_10_15": pct_10_15,
        "pct_5_10": pct_5_10,
        "pct_2_5": pct_2_5,
        "pct_0_2": pct_0_2,
        "pct_n2_0": pct_n2_0,
        "pct_n5_n2": pct_n5_n2,
        "pct_n10_n5": pct_n10_n5,
        "pct_lt_n10": pct_lt_n10,
        "dist_quality": dist_quality,
        "big_wins_pct": big_wins,
        "big_losses_pct": big_losses,
        "max_consec_losses": float(max_consec_losses),
        "max_consec_wins": float(max_consec_wins),
        "current_streak": float(current_streak),
        "pct_trades_below_breakeven": pct_trades_below_breakeven,
        "breakeven_magnitude": float(_BREAKEVEN_MAGNITUDE),
    })
    base_stats["expected_hold_score"] = expected_hold_score_from_stat(base_stats)
    return base_stats


def backtest_stats_global_intraday(o, h, l, c, score_matrix, atr, gp: GlobalParams, precomputed: Optional[Dict[str, np.ndarray]] = None, stage_gate: Optional[str] = None) -> Dict[str, float]:
    o = np.asarray(o, dtype=np.float64)
    h = np.asarray(h, dtype=np.float64)
    l = np.asarray(l, dtype=np.float64)
    c = np.asarray(c, dtype=np.float64)
    atr = np.asarray(atr, dtype=np.float64)
    x = np.asarray(score_matrix, dtype=np.float64)
    n = len(c)
    if n < 5 or x.ndim != 2 or x.shape[0] != n:
        return {"total_return": 0.0, "mdd": 0.0, "sharpe": 0.0, "n_trades": 0.0, "win_rate": 0.0, "avg_trade": 0.0}

    # --- Apply Minervini stage gate (opcional) ---
    _gate = stage_gate if stage_gate is not None else GA_STAGE_GATE
    if _gate != "off":
        x = _apply_stage_gate_to_score_matrix(x, c, _gate)

    feat_n = max(1, x.shape[1])
    ma = rolling_mean_np(c, int(gp.ma_filter_period), max(20, int(gp.ma_filter_period // 2)))
    if precomputed is not None and ("vol_rank" in precomputed):
        vol_rank = np.asarray(precomputed["vol_rank"], dtype=np.float64)
    else:
        vol_rank = rolling_percentile_rank(atr / np.maximum(c, ATR_EPS), 252)

    # Weighted voting (magnitude-aware)
    votes_long, votes_short = compute_weighted_votes(x, gp.z_threshold, feat_n)
    score_raw = votes_long - votes_short
    score_ev = ewm_mean_np(score_raw, int(gp.signal_ema_span))
    score_pctl = rolling_quantile_trigger(score_ev, float(gp.score_percentile_trigger), max(63, SCORE_LOOKBACK))

    score95 = np.nanpercentile(np.abs(score_ev), 95) if np.isfinite(np.nanmax(np.abs(score_ev))) else 1.0
    score95 = max(score95, ATR_EPS)

    # Regime score (multi-factor bull/bear detection)
    ma50_exit = rolling_mean_np(c, 50, 20)
    ma200 = rolling_mean_np(c, 200, 50)
    regime_score = compute_regime_score(c, ma200, vol_rank)

    # Volume confirmation: precompute volume moving averages
    vol_data = precomputed.get("volume", None) if precomputed is not None else None
    vol_ma20 = None
    vol_ma50 = None
    if vol_data is not None and gp.volume_confirm_mode > 0:
        vol_arr = np.asarray(vol_data, dtype=np.float64)
        vol_ma20 = rolling_mean_np(vol_arr, 20, 5)
        if gp.volume_confirm_mode == 2:
            vol_ma50 = rolling_mean_np(vol_arr, 50, 10)

    # Momentum confirmation: precompute N-day returns
    mom_days = int(gp.momentum_confirm_days)
    mom_ret = np.full(n, np.nan, dtype=np.float64)
    if mom_days > 0:
        mom_ret[mom_days:] = (c[mom_days:] / np.maximum(c[:-mom_days], 1e-8)) - 1.0

    # v5/v7 gates: precompute Woodie daily pivot + R1/S1 do bar anterior.
    # Usado tanto em evaluate_genome_full (fitness GA) quanto em apply.
    pivot_prev = np.full(n, np.nan, dtype=np.float64)
    r1_prev = np.full(n, np.nan, dtype=np.float64)
    s1_prev = np.full(n, np.nan, dtype=np.float64)
    if n >= 2:
        pivot_prev[1:] = (h[:-1] + l[:-1] + c[:-1]) / 3.0
        r1_prev[1:] = 2.0 * pivot_prev[1:] - l[:-1]
        s1_prev[1:] = 2.0 * pivot_prev[1:] - h[:-1]

    min_hold_bars = int(max(0, getattr(gp, "min_hold_bars", 3)))
    early_exit_block_bars = int(max(min_hold_bars, getattr(gp, "early_exit_block_bars", min_hold_bars)))
    profit_take_min_bars = int(max(min_hold_bars, getattr(gp, "profit_take_min_bars", min_hold_bars)))
    early_take_quality_gate = float(np.clip(getattr(gp, "early_take_quality_gate", 0.0), 0.0, 1.0))
    early_take_score_decay_max = float(np.clip(getattr(gp, "early_take_score_decay_max", 0.35), 0.0, 1.0))

    equity = 1.0
    peak = 1.0
    mdd = 0.0
    trade_rets = []
    trade_exit_types = []  # "stop", "take", "time", "hard_loss"
    trade_hold_bars = []
    trade_rets_after_3 = []
    trade_target_after_3 = []
    pos = 0
    entry_px = np.nan
    entry_bar_idx = -1
    entry_side = 0
    entry_take_abs = 0.0
    realized_partial_ret = 0.0
    bars = 0
    partial_taken = False
    partial_taken_2 = False
    max_fav = 0.0  # track maximum favorable excursion for trailing stop
    entry_score_strength = 0.0
    early_take_deferred_events = 0
    early_take_events = 0
    early_take_dependency_events = 0
    consec_long = 0
    consec_short = 0
    consec_stops = 0
    cooldown = 0
    exposure_acc = 0.0
    current_drawdown_duration = 0
    max_drawdown_duration = 0

    def _after_3_snapshot_ret() -> Tuple[Optional[float], bool]:
        if entry_bar_idx < 0 or entry_px <= 0.0 or entry_side == 0:
            return None, False
        idx3 = entry_bar_idx + 3
        if idx3 >= n:
            return None, False
        gross = (float(c[idx3]) / max(entry_px, ATR_EPS) - 1.0) * float(entry_side)
        net = gross - COST_PER_TRADE_PCT
        if net > 0.0:
            net *= (1.0 - IR_SWING_PCT)
        lo = min(n, idx3 + 1)
        if entry_side > 0:
            max_fav_3 = float(np.nanmax(h[entry_bar_idx + 1:lo] - entry_px)) if lo > entry_bar_idx + 1 else 0.0
        else:
            max_fav_3 = float(np.nanmax(entry_px - l[entry_bar_idx + 1:lo])) if lo > entry_bar_idx + 1 else 0.0
        target_hit_3 = bool(max_fav_3 >= max(entry_take_abs, ATR_EPS))
        return float(net), target_hit_3

    def _record_trade(ret: float, exit_type: str, hold_bars: float) -> None:
        nonlocal early_take_events, early_take_dependency_events
        after3_ret, target_hit_3 = _after_3_snapshot_ret()
        if after3_ret is not None:
            trade_rets_after_3.append(after3_ret)
            trade_target_after_3.append(target_hit_3)
        if exit_type == "take" and hold_bars < 3.0:
            early_take_events += 1
            if after3_ret is not None and after3_ret <= 0.0:
                early_take_dependency_events += 1
        trade_rets.append(float(ret))
        trade_exit_types.append(str(exit_type))
        trade_hold_bars.append(float(max(1.0, hold_bars)))

    for i in range(1, n):
        if cooldown > 0:
            cooldown -= 1

        if abs(pos) > 0:
            exposure_acc += float(min(1.0, abs(pos)))
        if pos != 0:
            bars += 1
            # -- Dynamic stop tightening --
            tighten = 1.0
            if bars >= max(int(gp.stop_tighten_after_bars), min_hold_bars):
                tighten = gp.stop_tighten_factor
            elif bars >= max(3, min_hold_bars):
                # Early P&L: tighten if underwater after 3+ bars
                early_pnl = (c[i - 1] / max(entry_px, ATR_EPS) - 1.0) * np.sign(pos)
                if early_pnl < -0.002:
                    tighten = max(gp.stop_tighten_factor, 0.85)
            # Vol-regime stop adjustment (mode 1: widen stops in high vol)
            vol_stop_adj = 1.0
            if gp.vol_regime_mode == 1 and np.isfinite(vol_rank[i - 1]):
                if vol_rank[i - 1] > 0.75:
                    vol_stop_adj = 1.15
                elif vol_rank[i - 1] < 0.25:
                    vol_stop_adj = 0.90
            stop_mult = gp.stop_atr_mult * tighten * vol_stop_adj
            stop_abs = max(ATR_EPS, stop_mult * max(atr[i], ATR_EPS))
            take_abs = gp.reward_risk_ratio * stop_abs
            hard_loss = abs(o[i] / max(entry_px, ATR_EPS) - 1.0)

            if hard_loss > gp.max_loss_per_trade_pct:
                final_leg_ret = (o[i] / entry_px - 1.0) * pos - COST_PER_TRADE_PCT
                trade_ret = float(realized_partial_ret + final_leg_ret)
                equity *= (1.0 + final_leg_ret)
                _record_trade(trade_ret, "hard_loss", float(max(1, bars)))
                consec_stops += 1 if trade_ret < 0 else 0
                if trade_ret > 0:
                    consec_stops = 0
                pos = 0
                entry_bar_idx = -1
                entry_side = 0
                entry_take_abs = 0.0
                realized_partial_ret = 0.0
                bars = 0
                partial_taken = False
                partial_taken_2 = False
                max_fav = 0.0
                entry_score_strength = 0.0
                continue

            fav = ((h[i] - entry_px) if pos > 0 else (entry_px - l[i]))
            adv = ((entry_px - l[i]) if pos > 0 else (h[i] - entry_px))
            max_fav = max(max_fav, fav)

            def _should_defer_early_take() -> bool:
                if profit_take_min_bars <= 0 or bars >= profit_take_min_bars:
                    return False
                if early_take_quality_gate <= 1e-12:
                    return True
                if pos < 0:
                    return False
                idx_prev = max(0, i - 1)
                signed_score = float(score_ev[idx_prev]) * float(np.sign(pos))
                score_strength_now = float(np.clip(signed_score / score95, 0.0, 1.0)) if np.isfinite(signed_score) else 0.0
                score_decay = max(0.0, float(entry_score_strength) - score_strength_now)
                pivot_ok = (not np.isfinite(pivot_prev[idx_prev])) or (c[idx_prev] >= pivot_prev[idx_prev])
                support_ok = (not np.isfinite(s1_prev[idx_prev])) or (c[idx_prev] >= s1_prev[idx_prev])
                trend_ok = True
                if np.isfinite(ma50_exit[idx_prev]) and np.isfinite(ma200[idx_prev]):
                    ma50_rising = idx_prev < 5 or ma50_exit[idx_prev] >= ma50_exit[max(0, idx_prev - 5)]
                    trend_ok = c[idx_prev] >= ma200[idx_prev] and (ma50_exit[idx_prev] >= ma200[idx_prev] or ma50_rising)
                return bool(
                    score_strength_now >= early_take_quality_gate
                    and score_decay <= early_take_score_decay_max
                    and pivot_ok
                    and support_ok
                    and trend_ok
                )

            # -- Trailing stop logic --
            effective_stop = stop_abs
            if gp.trailing_stop_mode >= 1 and max_fav > stop_abs:
                # Mode 1+2: move stop to breakeven after profit > 1x stop
                effective_stop = max_fav  # breakeven = 0 adverse from max
                if gp.trailing_stop_mode == 2 and max_fav > 2.0 * stop_abs:
                    # Mode 2: trail at 50% of max favorable excursion
                    effective_stop = 0.5 * max_fav

            early_profit_threshold = take_abs
            if gp.partial_take_pct > 0:
                early_profit_threshold = min(early_profit_threshold, gp.partial_take_level * stop_abs)
            if gp.partial_take_pct_2 > 0 and partial_taken:
                early_profit_threshold = min(early_profit_threshold, gp.partial_take_level_2 * stop_abs)
            defer_early_take = _should_defer_early_take() if fav >= early_profit_threshold else False
            profit_take_allowed = (bars >= profit_take_min_bars) or (not defer_early_take)
            if defer_early_take:
                early_take_deferred_events += 1

            partial_take_allowed = profit_take_allowed or (defer_early_take and bars < profit_take_min_bars)

            if partial_take_allowed and gp.partial_take_pct > 0 and (not partial_taken) and fav >= gp.partial_take_level * stop_abs:
                part_ret = gp.partial_take_pct * gp.partial_take_level * stop_abs / max(entry_px, ATR_EPS)
                net_part_ret = part_ret - 0.0003
                equity *= (1.0 + net_part_ret)
                realized_partial_ret += float(net_part_ret)
                pos = pos * (1.0 - gp.partial_take_pct)
                partial_taken = True

            # 2nd partial take at higher level
            if partial_take_allowed and gp.partial_take_pct_2 > 0 and partial_taken and (not partial_taken_2) and fav >= gp.partial_take_level_2 * stop_abs:
                part_ret2 = gp.partial_take_pct_2 * gp.partial_take_level_2 * stop_abs / max(entry_px, ATR_EPS)
                net_part_ret2 = part_ret2 - 0.0003
                equity *= (1.0 + net_part_ret2)
                realized_partial_ret += float(net_part_ret2)
                pos = pos * (1.0 - gp.partial_take_pct_2)
                partial_taken_2 = True

            # Use effective_stop for trailing, but original stop_abs for take/time
            trail_adv = max_fav - fav  # how far price pulled back from best
            trailing_active = gp.trailing_stop_mode > 0 and max_fav > stop_abs
            base_stop_hit = (adv >= stop_abs) if gp.trailing_stop_mode == 0 else ((not trailing_active) and adv >= stop_abs)
            trailing_stop_hit = trailing_active and trail_adv >= effective_stop
            stop_hit = bool(base_stop_hit or (bars >= early_exit_block_bars and trailing_stop_hit))
            exit_reason = "stop" if base_stop_hit else ("trailing" if (bars >= early_exit_block_bars and trailing_stop_hit) else "")
            take_hit = profit_take_allowed and (fav >= take_abs)
            time_stop = (bars >= max(int(gp.time_stop_bars), min_hold_bars)) and (fav < 0.5 * stop_abs)

            if stop_hit or take_hit or time_stop:
                exit_px = c[i]
                if stop_hit:
                    # For trailing stop: exit at trailed level, not original stop
                    if exit_reason == "trailing":
                        trail_stop_px = entry_px + np.sign(pos) * (max_fav - effective_stop)
                        ideal_exit = trail_stop_px
                    else:
                        ideal_exit = entry_px - np.sign(pos) * stop_abs
                    if pos > 0:
                        exit_px = min(ideal_exit, o[i]) if o[i] < ideal_exit else ideal_exit
                    else:
                        exit_px = max(ideal_exit, o[i]) if o[i] > ideal_exit else ideal_exit
                elif take_hit:
                    ideal_exit = entry_px + np.sign(pos) * take_abs
                    if pos > 0:
                        exit_px = max(ideal_exit, o[i]) if o[i] > ideal_exit else ideal_exit
                    else:
                        exit_px = min(ideal_exit, o[i]) if o[i] < ideal_exit else ideal_exit
                
                gross_ret = (exit_px / entry_px - 1.0) * pos
                # Custos: corretagem + B3 + slippage
                cost = COST_PER_TRADE_PCT
                if partial_taken or partial_taken_2:
                    cost *= 0.7  # partial takes already paid some friction
                net_ret = gross_ret - cost
                # IR: 15% sobre lucro (swing trade, isenção mensal ignorada por conservadorismo)
                if net_ret > 0:
                    net_ret = net_ret * (1.0 - IR_SWING_PCT)
                trade_ret = float(realized_partial_ret + net_ret)
                equity *= (1.0 + net_ret)
                # Track exit type for win_rate_target metric
                if take_hit:
                    _exit_type = "take"
                elif exit_reason == "trailing":
                    _exit_type = "trailing"
                elif stop_hit:
                    _exit_type = "stop"
                else:
                    _exit_type = "time"
                _record_trade(trade_ret, _exit_type, float(max(1, bars)))
                if exit_reason == "stop" and trade_ret < 0:
                    consec_stops += 1
                elif trade_ret > 0:
                    consec_stops = 0
                pos = 0
                entry_bar_idx = -1
                entry_side = 0
                entry_take_abs = 0.0
                realized_partial_ret = 0.0
                bars = 0
                partial_taken = False
                partial_taken_2 = False
                max_fav = 0.0
                entry_score_strength = 0.0
                if gp.consecutive_loss_cooldown > 0 and consec_stops >= 2:
                    cooldown = gp.consecutive_loss_cooldown
                continue

        if pos == 0 and cooldown == 0 and np.isfinite(score_ev[i - 1]) and np.isfinite(score_pctl[i - 1]):
            if gp.volatility_filter_percentile > 0 and np.isfinite(vol_rank[i - 1]) and vol_rank[i - 1] < gp.volatility_filter_percentile:
                continue
            # Vol regime mode 2: skip entries in very high volatility periods
            if gp.vol_regime_mode == 2 and np.isfinite(vol_rank[i - 1]) and vol_rank[i - 1] > 0.85:
                continue
            # Liquidity filter (ATR proxy)
            if atr[i-1] < 0.01:
                continue
            # Min signal strength filter
            if gp.min_signal_strength > 0:
                if abs(score_ev[i - 1]) / score95 < gp.min_signal_strength:
                    continue
            # Entry score threshold filter (v4)
            if gp.entry_score_threshold > 0:
                if abs(score_ev[i - 1]) / score95 < gp.entry_score_threshold:
                    continue
            # Volume confirmation filter (v4)
            if gp.volume_confirm_mode == 1 and vol_ma20 is not None and i - 1 < len(vol_ma20):
                if np.isfinite(vol_ma20[i - 1]) and vol_data[i - 1] < vol_ma20[i - 1]:
                    continue
            elif gp.volume_confirm_mode == 2 and vol_ma50 is not None and i - 1 < len(vol_ma50):
                if np.isfinite(vol_ma50[i - 1]) and vol_data[i - 1] < vol_ma50[i - 1]:
                    continue
            # Momentum confirmation filter (v4)
            if mom_days > 0 and np.isfinite(mom_ret[i - 1]) and mom_ret[i - 1] < 0:
                continue
            # Regime filter (v4): continuous regime score replaces binary MA filter
            if gp.regime_threshold > 0 and np.isfinite(regime_score[i - 1]):
                if regime_score[i - 1] < gp.regime_threshold:
                    continue  # market regime unfavorable for longs

            vl = votes_long[i - 1]
            vs = votes_short[i - 1]
            long_raw = (vl >= gp.vote_threshold_long) and (score_ev[i - 1] >= score_pctl[i - 1])
            short_raw = (vs >= gp.vote_threshold_short) and (-score_ev[i - 1] >= score_pctl[i - 1])

            if long_raw:
                consec_long += 1
            else:
                consec_long = 0
            if short_raw:
                consec_short += 1
            else:
                consec_short = 0

            long_ok = consec_long >= gp.entry_confirmation_days
            short_ok = consec_short >= gp.entry_confirmation_days

            if gp.ma_filter_mode == 1 and np.isfinite(ma[i - 1]):
                if c[i - 1] < ma[i - 1]:
                    long_ok = long_ok and (score_ev[i - 1] * 0.5 >= score_pctl[i - 1])
                if c[i - 1] > ma[i - 1]:
                    short_ok = short_ok and (-score_ev[i - 1] * 0.5 >= score_pctl[i - 1])
            elif gp.ma_filter_mode == 2 and np.isfinite(ma[i - 1]):
                if c[i - 1] < ma[i - 1]:
                    long_ok = False
                if c[i - 1] > ma[i - 1]:
                    short_ok = False

            # v5 pivot gate (ATR-based): bloqueia buy se close abaixo do pivot_prev
            # por mais de gene*ATR. gene=1.0 desliga. Aplicado no backtest do GA
            # (antes so estava em vectorized_signals => GA nao otimizava este gene).
            _ea = float(getattr(gp, "entry_aggressiveness", 1.0))
            if long_ok and _ea < 1.0 - 1e-9 and np.isfinite(pivot_prev[i - 1]):
                tolerance = _ea * float(atr[i - 1])
                if c[i - 1] < pivot_prev[i - 1] - tolerance:
                    long_ok = False
            # v7 resistance gate (ATR-based): bloqueia buy se close > R1 + gene*ATR
            _rog = float(getattr(gp, "resistance_overext_gate", 0.0))
            if long_ok and _rog > 1e-9 and np.isfinite(r1_prev[i - 1]):
                if c[i - 1] > r1_prev[i - 1] + _rog * float(atr[i - 1]):
                    long_ok = False
            # v7 support gate (ATR-based): bloqueia buy se close < S1 - gene*ATR
            _sbg = float(getattr(gp, "support_broken_gate", 0.0))
            if long_ok and _sbg > 1e-9 and np.isfinite(s1_prev[i - 1]):
                if c[i - 1] < s1_prev[i - 1] - _sbg * float(atr[i - 1]):
                    long_ok = False

            side = 1 if long_ok else (-1 if (short_ok and not LONG_ONLY) else 0)
            if side != 0 and np.isfinite(o[i]) and np.isfinite(atr[i]):
                strength = float(np.clip(abs(score_ev[i - 1]) / score95, 0.0, 1.0))
                # Support-adaptive discount: scale by distance to recent support
                base_discount = gp.entry_discount_atr_frac * (1.0 - gp.score_strength_scaling * strength)
                recent_low = np.nanmin(l[max(0, i - 10):i]) if i > 0 else l[i]
                support_dist = (o[i] - recent_low) / max(atr[i], ATR_EPS) if np.isfinite(recent_low) else 1.0
                support_factor = float(np.clip(support_dist / 3.0, 0.3, 1.5))
                discount = base_discount * support_factor
                limit_px = o[i] - side * discount * atr[i]
                fill = (l[i] <= limit_px <= h[i])
                if fill and limit_px > 0:
                    pos = side
                    entry_px = float(limit_px)
                    entry_bar_idx = i
                    entry_side = int(side)
                    entry_take_abs = float(gp.reward_risk_ratio * max(ATR_EPS, gp.stop_atr_mult * max(atr[i], ATR_EPS)))
                    realized_partial_ret = 0.0
                    bars = 0
                    partial_taken = False
                    partial_taken_2 = False
                    max_fav = 0.0
                    entry_score_strength = strength
                elif np.isfinite(o[i]) and o[i] > 0:
                    pos = side
                    entry_px = float(o[i])
                    entry_bar_idx = i
                    entry_side = int(side)
                    entry_take_abs = float(gp.reward_risk_ratio * max(ATR_EPS, gp.stop_atr_mult * max(atr[i], ATR_EPS)))
                    realized_partial_ret = 0.0
                    bars = 0
                    partial_taken = False
                    partial_taken_2 = False
                    max_fav = 0.0
                    entry_score_strength = strength

        peak = max(peak, equity)
        drawdown = (equity / max(peak, ATR_EPS)) - 1.0
        mdd = min(mdd, drawdown)
        if drawdown < -1e-12:
            current_drawdown_duration += 1
            max_drawdown_duration = max(max_drawdown_duration, current_drawdown_duration)
        else:
            current_drawdown_duration = 0
        # Equity drawdown circuit-breaker (progressive re-entry: 20 bars, was 30)
        if gp.equity_drawdown_stop_pct > 0 and drawdown < -gp.equity_drawdown_stop_pct:
            cooldown = max(cooldown, 20)  # ~1 month pause after DD exceeds threshold

    exposure = float(exposure_acc / max(1, n - 1))
    return _finalize_backtest_stats(
        trade_rets=trade_rets,
        trade_exit_types=trade_exit_types,
        trade_hold_bars=trade_hold_bars,
        exposure=exposure,
        total_return=float(equity - 1.0),
        mdd=float(mdd),
        n_bars=n,
        max_drawdown_duration=max_drawdown_duration,
        early_take_deferred_events=early_take_deferred_events,
        trade_rets_after_3=trade_rets_after_3,
        trade_target_after_3=trade_target_after_3,
        early_take_events=early_take_events,
        early_take_dependency_events=early_take_dependency_events,
    )


def global_fitness_from_stats(per_ticker_stats: List[Dict[str, float]]) -> float:
    """
    Multi-objective fitness optimised for:
      - High win rate (prefer few quality trades over many losing ones)
      - Low max drawdown (MDD must stay small)
      - Beat buy-and-hold on annualized alpha
      - Statistical volume (enough trades for significance)
    """
    if len(per_ticker_stats) == 0:
        return -1e9
    sharpe    = np.array([s.get("sharpe", 0.0) for s in per_ticker_stats], dtype=np.float64)
    sortino   = np.array([s.get("sortino", 0.0) for s in per_ticker_stats], dtype=np.float64)
    ret       = np.array([s.get("total_return", 0.0) for s in per_ticker_stats], dtype=np.float64)
    raw_excess = np.array([s.get("excess_return", s.get("total_return", 0.0)) for s in per_ticker_stats], dtype=np.float64)
    alpha_ann_vals = np.array([_extract_alpha_ann(s) for s in per_ticker_stats], dtype=np.float64)
    expectancy_vals = np.array([s.get("expectancy", s.get("avg_trade", 0.0)) for s in per_ticker_stats], dtype=np.float64)
    payoff_vals = np.array([s.get("payoff_ratio", 0.0) for s in per_ticker_stats], dtype=np.float64)
    profit_factor_vals = np.array([s.get("profit_factor", 0.0) for s in per_ticker_stats], dtype=np.float64)
    cagr_vals = np.array([s.get("cagr", 0.0) for s in per_ticker_stats], dtype=np.float64)
    hold_avg_vals = np.array([s.get("avg_hold_bars", 0.0) for s in per_ticker_stats], dtype=np.float64)
    hold_med_vals = np.array([s.get("median_hold_bars", 0.0) for s in per_ticker_stats], dtype=np.float64)
    hold_max_vals = np.array([s.get("max_hold_bars", 0.0) for s in per_ticker_stats], dtype=np.float64)
    mdd_duration_vals = np.array([s.get("max_drawdown_duration", 0.0) for s in per_ticker_stats], dtype=np.float64)
    mdd_vals  = np.array([s.get("mdd", 0.0) for s in per_ticker_stats], dtype=np.float64)
    # Phase 1.3: Cap extreme MDD at -60% to prevent outliers (-99%) from destroying median
    mdd_vals  = np.clip(mdd_vals, -0.60, 0.0)
    ntr       = np.array([s.get("n_trades", 0.0)      for s in per_ticker_stats], dtype=np.float64)
    exposure  = np.array([s.get("exposure", 0.0)      for s in per_ticker_stats], dtype=np.float64)
    win_rates = np.array([s.get("win_rate", 0.0)      for s in per_ticker_stats], dtype=np.float64)
    wr_targets = np.array([s.get("win_rate_target", 0.0) for s in per_ticker_stats], dtype=np.float64)  # NEW
    dist_qual  = np.array([s.get("dist_quality", 0.5)  for s in per_ticker_stats], dtype=np.float64)
    big_wins   = np.array([s.get("big_wins_pct", 0.0)  for s in per_ticker_stats], dtype=np.float64)
    big_losses = np.array([s.get("big_losses_pct", 0.0) for s in per_ticker_stats], dtype=np.float64)

    med_sharpe        = float(np.median(sharpe))
    mean_sharpe       = float(np.mean(sharpe))
    med_sortino       = float(np.median(sortino))
    mean_sortino      = float(np.mean(sortino))
    mean_ret          = float(np.mean(ret))
    med_ret           = float(np.median(ret))
    mean_excess       = float(np.mean(raw_excess))
    med_excess        = float(np.median(raw_excess))
    mean_alpha_ann    = float(np.mean(alpha_ann_vals))
    med_alpha_ann     = float(np.median(alpha_ann_vals))
    mean_expectancy   = float(np.mean(expectancy_vals))
    med_expectancy    = float(np.median(expectancy_vals))
    mean_payoff       = float(np.mean(payoff_vals))
    med_payoff        = float(np.median(payoff_vals))
    mean_profit_factor = float(np.mean(profit_factor_vals))
    med_profit_factor = float(np.median(profit_factor_vals))
    mean_cagr         = float(np.mean(cagr_vals))
    med_cagr          = float(np.median(cagr_vals))
    mean_hold_avg     = float(np.mean(hold_avg_vals))
    med_hold_med      = float(np.median(hold_med_vals))
    p75_hold_max      = float(np.percentile(hold_max_vals, 75)) if len(hold_max_vals) > 0 else 0.0
    mean_mdd_duration = float(np.mean(mdd_duration_vals))
    med_mdd_duration  = float(np.median(mdd_duration_vals))
    pct_positive      = float((ret > 0).mean())
    pct_excess_pos    = float((raw_excess > 0).mean())
    pct_alpha_pos     = float((alpha_ann_vals > 0).mean())
    med_trades        = float(np.median(ntr))
    mean_trades       = float(np.mean(ntr))
    mean_exposure     = float(np.mean(exposure))
    mean_win_rate     = float(np.mean(win_rates))
    med_win_rate      = float(np.median(win_rates))
    mean_wr_target    = float(np.mean(wr_targets))
    med_wr_target     = float(np.median(wr_targets))
    mean_mdd          = float(np.mean(mdd_vals))   # negative
    median_mdd        = float(np.median(mdd_vals)) # negative
    alpha_pos_floor   = 0.22 if GA_ALPHA_FOCUS else 0.18
    op_metrics = operational_metrics_from_stats(per_ticker_stats)
    op_count = int(op_metrics.get("n_buy_operable", 0) or 0)
    op_hold_med = float(op_metrics.get("hold_med_operable", 0.0) or 0.0) if op_count >= 5 else med_hold_med
    op_hold_p75_max = (
        float(op_metrics.get("max_hold_bars_p75_operable", 0.0) or 0.0)
        if op_count >= 5 else p75_hold_max
    )
    op_expected_hold_score = float(op_metrics.get("expected_hold_score_med_operable", 0.0) or 0.0)
    op_early_take_dependency = float(op_metrics.get("early_take_dependency_med_operable", 1.0))
    op_swing_survival_3d = float(op_metrics.get("swing_survival_3d_med_operable", 0.0) or 0.0)
    op_wr_after_3 = float(op_metrics.get("wr_after_3_bars_med_operable", 0.0) or 0.0)

    # -- Activity bonus/penalty --------------------------------------------
    # Target: 15-80 trades per year per ticker. Penalise extremes.
    # Tighter target range (was 100) to reduce churn and cost drag.
    trade_bonus = 0.0
    if med_trades < 8:
        trade_bonus -= (8 - med_trades) * 0.10   # hard penalty for near-zero trades
    elif med_trades < 15:
        trade_bonus -= (15 - med_trades) * 0.04
    if med_trades > 80:
        trade_bonus -= (med_trades - 80) * 0.012  # tighter target (was 100 × 0.008)
    if med_trades > 200:
        trade_bonus -= (med_trades - 200) * 0.020  # heavy penalty above 200 (was 250)
    if med_trades > 400:
        trade_bonus -= (med_trades - 400) * 0.025  # catastrophic above 400/yr
    if mean_exposure < 0.40:
        trade_bonus -= (0.40 - mean_exposure) * 2.0

    # -- MDD penalty (v7 — smooth softplus, no hard walls) ------------------
    # Softplus replaces piecewise linear to avoid discontinuities in GA landscape
    def _softplus(x, k=5.0):
        """Smooth penalty: 0 when x<0, rises steeply when x>0."""
        cx = max(min(float(k * x), 50.0), -50.0)
        return math.log1p(math.exp(cx)) / k

    mdd_penalty = 0.0
    abs_mdd = abs(median_mdd)
    # Primary: smooth ramp centered at 15%, steep above 20%
    mdd_penalty += 1.6 * _softplus((abs_mdd - 0.15) / 0.03, k=5.0)
    # Bonus for excellent control
    if abs_mdd < 0.18:
        mdd_penalty -= 4.0
    if abs_mdd < 0.12:
        mdd_penalty -= 3.0

    # Tail-risk penalty (worst-quartile): smooth ramp above 22%
    mdd_p25 = float(np.percentile(mdd_vals, 25))
    abs_mdd_tail = abs(mdd_p25)
    mdd_penalty += 0.8 * _softplus((abs_mdd_tail - 0.22) / 0.04, k=5.0)
    if abs_mdd_tail > 0.30:
        mdd_penalty += (abs_mdd_tail - 0.30) * 60.0
    if abs_mdd_tail > 0.40:
        mdd_penalty += (abs_mdd_tail - 0.40) * 100.0

    alpha_drag_penalty = 0.0
    if mean_alpha_ann < -0.06 and abs_mdd > 0.10:
        alpha_drag_penalty += (abs_mdd - 0.10) * (40.0 if GA_ALPHA_FOCUS else 20.0)
    if mean_alpha_ann < -0.08 and abs_mdd > 0.12:
        alpha_drag_penalty += (abs_mdd - 0.12) * (80.0 if GA_ALPHA_FOCUS else 40.0)
    if med_alpha_ann < -0.06 and abs_mdd > 0.11:
        alpha_drag_penalty += (abs_mdd - 0.11) * (36.0 if GA_ALPHA_FOCUS else 18.0)
    if pct_alpha_pos < alpha_pos_floor and abs_mdd > 0.10:
        alpha_drag_penalty += (alpha_pos_floor - pct_alpha_pos) * (18.0 if GA_ALPHA_FOCUS else 9.0)

    # -- Under-performance penalty -----------------------------------------
    underperf_penalty = 0.0
    alpha_mean_w = 34.0 if GA_ALPHA_FOCUS else 24.0
    alpha_med_w = 20.0 if GA_ALPHA_FOCUS else 14.0
    alpha_floor_mean = -0.02 if GA_ALPHA_FOCUS else -0.03
    alpha_floor_med = -0.015 if GA_ALPHA_FOCUS else -0.025
    if mean_alpha_ann < 0:
        underperf_penalty += alpha_mean_w * abs(mean_alpha_ann)
    if med_alpha_ann < 0:
        underperf_penalty += alpha_med_w * abs(med_alpha_ann)
    if mean_alpha_ann < alpha_floor_mean:
        underperf_penalty += (alpha_floor_mean - mean_alpha_ann) * (22.0 if GA_ALPHA_FOCUS else 10.0)
    if med_alpha_ann < alpha_floor_med:
        underperf_penalty += (alpha_floor_med - med_alpha_ann) * (16.0 if GA_ALPHA_FOCUS else 8.0)
    if pct_alpha_pos < alpha_pos_floor:
        underperf_penalty += (alpha_pos_floor - pct_alpha_pos) * (10.0 if GA_ALPHA_FOCUS else 6.0)
    if pct_alpha_pos < 0.35:
        underperf_penalty += (0.35 - pct_alpha_pos) * (7.0 if GA_ALPHA_FOCUS else 5.0)
    if mean_alpha_ann < -0.08:
        underperf_penalty += (abs(mean_alpha_ann) - 0.08) * (60.0 if GA_ALPHA_FOCUS else 30.0)
    if mean_alpha_ann < -0.09:
        underperf_penalty += (abs(mean_alpha_ann) - 0.09) * (85.0 if GA_ALPHA_FOCUS else 42.0)
    if med_alpha_ann < -0.06:
        underperf_penalty += (abs(med_alpha_ann) - 0.06) * (40.0 if GA_ALPHA_FOCUS else 20.0)
    if med_alpha_ann < -0.075:
        underperf_penalty += (abs(med_alpha_ann) - 0.075) * (55.0 if GA_ALPHA_FOCUS else 28.0)
    if mean_ret < 0.015:
        underperf_penalty += (0.015 - mean_ret) * 25.0
    if mean_ret < 0.0:
        underperf_penalty += abs(mean_ret) * 30.0

    alpha_recovery_bonus = 0.0
    if mean_alpha_ann > -0.10:
        alpha_recovery_bonus += (mean_alpha_ann + 0.10) * (24.0 if GA_ALPHA_FOCUS else 12.0)
    if mean_alpha_ann > -0.12:
        alpha_recovery_bonus += (mean_alpha_ann + 0.12) * (18.0 if GA_ALPHA_FOCUS else 10.0)
    if mean_alpha_ann > -0.09:
        alpha_recovery_bonus += (mean_alpha_ann + 0.09) * (36.0 if GA_ALPHA_FOCUS else 18.0)
    if mean_alpha_ann > -0.08:
        alpha_recovery_bonus += (mean_alpha_ann + 0.08) * (28.0 if GA_ALPHA_FOCUS else 14.0)
    if mean_alpha_ann > -0.07:
        alpha_recovery_bonus += (mean_alpha_ann + 0.07) * (52.0 if GA_ALPHA_FOCUS else 26.0)
    if mean_alpha_ann > -0.04:
        alpha_recovery_bonus += (mean_alpha_ann + 0.04) * (40.0 if GA_ALPHA_FOCUS else 20.0)
    if med_alpha_ann > -0.10:
        alpha_recovery_bonus += (med_alpha_ann + 0.10) * (10.0 if GA_ALPHA_FOCUS else 6.0)
    if med_alpha_ann > -0.08:
        alpha_recovery_bonus += (med_alpha_ann + 0.08) * (20.0 if GA_ALPHA_FOCUS else 10.0)
    if med_alpha_ann > -0.06:
        alpha_recovery_bonus += (med_alpha_ann + 0.06) * (18.0 if GA_ALPHA_FOCUS else 10.0)
    if pct_alpha_pos > 0.17:
        alpha_recovery_bonus += (pct_alpha_pos - 0.17) * (10.0 if GA_ALPHA_FOCUS else 5.0)
    if pct_alpha_pos > 0.18:
        alpha_recovery_bonus += (pct_alpha_pos - 0.18) * (8.0 if GA_ALPHA_FOCUS else 4.0)
    if pct_alpha_pos > 0.30:
        alpha_recovery_bonus += (pct_alpha_pos - 0.30) * (12.0 if GA_ALPHA_FOCUS else 6.0)

    # -- Win-rate bonus (v9: operational floor at 60%) ----------
    # Rationale: WR < 60% nao deve ser operado (aprovado pelo usuario).
    # Gradient: hard penalty abaixo de 60% + bonus agressivo acima.
    win_rate_bonus = 0.0
    # HARD floor: penalty severa abaixo de 60% (novo em v9)
    if mean_win_rate < 0.60:
        win_rate_bonus -= (0.60 - mean_win_rate) * 30.0  # 2x antes (15->30)
    if mean_win_rate < 0.55:
        win_rate_bonus -= (0.55 - mean_win_rate) * 20.0  # penalty extra abaixo de 55%
    if mean_win_rate < 0.50:
        win_rate_bonus -= (0.50 - mean_win_rate) * 40.0  # catastrofico abaixo de 50%
    # Base: linear from 60% upward (BASELINE agora e 60%, nao 55%)
    if mean_win_rate > 0.60:
        win_rate_bonus += (mean_win_rate - 0.60) * 8.0
    if mean_win_rate > 0.65:
        win_rate_bonus += (mean_win_rate - 0.65) * 9.0
    if mean_win_rate > 0.70:
        win_rate_bonus += (mean_win_rate - 0.70) * 10.0
    # Median win rate (consistency across tickers)
    if med_win_rate < 0.60:
        win_rate_bonus -= (0.60 - med_win_rate) * 10.0  # penalty ate mediana >= 60%
    if med_win_rate > 0.60:
        win_rate_bonus += (med_win_rate - 0.60) * 4.0
    if med_win_rate > 0.65:
        win_rate_bonus += (med_win_rate - 0.65) * 6.0
    # v7: Aggressive push above current baseline (68%)
    # Steep gradient only kicks in above 0.68 to incentivize pushing past current ceiling
    if med_win_rate > 0.68:
        win_rate_bonus += (med_win_rate - 0.68) * 18.0
    if med_win_rate > 0.70:
        win_rate_bonus += (med_win_rate - 0.70) * 26.0
    if mean_win_rate > 0.68:
        win_rate_bonus += (mean_win_rate - 0.68) * 12.0

    # v9: penalty por pct_sub60 (quantos tickers estao abaixo de 60%)
    # Desincentiva modelos que tem WR mean alto mas muita variacao
    pct_sub60 = float((win_rates < 0.60).mean())
    if pct_sub60 > 0.30:
        win_rate_bonus -= (pct_sub60 - 0.30) * 15.0  # forte penalty se > 30% dos tickers sub-60

    # -- Win-rate TARGET bonus (v8: reward actual alvo hits) ----------
    # Pushes GA to find genomes where trades actually hit take-profit target,
    # not just get closed by trailing stop at small profits. Baseline median
    # across 119 tickers is ~45%; max ~83%. Aggressive gradient above 50%.
    # Bonus values calibrated so that +10pp on median adds ~15 to fitness
    # (comparable weight to WR bonus 40-60x at similar thresholds).
    wr_target_bonus = 0.0
    # Sub-35% penalty (alvo raramente atingido = modelo nao sabe onde colocar alvo)
    if mean_wr_target < 0.35:
        wr_target_bonus -= (0.35 - mean_wr_target) * 25.0
    # Linear from 35% baseline upward
    if mean_wr_target > 0.35:
        wr_target_bonus += (mean_wr_target - 0.35) * 10.0
    # Tiered: aggressive rewards above 45% (current baseline median)
    if mean_wr_target > 0.45:
        wr_target_bonus += (mean_wr_target - 0.45) * 20.0
    if mean_wr_target > 0.55:
        wr_target_bonus += (mean_wr_target - 0.55) * 30.0
    if mean_wr_target > 0.65:
        wr_target_bonus += (mean_wr_target - 0.65) * 40.0
    # Median-based reward (consistencia across tickers)
    if med_wr_target > 0.40:
        wr_target_bonus += (med_wr_target - 0.40) * 8.0
    # Aggressive push above current median 45.5%
    if med_wr_target > 0.50:
        wr_target_bonus += (med_wr_target - 0.50) * 25.0
    if med_wr_target > 0.60:
        wr_target_bonus += (med_wr_target - 0.60) * 45.0
    if med_wr_target > 0.70:
        wr_target_bonus += (med_wr_target - 0.70) * 60.0

    # -- Consistency bonus: reward stable per-ticker performance -----------
    consistency_bonus = 0.0
    if len(win_rates) > 5:
        wr_std = float(np.std(win_rates))
        if wr_std < 0.08:
            consistency_bonus += 0.3   # very consistent across tickers
        elif wr_std > 0.15:
            consistency_bonus -= (wr_std - 0.15) * 2.0   # penalise inconsistency
    ret_std = float(np.std(ret))
    if ret_std < 0.10:
        consistency_bonus += 0.2

    # -- Calmar ratio bonus (v4) ---------------------------------------------
    calmar_bonus = 0.0
    if abs(median_mdd) > 0.01:
        calmar = mean_ret / abs(median_mdd)
        calmar_bonus = 0.8 * float(np.clip(calmar, 0.0, 5.0))

    # -- Distribution quality bonus (v6: reward high-gain precision) --------
    # Reward strategies where big wins >> big losses + high gain rate
    mean_dist_qual = float(np.mean(dist_qual))
    mean_big_wins = float(np.mean(big_wins))
    mean_big_losses = float(np.mean(big_losses))
    dist_bonus = 0.0
    if mean_dist_qual > 0.55:
        dist_bonus += (mean_dist_qual - 0.55) * 5.0
    if mean_dist_qual > 0.70:
        dist_bonus += (mean_dist_qual - 0.70) * 8.0
    if mean_big_losses > 0.12:
        dist_bonus -= (mean_big_losses - 0.12) * 8.0  # stronger penalty for big losses
    # v6: bonus for high % of trades with >10% gain (precision in high-gain trades)
    mean_pct_gt10 = float(np.mean([s.get("pct_gt15", 0.0) + s.get("pct_10_15", 0.0) for s in per_ticker_stats]))
    if mean_pct_gt10 > 0.10:
        dist_bonus += (mean_pct_gt10 - 0.10) * 8.0  # reward more >10% trades
    if mean_pct_gt10 > 0.20:
        dist_bonus += (mean_pct_gt10 - 0.20) * 12.0  # strong reward

    # -- Trade quality bonus (P0 metrics) ----------------------------------
    sortino_bonus = 0.0
    if mean_sortino > 0.0:
        sortino_bonus += 0.35 * float(np.clip(mean_sortino, 0.0, 4.0))
    if med_sortino > 0.0:
        sortino_bonus += 0.25 * float(np.clip(med_sortino, 0.0, 4.0))

    profit_factor_bonus = 0.0
    if mean_profit_factor > 1.0:
        profit_factor_bonus += 0.40 * float(np.clip(mean_profit_factor - 1.0, 0.0, 2.0))
    if med_profit_factor > 1.0:
        profit_factor_bonus += 0.30 * float(np.clip(med_profit_factor - 1.0, 0.0, 2.0))
    if mean_payoff > 1.0:
        profit_factor_bonus += 0.10 * float(np.clip(mean_payoff - 1.0, 0.0, 2.0))
    if med_payoff > 1.0:
        profit_factor_bonus += 0.10 * float(np.clip(med_payoff - 1.0, 0.0, 2.0))

    expectancy_bonus = 0.0
    if mean_expectancy > 0.0:
        expectancy_bonus += 30.0 * float(np.clip(mean_expectancy, 0.0, 0.03))
    if med_expectancy > 0.0:
        expectancy_bonus += 18.0 * float(np.clip(med_expectancy, 0.0, 0.03))
    if mean_cagr > 0.0:
        expectancy_bonus += 0.10 * float(np.clip(mean_cagr, 0.0, 2.0))
    if med_cagr > 0.0:
        expectancy_bonus += 0.08 * float(np.clip(med_cagr, 0.0, 2.0))

    drawdown_duration_penalty = 0.0
    med_mdd_duration_years = med_mdd_duration / 252.0
    mean_mdd_duration_years = mean_mdd_duration / 252.0
    if med_mdd_duration_years > 0.15:
        drawdown_duration_penalty += (med_mdd_duration_years - 0.15) * 2.0
    if med_mdd_duration_years > 0.35:
        drawdown_duration_penalty += (med_mdd_duration_years - 0.35) * 4.0
    if mean_mdd_duration_years > 0.20:
        drawdown_duration_penalty += (mean_mdd_duration_years - 0.20) * 1.5

    swing_bonus = 0.0
    if op_hold_med < 3.0:
        swing_bonus -= (3.0 - op_hold_med) * 6.0
    elif op_hold_med <= 10.0:
        swing_bonus += 2.0 - min(abs(op_hold_med - 6.5) * 0.18, 1.2)
    else:
        swing_bonus -= (op_hold_med - 10.0) * 2.0
    if op_hold_p75_max > 20.0:
        swing_bonus -= (op_hold_p75_max - 20.0) * 0.35
    if op_count >= 5 and not (3.0 <= op_hold_med <= 10.0 and op_hold_p75_max <= 20.0):
        swing_bonus -= 3.0
    if op_count >= 5:
        if op_expected_hold_score < 70.0:
            swing_bonus -= (70.0 - op_expected_hold_score) * 0.10
        else:
            swing_bonus += min((op_expected_hold_score - 70.0) * 0.04, 1.2)
        if op_early_take_dependency > 0.35:
            swing_bonus -= (op_early_take_dependency - 0.35) * 8.0
        if op_swing_survival_3d < 0.55:
            swing_bonus -= (0.55 - op_swing_survival_3d) * 5.0
        if op_wr_after_3 < 0.60:
            swing_bonus -= (0.60 - op_wr_after_3) * 8.0

    quality_bonus = sortino_bonus + profit_factor_bonus + expectancy_bonus
    alpha_quality_scale = 1.0
    if mean_alpha_ann < 0.0:
        alpha_quality_scale *= 0.35 if GA_ALPHA_FOCUS else 0.45
    if mean_alpha_ann < -0.06:
        alpha_quality_scale *= 0.70
    if med_alpha_ann < -0.05:
        alpha_quality_scale *= 0.80
    if pct_alpha_pos < (0.22 if GA_ALPHA_FOCUS else 0.18):
        alpha_quality_scale *= 0.75 if GA_ALPHA_FOCUS else 0.85
    if pct_alpha_pos < 0.35:
        alpha_quality_scale *= 0.75
    quality_bonus *= alpha_quality_scale

    # T3: aggregate break-even share across tickers (per-fold).
    pct_below_breakeven_vals = np.array(
        [s.get("pct_trades_below_breakeven", 0.0) for s in per_ticker_stats],
        dtype=np.float64,
    )
    mean_pct_below_breakeven = float(np.mean(pct_below_breakeven_vals))

    # -- Main fitness (v6.0 alpha-hard + breakeven/consistency hooks) ------
    # GA_ALPHA_FOCUS: amplifica sinal de alpha para forcar GA a priorizar
    # reducao de underperformance vs B&H via alpha anualizado.
    _alpha_w_mean = 26.0 if GA_ALPHA_FOCUS else 12.0
    _alpha_w_med = 18.0 if GA_ALPHA_FOCUS else 8.0
    _alpha_pos_w = 4.5 if GA_ALPHA_FOCUS else 2.5
    _alpha_clip_lo = -0.35 if GA_ALPHA_FOCUS else -0.20
    # T3: opt-in penalty for trades whose magnitude is below the break-even
    # threshold. GA_BREAKEVEN_W=0 (default) -> no behavior change vs v5.2.
    _ga_breakeven_w = float(os.environ.get("GA_BREAKEVEN_W", "0.0") or 0.0)
    breakeven_penalty = _ga_breakeven_w * mean_pct_below_breakeven
    fitness = (
        _alpha_w_mean * np.clip(mean_alpha_ann, _alpha_clip_lo, 0.50) +
        _alpha_w_med  * np.clip(med_alpha_ann,  _alpha_clip_lo, 0.50) +
        _alpha_pos_w * pct_alpha_pos +              # % tickers beating B&H on annualized alpha
        0.5 * np.clip(mean_ret,    -1.0, 5.0) +
        0.3 * np.clip(med_ret,     -1.0, 5.0) +
        0.5 * np.clip(mean_sharpe, -2.0, 3.0) +
        0.4 * np.clip(med_sharpe,  -2.0, 3.0) +
        0.3 * pct_positive +
        # Win rate: use ONLY tiered bonus (no double-counting with direct weight)
        win_rate_bonus +
        wr_target_bonus +                              # v8: reward alvo hits
        consistency_bonus +
        calmar_bonus +
        alpha_recovery_bonus +
        swing_bonus +
        quality_bonus +
        dist_bonus +                                   # v5: distribution quality (big wins vs big losses)
        trade_bonus -
        alpha_drag_penalty -
        drawdown_duration_penalty -
        mdd_penalty -
        underperf_penalty -
        breakeven_penalty                              # T3: cost-aware (opt-in)
    )
    return float(fitness)


def evaluate_global_walkforward(genome: List[float], payloads_by_window: List[Tuple[Dict[str, Dict[str, np.ndarray]], Dict[str, Dict[str, np.ndarray]]]]) -> Tuple[float, float, float]:
    # Returns (fitness, sharpe_train, sharpe_val)
    train_fits = []
    val_fits = []
    # Returns (fitness, sharpe_train, sharpe_val)
    gp = decode_global_params(genome)
    
    for tr_payloads, te_payloads in payloads_by_window:
        if tr_payloads and te_payloads:
            # Evaluate on train
            tr_stats = []
            for _, payload in tr_payloads.items():
                st = backtest_stats_global_intraday(
                    payload["open"], payload["high"], payload["low"], payload["close"],
                    payload["score_matrix"], payload["atr"], gp, precomputed=payload,
                )
                st["buy_hold_return"] = buyhold_capped(payload["close"])
                st["excess_return"] = st["total_return"] - st["buy_hold_return"]
                tr_stats.append(st)
            
            # Evaluate on test (OOS)
            te_stats = []
            for _, payload in te_payloads.items():
                st = backtest_stats_global_intraday(
                    payload["open"], payload["high"], payload["low"], payload["close"],
                    payload["score_matrix"], payload["atr"], gp, precomputed=payload,
                )
                st["buy_hold_return"] = buyhold_capped(payload["close"])
                st["excess_return"] = st["total_return"] - st["buy_hold_return"]
                te_stats.append(st)
                
            # Train fitness
            tr_fit = global_fitness_from_stats(tr_stats)
            # Test fitness (what we optimize for)
            te_fit = global_fitness_from_stats(te_stats)
            
            train_fits.append(tr_fit)
            val_fits.append(te_fit)
            
    if not val_fits:
        return -1e9, 0.0, 0.0

    mean_tr = float(np.mean(train_fits))
    mean_te = float(np.mean(val_fits))

    # Combine train and test: primarily OOS, small penalty for overfitting
    overfit_penalty = max(0.0, mean_tr - mean_te) * 0.3
    fitness = mean_te - overfit_penalty

    # T2: walk-forward consistency penalty (opt-in, default 0 = no effect).
    # GA_CONSISTENCY_W > 0 subtracts std(val_fits) * W so a genome that wins
    # one fold and loses another doesn't survive on mean alone. Optional
    # hard-fail if too many folds end up negative.
    _ga_consistency_w = float(os.environ.get("GA_CONSISTENCY_W", "0.0") or 0.0)
    if _ga_consistency_w > 0.0 and len(val_fits) >= 2:
        fitness -= _ga_consistency_w * float(np.std(val_fits))
    _ga_consistency_max_bad = int(os.environ.get("GA_CONSISTENCY_MAX_BAD_FOLDS", "0") or 0)
    if _ga_consistency_max_bad > 0:
        bad_folds = int(sum(1 for v in val_fits if float(v) < 0.0))
        if bad_folds >= _ga_consistency_max_bad:
            fitness *= 0.5  # heavy haircut for chronically negative folds

    return fitness, mean_tr, mean_te

# Global variable for multiprocessing to avoid pickling issues
_GLOBAL_PAYLOADS_BY_WINDOW = None
_GLOBAL_PAYLOAD_FILE = None   # path to temp pickle; workers load from here

def _init_worker_file(fpath):
    """Initializer for ProcessPoolExecutor workers on Windows (spawn mode).
    Loads the payloads from a temp pickle file instead of receiving via pipe
    (avoids deadlocks when initargs are large, ~100 MB, on Windows spawn).
    """
    import pickle as _pickle
    global _GLOBAL_PAYLOADS_BY_WINDOW
    with open(fpath, "rb") as _f:
        _GLOBAL_PAYLOADS_BY_WINDOW = _pickle.load(_f)

def _eval_ind_global(ind):
    global _GLOBAL_PAYLOADS_BY_WINDOW
    res = evaluate_global_walkforward(list(ind), _GLOBAL_PAYLOADS_BY_WINDOW)
    return res

def run_global_ga_20params(
    ticker_payloads: Dict[str, Dict[str, Any]],
    windows: List[Tuple[pd.Timestamp, pd.Timestamp, pd.Timestamp, pd.Timestamp]],
    pop_size: int = 100,
    ngen: int = 40,
    ga_max_windows: int = 4,
    seed_genome: Optional[List[float]] = None,
):
    """Run the GA using per-ticker payloads directly (consistent with Phase 3).

    Parameters
    ----------
    ticker_payloads : dict returned by Phase 1 (contains per-ticker score_matrix,
                      Spearman-selected & direction-directed z-scores).
    seed_genome     : previous best genome to warm-start the population; works even
                      if the feature set or model has changed (genome = trading params,
                      not feature weights).
    """
    _n_params = len(GLOBAL_PARAM_SPECS)
    _ind_cls_name = f"Individual_Global{_n_params}"
    if not hasattr(creator, _ind_cls_name):
        creator.create(_ind_cls_name, list, fitness=creator.FitnessMax_PT)
    Individual_Global = getattr(creator, _ind_cls_name)

    ga_t0 = time.perf_counter()
    # Select windows for GA evaluation.
    # BOTH FAST and FULL modes use uniform sampling to cover all historical periods
    # (including crises like 2008, 2015-16, 2020, not just the most recent bull market).
    # Using the last N windows only creates genomes that overfit to recent conditions
    # and fail to generalise across all 36 Phase-3 windows.
    if ga_max_windows is not None and int(ga_max_windows) > 0 and len(windows) > 0:
        nw = len(windows)
        k = min(int(ga_max_windows), nw)
        if nw > k:
            # Uniformly sample k indices from [0, nw) to cover full history in all modes
            _step = nw / k
            _indices = [int(round(i * _step)) for i in range(k)]
            _indices = [min(max(0, idx), nw - 1) for idx in _indices]
            windows_ga = [windows[i] for i in _indices]
        else:
            windows_ga = windows
    else:
        windows_ga = windows

    global _GLOBAL_PAYLOADS_BY_WINDOW
    # In FAST_MODE, subsample tickers for fitness evaluation to reduce eval time.
    # A fixed seed ensures consistent comparisons across generations.
    # Full ticker set is still used in Phase 3 (apply) regardless.
    FAST_EVAL_N_TICKERS = 20   # num tickers for GA fitness evaluation in fast mode
    if FAST_MODE and len(ticker_payloads) > FAST_EVAL_N_TICKERS:
        import random as _rng
        _rng_state = _rng.getstate()
        _rng.seed(42)
        _sampled_keys = _rng.sample(list(ticker_payloads.keys()), FAST_EVAL_N_TICKERS)
        _rng.setstate(_rng_state)
        eval_ticker_payloads = {k: ticker_payloads[k] for k in _sampled_keys}
        print(f"[GLOBAL_GA] FAST_MODE: sampled {FAST_EVAL_N_TICKERS}/{len(ticker_payloads)} tickers for GA eval")
    else:
        eval_ticker_payloads = ticker_payloads
    _GLOBAL_PAYLOADS_BY_WINDOW = precompute_global_payloads(windows_ga, eval_ticker_payloads)

    # Report median feature count across tickers
    feat_counts = [len(p.get("feat_cols", [])) for p in ticker_payloads.values()]
    med_feats = int(np.median(feat_counts)) if feat_counts else 0

    num_cpus_available = multiprocessing.cpu_count()
    num_cpus = int(max(1, min(GA_EVAL_WORKERS, num_cpus_available)))
    print(f"[GLOBAL_GA] config pop={int(pop_size)} ngen={int(ngen)} windows_total={len(windows)} windows_ga={len(windows_ga)} median_feats={med_feats}")
    print(f"[GLOBAL_GA] CPUs available={num_cpus_available} | CPUs used={num_cpus}")
    if seed_genome is not None:
        print(f"[GLOBAL_GA] Warm-starting from previous checkpoint genome (len={len(seed_genome)})")

    toolbox = base.Toolbox()
    for i, (_, lo, hi, _, _) in enumerate(GLOBAL_PARAM_SPECS):
        toolbox.register(f"attr_g{i}", random.uniform, float(lo), float(hi))

    toolbox.register("individual", tools.initCycle, Individual_Global, tuple(getattr(toolbox, f"attr_g{i}") for i in range(_n_params)), n=1)
    toolbox.register("population", tools.initRepeat, list, toolbox.individual)
    toolbox.register("select", tools.selTournament, tournsize=GA_TOURN)
    toolbox.register("mate", tools.cxSimulatedBinaryBounded, low=[s[1] for s in GLOBAL_PARAM_SPECS], up=[s[2] for s in GLOBAL_PARAM_SPECS], eta=20.0)

    def _mut(ind, sigma=0.08, gene_pb=0.20):
        for j in range(len(ind)):
            if random.random() < gene_pb:
                ind[j] = float(ind[j]) + random.gauss(0.0, sigma * (GLOBAL_PARAM_SPECS[j][2] - GLOBAL_PARAM_SPECS[j][1]))
                ind[j] = float(np.clip(ind[j], GLOBAL_PARAM_SPECS[j][1], GLOBAL_PARAM_SPECS[j][2]))
        return (ind,)

    toolbox.register("mutate", _mut)
    
    # Cache de avaliaÃ§Ãµes
    eval_cache = {}

    pop = toolbox.population(n=pop_size)

    # -- Warm-start: seed population with previous best genome ------------
    # Even if the model or features changed, the GA trading parameters are
    # model-agnostic, so we can always continue from the last known optimum.
    if seed_genome is not None:
        sanitized_seed = sanitize_global_genome(seed_genome)
        # Seed first individual as exact copy
        pop[0][:] = sanitized_seed
        if hasattr(pop[0], 'fitness'):
            del pop[0].fitness.values
        # Seed next few as small perturbations of the seed
        n_seeds = min(max(3, pop_size // 8), len(pop) - 1)
        for j in range(1, n_seeds + 1):
            varied = [
                float(np.clip(
                    g + random.gauss(0.0, 0.06 * (hi - lo)),
                    lo, hi
                ))
                for g, (_, lo, hi, _, _) in zip(sanitized_seed, GLOBAL_PARAM_SPECS)
            ]
            pop[j][:] = sanitize_global_genome(varied)
            if hasattr(pop[j], 'fitness'):
                del pop[j].fitness.values
        print(f"[GLOBAL_GA] Seeded {n_seeds + 1} individuals from checkpoint.")

    hof = tools.HallOfFame(5) # Top 5
    best_fit_seen = -1e18
    gens_without_improvement = 0
    diversity = 100.0

    # -- Executor setup ----------------------------------------------------
    # When num_cpus == 1 (enforced on Windows to avoid spawn-mode deadlocks)
    # use a simple single-threaded executor (no pickle, no pipe). On
    # Linux/Mac with fork-based multiprocessing, use ProcessPoolExecutor.
    _use_multiproc = (num_cpus > 1) and (GA_EVAL_WORKERS > 1)  # respect GA_EVAL_WORKERS=1
    _payload_tmp_path = None

    if _use_multiproc:
        import pickle as _pickle
        import tempfile as _tempfile
        _payload_tmp = _tempfile.NamedTemporaryFile(
            suffix="_ga_payloads.pkl", delete=False
        )
        _payload_tmp_path = _payload_tmp.name
        with _payload_tmp:
            _pickle.dump(_GLOBAL_PAYLOADS_BY_WINDOW, _payload_tmp, protocol=4)
        print(f"[GLOBAL_GA] payloads saved to {_payload_tmp_path} for workers")
        from concurrent.futures import ProcessPoolExecutor as _PPE
        executor = _PPE(
            max_workers=num_cpus,
            initializer=_init_worker_file,
            initargs=(_payload_tmp_path,),
        )
    else:
        # Single-threaded: use a dummy executor backed by the builtin map
        from concurrent.futures import ThreadPoolExecutor as _TPE
        executor = _TPE(max_workers=1)
        print(f"[GLOBAL_GA] single-threaded evaluation (Windows/1-CPU mode)")

    for gen in range(1, int(ngen) + 1):
        gen_t0 = time.perf_counter()
        invalid = [ind for ind in pop if not hasattr(ind, 'fitness') or not ind.fitness.valid]

        inds_to_eval = []
        for ind in invalid:
            key = tuple(ind)
            if key in eval_cache:
                res = eval_cache[key]
                ind.fitness.values = (res[0],)
                ind.sharpe_train = res[1]
                ind.sharpe_val = res[2]
            else:
                inds_to_eval.append(ind)
                
        if inds_to_eval:
            chunksize = max(1, len(inds_to_eval) // (num_cpus * 4))
            results = list(executor.map(_eval_ind_global, inds_to_eval, chunksize=chunksize))
            for ind, res in zip(inds_to_eval, results):
                key = tuple(ind)
                eval_cache[key] = res
                ind.fitness.values = (res[0],)
                ind.sharpe_train = res[1]
                ind.sharpe_val = res[2]

        hof.update(pop)

        offspring = list(map(toolbox.clone, toolbox.select(pop, len(pop))))
        for i in range(1, len(offspring), 2):
            if random.random() < GA_CX_PB:
                toolbox.mate(offspring[i - 1], offspring[i])
                del offspring[i - 1].fitness.values, offspring[i].fitness.values

        # Adaptive mutation based on diversity
        current_mut_pb = GA_MUT_PB
        if diversity < 20.0:
            current_mut_pb = min(0.9, GA_MUT_PB * 2.0)
        elif diversity < 40.0:
            current_mut_pb = min(0.7, GA_MUT_PB * 1.5)

        for i in range(len(offspring)):
            if random.random() < current_mut_pb:
                toolbox.mutate(offspring[i])
                del offspring[i].fitness.values

        # Evaluate offspring
        invalid_off = [ind for ind in offspring if not hasattr(ind, 'fitness') or not ind.fitness.valid]
        inds_to_eval_off = []
        for ind in invalid_off:
            key = tuple(ind)
            if key in eval_cache:
                res = eval_cache[key]
                ind.fitness.values = (res[0],)
                ind.sharpe_train = res[1]
                ind.sharpe_val = res[2]
            else:
                inds_to_eval_off.append(ind)
                
        if inds_to_eval_off:
            chunksize_off = max(1, len(inds_to_eval_off) // (num_cpus * 4))
            results_off = list(executor.map(_eval_ind_global, inds_to_eval_off, chunksize=chunksize_off))
            for ind, res in zip(inds_to_eval_off, results_off):
                key = tuple(ind)
                eval_cache[key] = res
                ind.fitness.values = (res[0],)
                ind.sharpe_train = res[1]
                ind.sharpe_val = res[2]

        hof.update(offspring)

        # Elitism: replace worst offspring with best from hof
        offspring.sort(key=lambda x: x.fitness.values[0], reverse=True)
        for j in range(len(hof)):
            offspring[-(j+1)] = toolbox.clone(hof[j])
        offspring.sort(key=lambda x: x.fitness.values[0], reverse=True)
        pop[:] = offspring

        # Metrics for print
        fits = [ind.fitness.values[0] for ind in pop]
        avg_fit = np.mean(fits)
        std_fit = np.std(fits)
        min_fit = np.min(fits)
        max_fit = np.max(fits)
        median_fit = np.median(fits)

        unique_inds = len(set(tuple(ind) for ind in pop))
        diversity = unique_inds / len(pop) * 100

        best_ind = hof[0]
        current_best_fit = best_ind.fitness.values[0]

        if current_best_fit > best_fit_seen:
            best_fit_seen = current_best_fit
            gens_without_improvement = 0
        else:
            gens_without_improvement += 1
        gen_dt = time.perf_counter() - gen_t0

        print(f"[GA] gen {gen:03d}/{int(ngen):03d} | best={best_fit_seen:.3f} (gen_max={max_fit:.3f}) avg={avg_fit:.3f} med={median_fit:.3f} min={min_fit:.3f} std={std_fit:.3f} | "
              f"sharpe_tr={getattr(best_ind, 'sharpe_train', 0.0):.2f} sharpe_val={getattr(best_ind, 'sharpe_val', 0.0):.2f} | "
              f"div={diversity:.1f}% | mut_pb={current_mut_pb:.2f} | eval={len(invalid_off)} | time={gen_dt:.1f}s")

        # -- Per-generation checkpoint (allows early stop without losing progress) --
        try:
            _ckpt_path = os.path.join(OUTPUT_DIR, "global_ga_checkpoint.json")
            _best_genome = list(hof[0]) if len(hof) else None
            if _best_genome is not None:
                with open(_ckpt_path, "w", encoding="utf-8") as _cf:
                    json.dump({"fitness": float(best_fit_seen), "genome": _best_genome, "generation": int(gen)}, _cf, ensure_ascii=False, indent=2)
        except Exception:
            pass

        if gens_without_improvement >= 15:
            print(f"[GA] Early stopping at generation {gen} (no improvement in 15 gens)")
            break
            
    executor.shutdown()

    # Clean up temp payload file
    if _payload_tmp_path is not None:
        try:
            import os as _os
            _os.unlink(_payload_tmp_path)
        except Exception:
            pass

    print("\n[GA] Top 5 cromossomos:")
    for i, ind in enumerate(hof):
        print(f"  #{i+1}: fitness={ind.fitness.values[0]:.3f} sharpe_tr={getattr(ind, 'sharpe_train', 0.0):.2f} sharpe_val={getattr(ind, 'sharpe_val', 0.0):.2f}")

    best = list(hof[0]) if len(hof) else [s[1] for s in GLOBAL_PARAM_SPECS]
    total_dt = time.perf_counter() - ga_t0
    print(f"[GLOBAL_GA] finished in {total_dt/60.0:.1f}m | best_fit={(hof[0].fitness.values[0] if len(hof) else -1e9):.5f}")
    return decode_global_params(best), sanitize_global_genome(best), (hof[0].fitness.values[0] if len(hof) else -1e9)

# 3) HELPERS
# ==============================================================================
def _parse_dates_smart(s: pd.Series) -> pd.Series:
    ss = s.astype(str)
    frac_dash = ss.str.contains("-", regex=False).mean()
    if frac_dash > 0.5:
        return pd.to_datetime(ss, errors="coerce", dayfirst=False)
    return pd.to_datetime(ss, errors="coerce", dayfirst=True)

def _sigmoid(x: float) -> float:
    x = float(np.clip(x, -50, 50))
    return float(1.0 / (1.0 + math.exp(-x)))

def add_sma200(df: pd.DataFrame) -> pd.DataFrame:
    df["sma200"] = df.groupby(TICKER_COL, sort=False)[CLOSE_COL].transform(
        lambda s: s.rolling(MA_WINDOW, min_periods=MA_WINDOW).mean()
    )
    if USE_MA_SLOPE_FILTER:
        df["sma200_slope"] = df.groupby(TICKER_COL, sort=False)["sma200"].transform(
            lambda x: (x - x.shift(MA_SLOPE_LOOKBACK)) / float(MA_SLOPE_LOOKBACK)
        )
    else:
        df["sma200_slope"] = np.nan
    return df

def add_atr_ohlc_fast(df: pd.DataFrame) -> pd.DataFrame:
    """
    ATR fast: compute TR with vector ops + groupby rolling mean.
    TR = max(high-low, abs(high-prev_close), abs(low-prev_close))
    """
    h = df[HIGH_COL].astype(float)
    l = df[LOW_COL].astype(float)
    c = df[CLOSE_COL].astype(float)
    pc = df.groupby(TICKER_COL, sort=False)[CLOSE_COL].shift(1).astype(float)

    tr1 = (h - l).abs()
    tr2 = (h - pc).abs()
    tr3 = (l - pc).abs()

    tr = np.nanmax(np.vstack([tr1.to_numpy(), tr2.to_numpy(), tr3.to_numpy()]), axis=0)
    tr = pd.Series(tr, index=df.index)

    df["atr"] = tr.groupby(df[TICKER_COL], sort=False).transform(
        lambda s: s.rolling(ATR_WINDOW, min_periods=ATR_MIN_PERIODS).mean()
    )
    return df


def add_technical_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add robust technical indicators for ML pipeline.

    Features (enhanced set):
    - Distance from Moving Average (20-day and 50-day)
    - ROC (Rate of Change, 5-day and 10-day)
    - Volatility (20-day rolling std)
    - Relative Volume (volume vs 20-day average)
    - Stochastic Oscillator (14-day %K and %D)
    - RSI (14-day)
    - MACD histogram
    - Bollinger Band %B
    - CCI (Commodity Channel Index, 20-day)
    - ADX proxy (directional strength)
    - Williams %R
    - Price momentum (rate of change of ROC)
    """
    grouped = df.groupby(TICKER_COL, sort=False)

    # Distance from 20-day Moving Average
    df['dist_ma20'] = grouped[CLOSE_COL].transform(
        lambda x: (lambda ma20: (x - ma20) / ma20)(x.rolling(20, min_periods=1).mean())
    )

    # Distance from 50-day Moving Average
    df['dist_ma50'] = grouped[CLOSE_COL].transform(
        lambda x: (lambda ma50: (x - ma50) / ma50)(x.rolling(50, min_periods=1).mean())
    )

    # ROC (Rate of Change) - 5 day (short-term momentum)
    df['roc_5'] = grouped[CLOSE_COL].transform(
        lambda x: (x - x.shift(5)) / x.shift(5).replace(0, np.nan)
    )

    # ROC (Rate of Change) - 10 day
    df['roc_10'] = grouped[CLOSE_COL].transform(
        lambda x: (x - x.shift(10)) / x.shift(10).replace(0, np.nan)
    )

    # Volatility - 20-day rolling standard deviation of returns
    df['volatility_20'] = grouped[CLOSE_COL].transform(
        lambda x: x.pct_change().rolling(20, min_periods=1).std()
    )

    # Relative Volume - volume relative to 20-day average
    if 'volume' in df.columns:
        df['rel_volume'] = grouped['volume'].transform(
            lambda x: (lambda avg: x / avg.replace(0, np.nan))(x.rolling(20, min_periods=1).mean())
        )
    else:
        df['rel_volume'] = np.nan

    # Stochastic Oscillator (14-day %K)
    high_14 = grouped[HIGH_COL].transform(lambda x: x.rolling(14, min_periods=1).max())
    low_14 = grouped[LOW_COL].transform(lambda x: x.rolling(14, min_periods=1).min())
    denom = (high_14 - low_14).replace(0, np.nan)
    df['stochastic_k'] = 100 * (df[CLOSE_COL] - low_14) / denom

    # Stochastic %D (3-day SMA of %K)
    df['stochastic_d'] = grouped['stochastic_k'].transform(
        lambda x: x.rolling(3, min_periods=1).mean()
    )

    # RSI (14-day)
    def _rsi_transform(x):
        delta = x.diff()
        gain = delta.clip(lower=0).rolling(14, min_periods=1).mean()
        loss = (-delta.clip(upper=0)).rolling(14, min_periods=1).mean()
        rs = gain / loss.replace(0, np.nan)
        return 100 - (100 / (1 + rs))
    df['rsi_14'] = grouped[CLOSE_COL].transform(_rsi_transform)

    # RSI acceleration (today RSI vs 5 days ago)
    df['rsi_accel_5'] = grouped['rsi_14'].transform(lambda x: x - x.shift(5))

    # MACD histogram (12-26-9)
    ema12 = grouped[CLOSE_COL].transform(lambda x: x.ewm(span=12, adjust=False, min_periods=1).mean())
    ema26 = grouped[CLOSE_COL].transform(lambda x: x.ewm(span=26, adjust=False, min_periods=1).mean())
    macd_line = ema12 - ema26
    signal_line = macd_line.groupby(df[TICKER_COL], sort=False).transform(
        lambda x: x.ewm(span=9, adjust=False, min_periods=1).mean()
    )
    df['macd_hist'] = (macd_line - signal_line) / df[CLOSE_COL].replace(0, np.nan)

    # Bollinger Band %B (20-day, 2 std)
    bb_ma = grouped[CLOSE_COL].transform(lambda x: x.rolling(20, min_periods=1).mean())
    bb_std = grouped[CLOSE_COL].transform(lambda x: x.rolling(20, min_periods=1).std())
    bb_upper = bb_ma + 2 * bb_std
    bb_lower = bb_ma - 2 * bb_std
    bb_width = (bb_upper - bb_lower).replace(0, np.nan)
    df['bb_pctb'] = (df[CLOSE_COL] - bb_lower) / bb_width

    # CCI (Commodity Channel Index, 20-day)
    tp = (df[HIGH_COL] + df[LOW_COL] + df[CLOSE_COL]) / 3.0
    tp_ma = tp.groupby(df[TICKER_COL], sort=False).transform(lambda x: x.rolling(20, min_periods=1).mean())
    tp_md = tp.groupby(df[TICKER_COL], sort=False).transform(
        lambda x: pd.Series(_rolling_mad(x.to_numpy(dtype=np.float64), 20), index=x.index)
    )
    df['cci_20'] = (tp - tp_ma) / (0.015 * tp_md.replace(0, np.nan))

    # ADX proxy: absolute directional movement normalized by ATR
    plus_dm = (df[HIGH_COL] - df[HIGH_COL].groupby(df[TICKER_COL], sort=False).shift(1)).clip(lower=0)
    minus_dm = (df[LOW_COL].groupby(df[TICKER_COL], sort=False).shift(1) - df[LOW_COL]).clip(lower=0)
    plus_di = plus_dm.groupby(df[TICKER_COL], sort=False).transform(lambda x: x.rolling(14, min_periods=1).mean())
    minus_di = minus_dm.groupby(df[TICKER_COL], sort=False).transform(lambda x: x.rolling(14, min_periods=1).mean())
    di_sum = (plus_di + minus_di).replace(0, np.nan)
    df['adx_proxy'] = (plus_di - minus_di).abs() / di_sum

    # Williams %R (14-day)
    df['williams_r'] = -100 * (high_14 - df[CLOSE_COL]) / denom

    # Price momentum (ROC of ROC: acceleration)
    df['momentum_accel'] = grouped['roc_10'].transform(
        lambda x: x - x.shift(5)
    )

    # Volatilidade relativa (ATR / Close)
    df['vol_rel_atr'] = df['atr'] / df[CLOSE_COL].replace(0, np.nan)

    # DistÃ¢ncia da mÃ©dia longa (Close vs SMA200)
    if 'sma200' in df.columns:
        df['dist_sma200'] = (df[CLOSE_COL] - df['sma200']) / df['sma200'].replace(0, np.nan)
    else:
        df['dist_sma200'] = np.nan

    # PadrÃ£o de volume (volume / mÃ©dia de 20 dias)
    df['volume_pattern_20'] = df['rel_volume']

    # Regime de mercado proxy (inclinaÃ§Ã£o da SMA200)
    if 'sma200_slope' in df.columns:
        df['regime_sma200_slope'] = df['sma200_slope']
        df['regime_bull'] = (df['sma200_slope'] > 0).astype(float)
    else:
        df['regime_sma200_slope'] = np.nan
        df['regime_bull'] = np.nan

    # -- NEW v3: Volatility regime features --
    # Rolling vol percentile: high = volatile regime, low = calm regime
    vol_20 = grouped[CLOSE_COL].transform(
        lambda x: x.pct_change().rolling(20, min_periods=5).std()
    )
    df['vol_regime_pctile'] = vol_20.groupby(df[TICKER_COL], sort=False).transform(
        lambda x: x.rolling(252, min_periods=60).rank(pct=True)
    )
    # Volatility expansion/contraction: current vol vs 60-day avg vol
    vol_60_avg = vol_20.groupby(df[TICKER_COL], sort=False).transform(
        lambda x: x.rolling(60, min_periods=20).mean()
    )
    df['vol_expansion'] = (vol_20 / vol_60_avg.replace(0, np.nan)).clip(0.2, 5.0) - 1.0

    # -- NEW v3: Trend consistency (% of last 10 closes above MA50) --
    ma50 = grouped[CLOSE_COL].transform(lambda x: x.rolling(50, min_periods=10).mean())
    above_ma50 = (df[CLOSE_COL] > ma50).astype(float)
    df['trend_consistency_10'] = above_ma50.groupby(df[TICKER_COL], sort=False).transform(
        lambda x: x.rolling(10, min_periods=5).mean()
    )

    # -- NEW v3: Bollinger Band width (vol proxy) --
    df['bb_width'] = (bb_upper - bb_lower) / bb_ma.replace(0, np.nan)

    # -- NEW v3: Mean reversion intensity (distance from BB mid as fraction of width) --
    df['mean_rev_intensity'] = ((df[CLOSE_COL] - bb_ma) / (bb_width.replace(0, np.nan) * bb_ma + 1e-9)).clip(-3, 3)

    # -- NEW v3: Intraday range efficiency (close position in day's range) --
    day_range = (df[HIGH_COL] - df[LOW_COL]).replace(0, np.nan)
    df['range_efficiency'] = (df[CLOSE_COL] - df[LOW_COL]) / day_range

    return df

def regime_ok(sig: int, price: float, sma200: float, sma_slope: float, ml_score: float = np.nan) -> bool:
    strong_buy = np.isfinite(ml_score) and (float(ml_score) >= ML_STRONG_SCORE_ABS)
    decent_signal = np.isfinite(ml_score) and (abs(float(ml_score)) >= ENTRY_SCORE_TRIGGER_ABS)

    # If SMA200 is not available, allow entry for decent ML signals
    if sig > 0:
        if (sma200 is None) or (not np.isfinite(sma200)):
            return decent_signal
        if (price < sma200) and (not strong_buy) and (not decent_signal):
            return False

    # MA rule: relaxed â€” decent signals can override MA filter
    if sig > 0:
        if REQUIRE_MA_FOR_ENTRY:
            if (sma200 is None) or (not np.isfinite(sma200)):
                ok_ma = decent_signal
            else:
                ok_ma = (price >= sma200) or strong_buy or decent_signal
        else:
            ok_ma = True
    else:
        if REQUIRE_MA_FOR_SELL_MA and REQUIRE_MA_FOR_ENTRY:
            if (sma200 is None) or (not np.isfinite(sma200)):
                ok_ma = decent_signal
            else:
                ok_ma = (price < sma200) or decent_signal
        else:
            ok_ma = True

    # slope rule: relaxed â€” decent signals bypass slope filter
    if USE_MA_SLOPE_FILTER:
        if (sma_slope is None) or (not np.isfinite(sma_slope)):
            ok_sl = decent_signal
        elif sig > 0 and (strong_buy or decent_signal):
            ok_sl = True
        else:
            ok_sl = (sma_slope > MA_SLOPE_EPS) if sig > 0 else (sma_slope < -MA_SLOPE_EPS)
    else:
        ok_sl = True

    return bool(ok_ma and ok_sl)

def buyhold_capped(close: np.ndarray) -> float:
    n = len(close)
    if n < 2:
        return 0.0
    log_eq = 0.0
    for i in range(1, n):
        pr0, pr1 = float(close[i-1]), float(close[i])
        if pr0 <= MIN_PRICE or pr1 <= MIN_PRICE:
            continue
        daily = (pr1/pr0) - 1.0
        daily = float(np.clip(daily, -CAP_DAILY_RET, CAP_DAILY_RET))
        log_eq += math.log1p(daily)
    return float(math.exp(log_eq) - 1.0)


def _finite_or_default(v: Any, default: float = 0.0) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return float(default)
    return x if math.isfinite(x) else float(default)


def fitness_return_1y(stats_1y: Dict[str, float]) -> float:
    ret = float(stats_1y["total_return"])
    mdd = float(stats_1y["mdd"])
    ntr = float(stats_1y["n_trades"])
    exp = float(stats_1y.get("exposure", 0.0))

    if ntr < GA_MIN_TRADES:
        return -1e9
    if exp < GA_MIN_EXPOSURE:
        return -1e9

    score = ret
    if mdd < -0.05:
        score -= LAMBDA_MDD_1Y * abs(mdd)
    if exp > MAX_EXPOSURE_1Y:
        score -= 0.5 * (exp - MAX_EXPOSURE_1Y)

    if ntr < GA_TARGET_TRADES:
        score -= (GA_TARGET_TRADES - ntr) * 0.005
    else:
        score += min(ntr - GA_TARGET_TRADES, 30) * GA_TRADE_BONUS_PER

    if ntr > MAX_TRADES_PER_YEAR:
        score -= (ntr - MAX_TRADES_PER_YEAR) * OVERTRADING_PENALTY_PER_TRADE

    return float(score)


def score_0_100_from_ev(
    score_ev: float,
    recent_scores_ev: np.ndarray,
    quality: float,
) -> float:
    """0 = venda forte, 50 = neutro, 100 = compra forte."""
    if not np.isfinite(score_ev):
        return 50.0
    recent = recent_scores_ev[np.isfinite(recent_scores_ev)] if recent_scores_ev is not None else np.array([], dtype=np.float64)
    if len(recent) < 5:
        # Sem historico suficiente, mapear via sigmoid suave
        raw = float(np.tanh(score_ev * 2.0))  # [-1, 1]
        return float(np.clip(50.0 + raw * 50.0, 0.0, 100.0))
    # Directional percentile: score_ev positivo = compra, negativo = venda
    pct_rank = float(np.mean(recent <= score_ev))
    # Mapear [0,1] -> [0,100] mantendo direcionalidade
    return float(np.clip(pct_rank * 100.0, 0.0, 100.0))

def compute_quality_factor(test_sharpe: float, test_return: float, trades_1y: float) -> float:
    q_sh = _sigmoid((float(test_sharpe) - 0.10) / 0.30) if np.isfinite(test_sharpe) else 0.5
    q_ret = _sigmoid(float(test_return) / 0.15) if np.isfinite(test_return) else 0.5
    q_tr = _sigmoid((float(trades_1y) - 8.0) / 4.0) if np.isfinite(trades_1y) else 0.3
    return float(0.50 * q_sh + 0.30 * q_ret + 0.20 * q_tr)


def build_direct_feature_signal(frame: pd.DataFrame, feat_cols: List[str]) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Build per-column directed z-scores (no single-feature model)."""
    feat = frame[feat_cols].apply(pd.to_numeric, errors="coerce").copy()
    roll_mean = feat.rolling(SCORE_LOOKBACK, min_periods=60).mean()
    roll_std = feat.rolling(SCORE_LOOKBACK, min_periods=60).std(ddof=0).replace(0.0, np.nan)
    z = (feat - roll_mean) / roll_std
    z = z.replace([np.inf, -np.inf], np.nan).clip(-4.0, 4.0)

    # Bearish tokens: features where HIGH value = WORSE (use negative sign -> high z-score = sell signal)
    bearish_tokens = ("risk", "down", "dd", "sell", "err_buy", "pe", "price_to_book",
                      "fund_dy_bearish", "fund_pe_vs_hist", "vol_regime_pctile",
                      "vol_expansion", "mean_rev_intensity")
    # Bullish override: features that contain bearish sub-strings but are INVERTED (high = bullish)
    bullish_override_tokens = ("earnings_yield", "book_yield", "xs_inv", "dy_xs",
                               "dy_vs_hist", "value_composite", "fund_pe_xs_inv",
                               "trend_consistency", "range_efficiency")
    signs = []
    for c in feat_cols:
        lc = str(c).lower()
        if any(tok in lc for tok in bullish_override_tokens):
            sign = 1.0  # explicitly bullish even if bearish sub-string present
        elif any(tok in lc for tok in bearish_tokens):
            sign = -1.0
        else:
            sign = 1.0
        signs.append(sign)
    sign_arr = np.asarray(signs, dtype=np.float64)

    z_np = z.to_numpy(np.float64)
    directed = z_np * sign_arr
    valid_counts = np.isfinite(directed).sum(axis=1)
    long_votes = np.nanmean((directed > 0.35).astype(np.float64), axis=1)
    short_votes = np.nanmean((directed < -0.35).astype(np.float64), axis=1)
    long_votes = np.where(valid_counts > 0, long_votes, np.nan)
    short_votes = np.where(valid_counts > 0, short_votes, np.nan)
    return directed.astype(np.float64), long_votes.astype(np.float64), short_votes.astype(np.float64)


def _build_history_from_etl(etl_path: str) -> pd.DataFrame:
    """Build minimal history DataFrame from ETL parquet (OHLC data).
    This allows GA to run independently without steps 2-3-4."""
    if not os.path.exists(etl_path):
        print(f"[ETL fallback] ETL parquet not found: {etl_path}")
        return None
    try:
        etl_raw = pd.read_parquet(etl_path)
    except Exception as e:
        print(f"[ETL fallback] Failed to read ETL: {e}")
        return None

    if isinstance(etl_raw.columns[0], tuple):
        # MultiIndex columns: (metric, ticker)
        tickers = sorted(set(c[1] for c in etl_raw.columns if len(c) > 1 and c[1]))
        metrics = sorted(set(c[0] for c in etl_raw.columns if len(c) > 1))
        # Reshape wide → long
        rows = []
        for tkr in tickers:
            cols_tkr = {m: (m, tkr) for m in metrics if (m, tkr) in etl_raw.columns}
            if not cols_tkr:
                continue
            df_tkr = etl_raw[[cols_tkr[m] for m in cols_tkr]].copy()
            df_tkr.columns = [m for m in cols_tkr]
            df_tkr[TICKER_COL] = tkr
            # Use index as date column, converting to datetime if needed
            idx = etl_raw.index
            if hasattr(idx, 'to_pydatetime') or hasattr(idx, 'date'):
                df_tkr[DATE_COL] = idx.values
            else:
                df_tkr[DATE_COL] = pd.to_datetime(idx, errors='coerce')
            rows.append(df_tkr)
        if not rows:
            return None
        df = pd.concat(rows, ignore_index=True)
        # Normalize column names
        col_map = {}
        for c in df.columns:
            cl = str(c).lower().strip()
            if cl in ('close', 'open', 'high', 'low', 'volume'):
                col_map[c] = cl
        df = df.rename(columns=col_map)
    else:
        df = etl_raw.copy()

    # Ensure required columns exist
    for col in [OPEN_COL, HIGH_COL, LOW_COL, CLOSE_COL]:
        if col not in df.columns:
            print(f"[ETL fallback] Missing column: {col}")
            return None

    # ANTI-FFILL: drop rows where OHLC are all NaN (weekends/holidays)
    # ou onde close/open/high/low sao NaN (nao houve trading).
    # Isso remove os precos fantasmas gerados por ffill antigo.
    _n_before = len(df)
    _ohlc_cols = [OPEN_COL, HIGH_COL, LOW_COL, CLOSE_COL]
    df = df.dropna(subset=_ohlc_cols, how="any")

    # FILTRO WEEKEND: B3 nao negocia sabado/domingo. O ETL as vezes tem esses
    # dias forward-filled vindos de outros mercados (yfinance group_by='column').
    # Remove Sat/Sun para evitar precos fantasmas na backtest.
    _dates_parsed = pd.to_datetime(df[DATE_COL], errors="coerce")
    _weekday = _dates_parsed.dt.dayofweek  # 0=Mon..6=Sun
    _weekend_mask = (_weekday == 5) | (_weekday == 6)
    _n_weekend = int(_weekend_mask.sum())
    if _n_weekend > 0:
        df = df[~_weekend_mask].copy()
        print(f"[ETL fallback] Dropped {_n_weekend} rows com data de fim de semana (ghost ffill)")

    # FILTRO HOLIDAY FFILL: remove dias onde OHLC sao IDENTICOS ao dia anterior
    # E o gap > 1 dia (indicativo de feriado forward-filled).
    # Apenas dias 100% flat DURANTE sequencia continua sao preservados (FIIs ilíquidos).
    # Tolerancia: |delta|<1e-8
    _n_before_ffill = len(df)
    df = df.sort_values([TICKER_COL, DATE_COL]).reset_index(drop=True)
    _prev_open = df.groupby(TICKER_COL)[OPEN_COL].shift(1)
    _prev_high = df.groupby(TICKER_COL)[HIGH_COL].shift(1)
    _prev_low = df.groupby(TICKER_COL)[LOW_COL].shift(1)
    _prev_close = df.groupby(TICKER_COL)[CLOSE_COL].shift(1)
    _prev_date = df.groupby(TICKER_COL)[DATE_COL].shift(1)
    _gap_days = (pd.to_datetime(df[DATE_COL]) - pd.to_datetime(_prev_date)).dt.days
    _same_ohlc = (
        ((df[OPEN_COL] - _prev_open).abs() < 1e-8)
        & ((df[HIGH_COL] - _prev_high).abs() < 1e-8)
        & ((df[LOW_COL] - _prev_low).abs() < 1e-8)
        & ((df[CLOSE_COL] - _prev_close).abs() < 1e-8)
    )
    # So remove se OHLC identico E houve gap temporal > 1 dia corrido
    # (indicativo de forward-fill de feriado, nao flat legitimo)
    _ffill_ghost = _same_ohlc & (_gap_days > 1)
    df = df[~_ffill_ghost.fillna(False)].copy()
    _n_ffill_dropped = _n_before_ffill - len(df)
    if _n_ffill_dropped > 0:
        print(f"[ETL fallback] Dropped {_n_ffill_dropped} rows com OHLC identico apos gap>1d (holiday ffill)")

    # FILTRO OUTLIER: remove valores impossiveis por ticker (yfinance as vezes
    # retorna precos corrompidos - ex: UGPA3 tem R$3.3M Jan-Mai/2007).
    # Usa mediana ROBUSTA (somente ultimos 3 anos onde dados tem melhor qualidade).
    # Threshold conservador (100x) para nao remover volatilidade normal.
    _n_before_outlier = len(df)
    # Mediana nos ultimos 3 anos por ticker (~750 dias uteis)
    _dates = pd.to_datetime(df[DATE_COL])
    _recent_cutoff = _dates.max() - pd.Timedelta(days=3 * 365)
    _recent_mask = _dates >= _recent_cutoff
    _recent_df = df[_recent_mask]
    _recent_med = _recent_df.groupby(TICKER_COL)[CLOSE_COL].median()
    # Map median back to full df
    _med_close = df[TICKER_COL].map(_recent_med)
    # Fallback: se ticker nao tem dados recentes, usa mediana full-history
    _full_med = df.groupby(TICKER_COL)[CLOSE_COL].transform("median")
    _med_close = _med_close.fillna(_full_med)
    _outlier_mask = (
        (df[CLOSE_COL] > 100.0 * _med_close)  # > 100x = impossivel
        | (df[CLOSE_COL] < _med_close / 100.0)  # < 1/100 = impossivel
        | (df[CLOSE_COL] <= 0)
    )
    df = df[~_outlier_mask.fillna(False)].copy()
    _n_outlier = _n_before_outlier - len(df)
    if _n_outlier > 0:
        print(f"[ETL fallback] Dropped {_n_outlier} rows com outliers (>100x ou <1/100 mediana-recente)")

    _n_dropped = _n_before - len(df)
    if _n_dropped > 0:
        print(f"[ETL fallback] Total: {_n_dropped} rows removidas (weekends/holidays/ffill)")

    print(f"[ETL fallback] Loaded {len(df)} rows, {df[TICKER_COL].nunique()} tickers from ETL")
    return df


def load_full_history_all_cols(path: str) -> pd.DataFrame:
    """Load history data. Falls back to ETL parquet if main history is unavailable."""
    df = None

    # Try primary source (history_consolidated.parquet)
    if os.path.exists(path):
        try:
            if path.endswith('.parquet'):
                df = pd.read_parquet(path)
            else:
                df = pd.read_csv(path, dtype={TICKER_COL:"string"}, low_memory=False)
            if len(df) < 100:
                print(f"[WARN] Primary history has only {len(df)} rows, trying ETL fallback...")
                df = None
        except Exception as e:
            print(f"[WARN] Failed to load {path}: {e}")
            df = None

    # Fallback: build history from ETL parquet (OHLC only, no ML features)
    if df is None:
        print(f"[GA] Primary history unavailable. Building from ETL data...")
        df = _build_history_from_etl(ETL_PARQUET_PATH)
        if df is None or len(df) == 0:
            raise FileNotFoundError(f"No data available: {path} and ETL fallback both failed")

    df[TICKER_COL] = df[TICKER_COL].astype("string").str.strip()
    df[DATE_COL] = _parse_dates_smart(df[DATE_COL])

    for col in [OPEN_COL, HIGH_COL, LOW_COL, CLOSE_COL]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.dropna(subset=[DATE_COL, TICKER_COL, CLOSE_COL])
    df = df.sort_values([TICKER_COL, DATE_COL]).reset_index(drop=True)

    if ALLOWED_SUFFIXES:
        mask = df[TICKER_COL].astype(str).str.endswith(tuple(ALLOWED_SUFFIXES))
        df = df[mask].copy()
    elif ONLY_SA:
        df = df[df[TICKER_COL].str.endswith(".SA")].copy()

    df = add_sma200(df)
    df = add_atr_ohlc_fast(df)
    df = add_technical_features(df)

    # -- Derived fundamental features (computed on-the-fly, no ETL re-run needed) --
    # These add alternative economic signal flavors so the GA can choose
    # among multiple hypotheses about dividend yield, PE, P/B direction.

    # 1. Earnings yield = 1/PE (positive signal: high yield = cheap stock = bullish)
    #    Works even with snapshot PE because cross-sectional ranks are valid
    if "trailing_pe" in df.columns:
        pe_pos = df["trailing_pe"].where(df["trailing_pe"] > 0.5, np.nan)  # only meaningful PE
        df["fund_earnings_yield"] = (1.0 / pe_pos).clip(0, 0.50)  # cap at 50% earnings yield

        # Cross-sectional rank of earnings yield per date (high rank = cheap vs market = bullish)
        df["fund_pe_xs_inv"] = df.groupby(DATE_COL)["fund_earnings_yield"].rank(
            pct=True, ascending=True, na_option="keep"
        )  # high rank = high earnings yield = cheap = bullish (sign=+1)

        # Ticker-relative PE: deviation from own rolling 2yr median (sign=-1: above hist = expensive)
        df["fund_pe_vs_hist"] = df.groupby(TICKER_COL)["trailing_pe"].transform(
            lambda x: (x - x.rolling(504, min_periods=60).median()) /
                      (x.rolling(504, min_periods=60).std().replace(0, np.nan) + 1e-9)
        ).clip(-3, 3)  # bearish when above own history -> sign controlled by "pe" in bearish_tokens

    # 2. Alternative dividend yield signals (two economic hypotheses)
    if "dividend_yield" in df.columns:
        # Hypothesis A (income): high DY = more income = bullish -> default sign=+1
        # (already in parquet as 'dividend_yield', which has no bearish token -> sign=+1)

        # Hypothesis B (value trap): high DY = distress signal = bearish
        df["fund_dy_bearish"] = df["dividend_yield"].clip(0, 1)  # raw: bearish token 'dy_bearish'

        # Hypothesis C: DY relative to ticker's own 2yr rolling median (above = unusually generous)
        df["fund_dy_vs_hist"] = df.groupby(TICKER_COL)["dividend_yield"].transform(
            lambda x: (x - x.rolling(504, min_periods=60).median()) /
                      (x.rolling(504, min_periods=60).std().replace(0, np.nan) + 1e-9)
        ).clip(-3, 3)  # sign=+1 (above historical DY = bullish, more income than usual)

        # Cross-sectional DY rank: high rank = high yield relative to market
        df["fund_dy_xs"] = df.groupby(DATE_COL)["dividend_yield"].rank(
            pct=True, ascending=True, na_option="keep"
        )  # sign=+1 (high DY rank = high income = bullish in income hypothesis)

    # 3. Alternative P/B signals
    if "price_to_book" in df.columns:
        pb_pos = df["price_to_book"].where(df["price_to_book"] > 0.01, np.nan)
        # Book yield = 1/P/B (low P/B = cheap = bullish, avoid "price_to_book" bearish token)
        df["fund_book_yield"] = (1.0 / pb_pos).clip(0, 5.0)  # sign=+1 (high book yield = cheap)

        # Cross-sectional P/B rank inverted: low P/B tickers rank higher = cheaper
        df["fund_pb_xs_inv"] = 1.0 - df.groupby(DATE_COL)["price_to_book"].rank(
            pct=True, ascending=True, na_option="keep"
        )  # sign=+1 (high score = low P/B = cheap = bullish)

    # 4. Composite value score (cross-sectional, weights earnings_yield + book_yield + dy)
    fund_components = [c for c in ["fund_earnings_yield", "fund_book_yield", "fund_dy_xs"]
                       if c in df.columns]
    if len(fund_components) >= 2:
        # Cross-sectional normalize each component per date, then average
        normed = []
        for fc in fund_components:
            ranked = df.groupby(DATE_COL)[fc].rank(pct=True, ascending=True, na_option="keep")
            normed.append(ranked)
        df["fund_value_composite"] = pd.concat(normed, axis=1).mean(axis=1)
        # sign=+1: higher composite rank = cheaper stock = bullish

    return df


def load_etl_features_long(etl_path: str, ticker_filter=None) -> pd.DataFrame:
    """Convert ETL MultiIndex wide-format parquet to long-format compatible with GA merge.

    Memory-optimized: reads only valuable feature columns via pyarrow to avoid OOM.
    """
    import pyarrow.parquet as pq
    import ast

    pf = pq.ParquetFile(etl_path)
    all_cols = pf.schema_arrow.names

    # Parse MultiIndex column names to get (feature, ticker) pairs
    col_map = {}  # feature -> set of tickers
    col_strs = {}  # (feature, ticker) -> column string
    for c in all_cols:
        try:
            t = ast.literal_eval(c)
            if isinstance(t, tuple) and len(t) == 2:
                feat, tkr = t
                col_map.setdefault(feat, set()).add(tkr)
                col_strs[(feat, tkr)] = c
        except (ValueError, SyntaxError):
            pass

    all_feats = set(col_map.keys())

    # Skip features already in consolidated or targets
    skip_prefixes = ("target_", "Open", "High", "Low", "Close", "Adj Close", "Volume")
    # Skip features GA computes internally (momentum, trend, volatility, volume indicators)
    # to save memory; keep only ETL-unique features
    skip_prefixes_internal = ("cross_",)  # 55 SMA crossover features, too many columns

    keep_prefixes = (
        "miner_",       # Minervini (12) — proven high value
    )
    keep_exact = {
        "dist_52w_high_pct", "dist_52w_low_pct",
        "sma50_slope_20d", "sma150_slope_20d", "sma200_slope_20d",
        "rel_strength_ibov_20d", "gk_volatility_20d",
        "vol_relative_20d",
        # Key pattern net scores (aggregated, low memory)
        "chan_pattern_net_5d", "dbl_pattern_net_5d", "hs_pattern_net_5d",
        "mtb_pattern_net_5d", "tri_pattern_net_5d", "wed_pattern_net_5d",
        "chan_pattern_net_20d", "dbl_pattern_net_20d", "hs_pattern_net_20d",
        "mtb_pattern_net_20d", "tri_pattern_net_20d", "wed_pattern_net_20d",
    }

    feat_names = []
    for f in sorted(all_feats):
        if any(f.startswith(p) for p in skip_prefixes):
            continue
        if any(f.startswith(p) for p in keep_prefixes) or f in keep_exact:
            feat_names.append(f)

    # Filter tickers
    all_tickers = sorted(set(t for tset in col_map.values() for t in tset))
    if ticker_filter:
        all_tickers = [t for t in all_tickers if ticker_filter(t)]

    # Build list of column strings to read
    read_cols = []
    for feat in feat_names:
        for tkr in all_tickers:
            key = (feat, tkr)
            if key in col_strs:
                read_cols.append(col_strs[key])

    if not read_cols:
        return pd.DataFrame()

    print(f"[ETL] Loading {len(feat_names)} features x {len(all_tickers)} tickers = {len(read_cols)} columns")

    # Read only selected columns (memory-efficient)
    df_wide = pd.read_parquet(etl_path, columns=read_cols)
    # Reconstruct MultiIndex (pandas may return strings or tuples depending on version)
    if not isinstance(df_wide.columns, pd.MultiIndex):
        mi_tuples = []
        for c in df_wide.columns:
            if isinstance(c, tuple):
                mi_tuples.append(c)
            else:
                mi_tuples.append(ast.literal_eval(c))
        df_wide.columns = pd.MultiIndex.from_tuples(mi_tuples)

    frames = []
    for tkr in all_tickers:
        available = [(f, tkr) for f in feat_names if (f, tkr) in df_wide.columns]
        if not available:
            continue
        sub = df_wide[available].copy()
        sub.columns = [f"etl_{feat}" for feat, _ in available]
        sub[TICKER_COL] = tkr
        sub[DATE_COL] = pd.to_datetime(sub.index)
        sub = sub.reset_index(drop=True)
        for c in sub.columns:
            if c not in (TICKER_COL, DATE_COL) and pd.api.types.is_float_dtype(sub[c]):
                sub[c] = sub[c].astype(np.float32)
        frames.append(sub)

    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True)


def build_temporal_windows(min_date: pd.Timestamp, max_date: pd.Timestamp,
                           train_years: int = 3, test_months: int = 6,
                           step_months: int = 6,
                           holdout_days: int = 0) -> List[Tuple[pd.Timestamp, pd.Timestamp, pd.Timestamp, pd.Timestamp]]:
    """Constroi walk-forward windows.

    holdout_days: se >0, RESERVA os ultimos N dias do range do max_date.
    O GA NUNCA ve esse range nas suas windows de treinamento/test, criando
    um TRUE pristine holdout para validacao posterior (overfitting_stage).
    Default 0 = comportamento original (sem holdout).

    Recomendado: holdout_days=90 (3 meses) para ter ~10 trades/ticker no
    holdout enquanto preserva 99%+ dos dados para o GA aprender.
    """
    windows = []
    cur_train_start = pd.Timestamp(min_date).normalize()
    max_date = pd.Timestamp(max_date).normalize()
    # Aplica holdout: GA so pode ver ate effective_max_date
    if holdout_days and holdout_days > 0:
        effective_max_date = max_date - pd.Timedelta(days=int(holdout_days))
        print(f"[WALK-FORWARD] holdout_days={holdout_days} active: GA windows "
              f"limitadas a {effective_max_date.date()} (excludes {holdout_days}d at end)")
    else:
        effective_max_date = max_date
    while True:
        train_end = cur_train_start + pd.DateOffset(years=train_years) - pd.Timedelta(days=1)
        test_start = train_end + pd.Timedelta(days=1)
        test_end = test_start + pd.DateOffset(months=test_months) - pd.Timedelta(days=1)
        if test_end > effective_max_date:
            break
        windows.append((cur_train_start, train_end, test_start, test_end))
        cur_train_start = cur_train_start + pd.DateOffset(months=step_months)
    return windows


def vectorized_signals(payload: Dict[str, Any], gp: GlobalParams, apply_mode: bool = False) -> np.ndarray:
    """Pre-compute signals for ALL days using backtest-consistent logic.
    Returns array of strings: "buy", "sell", or "hold" for each day.
    Uses same rolling_quantile_trigger as backtest (not np.nanpercentile).

    apply_mode: if True, skip transient filters (momentum, volume, score strength)
                that can temporarily block ALL signals. Keeps structural filters
                (MA trend, regime, volatility regime).
    """
    x = np.asarray(payload["score_matrix"], dtype=np.float64)
    c = np.asarray(payload["close"], dtype=np.float64)
    atr = np.asarray(payload["atr"], dtype=np.float64)
    # high/low para pivot gate (gene entry_aggressiveness)
    h = np.asarray(payload.get("high", c), dtype=np.float64)
    lw = np.asarray(payload.get("low", c), dtype=np.float64)
    n = len(c)
    signals = np.array(["hold"] * n, dtype=object)
    if n < 2 or x.ndim != 2:
        return signals

    # Daily pivot do bar anterior para entry_aggressiveness gate (gene v5).
    # pivot_prev[i] = (h[i-1] + l[i-1] + c[i-1]) / 3.0
    pivot_prev = np.full(n, np.nan, dtype=np.float64)
    # Woodie R1/S1 do bar anterior para gates v7 (resistance_overext/support_broken).
    # R1 = 2*P - L_prev, S1 = 2*P - H_prev. Alinhados a pivot_prev[i].
    r1_prev = np.full(n, np.nan, dtype=np.float64)
    s1_prev = np.full(n, np.nan, dtype=np.float64)
    if n >= 2:
        pivot_prev[1:] = (h[:-1] + lw[:-1] + c[:-1]) / 3.0
        r1_prev[1:] = 2.0 * pivot_prev[1:] - lw[:-1]
        s1_prev[1:] = 2.0 * pivot_prev[1:] - h[:-1]

    feat_n = max(1, x.shape[1])
    votes_long, votes_short = compute_weighted_votes(x, gp.z_threshold, feat_n)
    score_raw = votes_long - votes_short
    score_ev = ewm_mean_np(score_raw, int(gp.signal_ema_span))
    # Use SAME rolling_quantile_trigger as backtest (not np.nanpercentile)
    score_pctl = rolling_quantile_trigger(score_ev, float(gp.score_percentile_trigger), max(63, SCORE_LOOKBACK))

    ma = rolling_mean_np(c, int(gp.ma_filter_period), max(20, int(gp.ma_filter_period // 2)))
    vol_rel = atr / np.maximum(c, ATR_EPS)
    vol_rank = rolling_percentile_rank(vol_rel, 252)
    ma200 = rolling_mean_np(c, 200, 50)
    regime = compute_regime_score(c, ma200, vol_rank)

    # Momentum
    mom_days = int(gp.momentum_confirm_days)
    mom_ret = np.full(n, np.nan)
    if mom_days > 0:
        mom_ret[mom_days:] = (c[mom_days:] / np.maximum(c[:-mom_days], 1e-8)) - 1.0

    # Volume confirmation
    vol_data = payload.get("volume", None)
    vol_ma20 = vol_ma50 = None
    if vol_data is not None and gp.volume_confirm_mode > 0:
        vol_arr = np.asarray(vol_data, dtype=np.float64)
        vol_ma20 = rolling_mean_np(vol_arr, 20, 5)
        if gp.volume_confirm_mode == 2:
            vol_ma50 = rolling_mean_np(vol_arr, 50, 10)

    score95 = np.nanpercentile(np.abs(score_ev), 95) if np.isfinite(np.nanmax(np.abs(score_ev))) else 1.0
    score95 = max(score95, ATR_EPS)

    # Vectorized consecutive signal tracking
    consec_long = 0
    consec_short = 0
    for i in range(1, n):
        if not (np.isfinite(score_ev[i - 1]) and np.isfinite(score_pctl[i - 1])):
            consec_long = 0
            consec_short = 0
            continue

        # Raw signal condition (same as backtest lines 810-813)
        vl = votes_long[i - 1]
        vs = votes_short[i - 1]
        long_raw = (vl >= gp.vote_threshold_long) and (score_ev[i - 1] >= score_pctl[i - 1])
        short_raw = (vs >= gp.vote_threshold_short) and (-score_ev[i - 1] >= score_pctl[i - 1])

        if long_raw:
            consec_long += 1
        else:
            consec_long = 0
        if short_raw:
            consec_short += 1
        else:
            consec_short = 0

        long_ok = consec_long >= gp.entry_confirmation_days
        short_ok = consec_short >= gp.entry_confirmation_days

        # Structural filters — sempre aplicados em backtest, relaxados em apply_mode
        if gp.volatility_filter_percentile > 0 and np.isfinite(vol_rank[i - 1]) and vol_rank[i - 1] < gp.volatility_filter_percentile:
            if not apply_mode:
                continue
        # vol_regime_mode==2 bloqueia entradas em alta vol.
        # Em apply_mode, so bloqueamos se for EXTREMA (>0.95), pois Stage 2 + pullback
        # sao bons em alta vol tambem (o proprio pullback eh alta vol temporaria)
        if gp.vol_regime_mode == 2 and np.isfinite(vol_rank[i - 1]):
            if apply_mode:
                if vol_rank[i - 1] > 0.95:  # apenas volatilidade extrema
                    continue
            else:
                if vol_rank[i - 1] > 0.85:
                    continue
        if atr[i - 1] < 0.01:
            continue
        # Transient filters (skipped in apply_mode to avoid blocking all signals)
        if not apply_mode:
            if gp.min_signal_strength > 0 and abs(score_ev[i - 1]) / score95 < gp.min_signal_strength:
                continue
            if gp.entry_score_threshold > 0 and abs(score_ev[i - 1]) / score95 < gp.entry_score_threshold:
                continue
            if gp.volume_confirm_mode == 1 and vol_ma20 is not None and i - 1 < len(vol_ma20):
                if np.isfinite(vol_ma20[i - 1]) and vol_data[i - 1] < vol_ma20[i - 1]:
                    continue
            elif gp.volume_confirm_mode == 2 and vol_ma50 is not None and i - 1 < len(vol_ma50):
                if np.isfinite(vol_ma50[i - 1]) and vol_data[i - 1] < vol_ma50[i - 1]:
                    continue
            if mom_days > 0 and np.isfinite(mom_ret[i - 1]) and mom_ret[i - 1] < 0:
                continue
        if gp.regime_threshold > 0 and np.isfinite(regime[i - 1]) and regime[i - 1] < gp.regime_threshold:
            if not apply_mode:
                long_ok = False
            # Em apply_mode, regime_threshold nao eh hard block - deixa o stage filter decidir
        if gp.ma_filter_mode == 1 and np.isfinite(ma[i - 1]):
            if c[i - 1] < ma[i - 1]:
                long_ok = long_ok and (score_ev[i - 1] * 0.5 >= score_pctl[i - 1])
            if c[i - 1] > ma[i - 1]:
                short_ok = short_ok and (-score_ev[i - 1] * 0.5 >= score_pctl[i - 1])
        elif gp.ma_filter_mode == 2 and np.isfinite(ma[i - 1]):
            if c[i - 1] < ma[i - 1]:
                long_ok = False
            if c[i - 1] > ma[i - 1]:
                short_ok = False

        # NEW v5 gate: entry_aggressiveness
        # Controla o tradeoff pivot-breakout vs pullback:
        #   gene=0.0 => strict: bloqueia buy se close[i-1] < pivot_prev[i-1]
        #   gene=1.0 => lenient: bloqueia apenas se close < pivot - ATR
        #                       (~equivalente a desligar o gate no regime normal)
        #   valores intermediarios => interpolacao linear sobre ATR
        # Aplicado a buys em TODOS os modos (backtest + apply). Preserva
        # progresso previo: checkpoints legados migrados com gene=1.0 nao
        # mudam comportamento (tolerance = ATR ~ 2% de close — raramente
        # disparam em mercado normal).
        # getattr defensivo p/ compat com mocks (SimpleNamespace) em testes legados.
        _ea = float(getattr(gp, "entry_aggressiveness", 1.0))
        if long_ok and _ea < 1.0 - 1e-9 and np.isfinite(pivot_prev[i - 1]):
            tolerance = _ea * float(atr[i - 1])
            if c[i - 1] < pivot_prev[i - 1] - tolerance:
                long_ok = False

        # NEW v7 gates: Woodie R1/S1 resistance/support (ATR-based, v5-style)
        # resistance_overext_gate: bloqueia buy se close ja ultrapassou R1 por
        # mais de gene*ATR (sobre-extendido, risco de mean reversion).
        #   close[i-1] > R1_prev + gene*ATR[i-1] => long_ok = False
        # gene=0.0 desliga; gene=0.5 bloqueia ~1% acima de R1 (realista).
        _rog = float(getattr(gp, "resistance_overext_gate", 0.0))
        if long_ok and _rog > 1e-9 and np.isfinite(r1_prev[i - 1]):
            if c[i - 1] > r1_prev[i - 1] + _rog * float(atr[i - 1]):
                long_ok = False
        # support_broken_gate: bloqueia buy se close rompeu S1 por mais de
        # gene*ATR (suporte quebrado, tendencia baixista confirmada).
        #   close[i-1] < S1_prev - gene*ATR[i-1] => long_ok = False
        # gene=0.0 desliga; gene=0.5 bloqueia ~1% abaixo de S1 (realista).
        _sbg = float(getattr(gp, "support_broken_gate", 0.0))
        if long_ok and _sbg > 1e-9 and np.isfinite(s1_prev[i - 1]):
            if c[i - 1] < s1_prev[i - 1] - _sbg * float(atr[i - 1]):
                long_ok = False

        if long_ok:
            signals[i] = "buy"
        elif short_ok and not LONG_ONLY:
            signals[i] = "sell"

    return signals


def generate_signal_global(payload: Dict[str, Any], gp: GlobalParams, day_index: int) -> str:
    """DEPRECATED: Use vectorized_signals() instead. Kept for backward compatibility."""
    sigs = vectorized_signals(payload, gp)
    if day_index < 0 or day_index >= len(sigs):
        return "hold"
    return str(sigs[day_index])
    return "hold"

# -- Telegram notification -------------------------------------------------
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "8666128576:AAE0YltD0Pj_oG836EZ7BWshYqiBM7pt-1s")
TELEGRAM_CHAT_ID   = int(os.getenv("TELEGRAM_CHAT_ID", "-5240835501"))


def _send_telegram(filepath: str, caption: str = "") -> None:
    """Send a file to the Telegram group via Bot API."""
    import urllib.request, urllib.error
    try:
        import io, mimetypes
        boundary = "----FormBoundary7MA4YWxkTrZu0gW"
        fname = os.path.basename(filepath)
        mime = mimetypes.guess_type(fname)[0] or "application/octet-stream"

        with open(filepath, "rb") as f:
            file_data = f.read()

        if not caption:
            caption = f"GA summary ({pd.Timestamp.now().strftime('%Y-%m-%d %H:%M')})"

        body = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="chat_id"\r\n\r\n{TELEGRAM_CHAT_ID}\r\n'
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="caption"\r\n\r\n{caption}\r\n'
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="document"; filename="{fname}"\r\n'
            f"Content-Type: {mime}\r\n\r\n"
        ).encode("utf-8") + file_data + f"\r\n--{boundary}--\r\n".encode("utf-8")

        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendDocument"
        req = urllib.request.Request(url, data=body, method="POST")
        req.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")
        with urllib.request.urlopen(req, timeout=30) as resp:
            print(f"[TELEGRAM] Sent {fname} to group ({resp.status})")
    except Exception as e:
        print(f"[TELEGRAM] Failed to send: {e}")


# 4) MAIN
# ==============================================================================
def run():
    print("=== GA + Walk-Forward ML (OOS) + Intraday Backtest (v2) ===")
    random.seed(RANDOM_SEED)
    np.random.seed(RANDOM_SEED)

    df = load_full_history_all_cols(HISTORY_CSV_PATH)

    # -- Merge ETL features (expanded_stock_reduced.parquet) --------------
    if MERGE_ETL_FEATURES:
        try:
            consolidated_tickers = set(df[TICKER_COL].unique())
            etl_df = load_etl_features_long(
                ETL_PARQUET_PATH,
                ticker_filter=lambda t: t in consolidated_tickers,
            )
            if len(etl_df) > 0:
                # Ensure Date types match for merge
                df[DATE_COL] = pd.to_datetime(df[DATE_COL])
                etl_df[DATE_COL] = pd.to_datetime(etl_df[DATE_COL])
                n_before = len(df.columns)
                df = df.merge(etl_df, on=[DATE_COL, TICKER_COL], how="left")
                n_after = len(df.columns)
                print(f"[ETL MERGE] +{n_after - n_before} ETL features ({n_after} total cols)")
            else:
                print("[ETL MERGE] No ETL features loaded (empty result)")
        except Exception as e:
            print(f"[ETL MERGE] Failed: {e}. Continuing without ETL features.")

    # ── Causal feature allowlist ─────────────────────────────────────
    # Block model-derived columns to prevent circular feature contamination.
    # Only OHLCV-derived technicals and ETL features are allowed as GA inputs.
    _BLOCKED_PREFIXES = ("p_", "pred_", "EV_", "best_buy", "best_sell", "buy_trust", "sell_trust", "fund_")
    _BLOCKED_COLS = {
        DATE_COL, TICKER_COL, OPEN_COL, HIGH_COL, LOW_COL, CLOSE_COL,
        "sma200", "sma200_slope", "atr",
        # Model outputs (from stock_bin_models / stock_reg_models / stock_final_output)
        "risk_return", "upside_pct", "downside_pct", "err_buy_pct", "err_sell_pct",
        "up20_bin", "dd5_bin", "signal", "split",
        # Snapshot fundamentals (static values applied retroactively — look-ahead bias)
        "fund_score", "dividend_yield", "trailing_pe", "price_to_book", "market_cap",
        "price", "volume",
    }
    num_cols = [c for c in df.columns
                if c not in _BLOCKED_COLS
                and not any(c.startswith(pfx) for pfx in _BLOCKED_PREFIXES)
                and pd.api.types.is_numeric_dtype(df[c])]
    base_feat_cols = num_cols

    # Anti-leakage assertion: no model outputs should survive filtering
    _all_blocked = {c for c in df.columns if any(c.startswith(pfx) for pfx in _BLOCKED_PREFIXES)} | _BLOCKED_COLS
    _leaked = set(base_feat_cols) & _all_blocked
    if _leaked:
        print(f"[WARN] Blocked columns found in features, removing: {sorted(_leaked)}")
        base_feat_cols = [c for c in base_feat_cols if c not in _leaked]
    # Cap features to prevent search space explosion (>100 features degrades GA convergence)
    MAX_CAUSAL_FEATURES = 80
    if len(base_feat_cols) > MAX_CAUSAL_FEATURES:
        # Pre-filter: keep only features with sufficient variance across tickers
        _var_scores = []
        for c in base_feat_cols:
            _v = pd.to_numeric(df[c], errors="coerce")
            _std = float(_v.std(skipna=True)) if _v.notna().mean() > 0.3 else 0.0
            _var_scores.append((c, _std))
        _var_scores.sort(key=lambda x: x[1], reverse=True)
        base_feat_cols = [c for c, _ in _var_scores[:MAX_CAUSAL_FEATURES]]
        print(f"[FEATS] capped from {len(_var_scores)} to {MAX_CAUSAL_FEATURES} by variance")
    print(f"[FEATS] causal candidates: {len(base_feat_cols)} (blocked {len(_all_blocked & set(df.columns))} model/snapshot cols)")

    tickers = df[TICKER_COL].dropna().unique().tolist()
    total_tickers = len(tickers)
    if EVAL_ONLY_TICKER:
        t_req = str(EVAL_ONLY_TICKER).strip().upper()
        tickers = [t for t in tickers if str(t).upper() in {t_req, f"{t_req}.SA"}]
    elif TEST_ONLY_PREFIX_C_TICKERS:
        tickers = [t for t in tickers if str(t).startswith(TEST_TICKER_PREFIX)]

    print(f"[FEATS] numeric candidates: {len(base_feat_cols)} -> hybrid selects top {MAX_FEATURES} per ticker")
    print(f"[DATA] {len(df)} rows, {len(tickers)} tickers (out of {total_tickers})")
    print(f"[SYSTEM] CPUs available={multiprocessing.cpu_count()} | configured_workers={GA_EVAL_WORKERS}")

    out_global_ckpt = os.path.join(OUTPUT_DIR, "global_ga_checkpoint.json")
    out_xlsx = os.path.join(OUTPUT_DIR, f"summary_latest.xlsx")
    out_apply_csv = os.path.join(OUTPUT_DIR, f"apply_last_{APPLY_DAYS}d__H{FWD_H}.csv")

    # Freeze feature selection to the earliest trainable slice so the GA does not
    # rank features using future labels from later walk-forward windows.
    all_dates_for_selection = pd.DatetimeIndex(
        pd.Series(pd.to_datetime(df[DATE_COL], errors="coerce")).dropna().sort_values().unique()
    )
    feature_selection_cutoff = None
    if len(all_dates_for_selection) > 0:
        dmin_all = pd.Timestamp(all_dates_for_selection[0]).normalize()
        dmax_all = pd.Timestamp(all_dates_for_selection[-1]).normalize()
        first_train_end = dmin_all + pd.DateOffset(years=3) - pd.Timedelta(days=1)
        first_test_end = (first_train_end + pd.Timedelta(days=1)) + pd.DateOffset(months=6) - pd.Timedelta(days=1)
        if first_test_end <= dmax_all:
            feature_selection_cutoff = first_train_end - pd.offsets.BDay(FWD_H)
        else:
            cutoff_pos = max(0, int(round(len(all_dates_for_selection) * 0.70)) - 1)
            feature_selection_cutoff = pd.Timestamp(all_dates_for_selection[cutoff_pos]).normalize()
    if feature_selection_cutoff is not None:
        print(f"[FEATS] selection cutoff (train-only): <= {pd.Timestamp(feature_selection_cutoff).date()}")

    # ── Hybrid feature selection function ──────────────────────────────
    def hybrid_feature_selection(
        g: pd.DataFrame,
        candidate_cols: List[str],
        y_event: np.ndarray,
    ) -> Tuple[List[str], List[tuple]]:
        """Select features using point-biserial (binary) + MI+Spearman (continuous).
        Returns (feat_cols, sel_corrs) with up to MAX_FEATURES features."""
        import warnings as _w
        _w.filterwarnings("ignore", category=RuntimeWarning)

        binary_scores: List[tuple] = []
        continuous_scores_spear: List[tuple] = []

        for ccol in candidate_cols:
            s = pd.to_numeric(g[ccol], errors="coerce")
            if float(s.notna().mean()) < MIN_FEAT_NONNA_FRAC:
                continue
            if float(s.std(skipna=True)) <= MIN_FEAT_STD:
                continue

            arr = s.to_numpy(dtype=np.float64)
            valid = np.isfinite(arr) & np.isfinite(y_event)
            if valid.sum() < MIN_VALID_SAMPLES_FOR_CORRELATION:
                continue

            n_unique = len(np.unique(arr[valid & np.isfinite(arr)]))

            if n_unique <= BINARY_NUNIQUE_THRESH:
                # Binary feature -> point-biserial correlation
                try:
                    r_pb, _ = pointbiserialr(arr[valid], y_event[valid])
                    if np.isfinite(r_pb):
                        binary_scores.append((ccol, abs(r_pb), arr))
                except (ValueError, TypeError):
                    pass
            else:
                # Continuous -> Spearman pre-filter
                try:
                    r_sp, _ = spearmanr(arr[valid], y_event[valid])
                    if np.isfinite(r_sp):
                        continuous_scores_spear.append((ccol, abs(r_sp), arr))
                except ValueError:
                    pass

        # Sort continuous by Spearman, keep top MI_TOP_K_PREFILTER
        continuous_scores_spear.sort(key=lambda x: x[1], reverse=True)
        top_continuous = continuous_scores_spear[:MI_TOP_K_PREFILTER]

        # Run MI on top continuous candidates
        continuous_final: List[tuple] = []
        if len(top_continuous) >= 5:
            try:
                X_mi = np.column_stack([t[2] for t in top_continuous])
                y_mi = y_event.copy()
                # Handle NaN: fill with column median for MI computation
                for j in range(X_mi.shape[1]):
                    col = X_mi[:, j]
                    mask_nan = ~np.isfinite(col)
                    if mask_nan.any():
                        med = np.nanmedian(col)
                        col[mask_nan] = med if np.isfinite(med) else 0.0
                # MI needs finite y too
                y_valid = np.isfinite(y_mi)
                X_mi = X_mi[y_valid]
                y_mi = y_mi[y_valid]

                mi_scores = mutual_info_classif(X_mi, y_mi.astype(int),
                                                 discrete_features=False,
                                                 n_neighbors=5, random_state=42)
                # Normalize both Spearman and MI to [0, 1]
                spear_vals = np.array([t[1] for t in top_continuous])
                sp_max = spear_vals.max() if spear_vals.max() > 0 else 1.0
                mi_max = mi_scores.max() if mi_scores.max() > 0 else 1.0

                for i, (ccol, sp_r, arr) in enumerate(top_continuous):
                    sp_norm = sp_r / sp_max
                    mi_norm = mi_scores[i] / mi_max
                    combined = 0.5 * sp_norm + 0.5 * mi_norm
                    continuous_final.append((ccol, combined, arr))
            except Exception:
                # Fallback to pure Spearman if MI fails
                continuous_final = [(c, s, a) for c, s, a in top_continuous]
        else:
            continuous_final = [(c, s, a) for c, s, a in top_continuous]

        # Merge binary + continuous, sort by score
        all_scored = binary_scores + continuous_final
        all_scored.sort(key=lambda x: x[1], reverse=True)

        # Greedy dedup: keep features with pairwise |Spearman r| < threshold
        _sel_cols: List[str] = []
        _sel_arrays: List[np.ndarray] = []
        _sel_corrs: List[tuple] = []
        for _ccol, _score, _arr in all_scored:
            _redundant = False
            for _prev_arr in _sel_arrays:
                _valid = np.isfinite(_arr) & np.isfinite(_prev_arr)
                if _valid.sum() > MIN_VALID_SAMPLES_FOR_CORRELATION:
                    _r_pair, _ = spearmanr(_arr[_valid], _prev_arr[_valid])
                    if np.isfinite(_r_pair) and abs(_r_pair) > FEAT_DEDUP_CORR_THRESH:
                        _redundant = True
                        break
            if not _redundant:
                _sel_cols.append(_ccol)
                _sel_arrays.append(_arr)
                _sel_corrs.append((_ccol, _score))
            if len(_sel_cols) >= MAX_FEATURES:
                break

        return _sel_cols, _sel_corrs

    # FASE 1: Preparar payloads
    prep_t0 = time.perf_counter()
    ticker_payloads: Dict[str, Dict[str, Any]] = {}
    reasons: Dict[str, int] = {}

    for ix_tkr, tkr in enumerate(tickers, 1):
        g = df[df[TICKER_COL] == tkr].copy()
        if len(g) < MIN_ROWS_TICKER:
            reasons["few_rows"] = reasons.get("few_rows", 0) + 1
            continue

        g = g.sort_values(DATE_COL).reset_index(drop=True)
        c_temp = g[CLOSE_COL].to_numpy(np.float64)
        atr_temp = g["atr"].to_numpy(np.float64)
        ret_fwd_temp = np.empty_like(c_temp)
        ret_fwd_temp[:-FWD_H] = (c_temp[FWD_H:] / c_temp[:-FWD_H]) - 1.0
        ret_fwd_temp[-FWD_H:] = np.nan
        atr_pct_temp = atr_temp / np.maximum(c_temp, 1e-12)
        thr_temp = np.maximum(TARGET_RET_THRESHOLD, TARGET_ATR_MULT * atr_pct_temp)
        y_event_temp = (ret_fwd_temp > thr_temp).astype(float)
        y_event_temp[~np.isfinite(ret_fwd_temp)] = np.nan
        y_event_temp[~np.isfinite(thr_temp)] = np.nan

        # Hybrid feature selection must use only the trainable slice, otherwise later
        # walk-forward windows leak future labels into the feature ranking step.
        select_mask = np.ones(len(g), dtype=bool)
        if feature_selection_cutoff is not None:
            date_mask = pd.to_datetime(g[DATE_COL], errors="coerce") <= feature_selection_cutoff
            select_mask = np.asarray(date_mask, dtype=bool)
        if int(np.sum(select_mask & np.isfinite(y_event_temp))) < MIN_VALID_SAMPLES_FOR_CORRELATION:
            # Fallback for recent IPOs: use first 70% of VALID rows (not NaN rows)
            valid_rows = np.where(np.isfinite(y_event_temp))[0]
            if len(valid_rows) >= MIN_VALID_SAMPLES_FOR_CORRELATION:
                cutoff_idx = valid_rows[min(len(valid_rows) - 1, int(len(valid_rows) * 0.70))]
                select_mask = np.zeros(len(g), dtype=bool)
                select_mask[:cutoff_idx + 1] = True
            else:
                select_mask = np.isfinite(y_event_temp)  # use all valid rows

        g_select = g.loc[select_mask].reset_index(drop=True)
        y_event_select = y_event_temp[select_mask]

        # Hybrid feature selection: point-biserial (binary) + MI+Spearman (continuous)
        feat_cols, _sel_corrs = hybrid_feature_selection(g_select, base_feat_cols, y_event_select)
        if len(feat_cols) < 3:
            # Fallback 1: use default technical features if Spearman fails
            # (common for recent IPOs with little data before selection cutoff)
            _default_feats = [c for c in ["rsi_14", "macd_hist", "bb_pctb", "roc_5", "volatility_20",
                                           "dist_ma20", "rel_volume", "stochastic_k", "cci_20", "williams_r"]
                              if c in base_feat_cols]
            if len(_default_feats) >= 3:
                feat_cols = _default_feats[:MAX_FEATURES]
                _sel_corrs = [(c, 0.0) for c in feat_cols]
                print(f"  [{tkr}] Spearman found {len(feat_cols)} feats -> using {len(_default_feats)} defaults")
            else:
                # Fallback 2 (ultima saida): usar QUALQUER feature numerica do ticker
                # que tenha cobertura suficiente, ignorando base_feat_cols.
                # Isso garante que tickers com features incomuns nao sejam descartados.
                _any_feats = []
                for ccol in g.columns:
                    if ccol in {DATE_COL, TICKER_COL, OPEN_COL, HIGH_COL, LOW_COL, CLOSE_COL, "atr", "volume", "sma200"}:
                        continue
                    if ccol not in base_feat_cols:
                        continue
                    s = pd.to_numeric(g[ccol], errors="coerce")
                    if s.notna().mean() >= 0.50 and s.std(skipna=True) > 1e-12:
                        _any_feats.append(ccol)
                    if len(_any_feats) >= MAX_FEATURES:
                        break

                if len(_any_feats) >= 3:
                    feat_cols = _any_feats[:MAX_FEATURES]
                    _sel_corrs = [(c, 0.0) for c in feat_cols]
                    print(f"  [{tkr}] Default fallback failed -> using {len(feat_cols)} any-numeric features")
                else:
                    print(f"  [{tkr}] FILTERED few_feats: hybrid={len(feat_cols)} default={len(_default_feats)} any={len(_any_feats)}")
                    reasons["few_feats"] = reasons.get("few_feats", 0) + 1
                    continue

        directed_cols, long_votes, short_votes = build_direct_feature_signal(g, feat_cols)
        dates = pd.to_datetime(g[DATE_COL], errors="coerce").to_numpy()
        o = g[OPEN_COL].to_numpy(np.float64)
        h = g[HIGH_COL].to_numpy(np.float64)
        l = g[LOW_COL].to_numpy(np.float64)
        c = g[CLOSE_COL].to_numpy(np.float64)
        atr = g["atr"].to_numpy(np.float64)
        ma = g["sma200"].to_numpy(np.float64)

        valid_cols = np.isfinite(directed_cols).any(axis=1)
        valid_mask = np.isfinite(o) & np.isfinite(h) & np.isfinite(l) & np.isfinite(c) & np.isfinite(atr) & valid_cols
        if valid_mask.sum() < ML_MIN_TRAIN:
            reasons["few_valid"] = reasons.get("few_valid", 0) + 1
            continue

        # Extract volume data if available
        vol = g["volume"].to_numpy(np.float64) if "volume" in g.columns else np.full(len(c), np.nan)

        # Convert to float32 to save memory (half of float64)
        _seg = get_ticker_meta(str(tkr))
        ticker_payloads[str(tkr)] = {
            "open": o.astype(np.float32), "high": h.astype(np.float32),
            "low": l.astype(np.float32), "close": c.astype(np.float32),
            "atr": atr.astype(np.float32),
            "volume": vol.astype(np.float32), "ret_fwd": ret_fwd_temp.astype(np.float32),
            "score_matrix": directed_cols.astype(np.float32),
            "dates": dates, "ma": ma.astype(np.float32),
            "feat_cols": feat_cols, "valid_mask": valid_mask,
            "long_votes": long_votes.astype(np.float32),
            "short_votes": short_votes.astype(np.float32),
            "feat_corr": _sel_corrs,
            "segment_key": _seg["segment_key"],
            "asset_class": _seg["asset_class"],
        }
        if (ix_tkr % max(1, PRINT_EVERY)) == 0 or ix_tkr == len(tickers):
            dt = time.perf_counter() - prep_t0
            print(f"[PHASE1] prep {ix_tkr}/{len(tickers)} | payloads={len(ticker_payloads)} | elapsed={dt:.1f}s")

    prep_dt = time.perf_counter() - prep_t0
    print(f"[PHASE1] done payloads={len(ticker_payloads)} in {prep_dt:.1f}s")
    if reasons:
        print(f"[PHASE1] filtered: {reasons}")

    if not ticker_payloads:
        raise RuntimeError(
            "Nenhum ticker preparado para o GA. "
            "Verifique coverage do history_consolidated.parquet e MIN_ROWS_TICKER."
        )

    # --- Build PayloadStore (memmap) to eliminate per-window duplication ---
    store = PayloadStore.build_from_ticker_payloads(
        ticker_payloads, base_feat_cols, GA_MEMMAP_DIR
    )
    # Keep only Phase-3-exclusive fields in ticker_payloads to free memory
    phase3_fields = {"feat_cols", "long_votes", "short_votes", "feat_corr"}
    for tkr in list(ticker_payloads):
        ticker_payloads[tkr] = {k: v for k, v in ticker_payloads[tkr].items() if k in phase3_fields}
    del df
    gc.collect()
    print(f"[STORE] built memmap store at {store.store_path}, freed DataFrames")

    # FASE 2: GA global (two-stage) with memmap PayloadStore
    run_mode = str(RUN_MODE).strip().lower()
    global_params = None
    global_genome = None
    global_fit = float("nan")
    prev_genome_for_seed: Optional[List[float]] = None

    if os.path.exists(out_global_ckpt):
        try:
            ck = json.load(open(out_global_ckpt, "r", encoding="utf-8"))
            prev_genome = ck.get("genome", None)
            n_specs = len(GLOBAL_PARAM_SPECS)
            if prev_genome:
                prev_genome_original_len = len(prev_genome)
                if len(prev_genome) < n_specs:
                    for idx in range(len(prev_genome), n_specs):
                        name, lo, hi, step, is_int = GLOBAL_PARAM_SPECS[idx]
                        default_val = _LEGACY_GENE_DEFAULTS.get(name, (lo + hi) / 2.0)
                        default_val = round(default_val / step) * step
                        if is_int:
                            default_val = int(round(default_val))
                        prev_genome.append(default_val)
                    print(f"[GLOBAL_GA] padded checkpoint genome from {prev_genome_original_len} to {n_specs} genes")
                elif len(prev_genome) > n_specs:
                    prev_genome = prev_genome[:n_specs]
                if len(prev_genome) == n_specs:
                    prev_fit = float(ck.get("fitness", float("nan")))
                    prev_genome_for_seed = prev_genome
                    if run_mode == "load":
                        global_genome = prev_genome
                        global_params = decode_global_params(global_genome)
                        global_fit = prev_fit
                        print(f"[GLOBAL_GA] loaded from checkpoint (load mode) fit={global_fit:.4f}")
                    else:
                        print(f"[GLOBAL_GA] checkpoint found (fit={prev_fit:.4f}) — will warm-start GA")
        except Exception as e:
            print(f"[WARN] global checkpoint load failed: {e}")

    if global_params is None and run_mode == "load":
        print("[FATAL] load mode but no valid checkpoint found!")
        store.cleanup()
        raise SystemExit(1)

    if global_params is None:
        dmin = store.min_date
        dmax = store.max_date
        # ITEM 3 walk-forward TRUE: holdout_days reserva ultimos N dias para
        # pristine validation. Default 90 dias (3 meses) — GA nao ve esse range.
        # Desligar via GA_HOLDOUT_DAYS=0 para retornar ao comportamento antigo.
        _holdout_days = int(os.environ.get("GA_HOLDOUT_DAYS", "90"))
        windows = build_temporal_windows(
            dmin, dmax, train_years=3, test_months=6, step_months=6,
            holdout_days=_holdout_days,
        )
        if not windows:
            windows = [(dmin, dmax - pd.Timedelta(days=180), dmax - pd.Timedelta(days=179), dmax)]

        window_plans = build_window_plans(store, windows)
        mode_label = "FAST" if FAST_MODE else "FULL"
        print(f"[GLOBAL_GA] start ({mode_label} mode, windows={len(window_plans)}, tickers={len(store.tickers)})")

        # Auto-tune or manual config
        workers_override = int(GA_WORKERS_OVERRIDE) if GA_WORKERS_OVERRIDE is not None else None
        if GA_AUTO_TUNE:
            tuner = AutoTuner(store, window_plans, GA_TIME_BUDGET_HOURS, GA_RAM_RESERVE_GB, workers_override)
            tune_result = tuner.compute()
        else:
            tune_result = AutoTuner.manual_config(
                n_workers=GA_EVAL_WORKERS,
                stage1_pop=GA_STAGE1_POP_SIZE,
                stage1_ngen=GA_STAGE1_NGEN,
                stage1_windows=min(GA_MAX_WINDOWS, len(window_plans)),
                stage2_pop=GA_STAGE2_POP_SIZE if GA_TWO_STAGE else 0,
                stage2_ngen=GA_STAGE2_NGEN if GA_TWO_STAGE else 0,
                stage2_windows=min(GA_MAX_WINDOWS_STAGE2, len(window_plans)) if GA_TWO_STAGE else 0,
                time_budget_hours=GA_TIME_BUDGET_HOURS,
                ram_reserve_gb=GA_RAM_RESERVE_GB,
            )

        checkpoint_dir = os.path.join(OUTPUT_DIR, f"ga_checkpoints_H{FWD_H}")
        global_params, global_genome, global_fit = run_global_ga_two_stage(
            store_path=store.store_path,
            window_plans=window_plans,
            feature_cols=base_feat_cols,
            tune_result=tune_result,
            checkpoint_dir=checkpoint_dir,
            run_mode=run_mode,
            seed_genome=prev_genome_for_seed,
        )
        # Guardrail: only save checkpoint if fitness improved over previous
        prev_fit_for_guard = float("nan")
        if prev_genome_for_seed is not None and os.path.exists(out_global_ckpt):
            try:
                _prev_ck = json.load(open(out_global_ckpt, "r", encoding="utf-8"))
                prev_fit_for_guard = float(_prev_ck.get("fitness", float("nan")))
            except Exception:
                pass

        if np.isfinite(prev_fit_for_guard) and global_fit < prev_fit_for_guard:
            print(f"[GLOBAL_GA] GUARDRAIL: new fitness {global_fit:.4f} < previous {prev_fit_for_guard:.4f}")
            print(f"[GLOBAL_GA] Keeping previous checkpoint (no regression allowed)")
            # Reload previous genome for apply phase
            try:
                _prev_ck = json.load(open(out_global_ckpt, "r", encoding="utf-8"))
                global_genome = _prev_ck["genome"]
                global_params = decode_global_params(global_genome)
                global_fit = prev_fit_for_guard
            except Exception:
                pass
        else:
            try:
                with open(out_global_ckpt, "w", encoding="utf-8") as f:
                    json.dump({"fitness": float(global_fit), "genome": list(global_genome)}, f, ensure_ascii=False, indent=2)
                print(f"[GLOBAL_GA] checkpoint saved fit={global_fit:.4f}")
            except Exception as e:
                print(f"[WARN] global checkpoint save failed: {e}")
        print(f"[GLOBAL_GA] done fit={global_fit:.4f} mode={mode_label}")

    # FASE 3: apply rápido sem GA por ticker
    results_summary: List[Dict[str, Any]] = []
    results_apply: List[Dict[str, Any]] = []
    _overfit_meta = {
        "overfit_verdict": "UNKNOWN",
        "oos_wr_ci_lo": None,
        "oos_alpha_delta": None,
    }
    try:
        _of_path = os.path.join("analysis", "overfitting_stage_report.json")
        if os.path.exists(_of_path):
            with open(_of_path, "r", encoding="utf-8") as _f:
                _of = json.load(_f)
            _overfit_meta["overfit_verdict"] = str(_of.get("verdict", "UNKNOWN"))
            _boot = _of.get("bootstrap_result", {}) or {}
            _hold = _of.get("holdout_result", {}) or {}
            _delta = _hold.get("delta_holdout_vs_train", {}) or {}
            _overfit_meta["oos_wr_ci_lo"] = _boot.get("wr_wilson_lo", _boot.get("wr_ci_5"))
            _overfit_meta["oos_alpha_delta"] = _delta.get("alpha_ann_mean_operable", _delta.get("mean_alpha_ann"))
    except Exception:
        pass

    _recent_diag_map: Dict[str, Dict[str, Any]] = {}
    try:
        _recent_path = os.path.join("analysis", "holdout_operability_diagnostic_current.csv")
        if os.path.exists(_recent_path):
            _recent_df = pd.read_csv(_recent_path)
            for _row in _recent_df.to_dict(orient="records"):
                _ticker_key = str(_row.get("ticker", "") or "").strip()
                if not _ticker_key:
                    continue
                _recent_diag_map[_ticker_key] = {
                    "recent_operability_score": _row.get("holdout_recent_operability_score"),
                    "recent_operability_tier": _row.get("holdout_recent_operability_tier", "UNKNOWN"),
                    "recent_operability_blockers": _row.get("holdout_recent_operability_blockers", ""),
                }
    except Exception:
        _recent_diag_map = {}

    def _recent_diag_for_ticker(_ticker: str) -> Dict[str, Any]:
        return _recent_diag_map.get(str(_ticker), {})

    # Dynamic operational tiers based on CURRENT model snapshot
    # (swing-trade usability), not on stale offline JSON. Ported from codex branch.
    def _classify_universe_tier(_wr, _wr_tgt, _alpha_ann, _mdd_abs, _n_trades):
        """
        Dynamic operational tiers for the CURRENT model snapshot.

        These tiers are intentionally based on swing-trade usability rather than
        only on beating buy&hold, because the user prioritizes hit rate and
        operational safety.
        """
        return classify_operational_universe_tier(_wr, _wr_tgt, _alpha_ann, _mdd_abs, _n_trades)

    # Percentil de momento 12m (sem o ultimo mes) de cada acao entre as acoes,
    # nos dias de apply. Usado para rebaixar BUYs do terco inferior (momentum_filter.py).
    _mom_pct = momentum_filter.momentum_percentiles(
        momentum_filter.store_series(store, store.tickers, get_ticker_meta), last_n=APPLY_DAYS
    ) if momentum_filter.enabled() else {}
    print(f"[APPLY] filtro de momento 12m: {'ativo' if momentum_filter.enabled() else 'desligado'} "
          f"({len(_mom_pct)} dias com ranking)")

    n_tickers_phase3 = len(store.tickers)
    for ix_tkr, tkr in enumerate(store.tickers, 1):
        arrays = store.get_ticker_arrays(tkr)
        p3 = ticker_payloads.get(tkr, {})
        payload = {**arrays, **p3}
        # Cast memmap arrays to float64 for backtest/signal computation
        for _k in ("open", "high", "low", "close", "atr", "volume"):
            if _k in payload and payload[_k] is not None:
                payload[_k] = np.asarray(payload[_k], dtype=np.float64)
        if "score_matrix" in payload:
            payload["score_matrix"] = np.asarray(payload["score_matrix"], dtype=np.float64)
        # Convert int64 nanosecond dates back to datetime
        if "dates" in payload:
            _dates_raw = payload["dates"]
            payload["dates"] = pd.to_datetime(np.asarray(_dates_raw, dtype=np.int64), unit="ns")
        if "valid_mask" in payload:
            payload["valid_mask"] = np.asarray(payload["valid_mask"], dtype=bool)
        c = payload["close"]
        dates = payload["dates"]
        n = len(c)
        if n < 252:
            continue

        # Backtest full history with global params
        st = backtest_stats_global_intraday(
            payload["open"], payload["high"], payload["low"], payload["close"],
            payload["score_matrix"], payload["atr"], global_params, precomputed=payload
        )

        # Generate apply signals (vectorized pre-compute, loop only for signals)
        x = np.asarray(payload["score_matrix"], dtype=np.float64)
        feat_n = max(1, x.shape[1])
        # Weighted voting (magnitude-aware, consistent with backtest)
        votes_long, votes_short = compute_weighted_votes(x, global_params.z_threshold, feat_n)
        score_raw = votes_long - votes_short
        score_ev = ewm_mean_np(score_raw, int(global_params.signal_ema_span))
        
        quality = compute_quality_factor(st["sharpe"], st["total_return"], st["n_trades"] / max(n / 252, 0.1))
        score95 = np.nanpercentile(np.abs(score_ev), 95) if np.isfinite(np.nanmax(np.abs(score_ev))) else 1.0
        score95 = max(score95, ATR_EPS)
        lookback = max(63, SCORE_LOOKBACK)
        
        # Backtest consistency metrics for confidence
        bt_sharpe = st.get("sharpe", 0.0)
        bt_win_rate = st.get("win_rate", 0.0)
        bt_win_rate_target = st.get("win_rate_target", 0.0)  # NEW: only alvo hits
        bt_n_trades = st.get("n_trades", 0.0)
        n_years = max(n / 252.0, 0.1)
        trades_per_year = bt_n_trades / n_years

        # -- v6 STATISTICAL RIGOR: Wilson 95% CI para WR --
        # Planilha mais cuidadosa: so recomenda BUY se:
        #   (a) n_trades >= 20 (amostra minima para CI nao colapsar)
        #   (b) CI_lo > 0.55 (confianca que WR real > 55%)
        # Evita recomendar tickers com WR=100% em n=2 trades (CI 34-100%).
        def _wilson_ci(p: float, nn: int, z: float = 1.96) -> tuple:
            if nn <= 0:
                return (0.0, 1.0)
            denom = 1.0 + (z * z) / nn
            center = (p + (z * z) / (2.0 * nn)) / denom
            half = (z / denom) * math.sqrt(p * (1 - p) / nn + (z * z) / (4 * nn * nn))
            return (max(0.0, center - half), min(1.0, center + half))

        bt_ci_lo, bt_ci_hi = _wilson_ci(bt_win_rate, int(bt_n_trades))
        # Significancia estatistica: True se CI_lo > 55% E n >= 20
        _wr_stat_significant = (bt_ci_lo > 0.55) and (int(bt_n_trades) >= 20)
        # Confidence label textual
        if int(bt_n_trades) < 10:
            _stat_label = "insuf. n<10"
        elif not _wr_stat_significant:
            _stat_label = f"low CI [{bt_ci_lo*100:.0f}-{bt_ci_hi*100:.0f}%]"
        else:
            _stat_label = f"CI [{bt_ci_lo*100:.0f}-{bt_ci_hi*100:.0f}%]"

        # -- Win rate tier (v5): per-ticker quality classification --
        # Tiers based on win rate + minimum trades for statistical significance
        min_trades_for_tier = 20  # need at least 20 trades for reliable win rate
        if bt_n_trades < min_trades_for_tier:
            wr_tier = "insuficiente"  # not enough data
            wr_tier_num = 0
        elif bt_win_rate >= 0.70:
            wr_tier = "excelente"
            wr_tier_num = 4
        elif bt_win_rate >= 0.60:
            wr_tier = "bom"
            wr_tier_num = 3
        elif bt_win_rate >= 0.52:
            wr_tier = "aceitavel"
            wr_tier_num = 2
        elif bt_win_rate >= 0.45:
            wr_tier = "fraco"
            wr_tier_num = 1
        else:
            wr_tier = "ruim"
            wr_tier_num = 0

        # -- Distribution metrics (v5) --
        bt_dist_quality = st.get("dist_quality", 0.5)
        bt_big_wins = st.get("big_wins_pct", 0.0)
        bt_big_losses = st.get("big_losses_pct", 0.0)
        bt_pct_gt15 = st.get("pct_gt15", 0.0)
        bt_pct_10_15 = st.get("pct_10_15", 0.0)
        bt_pct_5_10 = st.get("pct_5_10", 0.0)
        bt_pct_2_5 = st.get("pct_2_5", 0.0)
        bt_pct_0_2 = st.get("pct_0_2", 0.0)
        bt_pct_n2_0 = st.get("pct_n2_0", 0.0)
        bt_pct_n5_n2 = st.get("pct_n5_n2", 0.0)
        bt_pct_n10_n5 = st.get("pct_n10_n5", 0.0)
        bt_pct_lt_n10 = st.get("pct_lt_n10", 0.0)

        ma_arr = payload.get("ma", np.full(n, np.nan))

        # Regime score for apply output (v4)
        ma200_apply = rolling_mean_np(c, 200, 50)
        vol_rank_apply = rolling_percentile_rank(payload["atr"] / np.maximum(c, ATR_EPS), 252)
        regime_arr = compute_regime_score(c, ma200_apply, vol_rank_apply)
        # MA50 for regime display
        ma50_apply = rolling_mean_np(c, 50, 10)

        # -- Pre-compute potential (upside) per day using vectorized forward returns --
        _potential_cache: Dict[int, float] = {}
        for fwd_h in [5, 10, 21]:
            # Vectorized forward return for this horizon
            if n > fwd_h:
                fwd_ret_h = np.empty(n, dtype=np.float64)
                fwd_ret_h[:-fwd_h] = (c[fwd_h:] / np.maximum(c[:-fwd_h], ATR_EPS)) - 1.0
                fwd_ret_h[-fwd_h:] = np.nan
                # Rolling stats over last 252 days of positive forward returns
                for i_pot in range(max(0, n - APPLY_DAYS), n):
                    window = fwd_ret_h[max(0, i_pot - 252):i_pot]
                    pos = window[np.isfinite(window) & (window > 0)]
                    if len(pos) >= 10:
                        pot = 0.6 * float(np.median(pos)) + 0.4 * float(np.percentile(pos, 75))
                        if i_pot not in _potential_cache or pot > _potential_cache[i_pot]:
                            _potential_cache[i_pot] = pot

        # Pre-compute ALL signals once (vectorized, backtest-consistent)
        signals_arr = vectorized_signals(payload, global_params)

        # For apply period: also compute relaxed signals (skip momentum/volume/score filters)
        # This avoids the problem where temporary filters block ALL signals in the apply window
        signals_relaxed = vectorized_signals(payload, global_params, apply_mode=True)

        for i in range(max(0, n - APPLY_DAYS), n):
            sig = str(signals_arr[i])
            # If strict signal is hold but relaxed signal is buy, use buy
            # (the strict filters are for backtest accuracy, but in apply we want actionable signals)
            if sig == "hold" and str(signals_relaxed[i]) == "buy":
                sig = "buy"

            recent_scores = score_ev[max(0, i - lookback + 1):i + 1]
            score_100 = score_0_100_from_ev(score_ev[i], recent_scores, quality)

            atr_val = max(payload["atr"][i], ATR_EPS)
            close_val = c[i]

            strength = float(np.clip(abs(score_ev[i]) / score95, 0.0, 1.0))
            discount = global_params.entry_discount_atr_frac * (1.0 - global_params.score_strength_scaling * strength)

            # ── ENTRADA: preco otimizado para ordem limite no dia seguinte ──
            # Estrategia: estimar a minima do proximo dia e comprar ligeiramente acima

            # Historico de intraday ranges: (low - close_anterior) / close_anterior
            _hist_lows = payload["low"][max(0, i-59):i+1]
            _hist_closes = c[max(0, i-60):i]
            if len(_hist_closes) >= 10 and len(_hist_lows) >= 10:
                _intraday_dips = (_hist_lows[-len(_hist_closes):] - _hist_closes) / np.maximum(_hist_closes, ATR_EPS)
                _finite_dips = _intraday_dips[np.isfinite(_intraday_dips)]
                if len(_finite_dips) >= 5:
                    # Percentil 30 das dips (conservador: 70% chance de ser preenchido)
                    _typical_dip = float(np.percentile(_finite_dips, 30))
                else:
                    _typical_dip = -0.005  # fallback -0.5%
            else:
                _typical_dip = -0.005

            # Entrada = close + dip tipica (negativo = abaixo do close)
            # Garantir: dip >= -3% (nao tentar pegar crash) e dip <= -0.5% (minimo desconto)
            _typical_dip = float(np.clip(_typical_dip, -0.03, -0.005))
            next_day_entry = close_val * (1.0 + _typical_dip)

            # Suporte 20d como piso absoluto
            recent_lows_20 = payload["low"][max(0, i-19):i+1]
            _finite_lows = recent_lows_20[np.isfinite(recent_lows_20)]
            recent_low = float(np.min(_finite_lows)) if len(_finite_lows) > 0 else close_val

            # Resistencia 20d para alvo
            recent_highs_20 = payload["high"][max(0, i-19):i+1]
            _finite_highs = recent_highs_20[np.isfinite(recent_highs_20)]
            recent_high = float(np.max(_finite_highs)) if len(_finite_highs) > 0 else close_val

            best_buy = round(max(next_day_entry, recent_low), 4)
            best_buy = min(best_buy, round(close_val * 0.995, 4))  # min 0.5% desconto
            entry_ref = best_buy

            # ── STOP: ATR-based com minimo % ──
            stop_atr_val = global_params.stop_atr_mult * atr_val
            stop_pct_from_atr = stop_atr_val / max(entry_ref, ATR_EPS)
            # Usar o MAIOR entre ATR-stop e minimo %
            effective_stop_pct = max(stop_pct_from_atr, MIN_STOP_PCT)
            stop_risk = entry_ref * effective_stop_pct
            stop_loss = round(entry_ref - stop_risk, 4)

            # ── ALVO: resistencia + potencial + custos reais ──
            statistical_potential = _potential_cache.get(i)
            min_target_pct = effective_stop_pct * MIN_RR_RATIO

            # Resistencia como alvo natural (preco ja atingido recentemente)
            resistance_pct = (recent_high - entry_ref) / max(entry_ref, ATR_EPS)

            # Para alvo ser viavel, deve cobrir custos + gerar lucro liquido
            # Custo total round-trip: ~0.55% + IR 15% sobre lucro
            # Para lucro liquido de X%, bruto precisa ser X/0.85 + 0.55%
            min_profitable_pct = COST_PER_TRADE_PCT / (1.0 - IR_SWING_PCT) + 0.005

            # Escolher alvo: resistencia se viavel, senao potencial estatistico
            if resistance_pct > max(min_target_pct, min_profitable_pct):
                potential = resistance_pct
            elif statistical_potential is not None and statistical_potential > max(min_target_pct, min_profitable_pct):
                potential = statistical_potential
            else:
                potential = max(min_target_pct, min_profitable_pct)

            # Cap: max 25%
            potential = min(potential, 0.25)

            # Alvo de venda: usar resistencia como referencia mas com margem
            # Vender ligeiramente ABAIXO da resistencia (mais realista)
            if resistance_pct > min_target_pct and potential >= resistance_pct * 0.9:
                # Alvo = 98% da resistencia (garantir execucao)
                take_profit = round(entry_ref + (recent_high - entry_ref) * 0.98, 4)
            else:
                take_profit = round(entry_ref * (1.0 + potential), 4)

            take_reward = take_profit - entry_ref

            # ── R:R calculation ──
            rr_ratio = take_reward / max(stop_risk, ATR_EPS)
            if rr_ratio < MIN_RR_RATIO:
                take_reward = stop_risk * MIN_RR_RATIO
                take_profit = round(entry_ref + take_reward, 4)
                rr_ratio = MIN_RR_RATIO

            # -- Previsao de queda maxima (drawdown esperado) --
            # Usa MDD historico do ticker + volatilidade atual
            hist_mdd = abs(st.get("mdd", 0.0))  # MDD do backtest inteiro
            vol_atual = atr_val / max(close_val, ATR_EPS)
            # Ajuste pela volatilidade atual vs media
            vol_med = float(np.nanmedian(payload["atr"] / np.maximum(c, ATR_EPS)))
            vol_factor = vol_atual / max(vol_med, ATR_EPS)
            queda_max_esperada = min(hist_mdd * float(np.clip(vol_factor, 0.5, 2.0)), 0.50)
            queda_max_preco = round(close_val * (1.0 - queda_max_esperada), 4)
            
            # Confidence (0-100): modelo de 7 fatores (v5)
            # q_backtest: sharpe e win_rate do backtest (heavier win_rate weight)
            q_bt = float(np.clip(_sigmoid((bt_sharpe - 0.1) / 0.3) * 0.3 + bt_win_rate * 0.7, 0.0, 1.0))
            # q_signal: forca direcional do sinal atual
            q_sig = strength
            # q_winrate: win rate tier — penaliza fortemente tickers com win rate ruim
            # Maps tier_num (0-4) to quality score (0.0-1.0)
            q_wr = float(np.clip(wr_tier_num / 4.0, 0.0, 1.0))
            # Extra penalty: win rate abaixo de 50% -> q_wr cai para 0
            if bt_win_rate < 0.50 and bt_n_trades >= min_trades_for_tier:
                q_wr = float(np.clip((bt_win_rate - 0.40) / 0.10, 0.0, q_wr))  # gradual from 40-50%
            # q_agreement: concordancia entre features (votes) — weighted
            vl = votes_long[i] if i < len(votes_long) else 0.0
            vs = votes_short[i] if i < len(votes_short) else 0.0
            q_agree = float(np.clip(max(vl, vs) * 2.0, 0.0, 1.0))
            # q_regime (v4): qualidade do regime de mercado
            regime_val = float(regime_arr[i]) if i < len(regime_arr) and np.isfinite(regime_arr[i]) else 0.5
            q_regime = float(np.clip(regime_val, 0.0, 1.0))
            # q_ml (v4): concordância do ensemble ML (buy_trust proxy)
            vote_consensus = float(np.clip(abs(vl - vs) * 3.0, 0.0, 1.0))
            q_ml = float(np.clip(0.5 * q_agree + 0.5 * vote_consensus, 0.0, 1.0))

            # q_viability (v6): R:R quality + liquidity + stop quality
            alvo_pct = take_reward / max(entry_ref, ATR_EPS)  # target as % of entry price
            vol_arr = payload.get("volume", np.full(n, np.nan))
            avg_vol_20 = float(np.nanmean(vol_arr[max(0, i-19):i+1])) if i < len(vol_arr) else 0.0
            vol_fin = avg_vol_20 * close_val  # volume financeiro medio 20d
            # R:R quality: capped at 3:1 (evita R:R artificialmente alto dominar)
            q_rr = float(np.clip((min(rr_ratio, 5.0) - 1.0) / 2.0, 0.0, 1.0))
            # Stop quality: penaliza stops < 3% (irrealistas p/ day-trade)
            stop_pct_display = stop_risk / max(entry_ref, ATR_EPS)
            q_stop = float(np.clip((stop_pct_display - 0.01) / 0.04, 0.0, 1.0))  # 0% at 1%, 100% at 5%+
            # Liquidity: 0% at R$100k, 100% at R$5M+
            q_liq = float(np.clip((vol_fin - 100_000) / 4_900_000, 0.0, 1.0))
            q_viability = 0.30 * q_rr + 0.35 * q_stop + 0.35 * q_liq
            # q_dist (v5): trade return distribution quality — big wins vs big losses
            q_dist = float(np.clip(bt_dist_quality, 0.0, 1.0))

            # -- Pre-compute Minervini stage (usado por confidence, rank e condicao) --
            _ma50_pre = ma50_apply[i] if i < len(ma50_apply) and np.isfinite(ma50_apply[i]) else np.nan
            _ma200_pre = ma200_apply[i] if i < len(ma200_apply) and np.isfinite(ma200_apply[i]) else np.nan
            _ma50_prev_pre = ma50_apply[i - 20] if i >= 20 and np.isfinite(ma50_apply[i - 20]) else np.nan
            _ma200_prev_pre = ma200_apply[i - 20] if i >= 20 and np.isfinite(ma200_apply[i - 20]) else np.nan
            _high_20_pre = float(np.nanmax(payload["high"][max(0, i - 19):i + 1])) if i >= 0 else close_val

            _stage_num_pre, _stage_label_pre, _timing_sub_pre, _stage_hint_pre = classify_minervini_stage(
                close=close_val,
                ma50=_ma50_pre,
                ma200=_ma200_pre,
                ma50_prev=_ma50_prev_pre,
                ma200_prev=_ma200_prev_pre,
                high_20=_high_20_pre,
            )

            # q_timing_pre derivado do stage + sub_timing (0.0 - 1.0)
            # Granularidade fina reflete qualidade real da oportunidade
            _timing_quality_map = {
                (2, "ideal"):        1.00,  # Stage 2 pegada ideal = melhor cenario
                (2, "momentum"):     0.90,  # Momentum estabelecido
                (2, "pullback"):     0.75,  # Correcao em tendencia
                (2, "cedo"):         0.70,  # Cruzamento recente, cautela
                (2, "atrasado"):     0.55,  # Preco esticado, risco
                (1, "consolidacao"): 0.45,  # Base lateral, aguardar
                (3, "evitar"):       0.25,  # Topo em formacao
                (4, "evitar"):       0.10,  # Queda confirmada
                (0, "-"):            0.40,  # Dados insuficientes
            }
            q_timing_pre = _timing_quality_map.get(
                (_stage_num_pre, _timing_sub_pre), 0.40
            )

            # Pivot pre-compute for confidence
            _prev_h_pre = float(payload["high"][i]) if i < len(payload["high"]) else close_val
            _prev_l_pre = float(payload["low"][i]) if i < len(payload["low"]) else close_val
            _pivot_pre = (_prev_h_pre + _prev_l_pre + close_val) / 3.0
            q_pivot_pre = 0.8 if close_val > _pivot_pre else 0.3

            # -- Quality penalty factors --
            penalty = 1.0
            if sig == "buy" and wr_tier_num <= 1 and bt_n_trades >= min_trades_for_tier:
                penalty *= 0.6
            if sig == "buy" and rr_ratio < 1.5:
                penalty *= 0.7
            # Stage-based penalty: GA buy em Stage 3/4 eh suspeito
            if sig == "buy" and _stage_num_pre == 3:
                penalty *= 0.55  # topo em formacao
            elif sig == "buy" and _stage_num_pre == 4:
                penalty *= 0.35  # queda confirmada
            elif sig == "buy" and _stage_num_pre == 2 and _timing_sub_pre == "atrasado":
                penalty *= 0.70  # preco esticado, aguardar pullback
            elif sig == "buy" and _stage_num_pre == 1:
                penalty *= 0.75  # base lateral, aguardar breakout

            # Confidence (0-100): 11 fatores including timing + pivot + wr_target
            # v3: reforca q_wr_target (0.06 -> 0.15) para recompensar alvo hits
            # e penaliza trades com WR_target < 35% (modelo nao sabe colocar alvo)
            # Normaliza pela meta realista de 60% (base mediana +15pp vs 45% antigo)
            q_wr_target = float(np.clip(bt_win_rate_target / 0.60, 0.0, 1.0))
            # Penalty multiplicativo: WR alto mas WR_target baixo -> trade e fake positive
            # (lucros vem de trailing stop, nao de alvo real). Aplicar so com trades suficientes.
            # Tambem penaliza fortemente WR < 60% para desincentivar esses tickers.
            wr_target_penalty = 1.0
            if bt_n_trades >= min_trades_for_tier:
                if bt_win_rate < 0.50:
                    wr_target_penalty = 0.40  # 60% haircut - WR muito ruim
                elif bt_win_rate < 0.60:
                    wr_target_penalty = 0.60  # 40% haircut - WR abaixo do minimo operacional
                elif bt_win_rate_target < 0.35:
                    wr_target_penalty = 0.75  # 25% haircut por WR_tgt baixo
                elif bt_win_rate_target < 0.45:
                    wr_target_penalty = 0.90  # 10% haircut
            raw_conf = (0.06 * q_bt + 0.05 * q_sig + 0.20 * q_wr + 0.15 * q_wr_target +
                 0.05 * q_dist +
                 0.04 * q_agree + 0.05 * q_regime + 0.04 * q_ml + 0.07 * q_viability +
                 0.14 * q_timing_pre +     # timing (Minervini stage - granular)
                 0.12 * q_pivot_pre)       # posicao vs pivot
            # weights sum = 0.97; the remaining 0.03 absorved into base_floor dynamic range
            # Apply penalty but ensure base floor of 25 for trades with reasonable WR
            base_floor = 25.0 if bt_win_rate > 0.55 else 15.0
            confidence = float(np.clip(
                base_floor + raw_conf * penalty * wr_target_penalty * 75.0,
                0.0, 100.0
            ))

            # -- Quality gates: demote unreliable buys to hold --
            # Nao removemos tickers da planilha - apenas mudamos signal para hold.
            _low_wr_reason = None  # preserva motivo para o texto de recomendacao
            if sig == "buy" and confidence < MIN_BUY_CONFIDENCE:
                sig = "hold"  # confidence too low
            if sig == "buy" and wr_tier == "insuficiente" and bt_n_trades < 10:
                sig = "hold"  # truly insufficient data (relaxed: allow if >=10 trades)
            # NOVO: gate de 60% WR - nao operar em tickers de baixa qualidade
            # Tickers ficam no xlsx mas como hold com marcador "[BAIXA QUAL]"
            if sig == "buy" and bt_n_trades >= min_trades_for_tier and bt_win_rate < 0.60:
                sig = "hold"
                _low_wr_reason = f"WR {bt_win_rate*100:.0f}% < 60% (nao operar)"

            # v6 STATISTICAL RIGOR GATE: demove BUY -> HOLD se metricas per-ticker
            # nao sao estatisticamente significantes (CI95% abaixo lower bound 55%
            # OU n_trades < 20). Evita recomendacao de tickers com amostra fraca
            # tipo WR=100% em n=2 (CI [34%, 100%] — nao confiavel).
            if sig == "buy" and not _wr_stat_significant:
                sig = "hold"
                if int(bt_n_trades) < 20:
                    _low_wr_reason = (
                        f"STATS n={int(bt_n_trades)} < 20 trades "
                        f"(amostra insuficiente; CI WR {bt_ci_lo*100:.0f}-{bt_ci_hi*100:.0f}%)"
                    )
                else:
                    _low_wr_reason = (
                        f"STATS CI95% {bt_ci_lo*100:.0f}-{bt_ci_hi*100:.0f}% "
                        f"(lower bound < 55% - low confidence)"
                    )

            # (gate de potencial minimo movido para APOS pivot override + coerce)

            # Universe quality tag based on CURRENT model metrics, not on a
            # stale offline subset file.
            _univ_tag = _classify_universe_tier(
                bt_win_rate,
                bt_win_rate_target,
                float(st.get("alpha_ann", 0.0)),
                abs(float(st["mdd"])),
                int(st["n_trades"]),
            )

            # ── UPSIDE SCORE: qualidade da oportunidade de subida (0-100) ──
            # Combina fatores que historicamente predizem subida:
            #   1. Proximity to support (quanto mais perto do suporte, melhor entrada)
            #   2. Momentum direction (score_ev positivo e crescente)
            #   3. Volatility-adjusted target (alvo % ajustado pela volatilidade)
            #   4. Trend alignment (preco acima de MA relevante)
            #   5. Upside potential vs downside risk (assimetria)

            # (1) Proximity to support: 0-1 (1 = perto da minima recente)
            recent_highs = payload["high"][max(0, i-19):i+1]
            _finite_highs = recent_highs[np.isfinite(recent_highs)]
            recent_high = float(np.max(_finite_highs)) if len(_finite_highs) > 0 else close_val
            _range_20d = recent_high - recent_low if recent_high > recent_low else ATR_EPS
            _pos_in_range = (close_val - recent_low) / _range_20d  # 0 = at low, 1 = at high
            s_support = float(np.clip(1.0 - _pos_in_range, 0.0, 1.0))  # higher = closer to support

            # (2) Momentum: score_ev direction and strength
            _prev_score = score_ev[max(0, i-5)] if i >= 5 else 0.0
            _score_accel = score_ev[i] - _prev_score if np.isfinite(_prev_score) else 0.0
            s_momentum = float(np.clip(score_ev[i] / max(score95, ATR_EPS) + _score_accel * 2.0, -1.0, 1.0))
            s_momentum = (s_momentum + 1.0) / 2.0  # normalize to 0-1

            # (3) Volatility-adjusted target: alvo_pct relative to recent vol
            _vol_20d = float(np.nanstd(np.diff(np.log(np.maximum(c[max(0,i-19):i+1], ATR_EPS))))) if i >= 2 else 0.02
            _vol_20d = max(_vol_20d, 0.005) * np.sqrt(5)  # annualize to ~5 day horizon
            _target_vs_vol = (take_reward / max(entry_ref, ATR_EPS)) / _vol_20d
            s_target = float(np.clip(_target_vs_vol / 3.0, 0.0, 1.0))  # 0% at 0x vol, 100% at 3x vol

            # (4) Trend alignment: price vs MA200 and MA50
            _ma200 = ma200_apply[i] if i < len(ma200_apply) and np.isfinite(ma200_apply[i]) else np.nan
            _ma50 = ma50_apply[i] if i < len(ma50_apply) and np.isfinite(ma50_apply[i]) else np.nan
            s_trend = 0.5  # neutral default
            if np.isfinite(_ma200):
                _above_200 = close_val > _ma200
                s_trend = 0.7 if _above_200 else 0.3
                if np.isfinite(_ma50):
                    _above_50 = close_val > _ma50
                    _ma_cross = _ma50 > _ma200  # golden cross
                    if _above_200 and _above_50 and _ma_cross:
                        s_trend = 1.0  # ideal: above both MAs + golden cross
                    elif _above_200 and _above_50:
                        s_trend = 0.85
                    elif not _above_200 and not _above_50:
                        s_trend = 0.15

            # (5) Asymmetry: upside vs downside (from historical potential and MDD)
            _hist_upside = potential  # expected positive return
            _hist_downside = queda_max_esperada  # expected max loss
            s_asymmetry = float(np.clip(_hist_upside / max(_hist_downside, 0.01), 0.0, 2.0)) / 2.0

            # Combined upside score (0-100)
            upside_score = float(np.clip(
                (0.20 * s_support + 0.25 * s_momentum + 0.20 * s_target +
                 0.20 * s_trend + 0.15 * s_asymmetry) * 100.0,
                0.0, 100.0
            ))

            # Stop % and alvo % for display (always relative to entrada/best_buy)
            stop_pct_val = round((best_buy - stop_loss) / max(best_buy, ATR_EPS) * 100.0, 2)
            alvo_pct_val = round((take_profit - best_buy) / max(best_buy, ATR_EPS) * 100.0, 2)
            rr_display = round(rr_ratio, 1)

            # -- Exit rules string --
            tighten_days = int(global_params.stop_tighten_after_bars)
            tighten_factor = global_params.stop_tighten_factor
            time_stop = int(global_params.time_stop_bars)
            min_hold = int(getattr(global_params, "min_hold_bars", 3))
            profit_take_min = int(getattr(global_params, "profit_take_min_bars", min_hold))
            hard_stop_pct = global_params.max_loss_per_trade_pct * 100
            exit_rules = (
                f"Stop: -{stop_pct_val:.1f}% ({global_params.stop_atr_mult:.1f}xATR, breakeven); "
                f"Take: +{alvo_pct_val:.1f}% (R:R {rr_display}:1); "
                f"MinHold: {min_hold}d; TakeMin: {profit_take_min}d; "
                f"Tight: {tighten_factor:.1f}xATR apos {tighten_days}d; "
                f"TimeStop: {time_stop}d; "
                f"HardStop: {hard_stop_pct:.0f}% gap"
            )

            # ── RANKING SCORE (v3): WR + WR_target co-dominant ──
            # Pesos: WR 20% + WR_target 15% = 35% combined (vs 25%+5% em v2)
            # Pesos restantes reduzidos proporcionalmente para somar 1.00
            # Correlacoes esperadas: rank vs WR +0.75, rank vs WR_target +0.55
            # Desconto explicito para WR < 60% (tickers de baixa qualidade
            # ficam no xlsx mas com rank muito baixo)
            _low_wr_rank_penalty = 0.0
            if bt_n_trades >= min_trades_for_tier:
                if bt_win_rate < 0.50:
                    _low_wr_rank_penalty = 20.0  # -20 pontos no rank
                elif bt_win_rate < 0.60:
                    _low_wr_rank_penalty = 10.0  # -10 pontos no rank

            # Boost rank para tickers com edge real
            # PREMIUM (alpha>+2pp): +15 pontos
            # HIGH_QUAL (alpha>=0): +8 pontos
            # REGULAR: 0
            _universe_boost = 0.0
            if _univ_tag == "PREMIUM":
                _universe_boost = 15.0
            elif _univ_tag == "HIGH_QUAL":
                _universe_boost = 8.0

            rank_score = round(
                0.13 * confidence +          # qualidade do backtest (ja inclui timing+pivot)
                0.13 * upside_score +         # momentum atual
                0.09 * q_timing_pre * 100 +   # timing (Minervini stage)
                0.09 * q_pivot_pre * 100 +    # posicao vs pivot
                0.08 * min(rr_ratio / 3.0, 1.0) * 100 +  # risco-retorno
                0.20 * bt_win_rate * 100 +    # win rate direto
                0.15 * bt_win_rate_target * 100 +  # % alvo hits (BOOSTED 5%->15%)
                0.07 * regime_val * 100 +     # regime de mercado
                0.06 * q_stop * 100           # qualidade do stop
                - _low_wr_rank_penalty        # penalidade WR < 60%
                + _universe_boost             # boost universe quality
            , 1)
            operable = _univ_tag in ("PREMIUM", "HIGH_QUAL")
            entry_score = float(np.clip(
                0.25 * confidence
                + 0.20 * upside_score
                + 0.15 * rank_score
                + 0.15 * q_timing_pre * 100.0
                + 0.10 * q_pivot_pre * 100.0
                + 0.10 * bt_win_rate * 100.0
                + 0.05 * bt_win_rate_target * 100.0,
                0.0,
                100.0,
            ))
            expected_hold_score = float(st.get("expected_hold_score", expected_hold_score_from_stat(st)) or 0.0)
            early_take_dependency = float(st.get("early_take_dependency", 0.0) or 0.0)
            alpha_ann_current = float(st.get("alpha_ann", 0.0) or 0.0)
            exit_score = 0.0

            # ── CLASSIFICACAO DE POTENCIAL (pre-override, sera recalculado abaixo) ──
            _net_pct = (take_reward / max(entry_ref, ATR_EPS) - COST_PER_TRADE_PCT) * (1.0 - IR_SWING_PCT)
            potencial = "-"  # placeholder; valor real sera atribuido apos o override

            # ── SAIDA: melhor preco de venda no dia seguinte ──
            # Estima a maxima do proximo dia usando historico de intraday highs
            _hist_highs = payload["high"][max(0, i-59):i+1]
            _hist_closes_h = c[max(0, i-60):i]
            if len(_hist_closes_h) >= 10 and len(_hist_highs) >= 10:
                _intraday_peaks = (_hist_highs[-len(_hist_closes_h):] - _hist_closes_h) / np.maximum(_hist_closes_h, ATR_EPS)
                _finite_peaks = _intraday_peaks[np.isfinite(_intraday_peaks)]
                if len(_finite_peaks) >= 5:
                    _typical_peak = float(np.percentile(_finite_peaks, 70))  # P70: 70% chance de atingir
                else:
                    _typical_peak = 0.005
            else:
                _typical_peak = 0.005
            _typical_peak = float(np.clip(_typical_peak, 0.003, 0.03))
            best_sell = round(close_val * (1.0 + _typical_peak), 4)
            # Saida nao pode ser acima do alvo (senao ignora o take profit)
            best_sell = min(best_sell, take_profit)

            # ── NIVEIS DE PIVOT (operacionais) ──
            # Pivot diario: baseado no OHLC do dia anterior
            _prev_h = float(payload["high"][i]) if i < len(payload["high"]) else close_val
            _prev_l = float(payload["low"][i]) if i < len(payload["low"]) else close_val
            _prev_c = close_val
            pivot = round((_prev_h + _prev_l + _prev_c) / 3.0, 4)
            r1 = round(2 * pivot - _prev_l, 4)
            s1 = round(2 * pivot - _prev_h, 4)
            r2 = round(pivot + (_prev_h - _prev_l), 4)

            # ── Reusa classificacao Minervini calculada ANTES da confidence ──
            # (_stage_num_pre, _stage_label_pre, _timing_sub_pre ja disponiveis)
            stage_num = _stage_num_pre
            stage_label = _stage_label_pre
            timing_sub = _timing_sub_pre
            _ma50_val = _ma50_pre
            _ma200_val = _ma200_pre

            # VCP contraction (volatilidade contraindo) - usado apenas para narrativa
            _vcp_score = 0.0
            if i >= 20:
                _rng_10 = float(np.max(payload["high"][max(0,i-9):i+1]) - np.min(payload["low"][max(0,i-9):i+1]))
                _rng_20 = float(np.max(payload["high"][max(0,i-19):i+1]) - np.min(payload["low"][max(0,i-19):i+1]))
                _vcp_score = 1.0 - min(_rng_10 / max(_rng_20, ATR_EPS), 1.0)

            # Label composta: "Stage 2 Alta - ideal"
            estagio = f"{stage_label} - {timing_sub}" if timing_sub != "-" else stage_label
            timing = timing_sub if timing_sub != "-" else "indefinido"

            _above_pivot = close_val > pivot
            _above_r1 = close_val > r1
            _above_s1 = close_val > s1
            _regime_str = "favoravel" if regime_val >= 0.6 else ("neutro" if regime_val >= 0.3 else "desfavoravel")
            exit_score = float(np.clip(
                (100.0 if stage_num == 4 else 70.0 if stage_num == 3 else 20.0)
                + (20.0 if close_val < pivot else 0.0)
                + (20.0 if not _above_s1 else 0.0)
                + (15.0 if close_val >= r1 or close_val >= take_profit else 0.0)
                + (15.0 if sig == "sell" else 0.0)
                + (10.0 if queda_max_esperada > potential else 0.0),
                0.0,
                100.0,
            ))

            # ── Entrada/Stop/Alvo em FUNCAO de Pivot/S1/R1 ──
            # Regra operacional classica:
            #   - Entrada: Pivot (retomada) ou S1 (pullback) dependendo da posicao
            #   - Stop:    S1 (quebra do suporte = tese invalida)
            #   - Alvo:    R1 (resistencia = primeiro alvo natural)
            # NAO forcamos minimo de stop ou alvo baseado em R:R - respeitamos
            # exatamente o que os levels indicam (decisao do usuario).
            if sig == "buy":
                # -- ENTRADA: pivot-based --
                if close_val > pivot:
                    # Preco acima do pivot: comprar em pullback ate pivot
                    _entry_pivot = round(pivot * 1.002, 4)
                    _entry_pivot = max(_entry_pivot, round(close_val * 0.97, 4))
                    best_buy = min(best_buy, _entry_pivot)
                    best_buy = max(best_buy, round(close_val * 0.97, 4))
                elif close_val > s1:
                    # Preco entre S1 e pivot: comprar perto de S1
                    best_buy = round(max(s1 * 1.002, close_val * 0.995), 4)
                else:
                    # Preco abaixo de S1: aguardar retomada
                    best_buy = round(close_val * 0.998, 4)

                # -- STOP: abaixo de S1 (quebra do suporte) --
                # Usa S1 diretamente; se S1 >= best_buy (raro), usa ATR
                if s1 > 0 and s1 < best_buy:
                    stop_loss = round(s1 * 0.995, 4)  # 0.5% abaixo de S1
                else:
                    # S1 invalido: fallback ATR
                    stop_loss = round(best_buy - (global_params.stop_atr_mult * atr_val), 4)
                # Garantir que stop_loss e' positivo e abaixo do entry
                if stop_loss <= 0 or stop_loss >= best_buy:
                    stop_loss = round(best_buy * 0.99, 4)  # ultimo fallback: 1% abaixo

                # -- ALVO: R1 como primeiro alvo natural --
                if r1 > best_buy:
                    take_profit = round(r1 * 0.998, 4)  # 0.2% abaixo de R1
                else:
                    # R1 invalido/abaixo do entry: mantem take_profit ATR-based anterior
                    pass

                # Recalcula R:R informativo (sem forcar ajuste)
                entry_ref = best_buy
                stop_risk = entry_ref - stop_loss
                take_reward = take_profit - entry_ref
                if stop_risk > 0:
                    rr_ratio = take_reward / stop_risk
                    rr_display = round(rr_ratio, 1)

            best_sell = round(min(take_profit * 0.99, close_val * 1.02), 4) if sig == "buy" else round(close_val, 4)

            # ═══════════════════════════════════════════════════════════════
            # SIGNAL + ACAO COERENTES: override GA com stage analysis
            # ═══════════════════════════════════════════════════════════════
            # score_strength: |score_ev| / score95 (0-1) no ultimo dia
            _score_now = float(score_ev[i - 1]) if i >= 1 and np.isfinite(score_ev[i - 1]) else 0.0
            _score_strength = float(np.clip(abs(_score_now) / max(score95, ATR_EPS), 0.0, 1.0))
            # Sinal direcional do score (usado na promocao)
            _score_signed = _score_now / max(score95, ATR_EPS)
            # Para promover hold->buy, score tem que ser positivo
            _score_strength_dir = _score_strength if _score_signed > 0 else -1.0

            final_sig, acao_final = compute_final_signal_and_acao(
                ga_sig=sig,
                stage_num=stage_num,
                sub_timing=timing_sub,
                regime_str=_regime_str,
                confidence=confidence,
                score_strength=_score_strength_dir,
            )
            # Preservar sinal bruto do GA (para debugging/auditoria)
            signal_ga = sig
            # Signal final (que vai para o usuario)
            sig = final_sig

            # Gate operacional Premium/HQ (APOS coerce + pivot override).
            _final_alvo_pct = (take_profit - best_buy) / max(best_buy, ATR_EPS)
            _final_net_pct = (_final_alvo_pct - COST_PER_TRADE_PCT) * (1.0 - IR_SWING_PCT)
            sig, _op_gate_reason = enforce_operational_buy_gate(
                sig,
                operable=operable,
                stage_num=stage_num,
                timing_sub=timing_sub,
                estagio=estagio,
                entry_score=entry_score,
                confidence=confidence,
                rank_score=rank_score,
                net_potential_pct=_final_net_pct,
                close_val=close_val,
                pivot=pivot,
                s1=s1,
                r1=r1,
                expected_hold_score=expected_hold_score,
                early_take_dependency=early_take_dependency,
                alpha_ann=alpha_ann_current,
            )
            if _op_gate_reason:
                _low_wr_reason = _op_gate_reason
            # Filtro de momento 12m: BUY no terco inferior vira HOLD (so acoes).
            _mom12_pct = momentum_filter.percentile_for(_mom_pct, tkr, dates[i])
            sig, _mom_reason = momentum_filter.demote_low_momentum_buy(sig, _mom12_pct)
            if _mom_reason:
                _low_wr_reason = _mom_reason
            final_sig = sig

            # ═══════════════════════════════════════════════════════════════
            # AJUSTE DE RANK/POTENCIAL baseado no signal final
            # ═══════════════════════════════════════════════════════════════
            # Rank deve refletir a decisao final, nao apenas o GA:
            #   - sell (Stage 4 ou 3+bear): rank <= 30 (topo do ranking = oportunidade)
            #   - hold cautela (Stage 3): rank <= 55
            #   - hold setup (Stage 2): rank <= 75 (ainda relevante para monitorar)
            #   - buy (Stage 2 ideal/momentum): rank = full (0-100)
            if final_sig == "sell":
                # Sells ficam no bottom do ranking (ordenados por urgencia inversa)
                rank_score = round(min(rank_score, 30.0), 1)
            elif final_sig == "hold":
                if stage_num == 3:
                    rank_score = round(min(rank_score, 55.0), 1)
                elif stage_num == 4:
                    rank_score = round(min(rank_score, 30.0), 1)
                elif stage_num == 2 and timing_sub == "atrasado":
                    rank_score = round(min(rank_score, 65.0), 1)
                elif stage_num == 1:
                    rank_score = round(min(rank_score, 70.0), 1)
                # Stage 2 ideal/momentum/cedo/pullback holds: mantem rank (sao bons watchlist)
            # Buys mantem rank original

            # ═══════════════════════════════════════════════════════════════
            # POTENCIAL NUMERICO: % esperado de alta ate o alvo
            # ═══════════════════════════════════════════════════════════════
            # Prioridade:
            #   1. BUY: % ate alvo (take_profit) a partir do preco de entrada
            #   2. HOLD Stage 2 ideal/momentum: % ate R1 (breakout target)
            #   3. HOLD Stage 2 pullback: % ate R1 apos segurar S1
            #   4. HOLD Stage 1 Base: % ate R1 (breakout target)
            #   5. HOLD Stage 3/4: negativo (potencial de queda)
            #   6. SELL: potencial = NaN ("-")
            _alvo_pct_num = (take_profit - best_buy) / max(best_buy, ATR_EPS) * 100.0 if best_buy > 0 else 0.0
            _stop_pct_num = abs(stop_loss - best_buy) / max(best_buy, ATR_EPS) * 100.0 if best_buy > 0 else 0.0
            _r1_pct = (r1 - close_val) / max(close_val, ATR_EPS) * 100.0 if close_val > 0 else 0.0

            if final_sig == "buy":
                # Potencial = % ate alvo (take_profit configurado pelo GA)
                potencial_pct = round(_alvo_pct_num, 1)
            elif final_sig == "hold":
                if stage_num == 2 and timing_sub in ("ideal", "momentum"):
                    # Esperado: breakout de R1 com alvo ~= take_profit
                    potencial_pct = round(_alvo_pct_num, 1)
                elif stage_num == 2 and timing_sub == "pullback":
                    # Entra no suporte S1, alvo ate take_profit
                    potencial_pct = round(_alvo_pct_num, 1)
                elif stage_num == 2 and timing_sub == "cedo":
                    # Convicção menor, alvo mais conservador (ate R1)
                    potencial_pct = round(max(_r1_pct, _alvo_pct_num * 0.7), 1)
                elif stage_num == 2 and timing_sub == "atrasado":
                    # Precisa de pullback primeiro, potencial reduzido
                    potencial_pct = round(_alvo_pct_num * 0.5, 1)
                elif stage_num == 1:
                    # Base lateral: breakout de R1
                    potencial_pct = round(_r1_pct if _r1_pct > 0 else _alvo_pct_num * 0.5, 1)
                elif stage_num == 3:
                    # Topo: potencial negativo (caminho e descer)
                    potencial_pct = round(-_stop_pct_num, 1)
                else:
                    potencial_pct = 0.0
            else:  # sell
                potencial_pct = None  # sera gravado como "-"

            # Legacy 'potencial' categorico (mantido para backward compat em scripts antigos)
            if final_sig == "sell":
                potencial = "-"
            elif final_sig == "buy":
                if _alvo_pct_num >= 10.0 and bt_win_rate >= 0.60:
                    potencial = "alto"
                elif _alvo_pct_num >= 5.0:
                    potencial = "medio"
                else:
                    potencial = "baixo"
            else:  # hold
                if stage_num == 2 and timing_sub in ("ideal", "momentum"):
                    potencial = "watchlist"
                elif stage_num == 2 and timing_sub in ("cedo", "pullback"):
                    potencial = "cautela"
                elif stage_num == 1:
                    potencial = "observar"
                else:
                    potencial = "-"

            # ═══════════════════════════════════════════════════════════════
            # RECOMENDACAO + CANCELAMENTO: texto unico com modo de execucao
            # ═══════════════════════════════════════════════════════════════
            # Modos de execucao para BUY:
            #   1. COMPRAR JA: close > entrada e close > pivot (gatilho ja disparou)
            #   2. ORDEM LIMITE: entrada < close (deixar ordem aguardando)
            #   3. AGUARDAR ROMPER PIVOT: close < pivot (precisa romper resistencia)
            #   4. AGUARDAR PULLBACK: close > entrada > pivot (preco esticado, esperar)
            #
            # CANCELAR: nivel abaixo do qual a tese fica invalidada (S1, MA200, ou stop)

            _wr_pct = round(bt_win_rate * 100, 0)
            _wr_tgt_pct = round(bt_win_rate_target * 100, 0)  # % alvo hits
            _stage_short = f"{stage_label.replace('Stage ', 'S')} {timing_sub}"
            # Close explicito em cada recomendacao (ported from codex):
            # user sabe imediatamente de qual preco estamos partindo.
            _close_info = f"Fechou @{close_val:.2f}"

            # Nivel de cancelamento da tese (mais conservador que o stop tactico)
            # - Stage 2 ideal/momentum: perder S1 do dia ou MA50 (o que for menor)
            # - Stage 2 pullback: perder MA200 (cancela pullback de tendencia)
            # - Stage 1: perder S1
            if stage_num == 2 and timing_sub == "pullback":
                _ma200_ok = np.isfinite(_ma200_val) and _ma200_val > 0
                _s1_ok = np.isfinite(s1) and s1 > 0
                if _ma200_ok and (_ma200_val <= s1 or not _s1_ok):
                    _cancel = float(_ma200_val)
                    _cancel_label = "MA200"
                else:
                    _cancel = float(s1)
                    _cancel_label = "S1"
            elif stage_num == 2:
                _cancel = float(min(s1, _ma50_val if np.isfinite(_ma50_val) else s1))
                _cancel_label = "MA50/S1"
            else:
                _cancel = float(s1)
                _cancel_label = "S1"

            if final_sig == "buy":
                # Determinar modo de execucao (ported from codex — mais casos)
                if timing_sub == "pullback":
                    if close_val < pivot:
                        _modo = f"RETOMADA APOS PULLBACK: esperar Pivot @{pivot:.2f}"
                        _detalhe = "contexto bom, mas sem entrada abaixo dele; so comprar apos fechamento acima do Pivot"
                    elif close_val > r1:
                        _modo = f"PULLBACK ESTICADO: preferir recuo @{best_buy:.2f}"
                        _detalhe = f"preco acima de R1 @{r1:.2f}"
                    elif best_buy < close_val * 0.998:
                        _modo = f"PULLBACK EM ALTA: ordem limite @{best_buy:.2f}"
                        _detalhe = f"recuo controlado acima do Pivot @{pivot:.2f}"
                    else:
                        _modo = f"PULLBACK EM ALTA: entrada @{best_buy:.2f}"
                        _detalhe = "gatilho ativo"
                elif close_val < pivot:
                    _modo = f"ABAIXO DO PIVOT: esperar confirmacao @{pivot:.2f}"
                    _detalhe = "setup montado, mas sem entrada agora; so comprar apos fechamento acima do Pivot"
                elif best_buy < close_val * 0.998:
                    _modo = f"ORDEM LIMITE @{best_buy:.2f}"
                    _detalhe = f"esperar recuo a partir do fechamento"
                else:
                    _modo = f"COMPRA ACIONADA @{best_buy:.2f}"
                    _detalhe = "gatilho ativo"

                recomendacao = (
                    f"{_close_info} * {_modo} * {_detalhe} * Contexto: {_stage_short} * "
                    f"+{_alvo_pct_num:.1f}% alvo @{take_profit:.2f} "
                    f"(WR {_wr_pct:.0f}% / alvo {_wr_tgt_pct:.0f}%) * "
                    f"Stop @{stop_loss:.2f} (-{_stop_pct_num:.1f}%) * "
                    f"Cancelar se < {_cancel_label} @{_cancel:.2f}"
                )

            elif final_sig == "sell":
                if stage_num == 4:
                    recomendacao = (
                        f"{_close_info} * VENDER * Stage 4 Queda * Abaixo MA200 (tendencia de baixa) * "
                        f"Sair posicao. Recomprar apos formar nova base acima MA200"
                    )
                elif stage_num == 3:
                    recomendacao = (
                        f"{_close_info} * VENDER * Stage 3 Topo + regime {_regime_str} * "
                        f"Distribuicao em bear * Stop apertado @{pivot:.2f}"
                    )
                else:
                    recomendacao = (
                        f"{_close_info} * VENDER * {stage_label} * regime {_regime_str} * "
                        f"Abaixo Pivot @{pivot:.2f}"
                    )

            else:  # hold
                if stage_num == 2 and timing_sub in ("ideal", "momentum"):
                    if _above_r1:
                        recomendacao = (
                            f"{_close_info} * AGUARDAR PULLBACK (esticado acima R1 @{r1:.2f}) * Contexto: {_stage_short} * "
                            f"Comprar @{pivot:.2f} ou @{s1:.2f} * "
                            f"Cancelar se < {_cancel_label} @{_cancel:.2f}"
                        )
                    elif _above_pivot:
                        # Nivel de cancelamento do breakout = Pivot (mais rigido)
                        _breakout_cancel = float(pivot) if np.isfinite(pivot) and pivot > 0 else float(_cancel)
                        _breakout_cancel_label = "Pivot" if np.isfinite(pivot) and pivot > 0 else _cancel_label
                        _cancel = _breakout_cancel
                        _cancel_label = _breakout_cancel_label
                        recomendacao = (
                            f"{_close_info} * AGUARDAR ROMPER R1 @{r1:.2f} * Contexto: {_stage_short} (entre Pivot e R1) * "
                            f"+{_alvo_pct_num:.1f}% alvo apos breakout * "
                            f"Cancelar se < {_breakout_cancel_label} @{_breakout_cancel:.2f}"
                        )
                    else:
                        recomendacao = (
                            f"{_close_info} * ABAIXO DO PIVOT: sem entrada agora * "
                            f"Contexto: {_stage_short}; so considerar compra se fechar acima do Pivot @{pivot:.2f} * "
                            f"Cancelar se < {_cancel_label} @{_cancel:.2f}"
                        )
                elif stage_num == 2 and timing_sub == "cedo":
                    recomendacao = (
                        f"{_close_info} * AGUARDAR CONFIRMACAO * Contexto: {_stage_short} (cruzamento MA50/MA200 recente) * "
                        f"Comprar apos 3+ fechamentos > R1 @{r1:.2f} * "
                        f"Cancelar se < {_cancel_label} @{_cancel:.2f} ou se MA50 voltar abaixo MA200"
                    )
                elif stage_num == 2 and timing_sub == "pullback":
                    recomendacao = (
                        f"{_close_info} * AGUARDAR PULLBACK ATE S1 @{s1:.2f} * Contexto: {_stage_short} (abaixo MA50 @{_ma50_val:.2f}) * "
                        f"Gatilho = segurar S1 e retomar MA50/Pivot * "
                        f"Cancelar se < {_cancel_label} @{_cancel:.2f}"
                    )
                elif stage_num == 2 and timing_sub == "atrasado":
                    recomendacao = (
                        f"{_close_info} * AGUARDAR PULLBACK * Contexto: {_stage_short} (esticado +{dist_ma_disp(close_val, _ma50_val)}% MA50) * "
                        f"Esperar correcao ate S1 @{s1:.2f} ou MA50 @{_ma50_val:.2f} * "
                        f"Cancelar se < {_cancel_label} @{_cancel:.2f}"
                    )
                elif stage_num == 3:
                    recomendacao = (
                        f"{_close_info} * NAO ABRIR * Stage 3 Topo (MA50 caindo, distribuicao) * "
                        f"Vender posicoes se perder Pivot @{pivot:.2f}"
                    )
                elif stage_num == 1:
                    recomendacao = (
                        f"{_close_info} * AGUARDAR BREAKOUT R1 @{r1:.2f} * Stage 1 Base lateral * "
                        f"Comprar se romper com volume * "
                        f"Evitar se perder S1 @{s1:.2f}"
                    )
                else:
                    recomendacao = (
                        f"{_close_info} * OBSERVAR * {stage_label} * regime {_regime_str} * "
                        f"R1 @{r1:.2f} S1 @{s1:.2f}"
                    )

            # Prefix quando BUY foi demovido para HOLD (ex: WR<60% ou potencial<5%)
            if _low_wr_reason:
                recomendacao = f"{_low_wr_reason}\n{recomendacao}"

            # Prefix universe tag para BUYs (ported from codex — sem brackets,
            # cabecalho em linha separada). Tiers agora sao dinamicos e
            # operacionais, baseados no modelo atual (_classify_universe_tier).
            if sig == "buy" and _univ_tag == "PREMIUM":
                recomendacao = f"PREMIUM\n{recomendacao}"
            elif sig == "buy" and _univ_tag == "HIGH_QUAL":
                recomendacao = f"ALTA QUALIDADE\n{recomendacao}"

            # Recommendation column is easier to scan with explicit newlines
            # in Excel instead of long inline separators.
            recomendacao = recomendacao.replace(" * ", "\n")


            # Formatar potencial_pct para exibicao
            _potencial_pct_str = f"{potencial_pct:+.1f}%" if potencial_pct is not None else "-"

            # Cancelar pode nao estar definido em final_sig=sell - usar pivot como fallback
            try:
                _cancel_val = round(_cancel, 4)
            except (NameError, TypeError):
                _cancel_val = round(pivot, 4) if final_sig != "sell" else None
            try:
                _hold_target_days = int(round(np.clip(float(st.get("median_hold_bars", 5.0) or 5.0), 3, 10)))
            except Exception:
                _hold_target_days = 5
            try:
                _oos_wr_ci_lo = _overfit_meta.get("oos_wr_ci_lo")
                _oos_wr_ci_lo = round(float(_oos_wr_ci_lo), 4) if _oos_wr_ci_lo is not None else None
            except Exception:
                _oos_wr_ci_lo = None
            try:
                _oos_alpha_delta = _overfit_meta.get("oos_alpha_delta")
                _oos_alpha_delta = round(float(_oos_alpha_delta), 4) if _oos_alpha_delta is not None else None
            except Exception:
                _oos_alpha_delta = None
            _recent_diag = _recent_diag_for_ticker(tkr)
            try:
                _recent_operability_score = _recent_diag.get("recent_operability_score")
                _recent_operability_score = (
                    round(float(_recent_operability_score), 1)
                    if _recent_operability_score not in (None, "")
                    else None
                )
            except Exception:
                _recent_operability_score = None
            _recent_operability_tier = str(_recent_diag.get("recent_operability_tier", "UNKNOWN") or "UNKNOWN")
            _recent_operability_blockers = str(_recent_diag.get("recent_operability_blockers", "") or "")

            results_apply.append({
                # === Identificacao (esquerda) ===
                "Date": pd.to_datetime(dates[i]).strftime("%Y-%m-%d"),
                "ticker": tkr,
                # === DECISAO UNIFICADA (coluna principal) ===
                "recomendacao": recomendacao,
                "potencial_pct": _potencial_pct_str,
                # === Filtros rapidos (signal + estagio) ===
                "signal": sig,
                "estagio": estagio,
                # === Preco e niveis operacionais ===
                "close": round(close_val, 4),
                "entrada": best_buy,
                "saida": best_sell,
                "stop": stop_loss,
                "alvo": take_profit,
                "cancelar": _cancel_val,
                "RR": rr_display,
                "pivot": pivot,
                "r1": r1,
                "s1": s1,
                # === Metadados de qualidade ===
                "rank": rank_score,
                "confidence": round(confidence, 1),
                "win_rate": round(bt_win_rate * 100, 2),
                "wr_alvo": round(bt_win_rate_target * 100, 2),  # v8: % alvo hits (2 decimais)
                # -- v6 STATISTICAL RIGOR: metricas de confianca per-ticker --
                "n_trades": int(bt_n_trades),                    # tamanho da amostra historica
                "wr_ci_lo": round(bt_ci_lo * 100, 1),            # lower bound Wilson 95%
                "wr_ci_hi": round(bt_ci_hi * 100, 1),            # upper bound Wilson 95%
                "stat_conf": _stat_label,                          # 'CI [X-Y%]' ou 'low CI [..]' ou 'insuf. n<10'
                "universe": _univ_tag,  # PREMIUM/HIGH_QUAL/REGULAR (dynamic from current metrics)
                "operable": bool(operable),
                "entry_score": round(entry_score, 1),
                "expected_hold_score": round(expected_hold_score, 1),
                "exit_score": round(exit_score, 1),
                "hold_target_days": _hold_target_days,
                "wr_after_3_bars": round(float(st.get("wr_after_3_bars", 0.0) or 0.0) * 100.0, 1),
                "target_wr_after_3_bars": round(float(st.get("target_wr_after_3_bars", 0.0) or 0.0) * 100.0, 1),
                "alpha_after_3_bars": round(float(st.get("alpha_after_3_bars", 0.0) or 0.0) * 100.0, 1),
                "early_take_dependency": round(early_take_dependency * 100.0, 1),
                "swing_survival_3d": round(float(st.get("swing_survival_3d", 0.0) or 0.0) * 100.0, 1),
                "early_exit_pct": round(float(st.get("pct_exit_early", 0.0) or 0.0) * 100.0, 1),
                "early_take_pct": round(float(st.get("pct_early_exit_take", 0.0) or 0.0) * 100.0, 1),
                "exit_take_pct": round(float(st.get("pct_exit_take", 0.0) or 0.0) * 100.0, 1),
                "exit_trailing_pct": round(float(st.get("pct_exit_trailing", 0.0) or 0.0) * 100.0, 1),
                "early_take_defer": round(float(st.get("early_take_defer_per_trade", 0.0) or 0.0), 2),
                "overfit_verdict": _overfit_meta.get("overfit_verdict", "UNKNOWN"),
                "oos_wr_ci_lo": _oos_wr_ci_lo,
                "oos_alpha_delta": _oos_alpha_delta,
                "recent_operability_score": _recent_operability_score,
                "recent_operability_tier": _recent_operability_tier,
                "recent_operability_blockers": _recent_operability_blockers,
                "queda_max": round(queda_max_esperada * 100, 1),
                "regime": _regime_str,
                # === Auditoria ===
                "signal_ga": signal_ga,      # sinal bruto do GA (pre-override)
                "momento_12m_pct": None if _mom12_pct is None else round(_mom12_pct * 100.0, 1),
            })

        _tkr_meta = get_ticker_meta(tkr)
        results_summary.append({
            "ticker": tkr,
            "segment_key": _tkr_meta["segment_key"],
            "asset_class": _tkr_meta["asset_class"],
            "test_return": st["total_return"],
            "test_mdd": st["mdd"],
            "test_sharpe": st["sharpe"],
            "test_trades": st["n_trades"],
            "test_win_rate": st["win_rate"],
            "test_win_rate_target": st.get("win_rate_target", 0.0),  # v8: alvo hits
            "test_avg_trade": st["avg_trade"],
            "buy_hold_return": buyhold_capped(c),
            "wr_tier": wr_tier,
            "dist_quality": round(bt_dist_quality * 100, 1),
            "big_wins": round(bt_big_wins * 100, 1),
            "big_losses": round(bt_big_losses * 100, 1),
        })

    df_sum = pd.DataFrame(results_summary)
    df_app = pd.DataFrame(results_apply)

    # Tier counts para exibir no header comment da coluna 'universe' (ported from codex)
    _universe_counts = (
        df_app["universe"].value_counts().to_dict()
        if (not df_app.empty and "universe" in df_app.columns)
        else {}
    )

    # Schema validation: ensure required columns exist before saving
    required_apply_cols = {
        "Date", "ticker", "recomendacao", "potencial_pct", "signal", "estagio",
        "confidence", "rank", "close", "entrada", "stop", "alvo", "RR",
        "operable", "entry_score", "expected_hold_score", "exit_score", "hold_target_days",
        "wr_after_3_bars", "target_wr_after_3_bars", "alpha_after_3_bars",
        "early_take_dependency", "swing_survival_3d",
        "early_exit_pct", "early_take_pct", "exit_take_pct",
        "exit_trailing_pct", "early_take_defer",
        "overfit_verdict", "oos_wr_ci_lo", "oos_alpha_delta",
        "recent_operability_score", "recent_operability_tier", "recent_operability_blockers",
    }
    required_summary_cols = {"ticker", "test_return", "test_mdd", "test_sharpe", "test_trades", "test_win_rate"}
    if not df_app.empty:
        missing_apply = sorted(required_apply_cols - set(df_app.columns))
        if missing_apply:
            raise RuntimeError(f"Apply output schema incomplete: missing {missing_apply}")
    if not df_sum.empty:
        missing_summary = sorted(required_summary_cols - set(df_sum.columns))
        if missing_summary:
            raise RuntimeError(f"Summary output schema incomplete: missing {missing_summary}")

    # Sort Apply: buy signals first, then by rank_score descending
    if not df_app.empty:
        # Keep only the most recent date per ticker
        df_app = df_app.sort_values("Date", ascending=False).drop_duplicates(subset=["ticker"], keep="first")

        # -- sell signals ja vem de compute_final_signal_and_acao() -----------
        # (Stage 4 = sell, Stage 3 + regime desfavoravel = sell).
        # Apenas contabilizar quantos holds viraram sell pelo override.
        _n_sells = int((df_app["signal"] == "sell").sum())
        _n_buys = int((df_app["signal"] == "buy").sum())
        _n_holds = int((df_app["signal"] == "hold").sum())
        print(f"[APPLY] signals: {_n_buys} buys, {_n_holds} holds, {_n_sells} sells (coerentes com stage)")

        df_app["_is_buy"] = (df_app["signal"] == "buy").astype(int)
        df_app["_is_sell"] = (df_app["signal"] == "sell").astype(int)
        df_app = df_app.sort_values(
            ["_is_buy", "_is_sell", "rank"],
            ascending=[False, True, False]
        ).drop(columns=["_is_buy", "_is_sell"]).reset_index(drop=True)

    if not df_sum.empty:
        df_sum = df_sum.sort_values("test_sharpe", ascending=False)

        # -- Objective validation summary ----------------------------------
        pct_ret_pos    = (df_sum["test_return"] > 0).mean() * 100
        pct_sharpe_pos = (df_sum["test_sharpe"] > 0).mean() * 100
        mean_ret       = df_sum["test_return"].mean()
        med_ret        = df_sum["test_return"].median()
        mean_bh        = df_sum["buy_hold_return"].mean()
        win_rate_mean  = df_sum["test_win_rate"].mean()
        win_rate_med   = df_sum["test_win_rate"].median()
        median_mdd     = df_sum["test_mdd"].median()
        mean_mdd       = df_sum["test_mdd"].mean()
        mean_trades    = df_sum["test_trades"].mean()
        mode_label     = "FAST" if FAST_MODE else "FULL"
        beats_bh_pct   = (df_sum["test_return"] > df_sum["buy_hold_return"]).mean() * 100

        sep = "=" * 60
        print("\n" + sep)
        print(f"=== OBJETIVOS ({mode_label} MODE) ===")
        print(sep)
        print(f"  win_rate_mean   : {win_rate_mean:.3f}  (median: {win_rate_med:.3f})  >> objetivo: ALTO")
        print(f"  median_mdd      : {median_mdd:.3f}  (mean: {mean_mdd:.3f})     >> objetivo: BAIXO")
        print(f"  beat buy&hold % : {beats_bh_pct:.1f}%  test_return({mean_ret:.4f}) vs buy_hold({mean_bh:.4f})")
        print(f"  mean trades/tkr : {mean_trades:.1f}")
        print(f"  % ret_pos       : {pct_ret_pos:.1f}%  | % sharpe_pos: {pct_sharpe_pos:.1f}%")
        print(f"  GA fitness      : {global_fit:.4f}")
        print(sep)
        obj_win_rate_ok = win_rate_mean >= 0.52
        obj_mdd_ok      = median_mdd >= -0.25
        obj_bh_ok       = mean_ret > mean_bh
        obj_trades_ok   = mean_trades >= 10
        results_str = lambda ok: "PASS" if ok else "FAIL"
        print(f"  win_rate_mean>=0.52  : {results_str(obj_win_rate_ok)} ({win_rate_mean:.3f})")
        print(f"  median_mdd>=-25%    : {results_str(obj_mdd_ok)} ({median_mdd:.3f})")
        print(f"  beats buy&hold      : {results_str(obj_bh_ok)} ({mean_ret:.4f} vs {mean_bh:.4f})")
        print(f"  trades>=10/ticker   : {results_str(obj_trades_ok)} ({mean_trades:.1f})")
        all_pass = obj_win_rate_ok and obj_mdd_ok and obj_bh_ok and obj_trades_ok
        print(f"  TODOS OBJETIVOS     : {'ALL PASS' if all_pass else 'FAIL -- re-avaliar'}")
        print(sep)

        # -- Per-segment metrics (equal-weight) ----------------------------
        if "segment_key" in df_sum.columns:
            print(f"\n{'-' * 60}")
            print(f"  METRICAS POR SEGMENTO (equal-weight)")
            print(f"{'-' * 60}")
            for seg, grp in df_sum.groupby("segment_key"):
                _wr = grp["test_win_rate"].median()
                _ret = grp["test_return"].median()
                _mdd = grp["test_mdd"].median()
                _n = len(grp)
                _tr = grp["test_trades"].median()
                print(f"  {seg:25s} | n={_n:3d} | WR={_wr:.1%} | Ret={_ret:+.1%} | MDD={_mdd:.1%} | Trades={_tr:.0f}")
            print(f"{'-' * 60}")

        # -- Feature importance per ticker ---------------------------------
        # Derived purely from data already in ticker_payloads (no logic change).
        # Metrics:
        #   relevance_score   – |Spearman r| with forward-return event (feature selection criterion)
        #   mean_abs_zscore  – mean |directed z-score| across all history (signal magnitude)
        #   pct_days_active  – % days where |z| > 0.35 (feature fires a vote)
        _feat_imp_rows: List[Dict] = []
        for _tkr in store.tickers:
            _pl = ticker_payloads.get(_tkr, {})
            _corrs: List[tuple] = _pl.get("feat_corr", [])   # (col, abs_r) sorted desc
            _arr = store.get_ticker_arrays(_tkr)
            _sm: np.ndarray = np.asarray(_arr.get("score_matrix", np.empty((0,0))), dtype=np.float64)
            for _rank0, (_feat, _abs_r) in enumerate(_corrs[:MAX_FEATURES]):
                _col_z = _sm[:, _rank0]
                _valid_z = _col_z[np.isfinite(_col_z)]
                _mean_abs_z = float(np.mean(np.abs(_valid_z))) if len(_valid_z) > 0 else float("nan")
                _pct_active = float(np.mean(np.abs(_valid_z) > 0.35)) * 100.0 if len(_valid_z) > 0 else float("nan")
                _feat_imp_rows.append({
                    "ticker":           _tkr,
                    "rank":             _rank0 + 1,
                    "feature":          _feat,
                    "relevance_score":   round(float(_abs_r), 4),
                    "mean_abs_zscore":  round(_mean_abs_z, 4),
                    "pct_days_active_%": round(_pct_active, 1),
                })
        df_feat_imp = pd.DataFrame(_feat_imp_rows) if _feat_imp_rows else pd.DataFrame()
        # -----------------------------------------------------------------

        # Save CSV first — never blocked by Excel having the xlsx open
        if not df_app.empty:
            df_app.to_csv(out_apply_csv, index=False)

        try:
            with pd.ExcelWriter(out_xlsx, engine="xlsxwriter") as writer:
                wb = writer.book

                # -- Apply sheet FIRST (most used) --------------------------
                if not df_app.empty:
                    df_app.to_excel(writer, sheet_name="Apply", index=False)

                # -- Summary sheet ------------------------------------------
                df_sum.to_excel(writer, sheet_name="Summary", index=False)
                ws_sum = writer.sheets["Summary"]
                hdr_fmt = wb.add_format({"bold": True, "bg_color": "#1F4E79", "font_color": "#FFFFFF", "border": 1})
                num2 = wb.add_format({"num_format": "0.00"})
                pct2 = wb.add_format({"num_format": "0.00%"})
                sum_widths = {
                    "ticker": 10,
                    "test_return": 13,
                    "test_mdd": 10,
                    "test_mdd_duration": 16,
                    "test_sharpe": 12,
                    "test_sortino": 12,
                    "test_profit_factor": 16,
                    "test_expectancy": 14,
                    "test_payoff_ratio": 16,
                    "test_cagr": 12,
                    "test_avg_hold_bars": 16,
                    "test_median_hold_bars": 18,
                    "test_trades": 12,
                    "test_win_rate": 13,
                    "test_win_rate_target": 16,
                    "test_avg_trade": 13,
                    "buy_hold_return": 15,
                    "buy_hold_cagr": 14,
                    "test_alpha_ann": 14,
                }
                for col_idx, col_name in enumerate(df_sum.columns):
                    ws_sum.write(0, col_idx, col_name, hdr_fmt)
                    ws_sum.set_column(col_idx, col_idx, sum_widths.get(col_name, 12))
                ws_sum.freeze_panes(1, 0)
                ws_sum.autofilter(0, 0, len(df_sum), len(df_sum.columns) - 1)

                # -- Apply sheet formatting ----------------------------------
                if not df_app.empty:
                    ws_app = writer.sheets["Apply"]

                    # Header comments explaining each column
                    col_comments = {
                        "Date": "Data do pregao",
                        "ticker": "Codigo do ativo",
                        "recomendacao": "Texto unificado com acao + stage + potencial + gatilho.\nSubstitui condicao/acao.",
                        "potencial_pct": "Potencial de alta esperado (%):\n- BUY: % ate alvo\n- HOLD Stage 2: % ate R1 ou alvo\n- HOLD Stage 1: % ate breakout R1\n- HOLD Stage 3: potencial negativo (caminho = descer)\n- SELL: -",
                        "signal": "buy = comprar | hold = aguardar | sell = sair",
                        "estagio": "Minervini Stage + sub-timing:\nStage 1 Base, Stage 2 Alta (ideal/momentum/cedo/pullback/atrasado),\nStage 3 Topo, Stage 4 Queda",
                        "confidence": "0-100: confianca no sinal (GA + stage + pivot + wr_alvo)",
                        "close": "Preco de fechamento",
                        "entrada": "Preco sugerido de compra (ordem limite)",
                        "stop": "Stop loss (baseado em ATR)",
                        "alvo": "Alvo de venda",
                        "RR": "Risco:Retorno. Minimo 1.0 para comprar",
                        "queda_max": "Previsao de queda maxima (%) baseada no MDD historico",
                        "win_rate": "Win rate do backtest (% trades positivos, incl. trailing stops)",
                        "wr_alvo": "% de trades que atingiram o alvo de take-profit (estrito)",
                        "n_trades": "Tamanho da amostra historica (num trades backtest).\nSe < 20: amostra insuficiente (BUY demovido para HOLD).",
                        "wr_ci_lo": "Wilson 95% CI lower bound para win_rate.\nSe < 55%: ticker nao e estatisticamente significativo (BUY demovido).",
                        "wr_ci_hi": "Wilson 95% CI upper bound para win_rate.\nBandwidth = wr_ci_hi - wr_ci_lo indica precisao do estimador.",
                        "stat_conf": "Label de confianca estatistica:\n- 'CI [X-Y%]': significante (ci_lo >= 55%, n >= 20)\n- 'low CI [X-Y%]': nao significante (ci_lo < 55%)\n- 'insuf. n<10': amostra muito pequena\nBUYs apenas para tickers significantes (gate v6).",
                        "universe": (
                            "Tier operacional do modelo atual:\n"
                            "PREMIUM = WR>=74%, WR alvo>=72%, alpha_ann>=-12pp, MDD<=13%, >=30 trades\n"
                            "HIGH_QUAL = WR>=67%, WR alvo>=65%, alpha_ann>=-20pp, MDD<=16%, >=20 trades\n"
                            "Apenas PREMIUM/HIGH_QUAL pode sair como BUY operacional\n"
                            "REGULAR = demais\n"
                            f"Hoje: PREMIUM={_universe_counts.get('PREMIUM', 0)} | "
                            f"HIGH_QUAL={_universe_counts.get('HIGH_QUAL', 0)} | "
                            f"REGULAR={_universe_counts.get('REGULAR', 0)}"
                        ),
                        "operable": "True quando universe e PREMIUM ou HIGH_QUAL. REGULAR vira HOLD/OBSERVAR.",
                        "entry_score": "0-100: qualidade de entrada combinando confidence, rank, timing, pivot e WR.",
                        "expected_hold_score": "0-100: probabilidade de o edge sobreviver a 3+ pregoes sem depender de take profit cedo.",
                        "exit_score": "0-100: risco de saida/reducao por alvo/R1, Stage 3/4, perda de pivot/S1/MA50, sell GA ou downside.",
                        "hold_target_days": "Holding operacional alvo em pregoes, limitado a 3-10 para swing trade.",
                        "wr_after_3_bars": "Win rate hipotetico se cada trade fosse marcado no terceiro pregao.",
                        "target_wr_after_3_bars": "Percentual de trades que ainda atingiriam alvo dentro da janela de 3 pregoes.",
                        "alpha_after_3_bars": "Alpha anualizado aproximado do edge marcado no terceiro pregao.",
                        "early_take_dependency": "% de takes antes de 3 pregoes que perderiam dinheiro se segurados ate o terceiro pregao.",
                        "swing_survival_3d": "% de trades historicos que chegam a 3+ pregoes.",
                        "overfit_verdict": "Ultimo verdict do relatorio OOS/overfit: CLEAN, MARGINAL, OVERFIT ou UNKNOWN.",
                        "oos_wr_ci_lo": "Lower bound Wilson/OOS do WR no universo operavel, quando disponivel.",
                        "oos_alpha_delta": "Delta de alpha OOS vs treino no universo operavel, quando disponivel.",
                        "recent_operability_score": "0-100: triagem OOS recente para priorizar candidatos; nao libera BUY nem promocao sozinha.",
                        "recent_operability_tier": "RECENT_READY, RECENT_WATCH ou RECENT_WEAK no holdout recente.",
                        "recent_operability_blockers": "Motivos que impedem o ticker de virar candidato recente forte.",
                        "regime": "Regime de mercado: favoravel/neutro/desfavoravel",
                        "signal_ga": "Sinal bruto do GA antes do override por stage (auditoria)",
                    }

                    # Write headers with comments
                    for col_idx, col_name in enumerate(df_app.columns):
                        ws_app.write(0, col_idx, col_name, hdr_fmt)
                        if col_name in col_comments:
                            ws_app.write_comment(0, col_idx, col_comments[col_name], {"width": 300, "height": 80})

                    # Column widths
                    apply_widths = {
                        "Date": 12, "ticker": 12,
                        "recomendacao": 54,          # narrower + wrap for multiline text (codex style)
                        "potencial_pct": 13,
                        "signal": 8, "estagio": 26,
                        "close": 10, "entrada": 10, "stop": 10, "alvo": 10,
                        "saida": 10, "RR": 6,
                        "pivot": 10, "r1": 10, "s1": 10,
                        "rank": 8, "confidence": 11, "win_rate": 10, "wr_alvo": 10,
                        "n_trades": 9, "wr_ci_lo": 10, "wr_ci_hi": 10, "stat_conf": 20,
                        "universe": 11, "operable": 9, "entry_score": 12, "expected_hold_score": 18,
                        "exit_score": 11, "hold_target_days": 16,
                        "wr_after_3_bars": 16, "target_wr_after_3_bars": 20,
                        "alpha_after_3_bars": 16, "early_take_dependency": 20,
                        "swing_survival_3d": 16, "overfit_verdict": 15,
                        "oos_wr_ci_lo": 12, "oos_alpha_delta": 14,
                        "recent_operability_score": 20, "recent_operability_tier": 18,
                        "recent_operability_blockers": 32,
                        "queda_max": 10, "regime": 13, "signal_ga": 10, "momento_12m_pct": 16,
                    }
                    for col_idx, col_name in enumerate(df_app.columns):
                        ws_app.set_column(col_idx, col_idx, apply_widths.get(col_name, 11))

                    # Row colors: buy = light green, hold = white (codex style)
                    # Formato extra para coluna 'recomendacao' com text_wrap + valign top.
                    buy_fmt  = wb.add_format({"bg_color": "#C6EFCE", "font_color": "#276221", "valign": "vcenter"})
                    hold_fmt = wb.add_format({"bg_color": "#FFFFFF", "valign": "vcenter"})
                    text_buy = wb.add_format({"bg_color": "#C6EFCE", "font_color": "#276221", "text_wrap": True, "valign": "top"})
                    text_hold = wb.add_format({"bg_color": "#FFFFFF", "text_wrap": True, "valign": "top"})
                    price_buy  = wb.add_format({"bg_color": "#C6EFCE", "font_color": "#276221", "num_format": "0.00", "valign": "vcenter"})
                    price_hold = wb.add_format({"num_format": "0.00", "valign": "vcenter"})
                    num1_buy   = wb.add_format({"bg_color": "#C6EFCE", "font_color": "#276221", "num_format": "0.0", "valign": "vcenter"})
                    num1_hold  = wb.add_format({"num_format": "0.0", "valign": "vcenter"})
                    int_buy    = wb.add_format({"bg_color": "#C6EFCE", "font_color": "#276221", "num_format": "0", "valign": "vcenter"})
                    int_hold   = wb.add_format({"num_format": "0", "valign": "vcenter"})

                    price_cols = {"close", "entrada", "stop", "alvo", "piso"}
                    # Note: venda_pct and trailing removed (always 100% and breakeven with current genome)
                    score_cols = {"confidence", "entry_score", "expected_hold_score", "exit_score", "recent_operability_score"}
                    int_cols = {"tight_dias", "time_stop", "hold_target_days"}

                    for row_idx, row in enumerate(df_app.itertuples(index=False), start=1):
                        is_buy = (row.signal == "buy")
                        # Row height adaptive baseado no comprimento do texto em 'recomendacao'
                        # (codex style): text_wrap + altura calculada ~19px por linha aproximada.
                        rec_text = str(getattr(row, "recomendacao", "") or "")
                        _segments = rec_text.splitlines() if rec_text else [""]
                        _approx_lines = sum(max(1, int(math.ceil(len(seg) / 42.0))) for seg in _segments)
                        _row_height = min(280, max(42, int(19 * (_approx_lines + 0.75))))
                        ws_app.set_row(row_idx, _row_height)
                        for col_idx, col_name in enumerate(df_app.columns):
                            val = getattr(row, col_name)
                            if col_name == "recomendacao":
                                fmt = text_buy if is_buy else text_hold
                            elif col_name in price_cols:
                                fmt = price_buy if is_buy else price_hold
                            elif col_name in score_cols:
                                fmt = num1_buy if is_buy else num1_hold
                            elif col_name in int_cols:
                                fmt = int_buy if is_buy else int_hold
                            else:
                                fmt = buy_fmt if is_buy else hold_fmt
                            ws_app.write(row_idx, col_idx, val, fmt)

                    ws_app.freeze_panes(1, 2)   # freeze Date + ticker
                    ws_app.autofilter(0, 0, len(df_app), len(df_app.columns) - 1)

                # -- Feature Importance sheet -------------------------------
                if not df_feat_imp.empty:
                    df_feat_imp.to_excel(writer, sheet_name="Feature_Importance", index=False)
                    ws_fi = writer.sheets["Feature_Importance"]
                    for col_idx, col_name in enumerate(df_feat_imp.columns):
                        ws_fi.write(0, col_idx, col_name, hdr_fmt)
                    ws_fi.set_column(0, 0, 12)   # ticker
                    ws_fi.set_column(1, 1, 6)    # rank
                    ws_fi.set_column(2, 2, 30)   # feature
                    ws_fi.set_column(3, 5, 16)   # metrics
                    ws_fi.freeze_panes(1, 0)
                    ws_fi.autofilter(0, 0, len(df_feat_imp), len(df_feat_imp.columns) - 1)

        except Exception as e:
            print(f"[WARN] xlsxwriter failed, trying openpyxl: {e}")
            try:
                with pd.ExcelWriter(out_xlsx, engine="openpyxl") as writer:
                    if not df_app.empty:
                        df_app.to_excel(writer, sheet_name="Apply", index=False)
                    df_sum.to_excel(writer, sheet_name="Summary", index=False)
                    if not df_feat_imp.empty:
                        df_feat_imp.to_excel(writer, sheet_name="Feature_Importance", index=False)
                    # Fallback formatting: recomendacao column width + row heights (codex style)
                    if not df_app.empty:
                        from openpyxl.styles import Alignment
                        ws_app = writer.sheets["Apply"]
                        ws_app.column_dimensions["C"].width = 54
                        for row_idx in range(2, len(df_app) + 2):
                            rec_text = str(ws_app[f"C{row_idx}"].value or "")
                            _segments = rec_text.splitlines() if rec_text else [""]
                            _approx_lines = sum(max(1, int(math.ceil(len(seg) / 42.0))) for seg in _segments)
                            _row_height = min(280, max(42, int(19 * (_approx_lines + 0.75))))
                            ws_app.row_dimensions[row_idx].height = _row_height
                            for col_idx in range(1, len(df_app.columns) + 1):
                                cell = ws_app.cell(row=row_idx, column=col_idx)
                                if col_idx == 3:
                                    cell.alignment = Alignment(wrap_text=True, vertical="top")
                                else:
                                    cell.alignment = Alignment(vertical="center")
            except Exception as e2:
                print(f"[WARN] xlsx save failed (file open in Excel?): {e2} -- CSV already saved.")

    print(f"Saved: {out_xlsx} | {out_apply_csv}")

    # Cleanup memmap store (unless GA_KEEP_STORE=1, which preserves it for
    # downstream tools like analysis/run_pristine_holdout.py).
    # Rationale: ga_run's cleanup uses shutil.rmtree with ignore_errors=True.
    # On Windows, large .dat files may be locked (mmap still mapped), so rmtree
    # deletes meta.json but leaves the .dat files — leading to a "half-deleted"
    # store. Setting GA_KEEP_STORE=1 skips the cleanup entirely so the store
    # remains usable for subsequent sweeps/analyses. Default 0 keeps legacy
    # behavior.
    if os.environ.get("GA_KEEP_STORE", "0") == "1":
        print(f"[STORE] GA_KEEP_STORE=1 -> preservando memmap em {store.store_dir}")
    else:
        store.cleanup()

    # -- Send to Telegram with metrics summary -----------------------------
    if os.path.exists(out_xlsx):
        # Build caption with key metrics and latest date
        try:
            _latest_date = df_app["Date"].max() if not df_app.empty else "N/A"
            _n_buy = int((df_app["signal"] == "buy").sum()) if not df_app.empty else 0
            _n_sell = int((df_app["signal"] == "sell").sum()) if not df_app.empty else 0
            _n_hold = int((df_app["signal"] == "hold").sum()) if not df_app.empty else 0
            _conf_med = float(pd.to_numeric(df_app["confidence"], errors="coerce").median()) if not df_app.empty else 0
            _wr_med = float(df_sum["test_win_rate"].median() * 100) if not df_sum.empty else 0
            _mdd_med = float(df_sum["test_mdd"].median() * 100) if not df_sum.empty else 0
            _tickers = len(df_sum) if not df_sum.empty else 0

            # -- Retorno anualizado + alpha vs buy&hold -----------------------
            # FILTRO: apenas tickers com WR > 65% (estrategia qualidade alta).
            # Isso reflete a performance REAL dos ativos que o sistema seleciona
            # como confiaveis, excluindo ruido de tickers que o GA ja nao operaria.
            # Periodo: 15 anos como estimativa mediana.
            _wr_filter = df_sum["test_win_rate"] > 0.65
            _df_filtered = df_sum[_wr_filter]
            _n_filtered = len(_df_filtered)
            _n_years_default = 15.0

            def _annualize_scalar(r, n):
                if not np.isfinite(r):
                    return 0.0
                ratio = max(1.0 + r, 0.001)
                return ratio ** (1.0 / n) - 1.0

            if _n_filtered > 0:
                _ret_col_f = _df_filtered["test_return"]
                _bh_col_f = _df_filtered["buy_hold_return"]
                _ret_ann_series = _annualize_returns_vec(_ret_col_f, _n_years_default)
                _bh_ann_series = _annualize_returns_vec(_bh_col_f, _n_years_default)
                _alpha_ann_series = _ret_ann_series - _bh_ann_series

                _ret_ann_med = float(_ret_ann_series.median() * 100)
                _bh_ann_med = float(_bh_ann_series.median() * 100)
                _alpha_ann_med = float(_alpha_ann_series.median() * 100)
                _pct_beat_bh = float((_ret_col_f > _bh_col_f).mean() * 100)
            else:
                _ret_ann_med = 0
                _bh_ann_med = 0
                _alpha_ann_med = 0
                _pct_beat_bh = 0

            # Top 5 buy signals by confidence
            _top_buys = ""
            if not df_app.empty:
                _buys = df_app[df_app["signal"] == "buy"].nlargest(5, "confidence")
                if len(_buys) > 0:
                    _top_buys = "\n\nTop BUY:\n" + "\n".join(
                        f"  {r.ticker} conf={r.confidence:.0f} R:R={r.RR:.1f} entrada={r.entrada:.2f}"
                        for r in _buys.itertuples()
                    )

            caption = (
                f"Trading Signals B3 - {_latest_date}\n"
                f"\n"
                f"Sinais: {_n_buy} BUY | {_n_hold} HOLD | {_n_sell} SELL\n"
                f"Tickers: {_tickers}\n"
                f"\n"
                f"WR: {_wr_med:.1f}% | MDD: {_mdd_med:.1f}%\n"
                f"(WR>65%, n={_n_filtered})\n"
                f"Ret a.a.: {_ret_ann_med:+.1f}% vs B&H {_bh_ann_med:+.1f}% (~{int(_n_years_default)}a)\n"
                f"Alpha a.a.: {_alpha_ann_med:+.1f}pp | Batem B&H: {_pct_beat_bh:.0f}%\n"
                f"Confidence: {_conf_med:.0f} | Fitness: {global_fit:.2f}"
                f"{_top_buys}"
            )
        except Exception:
            caption = f"Trading Signals B3 - fitness={global_fit:.2f}"

        # CRITICAL GUARD: respeita GA_DISABLE_TELEGRAM_SEND.
        # Evita que build_store/sweep_matrix/retrain enviem Telegram em paralelo
        # (so daily_pipeline.yml + send_telegram.py devem enviar — formato rico).
        _disable_env = str(os.environ.get("GA_DISABLE_TELEGRAM_SEND", "")).strip().lower()
        if _disable_env not in ("", "0", "false", "no", "off"):
            print(f"[TELEGRAM] SKIP — GA_DISABLE_TELEGRAM_SEND={_disable_env!r} "
                  f"(ga_run internal send desabilitado; use send_telegram.py).")
            _send_now = False
            _telegram_record = None
        else:
            # Dedup guard: evita enviar planilha identica (mesmo genome, mesma data,
            # mesmo fit) duas vezes. Override via GA_FORCE_TELEGRAM_SEND=1.
            _telegram_record = None
            try:
                from analysis.telegram_dedup import (
                    should_send_telegram as _dedup_check,
                    record_telegram_sent as _dedup_record,
                )
                _telegram_record = _dedup_record
                _should, _reason = _dedup_check(xlsx_path=out_xlsx)
                if not _should:
                    print(f"[TELEGRAM] SKIP (dedup): {_reason}")
                    _send_now = False
                else:
                    print(f"[TELEGRAM] dedup OK: {_reason}")
                    _send_now = True
            except Exception as _e:
                print(f"[TELEGRAM] WARN: dedup guard falhou: {_e} — enviando sem guard")
                _send_now = True

        if _send_now:
            print(f"[TELEGRAM] Sending {out_xlsx} ({os.path.getsize(out_xlsx)} bytes)...")
            ok = _send_telegram(out_xlsx, caption=caption)
            if ok and _telegram_record is not None:
                try:
                    _telegram_record(xlsx_path=out_xlsx)
                except Exception as _e:
                    print(f"[TELEGRAM] WARN: falha ao registrar no tracker: {_e}")
    else:
        print(f"[TELEGRAM] SKIP — file not found: {out_xlsx}")


if __name__ == "__main__":
    run()
