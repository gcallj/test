"""Fifth pre-registered batch (test 15): thirty-four new methods in Sweden,
judged together with test 14's sixty-eight.

Written and committed before the first run, like strategy_search.py (test
10) and strategy_search2.py to strategy_search4.py (tests 12 to 14). Every
rule is reported, pass or fail.

Why this batch. The user asked for more methods "to look for better results
in Sweden". Test 14 approved six low-risk rules there (lowcorr the
strongest: +5.7% a year, t 4.06 against a bar of 2.95) and nothing else.
Most of this batch tries to hold the low-risk idea better rather than find a
new one: portfolios built from the stocks' covariance, other ways to hold
the low-correlation third (fewer stocks, less trading, other weights,
timing, a liquidity screen), measures of risk not tried yet, composites,
better targets for learning from the past, and two fixed blends. Sweden
only; the B3 keeps test 14.

One family of 102. The new rules were chosen after test 14 was seen, so
they are judged together with its 68: the correction counts every rule
tried in Sweden in tests 14 and 15, and a rule is approved only if its t
beats what the best of 102 rules reaches by chance. Romano and Wolf take
into account how alike the rules are, so a near-copy of a rule raises the
bar little. Test 14's 68 are run exactly as there, so their numbers must
repeat.

New rules, one setting each (34). As in test 14, a "third" is a third of
the period's eligible stocks by percentile rank among those whose score is
defined; scores use closes (and volumes, dividends) up to the signal close;
stocks have equal weights unless a rule says otherwise; a rule that picks
nothing holds every eligible stock; lowcorr is test 14's bottom third by the
correlation of 252 daily log returns with the market series.
  Built from the stocks' covariance. Every eligible stock; daily log returns
  of the 252 sessions up to the signal close, on the market's calendar (a
  day without a close counts as 0); the covariance shrunk toward constant
  correlation (Ledoit and Wolf 2004); long only, fully invested; weights
  under 0.1% dropped and the rest scaled to 1.
    minvar          minimum variance, no stock above 10%
    minvar_1f       minimum variance with a one-factor covariance: the
                    market series' variance times beta beta' plus each
                    stock's residual variance (same 252 sessions, no
                    shrinkage), no stock above 10%
    maxdiv          maximum diversification (Choueifaty and Coignard): the
                    weights that maximize sum(w sigma) / sqrt(w' S w), found
                    as the minimum variance of the correlation matrix
                    divided by sigma; then any weight above 10% is cut to
                    10% and the excess shared among the other held stocks
                    in proportion, until none is above
    erc             equal risk contribution: each stock adds the same share
                    of the portfolio's variance
    hrp             hierarchical risk parity (Lopez de Prado 2016):
                    single-linkage tree on the Euclidean distance between
                    the columns of sqrt((1 - rho) / 2), weights by recursive
                    bisection of the tree's order with inverse-variance
                    halves
    invvol          weights proportional to 1 / volatility (252 sessions)
    lowcorr_mv      minimum variance within the low-correlation third, no
                    stock above 10%
    minvar_ma200    minvar while the market series is above its 200-session
                    average, else cash
    minvar_hold60   minvar chosen every third period (60 sessions) and held
                    meanwhile at the same weights; a stock that leaves the
                    data is dropped and the rest scaled up
  The low-correlation third, held in other ways
    lowcorr_top10   the 10 lowest correlations
    lowcorr_hold60  the third chosen every third period and held, as
                    lowbeta_hold60
    lowcorr_buffer  a stock enters when in the bottom third and stays while
                    in the bottom half
    lowcorr_ivw     weights proportional to 1 / volatility
    lowcorr_ma200   while the market series is above its 200-session
                    average, else cash
    lowcorr_voltarget  at voltarget's total weight (test 14), the rest cash
    lowcorr_above200   only its stocks above their own 200-session average,
                    at 1 / (size of the third) each; the rest in cash
    lowcorr_mom     the 12-1 top third within the low-correlation third
    lowcorr_liquid  the low-correlation third of the stocks outside the
                    least-traded third (traded value of 20 sessions)
    lowcorr_3d      bottom third by the correlation of 3-day log returns
                    over 756 sessions (Frazzini and Pedersen's, less
                    sensitive to prices that did not trade)
    lowcorr_vn      betting against correlation (Asness, Frazzini, Gormsen
                    and Pedersen 2020): within each volatility third, the
                    third with the lowest correlation
    lowvol_cn       betting against volatility, the same paper: within each
                    correlation third, the third with the lowest volatility
  New measures of risk, bottom third by
    lowbeta_dimson  Dimson's beta: the sum of the slopes of the stock's
                    daily log return on the market series' of the day
                    before, the same day and the day after, over 252
                    sessions, each over the market's variance (the last
                    pair uses the stock's return of the day before the
                    signal close)
    lowdcorr        correlation with the market series on the days it fell,
                    within 252 sessions
    lowsemivol      downside deviation, sqrt(mean(min(r, 0) ^ 2)) over 252
                    daily log returns
    lowes           the mean of the 13 worst daily log returns of 252 (the
                    5% expected shortfall), the third closest to zero
  Composites, top third by the mean of percentile ranks of
    def3            low beta, low volatility, low correlation
    def5            low beta, low Frazzini-Pedersen beta, low correlation,
                    low downside beta, low volatility
    lowcorr_div     low correlation and dividend yield
    lowcorr_mom_rank  low correlation and 12-1 momentum
  Learned from the past, fitted on periods over before the signal
    ml_ridge_resid  test 14's ml_ridge with two changes: the target is the
                    percentile rank of the period's residual return, ret -
                    beta x (the yardstick's return), since the measure is
                    Jensen's alpha; the features are ML_FEATURES plus
                    corr3d, beta_dimson, dcorr, semivol and es (36)
    ic_weight       top third by sum_f ICbar_f x (centred rank of f), with
                    ICbar_f the mean, over the 60 periods ending two before
                    (at least 36), of the correlation between the centred
                    ranks of feature f and of the residual return; the same
                    36 features; before that, every eligible stock
    best5_past      each period, an equal blend of the portfolios of the
                    five rules with the highest t of Jensen's alpha over the
                    60 periods ending two before (at least 36), among the
                    family's 97 rules that do not learn; before that, every
                    eligible stock
  Fixed blends of test 14's winners (chosen after test 14 was seen)
    blend_lowrisk   test 14's six approved: lowcorr, lowbeta_fp,
                    lowbeta_ma200, lowbeta_top10, lowbeta, lowbeta_hold60
    blend_lowcorr_rot  half lowcorr, half rot_mom_ma200 (test 14's strongest
                    and the one that missed the bar by 0.005 of t)
  A blend holds the average of its rules' weights and earns the average of
  their gross returns; costs are paid on the changes of the blended
  weights, at the average of its rules' cost per side (small's is double).

Measure, markets and periods: test 14's (Jensen's alpha above the Riksbank
rate against the equal-weight portfolio of every eligible stock, 20-session
periods, the median of the 20 grids, 0.55% round trip). Sweden 2003–2026;
sub-periods 2003–2010, 2011–2018 and 2019–2026.

Pass mark: test 14's, on one family of 102 rules (the 68 and the 34).
  Statistic: T = the full period's median t across the 20 grids.
  Bootstrap: Politis and Romano's stationary bootstrap of the aligned
  periods, mean block 6, 20,000 draws, seed 20261218 (test 14's draws, so
  the 68 rules' bootstrap statistics are unchanged and only the family
  grows); t* = (a* - a) / se*, its median across grids.
  1. Aprovado: Romano and Wolf's stepdown at 5% (family-wise, one side) over
     the 102, adjusted p at 0.05 or less; and alpha above zero in each
     sub-period.
  2. Promissor, not a pass: Benjamini and Hochberg at 10% over the 102, and
     alpha above zero in each sub-period.
  3. Não passou: anything else.

The dashboard, fixed now. The Swedish dashboard's method is the approved
rule with the highest T among the 102 (lowcorr if that is still the case).
Tracked (track.py): that rule, the other approved and the promising; a rule
new to the log starts at its next formation.

Reported, never a pass mark
  * Each rule against lowcorr, the dashboard's method today: the intercept
    of (r_rule - r_lowcorr) on (u - c) and its t, median of the grids. A
    rule with the higher T that does not beat lowcorr here is better by an
    amount noise explains.
  * Probability of backtest overfitting over the 102 (test 14's method).
  * Robustness: alpha with costs doubled; Romano and Wolf's adjusted p with
    mean blocks of 3 and 12.
  * Liquidity of what a rule holds: the mean, over the periods, of the
    weighted percentile rank of the holdings' traded value (20 sessions)
    among the eligible stocks; 0.5 is a typical stock, near 0 the least
    traded.
  * Thirteen neighbours, outside the family (rule 4 of the handoff:
    neighbouring windows and cuts are checks, not choices): lowcorr over
    126, 504 and 756 sessions; its bottom fifth and bottom half; the 20
    lowest; minvar over 504 sessions and with caps of 5% and 20%;
    rot_mom_ma200 with the index's 150- and 250-session averages, and with
    5 stocks (kept while among the 10 best) and 15 (kept while among 30).

Seen before. Test 14's 68 were run in Sweden and their numbers are known.
The 34 were chosen after that, knowing low risk passed: 25 of them hold
the low-risk idea in another way, and the two blends are built from test
14's winners. The correction counts every rule tried in tests 14 and 15;
it cannot count the choice of which rules to add. A new rule that passes
says it is about as strong as the low-risk family already approved, not
that it is a new discovery. Only the tracking (track.py) is out of sample.

What else a pass would and would not say: everything is in sample, on data
that tests 8 to 14 also used. The list is companies listed today
(survivorship bias). Flat costs favour rules that trade thin stocks; the
liquidity column shows which do. Daily covariances of thinly traded stocks
understate their risk (a price that did not move looks calm), which favours
the covariance rules; lowcorr_3d and lowbeta_dimson are the measures that
correct for it.

Data, counted for test 14 before any return was computed: 62 eligible
stocks in 2003 to 106 today, so every covariance has more sessions (252)
than stocks. The code was run end to end on a made-up market of 106 stocks
of random prices before this file was committed (timing and plumbing only):
about 6 minutes for the 20 grids, seconds for the 20,000 draws; no rule
passed there and the probability of overfitting came out near one half, as
it should on noise.
"""

from __future__ import annotations

import argparse
import json
import math
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view
from scipy.cluster.hierarchy import ClusterWarning, leaves_list, linkage

from analysis.prob_engine import rates
from analysis.prob_engine import stage_rule_test as R
from analysis.prob_engine import strategy_search as S
from analysis.prob_engine import strategy_search2 as S2
from analysis.prob_engine import strategy_search3 as S3
from analysis.prob_engine import strategy_search4 as S4

HOME = "Suécia"
MOM, SKIP = S4.MOM, S4.SKIP
HIST = S4.HIST
COV_WINDOW = 252
CAP = 0.10
MIN_WEIGHT = 0.001
TAIL_K = 13  # 5% of 252 sessions
BUFFER_IN, BUFFER_STAY = 1 / 3, 1 / 2
TOP_N = S4.TOP_N
HOLD_EVERY = S4.HOLD_EVERY
BEST_N = 5
BLENDS = {
    "blend_lowrisk": ("lowcorr", "lowbeta_fp", "lowbeta_ma200", "lowbeta_top10", "lowbeta", "lowbeta_hold60"),
    "blend_lowcorr_rot": ("lowcorr", "rot_mom_ma200"),
}
NEW = (
    "minvar", "minvar_1f", "maxdiv", "erc", "hrp", "invvol", "lowcorr_mv", "minvar_ma200", "minvar_hold60",
    "lowcorr_top10", "lowcorr_hold60", "lowcorr_buffer", "lowcorr_ivw", "lowcorr_ma200", "lowcorr_voltarget",
    "lowcorr_above200", "lowcorr_mom", "lowcorr_liquid", "lowcorr_3d", "lowcorr_vn", "lowvol_cn",
    "lowbeta_dimson", "lowdcorr", "lowsemivol", "lowes",
    "def3", "def5", "lowcorr_div", "lowcorr_mom_rank",
    "ml_ridge_resid", "ic_weight", "best5_past",
    "blend_lowrisk", "blend_lowcorr_rot",
)
RULES = S4.RULES + NEW
CHECKS = ("lowcorr126", "lowcorr504", "lowcorr756", "lowcorr_fifth", "lowcorr_half", "lowcorr_top20",
          "minvar504", "minvar_cap5", "minvar_cap20", "rot_mom_ma150", "rot_mom_ma250", "rot5_ma200", "rot15_ma200")
LEARNED = ("ml_ridge", "best_past", "ml_ridge_resid", "ic_weight", "best5_past")
BEST5_POOL = tuple(r for r in RULES if r not in LEARNED)
ML_FEATURES = S4.ML_FEATURES + ("corr3d", "beta_dimson", "dcorr", "semivol", "es")
RULE_COST = {"small": S4.SMALL_COST}
BASIS_NOW = "lowcorr"  # the dashboard's method after test 14
FAMILY = {
    **S4.FAMILY,
    **{r: "Carteira otimizada" for r in ("minvar", "minvar_1f", "maxdiv", "erc", "hrp", "invvol", "lowcorr_mv",
                                         "minvar_ma200", "minvar_hold60")},
    **{r: "Correlação baixa, outras formas" for r in ("lowcorr_top10", "lowcorr_hold60", "lowcorr_buffer",
                                                     "lowcorr_ivw", "lowcorr_ma200", "lowcorr_voltarget",
                                                     "lowcorr_above200", "lowcorr_mom", "lowcorr_liquid",
                                                     "lowcorr_3d", "lowcorr_vn", "lowvol_cn")},
    **{r: "Baixo risco" for r in ("lowbeta_dimson", "lowdcorr", "lowsemivol", "lowes")},
    **{r: "Combinação" for r in ("def3", "def5", "lowcorr_div", "lowcorr_mom_rank")},
    **{r: "Aprendido do passado" for r in ("ml_ridge_resid", "ic_weight", "best5_past")},
    **{r: "Mistura" for r in BLENDS},
    **{r: "Checagem" for r in CHECKS},
}
LABELS = {
    **S4.LABELS,
    "minvar": "Mínima variância", "minvar_1f": "Mínima variância (modelo de 1 fator)",
    "maxdiv": "Máxima diversificação", "erc": "Risco igual por ação", "hrp": "Paridade de risco hierárquica",
    "invvol": "Todas, peso pelo inverso do risco", "lowcorr_mv": "Correlação baixa, mínima variância",
    "minvar_ma200": "Mínima variância com média de 200 do índice",
    "minvar_hold60": "Mínima variância, troca a cada 60 pregões",
    "lowcorr_top10": "10 de menor correlação", "lowcorr_hold60": "Correlação baixa, troca a cada 60 pregões",
    "lowcorr_buffer": "Correlação baixa com folga para ficar",
    "lowcorr_ivw": "Correlação baixa, peso pelo inverso do risco",
    "lowcorr_ma200": "Correlação baixa com média de 200 do índice",
    "lowcorr_voltarget": "Correlação baixa, exposição pela volatilidade",
    "lowcorr_above200": "Correlação baixa, só acima da própria média de 200",
    "lowcorr_mom": "Correlação baixa + momento", "lowcorr_liquid": "Correlação baixa entre as mais negociadas",
    "lowcorr_3d": "Correlação baixa (3 anos, retornos de 3 dias)",
    "lowcorr_vn": "Correlação baixa em cada faixa de volatilidade",
    "lowvol_cn": "Volatilidade baixa em cada faixa de correlação",
    "lowbeta_dimson": "Beta baixo com atraso corrigido (Dimson)", "lowdcorr": "Correlação baixa nos dias de queda",
    "lowsemivol": "Quedas diárias mais suaves", "lowes": "Piores dias mais leves",
    "def3": "Três notas de baixo risco", "def5": "Cinco notas de baixo risco",
    "lowcorr_div": "Correlação baixa + dividendos", "lowcorr_mom_rank": "Nota de correlação baixa e momento",
    "ml_ridge_resid": "Modelo do passado, alvo sem o mercado", "ic_weight": "Sinais pesados pelo acerto passado",
    "best5_past": "Mistura dos 5 melhores dos últimos 5 anos",
    "blend_lowrisk": "Mistura dos 6 aprovados no teste 14",
    "blend_lowcorr_rot": "Metade correlação baixa, metade rotação",
    "lowcorr126": "Correlação baixa (6 meses)", "lowcorr504": "Correlação baixa (2 anos)",
    "lowcorr756": "Correlação baixa (3 anos)", "lowcorr_fifth": "Correlação baixa, quinto de baixo",
    "lowcorr_half": "Correlação baixa, metade de baixo", "lowcorr_top20": "20 de menor correlação",
    "minvar504": "Mínima variância (2 anos)", "minvar_cap5": "Mínima variância, até 5% por ação",
    "minvar_cap20": "Mínima variância, até 20% por ação", "rot_mom_ma150": "Rotação com média de 150 do índice",
    "rot_mom_ma250": "Rotação com média de 250 do índice", "rot5_ma200": "Rotação de 5 ações com média de 200",
    "rot15_ma200": "Rotação de 15 ações com média de 200",
}
DETAIL = {
    **S4.DETAIL,
    "minvar": "a combinação de ações que menos oscila, pela covariância de 1 ano, até 10% por ação",
    "minvar_1f": "a combinação que menos oscila, medindo o risco pelo beta e pela oscilação própria de cada ação, até 10% por ação",
    "maxdiv": "a combinação em que as ações mais se compensam (máxima diversificação), até 10% por ação",
    "erc": "todas as ações, cada uma contribuindo com o mesmo risco para a carteira",
    "hrp": "todas as ações, o risco dividido entre grupos de ações parecidas",
    "invvol": "todas as ações, mais peso para as que oscilam menos",
    "lowcorr_mv": "a combinação que menos oscila dentro do terço de menor correlação, até 10% por ação",
    "minvar_ma200": "a mínima variância, só com o índice acima da média de 200 dias; senão caixa",
    "minvar_hold60": "a mínima variância, refeita a cada 60 pregões",
    "lowcorr_top10": "as 10 ações que menos andam junto com o mercado",
    "lowcorr_hold60": "terço de menor correlação, escolhido a cada 60 pregões",
    "lowcorr_buffer": "entra quem está no terço de menor correlação; quem já está fica enquanto estiver na metade de baixo",
    "lowcorr_ivw": "terço de menor correlação, mais peso para as que oscilam menos",
    "lowcorr_ma200": "terço de menor correlação, só com o índice acima da média de 200 dias; senão caixa",
    "lowcorr_voltarget": "terço de menor correlação, com menos peso quando o índice oscila mais que o normal; o resto em caixa",
    "lowcorr_above200": "terço de menor correlação, só as ações acima da própria média de 200 dias; o resto em caixa",
    "lowcorr_mom": "terço de maior momento dentro do terço de menor correlação",
    "lowcorr_liquid": "terço de menor correlação entre os dois terços mais negociados",
    "lowcorr_3d": "terço de menor correlação medida em 3 anos, com retornos de 3 dias",
    "lowcorr_vn": "em cada faixa de volatilidade, o terço de menor correlação",
    "lowvol_cn": "em cada faixa de correlação, o terço de menor volatilidade",
    "lowbeta_dimson": "terço de menor beta, contando o atraso das ações pouco negociadas",
    "lowdcorr": "terço que menos acompanha o mercado nos dias de queda",
    "lowsemivol": "terço com as quedas diárias mais suaves (1 ano)",
    "lowes": "terço cujos 13 piores dias do último ano foram os mais leves",
    "def3": "terço com a melhor nota média de beta, volatilidade e correlação baixos",
    "def5": "terço com a melhor nota média de cinco medidas de baixo risco",
    "lowcorr_div": "terço com a melhor nota média de correlação baixa e dividendos",
    "lowcorr_mom_rank": "terço com a melhor nota média de correlação baixa e momento",
    "ml_ridge_resid": "terço com a melhor nota de um modelo que aprende, só com o passado, o ganho de cada ação além do mercado",
    "ic_weight": "terço com a melhor nota de 36 sinais, cada um pesado pelo acerto nos 5 anos anteriores",
    "best5_past": "a cada mês, a média das carteiras dos 5 métodos com o melhor resultado nos 5 anos anteriores",
    "blend_lowrisk": "a média das carteiras dos 6 métodos aprovados no teste 14",
    "blend_lowcorr_rot": "metade na correlação baixa, metade na rotação com média de 200 do índice",
    "lowcorr126": "terço de menor correlação medida em 6 meses",
    "lowcorr504": "terço de menor correlação medida em 2 anos",
    "lowcorr756": "terço de menor correlação medida em 3 anos",
    "lowcorr_fifth": "quinto de menor correlação",
    "lowcorr_half": "metade de menor correlação",
    "lowcorr_top20": "as 20 ações de menor correlação",
    "minvar504": "a mínima variância pela covariância de 2 anos",
    "minvar_cap5": "a mínima variância com até 5% por ação",
    "minvar_cap20": "a mínima variância com até 20% por ação",
    "rot_mom_ma150": "a rotação, só com o índice acima da média de 150 dias",
    "rot_mom_ma250": "a rotação, só com o índice acima da média de 250 dias",
    "rot5_ma200": "5 ações de maior momento, que ficam enquanto estiverem entre as 10; índice acima da média de 200",
    "rot15_ma200": "15 ações de maior momento, que ficam enquanto estiverem entre as 30; índice acima da média de 200",
}
SEEN = {
    **{r: "teste 14" for r in S4.RULES},
    **{r: "escolhido depois do teste 14" for r in NEW},
    **{r: "feito com os aprovados do teste 14" for r in BLENDS},
}


# ---------------------------------------------------------------- signals

def tail_mean(r: np.ndarray, window: int = MOM, k: int = TAIL_K) -> np.ndarray:
    """Mean of the k lowest values of each window of `window` values ending
    at each bar (NaN unless the window is complete)."""
    out = np.full(len(r), np.nan)
    if len(r) < window:
        return out
    w = sliding_window_view(np.asarray(r, dtype=float), window)
    ok = np.isfinite(w).all(axis=1)
    low = np.partition(np.where(np.isfinite(w), w, np.inf), k - 1, axis=1)[:, :k]
    with np.errstate(invalid="ignore"):
        out[window - 1:] = np.where(ok, low.mean(axis=1), np.nan)
    return out


def stock_signals(c: pd.Series, v: pd.Series, lidx: pd.Series, cash: pd.Series, divs: pd.DataFrame | None) -> pd.DataFrame:
    """Test 14's scores (strategy_search4.stock_signals) and this batch's,
    for one stock on each of its bars, from data up to that bar."""
    base = S4.stock_signals(c, v, lidx, cash, divs)
    c = c.astype(float)
    r = np.log(c).diff()
    lm = S3._on(lidx, c.index)
    m = lm.diff()
    mp = MOM - 12
    var_m = m.rolling(MOM, min_periods=mp).var()
    dimson = (r.rolling(MOM, min_periods=mp).cov(m.shift(1)) + r.rolling(MOM, min_periods=mp).cov(m)
              + r.shift(1).rolling(MOM, min_periods=mp).cov(m)) / var_m
    down = m < 0
    corr = lambda w: r.rolling(w, min_periods=w - w // 20).corr(m)
    extra = pd.DataFrame({
        "corr3d": np.log(c).diff(3).rolling(756, min_periods=600).corr(lm.diff(3)),
        "beta_dimson": dimson,
        "dcorr": r.where(down).rolling(MOM, min_periods=60).corr(m.where(down)),
        "semivol": np.sqrt((np.minimum(r, 0.0) ** 2).rolling(MOM, min_periods=mp).mean()),
        "es": tail_mean(r.to_numpy()),
        "corr126": corr(126), "corr504": corr(504), "corr756": corr(756),
    }, index=c.index)
    extra = extra.replace([np.inf, -np.inf], np.nan)
    return pd.concat([base, extra.reset_index(drop=True)], axis=1)


def signal_frame(assets: dict, index: pd.Series, cash: pd.Series, divs: dict) -> pd.DataFrame:
    lidx = np.log(index.astype(float))
    rows = []
    for t, a in assets.items():
        if a.cls != "equity" or t.startswith("^"):
            continue
        f = stock_signals(a.px["Close"], a.px["Volume"], lidx, cash, divs.get(t))
        f.insert(0, "ticker", t)
        rows.append(f)
    return pd.concat(rows, ignore_index=True)


def eligible(p: pd.DataFrame, sig: pd.DataFrame) -> pd.DataFrame:
    return S4.eligible(p, sig)


def market_flags(index: pd.Series, cash: pd.Series, dates: pd.Series, p: pd.DataFrame) -> dict[str, pd.Series]:
    """Test 14's flags and, for the checks, the series above its 150- and
    250-session averages."""
    out = S4.market_flags(index, cash, dates, p)
    d = dates.to_numpy()
    for w in (150, 250):
        with np.errstate(invalid="ignore"):
            out[f"ma{w}"] = pd.Series(index.reindex(d).to_numpy() > index.rolling(w).mean().reindex(d).to_numpy(),
                                      index=dates.index)
    return out


# ---------------------------------------------------------------- covariance and the optimizers

def daily_returns(assets: dict, calendar: pd.DatetimeIndex) -> pd.DataFrame:
    """Daily log returns of every stock on the market's calendar (the last
    close carried over a day without one; NaN before the first close)."""
    cols = {}
    for t, a in assets.items():
        if a.cls != "equity" or t.startswith("^"):
            continue
        c = a.px["Close"].astype(float)
        c = c.reindex(c.index.union(calendar)).ffill().reindex(calendar)
        cols[t] = np.log(c).diff()
    return pd.DataFrame(cols, index=calendar)


class Cov:
    """The windows of daily returns the optimizers need."""

    def __init__(self, rets: pd.DataFrame, mret: pd.Series):
        self.cal = rets.index
        self.R = rets.to_numpy()
        self.col = {t: j for j, t in enumerate(rets.columns)}
        self.m = mret.reindex(self.cal).to_numpy()

    def window(self, date, tickers, n: int = COV_WINDOW) -> tuple[np.ndarray, np.ndarray]:
        """(sessions x stocks, sessions) of the `n` sessions up to `date`,
        missing returns as 0."""
        i = self.cal.get_loc(pd.Timestamp(date))
        lo = max(0, i - n + 1)
        X = self.R[lo:i + 1][:, [self.col[t] for t in tickers]]
        return np.nan_to_num(X, nan=0.0), np.nan_to_num(self.m[lo:i + 1], nan=0.0)


def lw_cov(X: np.ndarray) -> np.ndarray:
    """Ledoit and Wolf's (2004) shrinkage of the sample covariance of the
    rows of X (sessions x stocks) toward constant correlation."""
    T, N = X.shape
    X = X - X.mean(axis=0)
    with np.errstate(all="ignore"):  # Accelerate's matmul raises spurious flags
        S_ = X.T @ X / T
        var = np.maximum(np.diag(S_).copy(), 1e-12)
        sd = np.sqrt(var)
        rbar = (float((S_ / np.outer(sd, sd)).sum()) - N) / (N * (N - 1)) if N > 1 else 0.0
        F = rbar * np.outer(sd, sd)
        np.fill_diagonal(F, var)
        Y = X ** 2
        phi = Y.T @ Y / T - S_ ** 2
        theta = (X ** 3).T @ X / T - var[:, None] * S_
        np.fill_diagonal(theta, 0.0)
        rho = float(np.trace(phi)) + rbar * float((np.outer(1.0 / sd, sd) * theta).sum())
        gamma = float(((F - S_) ** 2).sum())
    delta = 0.0 if gamma <= 0 else max(0.0, min(1.0, (float(phi.sum()) - rho) / gamma / T))
    out = delta * F + (1.0 - delta) * S_
    np.fill_diagonal(out, var)
    return out


def one_factor_cov(X: np.ndarray, m: np.ndarray) -> np.ndarray:
    """var(m) beta beta' + diag(residual variances), from the same sessions."""
    X = X - X.mean(axis=0)
    m = m - m.mean()
    vm = float(m @ m) / len(m)
    with np.errstate(all="ignore"):
        beta = (X.T @ m) / len(m) / vm if vm > 0 else np.zeros(X.shape[1])
        resid = np.maximum((X * X).mean(axis=0) - beta ** 2 * vm, 1e-12)
    return vm * np.outer(beta, beta) + np.diag(resid)


def project_capped_simplex(v: np.ndarray, cap: float) -> np.ndarray:
    """The point of {w: 0 <= w <= cap, sum w = 1} nearest to v."""
    v = np.asarray(v, dtype=float)
    cap = max(cap, 1.0 / len(v))
    bp = np.unique(np.concatenate([v, v - cap]))
    f = np.clip(v[None, :] - bp[:, None], 0.0, cap).sum(axis=1)  # decreasing in the breakpoint
    j = int(np.argmax(f <= 1.0))
    if f[j] == 1.0 or j == 0:
        tau = bp[j]
    else:
        tau = bp[j - 1] + (f[j - 1] - 1.0) * (bp[j] - bp[j - 1]) / (f[j - 1] - f[j])
    return np.clip(v - tau, 0.0, cap)


def min_var(S_: np.ndarray, cap: float = 1.0, tol: float = 1e-11, max_iter: int = 20_000) -> np.ndarray:
    """Long-only minimum variance with no weight above `cap`: accelerated
    projected gradient (FISTA with restarts) to the exact optimum."""
    n = len(S_)
    with np.errstate(all="ignore"):
        L = 2.0 * float(np.linalg.eigvalsh(S_)[-1])
    w = project_capped_simplex(np.full(n, 1.0 / n), cap)
    if L <= 0:
        return w
    y, t = w.copy(), 1.0
    for _ in range(max_iter):
        with np.errstate(all="ignore"):
            g = 2.0 * (S_ @ y)
        w_new = project_capped_simplex(y - g / L, cap)
        step = w_new - w
        if float(np.abs(step).max()) < tol:
            w = w_new
            break
        t_new = (1.0 + math.sqrt(1.0 + 4.0 * t * t)) / 2.0
        if float((y - w_new) @ step) > 0:  # restart when the momentum points uphill
            y, t = w_new.copy(), 1.0
        else:
            y, t = w_new + (t - 1.0) / t_new * step, t_new
        w = w_new
    return w


def cap_weights(w: np.ndarray, cap: float) -> np.ndarray:
    """Weights above `cap` cut to it, the excess shared among the other held
    stocks in proportion, repeated until none is above (equally among the
    stocks not held if every held one reaches the cap)."""
    w = np.asarray(w, dtype=float).copy()
    cap = max(cap, 1.0 / len(w))
    for _ in range(2 * len(w)):
        over = w > cap + 1e-12
        if not over.any():
            break
        excess = float((w[over] - cap).sum())
        w[over] = cap
        room = (w < cap - 1e-12) & (w > 0)
        if not room.any():
            room = w < cap - 1e-12
            w[room] += excess / room.sum()
        else:
            w[room] += excess * w[room] / w[room].sum()
    return w


def max_div(S_: np.ndarray, cap: float = 1.0) -> np.ndarray:
    """Maximum diversification: the minimum variance of the correlation
    matrix, divided by each stock's volatility and scaled to 1, then capped."""
    sd = np.sqrt(np.maximum(np.diag(S_), 1e-12))
    z = min_var(S_ / np.outer(sd, sd))
    w = z / sd
    return cap_weights(w / w.sum(), cap)


def erc(S_: np.ndarray, tol: float = 1e-12, max_iter: int = 100) -> np.ndarray:
    """Equal risk contribution: Newton's method on 0.5 y'Sy - sum(log y) / n
    (Spinu), whose minimum, scaled to 1, gives every stock the same share of
    the variance."""
    n = len(S_)
    b = 1.0 / n
    y = 1.0 / np.sqrt(np.maximum(np.diag(S_), 1e-12))
    with np.errstate(all="ignore"):
        y = y / math.sqrt(float(y @ S_ @ y))
        f = lambda z: 0.5 * float(z @ S_ @ z) - b * float(np.log(z).sum())
        for _ in range(max_iter):
            Sy = S_ @ y
            g = Sy - b / y
            if float(np.abs(g * y).max()) < tol:
                break
            d = np.linalg.solve(S_ + np.diag(b / y ** 2), g)
            step, f0, slope = 1.0, f(y), float(g @ d)
            while True:
                z = y - step * d
                if (z > 0).all() and f(z) <= f0 - 1e-4 * step * slope:
                    break
                step *= 0.5
                if step < 1e-12:
                    z = y
                    break
            y = z
    return y / y.sum()


def _ivp_var(S_: np.ndarray, idx: np.ndarray) -> float:
    s = S_[np.ix_(idx, idx)]
    ivp = 1.0 / np.diag(s)
    ivp /= ivp.sum()
    with np.errstate(all="ignore"):  # Accelerate's matmul raises spurious flags
        return float(ivp @ s @ ivp)


def hrp(S_: np.ndarray) -> np.ndarray:
    """Hierarchical risk parity, as Lopez de Prado (2016)."""
    n = len(S_)
    if n == 1:
        return np.ones(1)
    sd = np.sqrt(np.maximum(np.diag(S_), 1e-12))
    C = np.clip(S_ / np.outer(sd, sd), -1.0, 1.0)
    D = np.sqrt(np.clip((1.0 - C) / 2.0, 0.0, None))
    np.fill_diagonal(D, 0.0)
    with warnings.catch_warnings():  # D is meant as observations: the paper's distance between its columns
        warnings.simplefilter("ignore", ClusterWarning)
        order = leaves_list(linkage(D, method="single", metric="euclidean"))
    w = np.ones(n)
    stack = [order]
    while stack:
        c = stack.pop()
        if len(c) < 2:
            continue
        a, b = c[:len(c) // 2], c[len(c) // 2:]
        va, vb = _ivp_var(S_, a), _ivp_var(S_, b)
        alpha = 1.0 - va / (va + vb)
        w[a] *= alpha
        w[b] *= 1.0 - alpha
        stack += [a, b]
    return w / w.sum()


def _as_weights(names: np.ndarray, w: np.ndarray) -> dict[str, float]:
    """{ticker: weight}, weights under MIN_WEIGHT dropped and the rest scaled
    to 1."""
    keep = w >= MIN_WEIGHT
    if not keep.any():
        keep = w >= w.max()
    s = float(w[keep].sum())
    return {t: float(x) / s for t, x in zip(names[keep], w[keep])}


# ---------------------------------------------------------------- rules

def _equal(tick: np.ndarray, sel) -> dict[str, float]:
    sel = np.asarray(sel, dtype=int)
    return {t: 1.0 / len(sel) for t in tick[sel]} if len(sel) else {}


def rotation_pick(score: np.ndarray, tick: np.ndarray, rows: np.ndarray, held: set, n: int, keep_within: int) -> np.ndarray:
    """strategy_search3.rotation_pick with its sizes as arguments: keep held
    stocks ranked within `keep_within`, fill to `n` with the best of the rest."""
    m = score[rows]
    ok = np.isfinite(m)
    order = rows[ok][np.argsort(-m[ok], kind="stable")]
    keep = [i for i in order[:keep_within] if tick[i] in held]
    for i in order:
        if len(keep) >= n:
            break
        if i not in keep:
            keep.append(i)
    return np.array(sorted(keep), dtype=int)


def buffer_pick(pct: np.ndarray, tick: np.ndarray, rows: np.ndarray, held: set) -> np.ndarray:
    """lowcorr_buffer on one period: the bottom third by `pct` (the
    correlation's percentile rank), plus held stocks still in the bottom
    half; every row if that leaves none."""
    sel = [i for i in rows if pct[i] <= BUFFER_IN or (tick[i] in held and pct[i] <= BUFFER_STAY)]
    return np.array(sel if sel else list(rows), dtype=int)


def masks(p: pd.DataFrame) -> dict[str, np.ndarray]:
    """Stock masks of this batch's rules (and checks) that hold a set of
    stocks at equal weights."""
    out = {}
    by = p.groupby("period")
    pct = lambda col, asc=True: by[col].rank(pct=True, ascending=asc)
    bottom = lambda col, cut=1 / 3: (pct(col) <= cut).to_numpy()
    for r, col in (("lowcorr_3d", "corr3d"), ("lowbeta_dimson", "beta_dimson"), ("lowdcorr", "dcorr"),
                   ("lowsemivol", "semivol"), ("lowcorr126", "corr126"), ("lowcorr504", "corr504"),
                   ("lowcorr756", "corr756")):
        out[r] = bottom(col)
    out["lowes"] = (pct("es") > 2 / 3).to_numpy()
    out["lowcorr_fifth"] = bottom("corr", 1 / 5)
    out["lowcorr_half"] = bottom("corr", 1 / 2)
    out["lowcorr_top10"] = (by["corr"].rank(method="first") <= TOP_N).to_numpy()
    out["lowcorr_top20"] = (by["corr"].rank(method="first") <= 20).to_numpy()
    low_corr = pct("corr") <= 1 / 3
    rm = p[low_corr].groupby("period").mom.rank(pct=True).reindex(p.index)
    out["lowcorr_mom"] = (low_corr & (rm > 2 / 3)).to_numpy()
    liquid = pct("adv20") > 1 / 3
    rc = p[liquid].groupby("period")["corr"].rank(pct=True).reindex(p.index)
    out["lowcorr_liquid"] = (liquid & (rc <= 1 / 3)).to_numpy()
    third = lambda col: np.ceil(pct(col) * 3).clip(1, 3)
    out["lowcorr_vn"] = (p.assign(g=third("vol")).groupby(["period", "g"])["corr"].rank(pct=True) <= 1 / 3).to_numpy()
    out["lowvol_cn"] = (p.assign(g=third("corr")).groupby(["period", "g"]).vol.rank(pct=True) <= 1 / 3).to_numpy()
    avg = lambda parts: sum(parts) / len(parts)
    q = p.assign(k3=avg([pct("beta", False), pct("vol", False), pct("corr", False)]),
                 k5=avg([pct("beta", False), pct("beta_fp", False), pct("corr", False), pct("dbeta", False),
                         pct("vol", False)]),
                 kcd=avg([pct("corr", False), pct("divyield")]),
                 kcm=avg([pct("corr", False), pct("mom")]))
    byq = q.groupby("period")
    for r, k in (("def3", "k3"), ("def5", "k5"), ("lowcorr_div", "kcd"), ("lowcorr_mom_rank", "kcm")):
        out[r] = (byq[k].rank(pct=True) > 2 / 3).to_numpy()
    return out


def residual_rank(p: pd.DataFrame) -> np.ndarray:
    """Centred percentile rank, within the period, of ret - beta x (the
    period's mean return of the eligible stocks, the yardstick's)."""
    u = p.groupby("period").ret.transform("mean")
    res = p.ret - p.beta * u
    return (res.groupby(p.period).rank(pct=True) - 0.5).to_numpy()


def _features(p: pd.DataFrame, features=ML_FEATURES) -> np.ndarray:
    by = p.groupby("period")
    return np.column_stack([(by[f].rank(pct=True) - 0.5).fillna(0.0).to_numpy() for f in features])


def ridge_resid_scores(p: pd.DataFrame) -> np.ndarray:
    """ml_ridge_resid's prediction for each row: strategy_search4.ridge_scores
    with the residual target and 36 features."""
    F, y = _features(p), residual_rank(p)
    per = p.period.to_numpy()
    out = np.full(len(p), np.nan)
    beta, last_fit = None, None
    for k in np.sort(np.unique(per)):
        train = per <= k - 2
        n_per = len(np.unique(per[train]))
        if n_per >= S4.ML_MIN and (beta is None or n_per - last_fit >= S4.ML_REFIT):
            X, Y = F[train], y[train]
            with np.errstate(all="ignore"):
                beta = np.linalg.solve(X.T @ X + S4.ML_LAMBDA * len(X) * np.eye(X.shape[1]), X.T @ Y)
            last_fit = n_per
        if beta is not None:
            rows = per == k
            with np.errstate(all="ignore"):
                out[rows] = F[rows] @ beta
    return out


def period_ics(F: np.ndarray, y: np.ndarray, per: np.ndarray) -> dict[int, np.ndarray]:
    """{period: correlation of each feature column with y within it}."""
    out = {}
    for k in np.sort(np.unique(per)):
        rows = per == k
        Fc = F[rows] - F[rows].mean(axis=0)
        yc = y[rows] - y[rows].mean()
        with np.errstate(all="ignore"):
            den = np.sqrt((Fc ** 2).sum(axis=0) * float(yc @ yc))
            out[int(k)] = np.where(den > 0, (Fc.T @ yc) / np.where(den > 0, den, 1.0), 0.0)
    return out


def ic_scores(p: pd.DataFrame) -> np.ndarray:
    """ic_weight's score for each row (NaN before 36 periods are over)."""
    F, y = _features(p), residual_rank(p)
    per = p.period.to_numpy()
    ic = period_ics(F, y, per)
    out = np.full(len(p), np.nan)
    for k in np.sort(np.unique(per)):
        past = [j for j in ic if k - 1 - S4.BEST_WINDOW <= j <= k - 2]
        if len(past) < S4.BEST_MIN:
            continue
        rows = per == k
        with np.errstate(all="ignore"):
            out[rows] = F[rows] @ np.mean([ic[j] for j in past], axis=0)
    return out


def rule_set(p: pd.DataFrame, flags: dict, cov: Cov) -> dict:
    """{rule: (pick, cost per side)} for this batch's rules that are not
    blends or best5_past, and the checks; pick(k, rows, prev) gives the
    weights of period k (the rest in cash)."""
    mk4, mk = S4.masks(p), masks(p)
    tick = p.ticker.to_numpy()
    vol, above = p.vol.to_numpy(), p.above200.fillna(False).to_numpy(dtype=bool)
    mom = p.mom.to_numpy()
    pc = p.groupby("period")["corr"].rank(pct=True).to_numpy()
    date = p.groupby("period").date.first()
    lowc = mk4["lowcorr"]
    memo: dict = {}
    ridge = ridge_resid_scores(p) if p.ret.notna().any() else np.full(len(p), np.nan)
    ics = ic_scores(p) if p.ret.notna().any() else np.full(len(p), np.nan)

    def top_third(score):
        s = pd.Series(score).groupby(p.period.to_numpy()).rank(pct=True).to_numpy()
        return s > 2 / 3

    ridge_top, ic_top = top_third(ridge), top_third(ics)

    def solve(kind, k, rows, n=COV_WINDOW, cap=CAP):
        key = (kind, k, n, cap, rows.tobytes())
        if key not in memo:
            names = tick[rows]
            X, m = cov.window(date[k], names, n)
            if kind == "minvar_1f":
                w = min_var(one_factor_cov(X, m), cap)
            else:
                ck = ("lw", k, n, rows.tobytes())
                if ck not in memo:
                    memo[ck] = lw_cov(X)
                S_ = memo[ck]
                w = {"minvar": lambda: min_var(S_, cap), "maxdiv": lambda: max_div(S_, cap),
                     "erc": lambda: erc(S_), "hrp": lambda: hrp(S_)}[kind]()
            memo[key] = _as_weights(names, w)
        return memo[key]

    def optimized(kind, n=COV_WINDOW, cap=CAP, within=None):
        def pick(k, rows, prev):
            sel = rows if within is None else rows[within[rows]]
            return solve(kind, k, sel if len(sel) else rows, n, cap)
        return pick

    def masked(m):
        def pick(k, rows, prev):
            sel = rows[m[rows]]
            return _equal(tick, sel if len(sel) else rows)
        return pick

    def timed(base, flag):
        def pick(k, rows, prev):
            return base(k, rows, prev) if bool(flag.get(k, True)) else {}
        return pick

    def held_equal(base):  # as strategy_search4's 60-session holds
        def pick(k, rows, prev):
            if k % HOLD_EVERY == 0 or not prev:
                return base(k, rows, prev)
            here = set(tick[rows])
            keep = [t for t in prev if t in here]
            return {t: 1.0 / len(keep) for t in keep} if keep else base(k, rows, prev)
        return pick

    def held_weights(base):
        def pick(k, rows, prev):
            if k % HOLD_EVERY == 0 or not prev:
                return base(k, rows, prev)
            here = set(tick[rows])
            keep = {t: w for t, w in prev.items() if t in here}
            s = sum(keep.values())
            return {t: w / s for t, w in keep.items()} if s > 0 else base(k, rows, prev)
        return pick

    def scaled(base, weight):
        def pick(k, rows, prev):
            x = float(weight.get(k, 1.0))
            return {t: w * x for t, w in base(k, rows, prev).items()}
        return pick

    def buffer(k, rows, prev):
        return _equal(tick, buffer_pick(pc, tick, rows, set(prev)))

    def ivw(k, rows, prev):
        sel = rows[lowc[rows]]
        if not len(sel):
            return _equal(tick, rows)
        w = 1.0 / vol[sel]
        w = np.where(np.isfinite(w), w, 0.0)
        return dict(zip(tick[sel], w / w.sum())) if w.sum() > 0 else _equal(tick, sel)

    def invvol(k, rows, prev):
        w = 1.0 / vol[rows]
        w = np.where(np.isfinite(w), w, 0.0)
        return dict(zip(tick[rows], w / w.sum())) if w.sum() > 0 else _equal(tick, rows)

    def lc_trend(k, rows, prev):
        third = rows[lowc[rows]]
        if not len(third):
            return _equal(tick, rows)
        return {t: 1.0 / len(third) for t in tick[third[above[third]]]}

    def learned(top, score):
        def pick(k, rows, prev):
            if not np.isfinite(score[rows]).any():
                return _equal(tick, rows)
            sel = rows[top[rows]]
            return _equal(tick, sel if len(sel) else rows)
        return pick

    def rotation(n, keep_within, flag):
        def pick(k, rows, prev):
            return _equal(tick, rotation_pick(mom, tick, rows, set(prev), n, keep_within))
        return timed(pick, flag)

    cost = R.COST_ONE_WAY
    out = {r: (masked(m), cost) for r, m in mk.items()}
    out.update({
        "minvar": (optimized("minvar"), cost), "minvar_1f": (optimized("minvar_1f"), cost),
        "maxdiv": (optimized("maxdiv"), cost), "erc": (optimized("erc"), cost), "hrp": (optimized("hrp"), cost),
        "invvol": (invvol, cost), "lowcorr_mv": (optimized("minvar", within=lowc), cost),
        "minvar_ma200": (timed(optimized("minvar"), flags["ma200"]), cost),
        "minvar_hold60": (held_weights(optimized("minvar")), cost),
        "lowcorr_hold60": (held_equal(masked(lowc)), cost), "lowcorr_buffer": (buffer, cost),
        "lowcorr_ivw": (ivw, cost), "lowcorr_ma200": (timed(masked(lowc), flags["ma200"]), cost),
        "lowcorr_voltarget": (scaled(masked(lowc), flags["voltarget"]), cost),
        "lowcorr_above200": (lc_trend, cost),
        "ml_ridge_resid": (learned(ridge_top, ridge), cost), "ic_weight": (learned(ic_top, ics), cost),
        "minvar504": (optimized("minvar", n=504), cost), "minvar_cap5": (optimized("minvar", cap=0.05), cost),
        "minvar_cap20": (optimized("minvar", cap=0.20), cost),
        "rot_mom_ma150": (rotation(10, 20, flags["ma150"]), cost),
        "rot_mom_ma250": (rotation(10, 20, flags["ma250"]), cost),
        "rot5_ma200": (rotation(5, 10, flags["ma200"]), cost), "rot15_ma200": (rotation(15, 30, flags["ma200"]), cost),
    })
    missing = [r for r in NEW + CHECKS if r not in out and r not in BLENDS and r != "best5_past"]
    assert not missing, missing
    return out


def blend(ports: dict, held: dict, choose) -> tuple[pd.DataFrame, list, list]:
    """A blend of rules' portfolios: choose(i) gives the rules of the i-th
    period; the blend holds the average of their weights, earns the average
    of their gross returns and pays on the changes of the blended weights,
    at the average of their cost per side."""
    base = ports["universo"]
    prev: dict[str, float] = {}
    out, wts, chosen = [], [], []
    for i, k in enumerate(base.index):
        names = choose(i)
        w: dict[str, float] = {}
        for r in names:
            for t, x in held[r][i].items():
                w[t] = w.get(t, 0.0) + x / len(names)
        gross = float(np.mean([ports[r].gross.iat[i] for r in names]))
        rate = float(np.mean([RULE_COST.get(r, R.COST_ONE_WAY) for r in names]))
        turnover = sum(abs(w.get(s, 0.0) - prev.get(s, 0.0)) for s in set(w) | set(prev))
        out.append({"period": k, "date": base.date.iat[i], "gross": gross, "cash": float(base.cash.iat[i]),
                    "net": gross - turnover * rate, "turnover": turnover, "cost_paid": turnover * rate,
                    "on": sum(w.values()) > 0, "invested_w": sum(w.values()), "n": len(w)})
        wts.append(w)
        chosen.append(",".join(names))
        prev = w
    return pd.DataFrame(out).set_index("period"), wts, chosen


def best_n(ports: dict, cash: pd.Series, names=BEST5_POOL, n: int = BEST_N) -> list[list[str]]:
    """For each period, the n rules with the highest t of Jensen's alpha over
    the 60 periods ending two before (at least 36); else the yardstick."""
    base = ports["universo"]
    idx = base.index
    c = cash.reindex(idx).to_numpy()
    x = base.net.to_numpy() - c
    Y = np.column_stack([ports[r].net.reindex(idx).to_numpy() - c for r in names])
    out = []
    for i in range(len(idx)):
        lo, hi = max(0, i - 1 - S4.BEST_WINDOW), i - 1
        pick = ["universo"]
        if hi - lo >= S4.BEST_MIN:
            t = S4._window_t(x, Y, lo, hi)
            if np.isfinite(t).sum() >= n:
                order = np.argsort(-np.where(np.isfinite(t), t, -np.inf), kind="stable")[:n]
                pick = [names[j] for j in order]
        out.append(pick)
    return out


def run_all(p: pd.DataFrame, flags: dict, cash: pd.Series, cov: Cov) -> tuple[dict, dict, dict]:
    """Test 14's 68 (strategy_search4.run_all, unchanged), this batch's 34
    and the checks: per-period returns, weights, and what the two rules that
    follow others followed."""
    ports, held, chosen = S4.run_all(p, flags, cash)
    groups = sorted(p.groupby("period").indices.items())
    ret, tick = p.ret.to_numpy(), p.ticker.to_numpy()
    rmaps = {k: dict(zip(tick[rows], ret[rows])) for k, rows in groups}
    for r, (pick, cost) in rule_set(p, flags, cov).items():
        ports[r], held[r] = S4.run_rule(p, groups, pick, cash, cost, rmaps)
    for r, names in BLENDS.items():
        ports[r], held[r], _ = blend(ports, held, lambda i, names=names: names)
    picks = best_n(ports, cash)
    ports["best5_past"], held["best5_past"], chosen5 = blend(ports, held, lambda i: picks[i])
    return ports, held, {"best_past": chosen, "best5_past": chosen5}


# ---------------------------------------------------------------- the market

def study(assets: dict, index: pd.Series, cash_index: pd.Series, divs: dict, progress=print):
    """Per-grid metrics of every rule and check by period, yearly excess over
    the yardstick, growth curves, the full period's per-period excess returns
    for the bootstrap, what the following rules followed, and the liquidity
    of each rule's holdings."""
    sig = signal_frame(assets, index, cash_index, divs)
    cov = Cov(daily_returns(assets, index.index), np.log(index.astype(float)).diff())
    periods, start = S3.periods_of(HOME)
    full_label = S4.MARKETS[HOME]["full"][0]
    names = ("universo",) + RULES + CHECKS
    rows, years, curves, boot, follow, liq = [], [], [], [], [], []
    for off in range(R.HOLD):
        dates = R.rebalance_dates(index, start=start or R.START, offset=off)
        p = eligible(R.panel(assets, "equity", index, dates), sig)
        cash = pd.Series(rates.period_cash(cash_index, index.index, dates, R.HOLD), index=np.arange(len(dates)))
        flags = market_flags(index, cash_index, p.groupby("period").date.first(), p)
        ports, held, chosen = run_all(p, flags, cash, cov)
        for r, ch in chosen.items():
            follow += [{"market": HOME, "offset": off, "rule": r, "period": int(k), "follows": x}
                       for k, x in zip(ports["universo"].index, ch)]
        base, lc = ports["universo"], ports["lowcorr"]
        adv = p.assign(q=p.groupby("period").adv20.rank(pct=True))
        advmap = {k: dict(zip(g.ticker, g.q)) for k, g in adv.groupby("period")}
        for rule in names:
            d = ports[rule]
            for lab, s, e in periods:
                sel = S._between(d, s, e)
                u = base.net.reindex(sel.index).to_numpy()
                cc = sel.cash.to_numpy()
                a2, t2, _ = S.alpha_t((sel.net - sel.cost_paid).to_numpy() - cc, u - cc)
                ad, td, _ = S.alpha_t((sel.net - lc.net.reindex(sel.index)).to_numpy(), u - cc)
                rows.append({"market": HOME, "offset": off, "period": lab, "strategy": rule,
                             "n": float(sel.n[sel.on].median()) if sel.on.any() else 0.0,
                             "turnover": float(sel.turnover.mean()), "invested": float(sel.on.mean()),
                             "weight": float(sel.invested_w.mean()),
                             "alpha_2x": a2 * R.PERIODS_PER_YEAR, "alpha_2x_t": t2,
                             "alpha_vs_lowcorr": ad * R.PERIODS_PER_YEAR, "t_vs_lowcorr": td,
                             **S2.metrics(sel.net.to_numpy(), u, cc)})
            q = []
            for k, w in zip(d.index, held[rule]):
                tot = sum(w.values())
                if tot > 0:
                    q.append(sum(x * advmap[k].get(t, np.nan) for t, x in w.items()) / tot)
            liq.append({"strategy": rule, "offset": off, "liq": float(np.nanmean(q)) if q else np.nan})
            value = np.concatenate([[1.0], np.cumprod(1 + d.net.to_numpy())[:-1]])
            curves.append(pd.DataFrame({"market": HOME, "offset": off, "strategy": rule,
                                        "date": d.date.to_numpy(), "value": value}))
            ex = d.net - base.net.reindex(d.index)
            for y, v in ex.groupby(d.date.dt.year):
                years.append({"market": HOME, "offset": off, "strategy": rule, "year": int(y), "excess": float(v.sum())})
        c = base.cash.to_numpy()
        boot.append({"x": base.net.to_numpy() - c,
                     "y": np.vstack([ports[r].net.reindex(base.index).to_numpy() - c for r in RULES]),
                     "date": base.date.to_numpy()})
        assert full_label == periods[-1][0]
        progress(f"{HOME}: grade {off + 1}/{R.HOLD}")
    return (pd.DataFrame(rows), pd.DataFrame(years), pd.concat(curves, ignore_index=True), boot,
            pd.DataFrame(follow), pd.DataFrame(liq))


# ---------------------------------------------------------------- tables

def table(grid: pd.DataFrame, liq: pd.DataFrame) -> pd.DataFrame:
    """Medians across the 20 grids, with the range of alpha."""
    g = grid.groupby(["market", "period", "strategy"], sort=False)
    out = g.agg(alpha_med=("alpha", "median"), alpha_min=("alpha", "min"), alpha_max=("alpha", "max"),
                alpha_t_med=("alpha_t", "median"), alpha_pos_share=("alpha", lambda x: float((x > 0).mean())),
                alpha_raw_med=("alpha_raw", "median"), alpha_raw_t_med=("alpha_raw_t", "median"),
                vs_med=("vs", "median"), vs_t_med=("vs_t", "median"), beta=("beta", "median"),
                cagr=("cagr", "median"), vol=("vol", "median"), sharpe=("sharpe", "median"),
                max_dd=("max_dd", "median"), cash=("cash", "median"), turnover=("turnover", "median"),
                invested=("invested", "median"), weight=("weight", "median"), n_med=("n", "median"),
                alpha_2x_med=("alpha_2x", "median"), alpha_2x_t_med=("alpha_2x_t", "median"),
                vs_lowcorr_med=("alpha_vs_lowcorr", "median"), t_vs_lowcorr_med=("t_vs_lowcorr", "median"),
                grids=("alpha", "size")).reset_index()
    out["liq"] = out.strategy.map(liq.groupby("strategy").liq.median())
    out["label"] = out.strategy.map(LABELS)
    out["family"] = out.strategy.map(FAMILY).fillna("")
    return out


def verdict(tab: pd.DataFrame, inf: dict, t14: pd.DataFrame | None = None) -> pd.DataFrame:
    """The pass mark of the module docstring, rule by rule, and the
    dashboard's method."""
    t = tab.set_index(["period", "strategy"])
    cfg = S4.MARKETS[HOME]
    full = cfg["full"][0]

    def get(period, rule, col):
        key = (period, rule)
        return float(t.loc[key, col]) if key in t.index else np.nan

    prior = {}
    if t14 is not None and len(t14):
        prior = {r.rule: (r.status, float(r.t)) for r in t14[t14.market == HOME].itertuples()}
    rows = []
    for j, rule in enumerate(RULES):
        sub = {lab: get(lab, rule, "alpha_med") for lab, _, _ in cfg["split"]}
        periods_ok = all(v > 0 for v in sub.values())
        rw, fdr = bool(inf["p_rw"][j] <= S4.FWER), bool(inf["q_bh"][j] <= S4.FDR)
        alpha = get(full, rule, "alpha_med")
        status = "aprovado" if rw and periods_ok else "promissor" if fdr and periods_ok else "não passou"
        reason = "" if status != "não passou" else (
            "abaixo do caixa e da régua" if not alpha > 0 else "perdeu num dos períodos" if (rw or fdr) else "t abaixo do corte")
        before = prior.get(rule, ("", np.nan))
        rows.append({
            "candidate": f"{rule}_se", "rule": rule, "label": LABELS[rule], "family": FAMILY[rule],
            "detail": DETAIL[rule], "market": HOME, "period": full,
            "alpha": alpha, "alpha_min": get(full, rule, "alpha_min"), "alpha_max": get(full, rule, "alpha_max"),
            "t": float(inf["T"][j]), "t_table": get(full, rule, "alpha_t_med"),
            "p_boot": float(inf["p_boot"][j]), "p_rw": float(inf["p_rw"][j]), "t_needed": float(inf["bar"][j]),
            "q_bh": float(inf["q_bh"][j]),
            **{f"alpha_p{n + 1}": v for n, v in enumerate(sub.values())},
            "sub": " · ".join(f"{lab}: {v * 100:+.1f}%" for lab, v in sub.items()),
            "alpha_2x": get(full, rule, "alpha_2x_med"), "t_2x": get(full, rule, "alpha_2x_t_med"),
            "p_rw_block3": float(inf["p_rw_block3"][j]) if "p_rw_block3" in inf else np.nan,
            "p_rw_block12": float(inf["p_rw_block12"][j]) if "p_rw_block12" in inf else np.nan,
            "vs_lowcorr": get(full, rule, "vs_lowcorr_med"), "t_vs_lowcorr": get(full, rule, "t_vs_lowcorr_med"),
            "liq": get(full, rule, "liq"), "beta": get(full, rule, "beta"), "max_dd": get(full, rule, "max_dd"),
            "sharpe": get(full, rule, "sharpe"), "cagr": get(full, rule, "cagr"),
            "turnover": get(full, rule, "turnover"), "n_med": get(full, rule, "n_med"),
            "pass_rw": rw, "pass_fdr": fdr, "pass_periods": periods_ok,
            "passed": status == "aprovado", "status": status, "reason": reason,
            "new": rule in NEW, "seen": SEEN[rule], "test14": before[0], "t14": before[1],
        })
    v = pd.DataFrame(rows)
    approved = v[v.passed].sort_values("t", ascending=False)
    basis = approved.rule.iloc[0] if len(approved) else BASIS_NOW
    v["basis"] = v.rule == basis
    return v


def checks_table(tab: pd.DataFrame) -> pd.DataFrame:
    """The neighbours, reported beside the rule they neighbour."""
    near = {"lowcorr": ("lowcorr126", "lowcorr504", "lowcorr756", "lowcorr_fifth", "lowcorr_half", "lowcorr_top20"),
            "minvar": ("minvar504", "minvar_cap5", "minvar_cap20"),
            "rot_mom_ma200": ("rot_mom_ma150", "rot_mom_ma250", "rot5_ma200", "rot15_ma200")}
    full = S4.MARKETS[HOME]["full"][0]
    t = tab[tab.period == full].set_index("strategy")
    rows = []
    for rule, checks in near.items():
        for c in (rule,) + checks:
            rows.append({"of": rule, "strategy": c, "label": LABELS[c], "alpha": float(t.loc[c, "alpha_med"]),
                         "t": float(t.loc[c, "alpha_t_med"]), "alpha_2x": float(t.loc[c, "alpha_2x_med"]),
                         "turnover": float(t.loc[c, "turnover"]), "n_med": float(t.loc[c, "n_med"]),
                         "liq": float(t.loc[c, "liq"]), "is_check": c in CHECKS})
    return pd.DataFrame(rows)


def years_table(years: pd.DataFrame) -> pd.DataFrame:
    y = years[years.strategy != "universo"]
    return y.groupby(["market", "strategy", "year"]).excess.median().reset_index()


def follow_table(follow: pd.DataFrame) -> pd.DataFrame:
    """How often each following rule followed each rule, over all grids."""
    f = follow.assign(followed=follow.follows.str.split(",")).explode("followed")
    f = f.groupby(["rule", "followed"]).size().rename("periods").reset_index()
    f["share"] = f.periods / f.groupby("rule").periods.transform("sum")
    return f.sort_values(["rule", "periods"], ascending=[True, False])


def run(out: Path, refresh: bool = False, draws: int = S4.BOOT) -> dict[str, pd.DataFrame]:
    """Sweden, every rule and check; writes the tables to `out` as CSV."""
    assets, index, cash, _ = S3.load_market(HOME, refresh)
    g, y, c, boot, follow, liq = study(assets, index, cash, S4.divs_for(assets))
    inf = S4.inference(boot, draws=draws)
    for blk in (3, 12):  # robustness, reported only
        inf[f"p_rw_block{blk}"] = S4.inference(boot, draws=draws, block=blk)["p_rw"]
    pb = {"market": HOME, **S4.pbo(boot), "periods": inf["periods"], "draws": draws, "block": S4.BLOCK,
          "rules": len(RULES)}
    tab = table(g, liq)
    p14 = Path("output/strategy_search4/verdict.csv")
    t14 = pd.read_csv(p14) if p14.exists() else None
    out_tabs = {"table": tab, "verdict": verdict(tab, inf, t14), "checks": checks_table(tab),
                "years": years_table(y), "curves": S.curve_table(c), "grid": g, "pbo": pd.DataFrame([pb]),
                "follow": follow_table(follow)}
    out.mkdir(parents=True, exist_ok=True)
    for k, v in out_tabs.items():
        v.to_csv(out / f"{k}.csv", index=False)
    return out_tabs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="output/strategy_search5")
    ap.add_argument("--refresh", action="store_true", help="download prices and rates again")
    args = ap.parse_args()
    tabs = run(Path(args.out), args.refresh)
    pd.set_option("display.width", 250)
    v = tabs["verdict"].sort_values("t", ascending=False)
    print(v[["rule", "alpha", "t", "p_rw", "t_needed", "q_bh", "sub", "vs_lowcorr", "t_vs_lowcorr", "liq",
             "status", "basis"]].to_string())
    print(tabs["checks"].to_string())
    print(tabs["pbo"].to_string())
    print(json.dumps({"out": args.out}))


if __name__ == "__main__":
    main()


# ---------------------------------------------------------------- for the dashboard, not part of the test

class Market(S4.Market):
    """Sweden's prices, cash, dividends, signals (this batch's, a superset of
    test 14's) and daily returns, loaded once."""

    def __init__(self, name: str = HOME, refresh: bool = False):
        self.name = name
        self.assets, self.index, self.cash, _ = S3.load_market(name, refresh)
        self.divs = S4.divs_for(self.assets)
        self.sig = signal_frame(self.assets, self.index, self.cash, self.divs)
        self.calendar = self.index.index
        self.cov = Cov(daily_returns(self.assets, self.calendar), np.log(self.index.astype(float)).diff())
        self._hist = None
        self._hist5 = None

    def history5(self):
        """Grid 0's eligible panel and every rule's returns and weights."""
        if self._hist5 is None:
            start = S3.periods_of(self.name)[1]
            dates = R.rebalance_dates(self.index, start=start or R.START, offset=0)
            p = eligible(R.panel(self.assets, "equity", self.index, dates), self.sig)
            cash = pd.Series(rates.period_cash(self.cash, self.index.index, dates, R.HOLD), index=np.arange(len(dates)))
            flags = market_flags(self.index, self.cash, p.groupby("period").date.first(), p)
            ports, held, _ = run_all(p, flags, cash, self.cov)
            self._hist5 = (p, ports, held, cash)
        return self._hist5

    def picks_at(self, at, prev: dict | None = None, k: int = 0):
        return picks_at(self, at, prev, k)


def picks_at(m: Market, at, prev: dict | None = None, k: int = 0) -> tuple[pd.DataFrame, dict, dict]:
    """strategy_search4.picks_at for test 14's 68 and, the same way, this
    batch's 34, from data up to the close of `at`."""
    at = pd.Timestamp(at)
    prev = prev or {}
    p, weights, state = S4.picks_at(m, at, prev, k)
    flags = market_flags(m.index, m.cash, pd.Series([at], index=[k]), p)
    rows = np.arange(len(p))
    tick = p.ticker.to_numpy()
    for r, (pick, _) in rule_set(p, flags, m.cov).items():
        if r not in ("ml_ridge_resid", "ic_weight"):
            weights[r] = pick(k, rows, prev.get(r, {}))
    hp, hports, hheld, hcash = m.history5()
    pos = m.index.index.get_indexer([at])[0]
    first = hp.groupby("period").date.first()
    known = sorted(first.index[S4._exit_pos(m, first) <= pos])
    tr = hp[hp.period.isin(known)]
    Fn = _features(p)
    if tr.period.nunique() >= S4.ML_MIN:
        F, y = _features(tr), residual_rank(tr)
        with np.errstate(all="ignore"):
            beta = np.linalg.solve(F.T @ F + S4.ML_LAMBDA * len(F) * np.eye(F.shape[1]), F.T @ y)
            p["ml_resid_score"] = Fn @ beta
        weights["ml_ridge_resid"] = _equal(tick, rows[p.ml_resid_score.rank(pct=True).to_numpy() > 2 / 3])
    else:
        p["ml_resid_score"] = np.nan
        weights["ml_ridge_resid"] = _equal(tick, rows)
    last = known[-S4.BEST_WINDOW:]
    if len(last) >= S4.BEST_MIN:
        sub = tr[tr.period.isin(last)]
        ic = period_ics(_features(sub), residual_rank(sub), sub.period.to_numpy())
        with np.errstate(all="ignore"):
            p["ic_score"] = Fn @ np.mean(list(ic.values()), axis=0)
        weights["ic_weight"] = _equal(tick, rows[p.ic_score.rank(pct=True).to_numpy() > 2 / 3])
    else:
        p["ic_score"] = np.nan
        weights["ic_weight"] = _equal(tick, rows)

    def mean_of(names):
        w: dict[str, float] = {}
        for r in names:
            for t, x in weights[r].items():
                w[t] = w.get(t, 0.0) + x / len(names)
        return w

    for r, names in BLENDS.items():
        weights[r] = mean_of(names)
    base = hports["universo"].reindex(known)
    c = hcash.reindex(known).to_numpy()
    x = base.net.to_numpy() - c
    Y = np.column_stack([hports[r].net.reindex(known).to_numpy() - c for r in BEST5_POOL])
    lo = max(0, len(known) - S4.BEST_WINDOW)
    follows = ["universo"]
    if len(known) - lo >= S4.BEST_MIN:
        t = S4._window_t(x, Y, lo, len(known))
        if np.isfinite(t).sum() >= BEST_N:
            follows = [BEST5_POOL[j] for j in np.argsort(-np.where(np.isfinite(t), t, -np.inf), kind="stable")[:BEST_N]]
    weights["best5_past"] = mean_of(follows) if follows != ["universo"] else _equal(tick, rows)
    for r in NEW + CHECKS:
        if r in weights:
            p["w_" + r] = [weights[r].get(s, 0.0) for s in tick]
    state["best5_past_follows"] = ",".join(follows)
    return p, weights, state
