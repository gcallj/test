"""Fourth pre-registered batch (test 14): sixty-eight methods, on the B3 and
in Sweden only, judged against the number of methods tried.

Written and committed before the first run, like strategy_search.py (test
10), strategy_search2.py (12) and strategy_search3.py (13). Every rule is
reported in both markets, pass or fail.

Why no other market. Test 13 confirmed what passed at home on markets the
search had never used (Mexico + Chile, Norway + Denmark + Finland). The
user invests only on the B3 and in Sweden and asked for that comparison to
stop. Without an untouched market, the protection against luck has to come
from each market's own history: when sixty-eight rules are tried on the
same data, the best of them looks good by chance. So the rules of a market
are held together to a correction for the number tried that takes into
account how alike they are (Romano and Wolf's stepdown, bootstrapped). The
price is a higher bar: a gain of a few points a year needs a t of about 3,
which 15 years of B3 data rarely give. No part of the two histories is left
untouched: the B3 before 2011 had 18 to 30 eligible stocks (counted below),
too few for thirds, so both markets keep test 13's periods.

Rules, one setting each, 68 per market. A "third" is a third of the
period's eligible stocks by percentile rank, among those whose score is
defined; every score uses closes (and volumes, dividends) up to the signal
close. Unless a rule says otherwise its stocks have equal weights, and a
rule that picks nothing holds every eligible stock. [13] marks the 23 rules
of test 13, run here exactly as there.
  Momentum, top third by
    mom [13]        12-1 momentum: close 21 sessions ago over close 252 ago
    mom3            3-1: close 21 ago over close 63 ago
    mom6 [13]       6-1: close 21 ago over close 126 ago
    mom9            9-1: close 21 ago over close 189 ago
    mom12           12-0: close over close 252 ago (the last month kept)
    mom_int         12-7 (Novy-Marx): close 147 ago over close 252 ago
    mom_vol [13]    12-1 over the standard deviation of 252 daily log returns
    resid_mom [13]  residual momentum (test 10)
    high52 [13]     close over its highest close of 252 sessions
    fip             12-1, among the half of the period's stocks whose
                    information discreteness is at or below the median
                    (frog in the pan): ID = sign(12-1) x (share of down days
                    - share of up days) over sessions 252 to 22 back
    clenow          slope of an OLS of log close on time over 90 sessions,
                    annualized (exp(252 slope) - 1), times the R squared
    consist         most positive 21-session returns among the 11 windows
                    from 252 to 22 sessions back; ties by 12-1
  Momentum, other constructions
    tsmom           every stock whose 12-1 return beat cash over the same
                    sessions, at 1/N each (N = eligible stocks); the rest
                    in cash, all cash when none
    dual_mom        the 12-1 top third, but only its stocks that beat cash,
                    at 1/(size of the third) each; the rest in cash
    mom_top10       the 10 highest by 12-1
    mom_hold60      the 12-1 top third, chosen every third period (60
                    sessions) and held meanwhile; a held stock that leaves
                    the data is dropped
    mom_ivw         the 12-1 top third, weights proportional to 1/volatility
    rot_mom [13]    the 10 highest by 12-1; a held stock stays while it is
                    among the 20 highest
    rot_mom_ma200 [13]  rot_mom while the market series is above its
                    200-session average, else cash
    rot_momvol      rot_mom ranked by mom_vol
    mom_ma200       the 12-1 top third while the market series is above
                    its 200-session average, else cash
  Low risk, bottom third by
    lowbeta [13]    beta of 252 daily log returns on the market series
    lowbeta_fp      Frazzini-Pedersen beta: correlation of 3-day log returns
                    over 756 sessions times the ratio of 252-session
                    volatilities (stock over market series)
    lowvol [13]     standard deviation of 252 daily log returns
    lowvol3m        the same over 63 sessions
    lowivol [13]    volatility of the daily residuals on the market (test 13)
    lowmax [13]     largest daily gain of the last 21 sessions
    lowdbeta        downside beta: the beta over the sessions of the last
                    252 on which the market series fell
    lowskew         skewness of 252 daily log returns
    lowdd           the smallest drawdown from a high within 252 sessions
                    (top third by drawdown, closest to zero)
    lowcorr         correlation of 252 daily log returns with the market
  Low risk, other constructions
    lowbeta_top10   the 10 lowest betas
    lowbeta_hold60  the low-beta third, chosen every third period and held
    lowbeta_ma200   the low-beta third while the market series is above its
                    200-session average, else cash
  Reversal, bottom third by
    strev [13]      return of the last 21 sessions
    strev5          return of the last 5 sessions
    ltrev [13]      return from 756 to 252 sessions back
  Seasonality, top third by
    season [13]     mean return of the same 20 sessions 1, 2 and 3 years back
    season5         the same, 1 to 5 years back
  Dividends
    divyield [13]   top third by dividends with ex-day in the last 252
                    sessions over the close (dividends.py)
    divpayer        every stock that paid a dividend in the last 252 sessions
    divgrowth       every stock whose dividends of the last 252 sessions
                    exceed those of the 252 before
  Size and trading, by the mean daily traded value (close x volume)
    big             top third by traded value of 20 sessions
    small           bottom third by the same, with costs doubled (1.1% round
                    trip), since small stocks cost more to trade
    highvolume      top third by traded value of 21 sessions over that of 252
  Trend
    above200 [13]   every stock whose close is above its 200-session average
    golden          every stock whose 50-session average is above its 200
    tendencia [13]  active_rr's filter (test 13)
    breakout        every stock within 1% of its highest close of 252 sessions
    dist200         top third by close over its 200-session average
  Combinations
    lowbeta_mom [13]  12-1 top third within the low-beta third
    lowvol_mom      12-1 top third within the low-volatility third
    mom_lowvol [13] top third by the mean rank of 12-1 and low volatility
    multi [13]      the same with 12-1, low volatility and dividend yield
    lowvol_div      the same with low volatility and dividend yield
    mom_high52      the same with 12-1 and high52
    multi5          the same with 12-1, high52, low volatility, low beta and
                    dividend yield
  Timing: every eligible stock when the condition holds, else cash
    ma200 [13]      market series above its 200-session average
    halloween [13]  November to April
    absmom [13]     market series' 252-session return above cash's
    ma100           market series above its 100-session average
    cross           market series' 50-session average above its 200
    index6m         market series' 126-session return above cash's
    dd_index        market series within 15% of its 252-session high
    breadth         at least half the eligible stocks above their own
                    200-session average
    voltarget       every eligible stock at a total weight of min(1, typical
                    volatility / recent volatility), the rest in cash; recent
                    = the market series' 63-session volatility, typical = its
                    median over the last 756 sessions (weight 1 before that)
  Learned from the past
    ml_ridge        top third by a ridge regression fitted on earlier periods
                    only: features, the period's percentile ranks of 31
                    scores (ML_FEATURES), centred, missing at the centre;
                    target, the percentile rank of the period's return,
                    centred; penalty 0.05 x rows; fitted on the periods
                    ending before the signal (all but the last two), first
                    after 36 periods and again every 12; before the first
                    fit it holds every eligible stock
    best_past       each period, the portfolio of the rule (any of the other
                    67) with the highest t of Jensen's alpha over the 60
                    periods ending two before (at least 36 of them); before
                    that, every eligible stock; switching pays the turnover

Measure, as tests 12 and 13: Jensen's alpha, the intercept of (r - c) = a +
b (u - c) over 20-session periods, u the equal-weight portfolio of every
eligible stock (the yardstick), c cash; annualized by 252/20; the median of
the 20 rebalance grids, with the t of the same regression. Eligibility (777
sessions of history, beta and 12-1 momentum defined), costs (0.55% round
trip on turnover, 1.1% for small), entry at the next close, cash at the
local rate (CDI, Riksbank) out of the market: all as test 13, so the 23
rules marked [13] repeat test 13's home numbers (a check of the code).

Markets and periods (test 13's)
  B3      Ibovespa as calendar and market series, CDI. 2011–2026;
          sub-periods 2011–2018 and 2019–2026.
  Suécia  equal-weight index of the list, Riksbank rate. 2003–2026;
          sub-periods 2003–2010, 2011–2018 and 2019–2026.

Pass mark, per rule and market; each market is one family of 68 rules.
  Statistic: T = the full period's median t across the 20 grids.
  Bootstrap: the full period's 20-session periods, aligned across the grids
  (period j of every grid; a grid's extra last period is left out), drawn
  with Politis and Romano's stationary bootstrap, mean block 6 periods,
  20,000 draws, seed 20261218; the same draw for every grid and rule, so
  their dependence is kept. In each draw each grid's alpha and its t are
  recomputed, centred at the full sample's alpha: t* = (a* - a) / se*, and
  T* is their median across grids.
  1. Aprovado: Romano and Wolf's stepdown at 5% (family-wise error, one
     side: alpha > 0), its adjusted p at 0.05 or less; and alpha above zero
     in each sub-period (median of the grids).
  2. Promissor, not a pass: Benjamini and Hochberg at 10% false discovery
     on the bootstrap p of each rule (the share of draws with T* >= T), and
     alpha above zero in each sub-period.
  3. Não passou: anything else.

Reported, never a pass mark
  * Probability of backtest overfitting (Bailey, Borwein, Lopez de Prado
    and Zhu), per market: the full period cut in 16 blocks; for each of the
    12,870 halves, the rule with the best alpha on one half and its rank
    on the other, using the mean of the 20 grids' period returns.
  * Each rule's t in the other market, and (t_B3 + t_SE) / sqrt 2.
  * The test 13 result of the 23 repeated rules.
  * Robustness: each rule's alpha with costs doubled (the same trades, twice
    the cost per side), and Romano and Wolf's adjusted p with mean blocks of
    3 and 12 periods instead of 6.

Seen before. The 23 rules marked [13] were run on both markets by test 13
(and some by tests 8 to 12); their home numbers are known. Test 13
approved, at home, rot_mom_ma200, lowbeta_mom and lowbeta in Sweden and mom
and mom_vol on the B3. The other 45 have never been run. The correction is
held over all 68 because they were all tried, the known ones included.

What a pass would and would not say. Everything is in sample: an approved
rule beat the yardstick by more than 68 tries explain, on data that tests 8
to 13 also used. The lists are companies listed today (survivorship bias),
which favours buying past winners. Flat costs favour rules that trade
small, illiquid stocks; small pays twice. Traded value uses the adjusted
close, a little low for old dates of big dividend payers. Dividends are
Yahoo's column (dividends.py), understated where Yahoo misses one.

Data, counted before the pre-registration was committed (no returns were
computed): eligible stocks (777 sessions) at the start of each year, B3:
18 (2005), 19 (2006–2007), 22 (2008), 26 (2009), 30 (2010), 42 (2011), 76
(2026); Sweden 62 (2003) to 106. The B3 index and the CDI start in 2000.
The code was run end to end on a made-up market of random prices (timing
and plumbing only): about 15 seconds per market for the 20 grids and 1
second for the 20,000 draws, so the batch costs minutes, not hours.
"""

from __future__ import annotations

import argparse
import itertools
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view

from analysis.prob_engine import dividends, rates
from analysis.prob_engine import stage_rule_test as R
from analysis.prob_engine import strategy_search as S
from analysis.prob_engine import strategy_search2 as S2
from analysis.prob_engine import strategy_search3 as S3

HIST = S.HIST  # 777 sessions
MOM, SKIP = 252, 21
FWER, FDR = 0.05, 0.10
BOOT, BLOCK, SEED = 20_000, 6, 20261218
BOOT_CHUNK = 2_000
PBO_BLOCKS = 16
ML_MIN, ML_REFIT, ML_LAMBDA = 36, 12, 0.05
BEST_WINDOW, BEST_MIN = 60, 36
HOLD_EVERY = 3  # 60 sessions
TOP_N = 10
SMALL_COST = 2 * R.COST_ONE_WAY
MARKETS = {k: S3.MARKETS[k] for k in ("B3", "Suécia")}
HOME = ("Suécia", "B3")
RULES = (
    "mom", "mom3", "mom6", "mom9", "mom12", "mom_int", "mom_vol", "resid_mom", "high52", "fip", "clenow", "consist",
    "tsmom", "dual_mom", "mom_top10", "mom_hold60", "mom_ivw", "rot_mom", "rot_mom_ma200", "rot_momvol", "mom_ma200",
    "lowbeta", "lowbeta_fp", "lowvol", "lowvol3m", "lowivol", "lowmax", "lowdbeta", "lowskew", "lowdd", "lowcorr",
    "lowbeta_top10", "lowbeta_hold60", "lowbeta_ma200",
    "strev", "strev5", "ltrev", "season", "season5", "divyield", "divpayer", "divgrowth",
    "big", "small", "highvolume", "above200", "golden", "tendencia", "breakout", "dist200",
    "lowbeta_mom", "lowvol_mom", "mom_lowvol", "multi", "lowvol_div", "mom_high52", "multi5",
    "ma200", "halloween", "absmom", "ma100", "cross", "index6m", "dd_index", "breadth", "voltarget",
    "ml_ridge", "best_past",
)
TEST13 = set(S3.RULES)
TIMING = ("ma200", "halloween", "absmom", "ma100", "cross", "index6m", "dd_index", "breadth")
FAMILY = {
    **{r: "Momento" for r in ("mom", "mom3", "mom6", "mom9", "mom12", "mom_int", "mom_vol", "resid_mom", "high52",
                              "fip", "clenow", "consist")},
    **{r: "Momento, outras formas" for r in ("tsmom", "dual_mom", "mom_top10", "mom_hold60", "mom_ivw", "rot_mom",
                                             "rot_mom_ma200", "rot_momvol", "mom_ma200")},
    **{r: "Baixo risco" for r in ("lowbeta", "lowbeta_fp", "lowvol", "lowvol3m", "lowivol", "lowmax", "lowdbeta",
                                  "lowskew", "lowdd", "lowcorr", "lowbeta_top10", "lowbeta_hold60", "lowbeta_ma200")},
    **{r: "Reversão" for r in ("strev", "strev5", "ltrev")},
    **{r: "Sazonalidade" for r in ("season", "season5")},
    **{r: "Dividendos" for r in ("divyield", "divpayer", "divgrowth")},
    **{r: "Tamanho e liquidez" for r in ("big", "small", "highvolume")},
    **{r: "Tendência" for r in ("above200", "golden", "tendencia", "breakout", "dist200")},
    **{r: "Combinação" for r in ("lowbeta_mom", "lowvol_mom", "mom_lowvol", "multi", "lowvol_div", "mom_high52", "multi5")},
    **{r: "Entrar e sair" for r in TIMING + ("voltarget",)},
    **{r: "Aprendido do passado" for r in ("ml_ridge", "best_past")},
}
LABELS = {
    "universo": "Todas as ações (régua)",
    "mom": "Momento 12-1", "mom3": "Momento 3-1", "mom6": "Momento 6-1", "mom9": "Momento 9-1",
    "mom12": "Momento 12 meses, com o último", "mom_int": "Momento 12-7 (intermediário)",
    "mom_vol": "Momento 12-1 por volatilidade", "resid_mom": "Momento residual",
    "high52": "Perto da máxima de 52 semanas", "fip": "Momento de alta contínua",
    "clenow": "Tendência mais regular (90 pregões)", "consist": "Meses positivos (12-1)",
    "tsmom": "Cada ação que rendeu mais que o caixa", "dual_mom": "Momento 12-1 só com quem bateu o caixa",
    "mom_top10": "10 de maior momento", "mom_hold60": "Momento 12-1, troca a cada 60 pregões",
    "mom_ivw": "Momento 12-1, peso pelo inverso do risco", "rot_mom": "Rotação: 10 de maior momento",
    "rot_mom_ma200": "Rotação com média de 200 do índice", "rot_momvol": "Rotação por momento/volatilidade",
    "mom_ma200": "Momento 12-1 com média de 200 do índice",
    "lowbeta": "Beta baixo", "lowbeta_fp": "Beta baixo (3 anos)", "lowvol": "Volatilidade baixa",
    "lowvol3m": "Volatilidade baixa (3 meses)", "lowivol": "Volatilidade própria baixa",
    "lowmax": "Sem dias de bilhete (MAX baixo)", "lowdbeta": "Beta de queda baixo", "lowskew": "Assimetria baixa",
    "lowdd": "Menor queda em 1 ano", "lowcorr": "Correlação baixa com o mercado",
    "lowbeta_top10": "10 de menor beta", "lowbeta_hold60": "Beta baixo, troca a cada 60 pregões",
    "lowbeta_ma200": "Beta baixo com média de 200 do índice",
    "strev": "Perdedoras do último mês", "strev5": "Perdedoras da última semana", "ltrev": "Perdedoras de 3 anos",
    "season": "Mesmo mês, 3 anos antes", "season5": "Mesmo mês, 5 anos antes",
    "divyield": "Dividendos altos", "divpayer": "Pagaram dividendos", "divgrowth": "Dividendos crescendo",
    "big": "Mais negociadas", "small": "Menos negociadas (custo dobrado)", "highvolume": "Volume acima do normal",
    "above200": "Acima da própria média de 200", "golden": "Média de 50 acima da de 200",
    "tendencia": "Tendência (filtro do painel antigo)", "breakout": "Na máxima de 52 semanas",
    "dist200": "Mais acima da média de 200",
    "lowbeta_mom": "Beta baixo + momento", "lowvol_mom": "Volatilidade baixa + momento",
    "mom_lowvol": "Momento + volatilidade baixa", "multi": "Momento + vol. baixa + dividendos",
    "lowvol_div": "Volatilidade baixa + dividendos", "mom_high52": "Momento + máxima de 52 semanas",
    "multi5": "Cinco notas juntas",
    "ma200": "Índice acima da média de 200", "halloween": "Novembro a abril",
    "absmom": "Índice subiu mais que o caixa em 12 meses", "ma100": "Índice acima da média de 100",
    "cross": "Média de 50 do índice acima da de 200", "index6m": "Índice subiu mais que o caixa em 6 meses",
    "dd_index": "Índice a menos de 15% da máxima", "breadth": "Metade das ações acima da média de 200",
    "voltarget": "Exposição pela volatilidade do índice",
    "ml_ridge": "Modelo treinado com o passado (ridge)", "best_past": "Seguir o melhor dos últimos 5 anos",
}
DETAIL = {
    "mom": "terço com maior retorno de 12 meses, sem o último mês",
    "mom3": "terço com maior retorno de 3 meses, sem o último mês",
    "mom6": "terço com maior retorno de 6 meses, sem o último mês",
    "mom9": "terço com maior retorno de 9 meses, sem o último mês",
    "mom12": "terço com maior retorno de 12 meses, contando o último mês",
    "mom_int": "terço com maior retorno entre 12 e 7 meses atrás",
    "mom_vol": "terço com maior momento 12-1 dividido pela volatilidade de 1 ano",
    "resid_mom": "terço com maior momento de 12 meses depois de tirar o efeito do mercado",
    "high52": "terço com o preço mais perto da máxima de 1 ano",
    "fip": "terço de maior momento entre as ações que subiram aos poucos, sem saltos",
    "clenow": "terço com a alta mais forte e regular dos últimos 90 pregões",
    "consist": "terço com mais meses de alta entre os últimos 12 (sem o último)",
    "tsmom": "cada ação cujo retorno de 12 meses (sem o último) superou o caixa; o resto em caixa",
    "dual_mom": "terço de maior momento, só as que superaram o caixa; o resto em caixa",
    "mom_top10": "as 10 ações de maior momento 12-1",
    "mom_hold60": "terço de maior momento 12-1, escolhido a cada 60 pregões",
    "mom_ivw": "terço de maior momento 12-1, mais peso para as que oscilam menos",
    "rot_mom": "10 ações de maior momento 12-1; quem já está fica enquanto estiver entre as 20",
    "rot_mom_ma200": "a rotação, só com o índice acima da média de 200 dias; senão caixa",
    "rot_momvol": "a rotação, ordenada por momento dividido pela volatilidade",
    "mom_ma200": "terço de maior momento 12-1, só com o índice acima da média de 200 dias; senão caixa",
    "lowbeta": "terço que menos acompanha o mercado (beta de 1 ano)",
    "lowbeta_fp": "terço de menor beta medido em 3 anos (correlação) e 1 ano (volatilidade)",
    "lowvol": "terço que menos oscila (1 ano)",
    "lowvol3m": "terço que menos oscila (3 meses)",
    "lowivol": "terço que menos oscila por conta própria, sem o mercado (1 ano)",
    "lowmax": "terço cuja maior alta diária do último mês foi a menor",
    "lowdbeta": "terço que menos cai nos dias de queda do mercado (1 ano)",
    "lowskew": "terço com menos saltos para cima (assimetria de 1 ano)",
    "lowdd": "terço com a menor queda a partir de um topo no último ano",
    "lowcorr": "terço que menos anda junto com o mercado (1 ano)",
    "lowbeta_top10": "as 10 ações de menor beta",
    "lowbeta_hold60": "terço de menor beta, escolhido a cada 60 pregões",
    "lowbeta_ma200": "terço de menor beta, só com o índice acima da média de 200 dias; senão caixa",
    "strev": "terço que mais caiu no último mês",
    "strev5": "terço que mais caiu na última semana",
    "ltrev": "terço que mais caiu entre 3 anos e 1 ano atrás",
    "season": "terço que mais subiu nestas mesmas semanas nos 3 anos anteriores",
    "season5": "terço que mais subiu nestas mesmas semanas nos 5 anos anteriores",
    "divyield": "terço com maior dividendo pago em 1 ano sobre o preço",
    "divpayer": "toda ação que pagou dividendo no último ano",
    "divgrowth": "toda ação que pagou mais dividendos no último ano do que no anterior",
    "big": "terço com maior volume financeiro (20 pregões)",
    "small": "terço com menor volume financeiro, pagando o dobro de custo",
    "highvolume": "terço com volume do último mês mais acima do seu normal de 1 ano",
    "above200": "toda ação com preço acima da sua média de 200 dias",
    "golden": "toda ação com média de 50 dias acima da de 200",
    "tendencia": "preço acima da média de 200, média de 50 acima da de 200, 6 meses acima do caixa com força",
    "breakout": "toda ação a menos de 1% da máxima de 1 ano",
    "dist200": "terço com preço mais acima da própria média de 200 dias",
    "lowbeta_mom": "terço de maior momento dentro do terço de beta baixo",
    "lowvol_mom": "terço de maior momento dentro do terço de volatilidade baixa",
    "mom_lowvol": "terço com a melhor nota média de momento e de volatilidade baixa",
    "multi": "terço com a melhor nota média de momento, volatilidade baixa e dividendos",
    "lowvol_div": "terço com a melhor nota média de volatilidade baixa e dividendos",
    "mom_high52": "terço com a melhor nota média de momento e de proximidade da máxima de 1 ano",
    "multi5": "terço com a melhor nota média de momento, máxima de 1 ano, volatilidade baixa, beta baixo e dividendos",
    "ma200": "todas as ações com o índice acima da média de 200 dias; senão caixa",
    "halloween": "todas as ações de novembro a abril; senão caixa",
    "absmom": "todas as ações quando o índice rendeu mais que o caixa em 12 meses; senão caixa",
    "ma100": "todas as ações com o índice acima da média de 100 dias; senão caixa",
    "cross": "todas as ações com a média de 50 dias do índice acima da de 200; senão caixa",
    "index6m": "todas as ações quando o índice rendeu mais que o caixa em 6 meses; senão caixa",
    "dd_index": "todas as ações com o índice a menos de 15% da máxima de 1 ano; senão caixa",
    "breadth": "todas as ações quando ao menos metade está acima da própria média de 200; senão caixa",
    "voltarget": "todas as ações, com menos peso quando o índice oscila mais que o normal; o resto em caixa",
    "ml_ridge": "terço com a melhor nota de um modelo que aprende, só com o passado, como 31 sinais se combinam",
    "best_past": "a cada mês, a carteira do método com o melhor resultado nos 5 anos anteriores",
}
ML_FEATURES = ("mom", "mom3", "mom6", "mom9", "mom12", "mom_int", "mom_vol", "resid_mom", "high52", "fip_id",
               "clenow", "consist", "vol", "vol63", "beta", "beta_fp", "ivol", "maxret", "dbeta", "skew", "maxdd",
               "corr", "strev", "strev5", "ltrev", "season", "season5", "divyield", "adv20", "vol_ratio", "dist200")
CURVES = RULES


# ---------------------------------------------------------------- signals

def rolling_max_drawdown(c: np.ndarray, window: int = MOM) -> np.ndarray:
    """Largest fall from a running high within each window of `window`
    closes ending at each bar (a number <= 0; NaN before a full window)."""
    out = np.full(len(c), np.nan)
    if len(c) < window:
        return out
    w = sliding_window_view(np.asarray(c, dtype=float), window)
    out[window - 1:] = (w / np.maximum.accumulate(w, axis=1) - 1.0).min(axis=1)
    return out


def stock_signals(c: pd.Series, v: pd.Series, lidx: pd.Series, cash: pd.Series, divs: pd.DataFrame | None) -> pd.DataFrame:
    """Test 13's scores (strategy_search3.stock_signals) and this batch's, for
    one stock on each of its bars, from data up to that bar."""
    yld = dividends.trailing_yield(divs) if divs is not None else None
    base = S3.stock_signals(c, lidx, cash, yld)
    c = c.astype(float)
    r = np.log(c).diff()
    simple = c.pct_change()
    lm = S3._on(lidx, c.index)
    m = lm.diff()
    mp = MOM - 12
    vol = r.rolling(MOM, min_periods=mp).std()
    mom = c.shift(SKIP) / c.shift(MOM) - 1.0
    win = MOM - SKIP
    up = (simple > 0).astype(float).where(simple.notna()).shift(SKIP).rolling(win, min_periods=win - 20).mean()
    dn = (simple < 0).astype(float).where(simple.notna()).shift(SKIP).rolling(win, min_periods=win - 20).mean()
    lp = np.log(c)
    tt = pd.Series(np.arange(len(c), dtype=float), index=c.index)
    slope = lp.rolling(90, min_periods=80).cov(tt) / tt.rolling(90, min_periods=80).var()
    r2 = lp.rolling(90, min_periods=80).corr(tt) ** 2
    r21 = c / c.shift(SKIP) - 1.0
    consist = sum((r21.shift(SKIP * k) > 0).astype(float) for k in range(1, 12)).where(mom.notna())
    corr3y = np.log(c).diff(3).rolling(756, min_periods=600).corr(lm.diff(3))
    down = m < 0
    mm, rr = m.where(down), r.where(down)
    ma50, ma200 = c.rolling(50).mean(), c.rolling(200).mean()
    value = c * v.reindex(c.index).astype(float)
    cv = S3._on(cash, c.index)
    if divs is not None:
        dsum = dividends.dividends(divs).rolling(252, min_periods=1).sum()
        before = dsum.shift(252)
        grow = ((dsum > before) & (dsum > 0) & before.notna()).astype(float)
        divgrowth = S3._on(grow, c.index).fillna(0.0) > 0.5
    else:
        divgrowth = pd.Series(False, index=c.index)
    extra = pd.DataFrame({
        "mom3": c.shift(SKIP) / c.shift(63) - 1.0,
        "mom9": c.shift(SKIP) / c.shift(189) - 1.0,
        "mom12": c / c.shift(MOM) - 1.0,
        "mom_int": c.shift(147) / c.shift(MOM) - 1.0,
        "fip_id": np.sign(mom) * (dn - up),
        "clenow": (np.exp(slope * 252) - 1.0) * r2,
        "consist": consist,
        "vol63": r.rolling(63, min_periods=50).std(),
        "beta_fp": corr3y * vol / m.rolling(MOM, min_periods=mp).std(),
        "dbeta": rr.rolling(MOM, min_periods=60).cov(mm) / mm.rolling(MOM, min_periods=60).var(),
        "skew": r.rolling(MOM, min_periods=mp).skew(),
        "maxdd": rolling_max_drawdown(c.to_numpy()),
        "corr": r.rolling(MOM, min_periods=mp).corr(m),
        "strev5": c / c.shift(5) - 1.0,
        "season5": sum(c.shift(252 * k - 21) / c.shift(252 * k - 1) - 1.0 for k in range(1, 6)) / 5.0,
        "adv20": value.rolling(20, min_periods=15).mean(),
        "vol_ratio": value.rolling(21, min_periods=15).mean() / value.rolling(MOM, min_periods=200).mean(),
        "dist200": c / ma200 - 1.0,
        "golden": (ma50 > ma200),
        "breakout": c >= 0.99 * c.rolling(MOM).max(),
        "cash_mom": cv.shift(SKIP) / cv.shift(MOM) - 1.0,
        "divgrowth": divgrowth,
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
    """As tests 12 and 13: 777 sessions of history, beta and 12-1 momentum."""
    return S3.eligible(p, sig)


def market_flags(index: pd.Series, cash: pd.Series, dates: pd.Series, p: pd.DataFrame) -> dict[str, pd.Series]:
    """Per period: test 13's three flags, this batch's five, and voltarget's
    weight (a number between 0 and 1, not a flag)."""
    out = dict(S3.market_flags(index, cash, dates))
    d = dates.to_numpy()
    at = lambda s: s.reindex(d).to_numpy()
    cv = S3._on(cash, index.index)
    li = np.log(index.astype(float)).diff()
    s63 = li.rolling(63, min_periods=50).std()
    typical = s63.rolling(756, min_periods=500).median()
    weight = np.minimum(1.0, typical / s63).fillna(1.0)
    flag = lambda x: pd.Series(np.asarray(x, dtype=bool), index=dates.index)
    with np.errstate(invalid="ignore"):
        out["ma100"] = flag(at(index) > at(index.rolling(100).mean()))
        out["cross"] = flag(at(index.rolling(50).mean()) > at(index.rolling(200).mean()))
        out["index6m"] = flag(at(index / index.shift(126)) > at(cv / cv.shift(126)))
        out["dd_index"] = flag(at(index) >= 0.85 * at(index.rolling(MOM).max()))
    share = p.groupby("period").above200.apply(lambda s: float(s.fillna(False).astype(bool).mean()))
    out["breadth"] = flag((share.reindex(dates.index).fillna(0.0) >= 0.5).to_numpy())
    out["voltarget"] = pd.Series(at(weight), index=dates.index)
    return out


# ---------------------------------------------------------------- rules

def _ranks(p: pd.DataFrame, by, col: str, ascending: bool = True) -> pd.Series:
    return by[col].rank(pct=True, ascending=ascending)


def masks(p: pd.DataFrame) -> dict[str, np.ndarray]:
    """Stock masks of every rule that picks a set of stocks each period with
    equal weights (test 13's and this batch's)."""
    out = dict(S3.masks(p))
    by = p.groupby("period")
    pct = lambda col, asc=True: _ranks(p, by, col, asc)
    top = lambda col: (pct(col) > 2 / 3).to_numpy()
    bottom = lambda col: (pct(col) <= 1 / 3).to_numpy()
    for r, col in (("mom3", "mom3"), ("mom9", "mom9"), ("mom12", "mom12"), ("mom_int", "mom_int"),
                   ("clenow", "clenow"), ("season5", "season5"), ("big", "adv20"), ("highvolume", "vol_ratio"),
                   ("dist200", "dist200"), ("lowdd", "maxdd")):
        out[r] = top(col)
    for r, col in (("lowbeta_fp", "beta_fp"), ("lowvol3m", "vol63"), ("lowdbeta", "dbeta"), ("lowskew", "skew"),
                   ("lowcorr", "corr"), ("strev5", "strev5"), ("small", "adv20")):
        out[r] = bottom(col)
    q = p.assign(consist_key=p.consist + 0.5 * pct("mom"))
    out["consist"] = (q.groupby("period").consist_key.rank(pct=True) > 2 / 3).to_numpy()
    cont = p.fip_id <= by.fip_id.transform("median")
    rm_cont = p[cont].groupby("period").mom.rank(pct=True).reindex(p.index)
    out["fip"] = (cont & (rm_cont > 2 / 3)).to_numpy()
    low_vol = pct("vol") <= 1 / 3
    rm_lv = p[low_vol].groupby("period").mom.rank(pct=True).reindex(p.index)
    out["lowvol_mom"] = (low_vol & (rm_lv > 2 / 3)).to_numpy()
    avg = lambda parts: sum(parts) / len(parts)
    q = p.assign(k_ld=avg([pct("vol", False), pct("divyield")]),
                 k_mh=avg([pct("mom"), pct("high52")]),
                 k_m5=avg([pct("mom"), pct("high52"), pct("vol", False), pct("beta", False), pct("divyield")]))
    byq = q.groupby("period")
    out["lowvol_div"] = (byq.k_ld.rank(pct=True) > 2 / 3).to_numpy()
    out["mom_high52"] = (byq.k_mh.rank(pct=True) > 2 / 3).to_numpy()
    out["multi5"] = (byq.k_m5.rank(pct=True) > 2 / 3).to_numpy()
    out["mom_top10"] = (by.mom.rank(ascending=False, method="first") <= TOP_N).to_numpy()
    out["lowbeta_top10"] = (by.beta.rank(ascending=True, method="first") <= TOP_N).to_numpy()
    for r in ("golden", "breakout", "divgrowth"):
        out[r] = p[r].fillna(False).to_numpy(dtype=bool)
    out["divpayer"] = (p.divyield.fillna(0.0) > 0).to_numpy()
    return out


def ridge_scores(p: pd.DataFrame) -> np.ndarray:
    """ml_ridge's prediction for each row: a ridge fit on periods that ended
    before the row's signal close (NaN where there is no fit yet)."""
    by = p.groupby("period")
    F = np.column_stack([(by[f].rank(pct=True) - 0.5).fillna(0.0).to_numpy() for f in ML_FEATURES])
    y = (by.ret.rank(pct=True) - 0.5).to_numpy()
    per = p.period.to_numpy()
    out = np.full(len(p), np.nan)
    beta, last_fit = None, None
    for k in np.sort(np.unique(per)):
        train = per <= k - 2
        n_per = len(np.unique(per[train]))
        if n_per >= ML_MIN and (beta is None or n_per - last_fit >= ML_REFIT):
            X, Y = F[train], y[train]
            with np.errstate(all="ignore"):  # Accelerate's matmul raises spurious flags
                beta = np.linalg.solve(X.T @ X + ML_LAMBDA * len(X) * np.eye(X.shape[1]), X.T @ Y)
            last_fit = n_per
        if beta is not None:
            rows = per == k
            with np.errstate(all="ignore"):
                out[rows] = F[rows] @ beta
    return out


def _equal(tick: np.ndarray, sel: np.ndarray) -> dict[str, float]:
    return {t: 1.0 / len(sel) for t in tick[sel]} if len(sel) else {}


def rule_set(p: pd.DataFrame, flags: dict) -> dict:
    """{rule: (pick, cost per side)}; pick(k, rows, prev) gives the weights
    {ticker: weight} of period k (the rest in cash), prev the weights held."""
    mk = masks(p)
    tick = p.ticker.to_numpy()
    mom, vol, cmom = p.mom.to_numpy(), p.vol.to_numpy(), p.cash_mom.to_numpy()
    momvol = p.mom_vol.to_numpy()
    ml = ridge_scores(p)
    ml_top = (pd.Series(ml).groupby(p.period.to_numpy()).rank(pct=True) > 2 / 3).to_numpy()
    has_ml = np.isfinite(ml)

    def masked(m):
        def pick(k, rows, prev):
            sel = rows[m[rows]]
            return _equal(tick, sel if len(sel) else rows)
        return pick

    def timed(base, flag):
        def pick(k, rows, prev):
            return base(k, rows, prev) if bool(flag.get(k, True)) else {}
        return pick

    def held(base):
        def pick(k, rows, prev):
            if k % HOLD_EVERY == 0 or not prev:
                return base(k, rows, prev)
            here = set(tick[rows])
            keep = [t for t in prev if t in here]
            return {t: 1.0 / len(keep) for t in keep} if keep else base(k, rows, prev)
        return pick

    def rotation(score):
        def pick(k, rows, prev):
            return _equal(tick, S3.rotation_pick(score, tick, rows, set(prev)))
        return pick

    def tsmom(k, rows, prev):
        sel = rows[mom[rows] > cmom[rows]]
        return {t: 1.0 / len(rows) for t in tick[sel]}

    def dual(k, rows, prev):
        topr = rows[mk["mom"][rows]]
        sel = topr[mom[topr] > cmom[topr]]
        return {t: 1.0 / len(topr) for t in tick[sel]} if len(topr) else {}

    def ivw(k, rows, prev):
        sel = rows[mk["mom"][rows]]
        if not len(sel):
            return _equal(tick, rows)
        w = 1.0 / vol[sel]
        w = np.where(np.isfinite(w), w, 0.0)
        return dict(zip(tick[sel], w / w.sum())) if w.sum() > 0 else _equal(tick, sel)

    def voltarget(k, rows, prev):
        w = float(flags["voltarget"].get(k, 1.0))
        return {t: w / len(rows) for t in tick[rows]}

    def ridge(k, rows, prev):
        if not has_ml[rows].any():
            return _equal(tick, rows)
        sel = rows[ml_top[rows]]
        return _equal(tick, sel if len(sel) else rows)

    allm = lambda k, rows, prev: _equal(tick, rows)
    cost = R.COST_ONE_WAY
    out = {"universo": (allm, cost)}
    for r, m in mk.items():
        if r in RULES:
            out[r] = (masked(m), cost)
    out["small"] = (masked(mk["small"]), SMALL_COST)
    out["tsmom"] = (tsmom, cost)
    out["dual_mom"] = (dual, cost)
    out["mom_hold60"] = (held(masked(mk["mom"])), cost)
    out["lowbeta_hold60"] = (held(masked(mk["lowbeta"])), cost)
    out["mom_ivw"] = (ivw, cost)
    out["rot_mom"] = (rotation(mom), cost)
    out["rot_mom_ma200"] = (timed(rotation(mom), flags["ma200"]), cost)
    out["rot_momvol"] = (rotation(momvol), cost)
    out["mom_ma200"] = (timed(masked(mk["mom"]), flags["ma200"]), cost)
    out["lowbeta_ma200"] = (timed(masked(mk["lowbeta"]), flags["ma200"]), cost)
    for r in TIMING:
        out[r] = (timed(allm, flags[r]), cost)
    out["voltarget"] = (voltarget, cost)
    out["ml_ridge"] = (ridge, cost)
    missing = [r for r in RULES if r not in out and r != "best_past"]
    assert not missing, missing
    return out


def run_rule(p: pd.DataFrame, groups: list, pick, cash: pd.Series, cost: float, rmaps: dict) -> tuple[pd.DataFrame, list]:
    """Per-period net return of one rule and the weights it held. As
    strategy_search3.portfolio for equal weights; here weights may be unequal
    and sum to less than 1, the rest earning cash. rmaps: {period: {ticker:
    return of the period}}."""
    prev: dict[str, float] = {}
    out, held = [], []
    for k, rows in groups:
        c = float(cash.loc[k])
        w = pick(k, rows, prev)
        rmap = rmaps[k]
        invested = sum(w.values())
        gross = sum(wt * rmap[t] for t, wt in w.items()) + (1.0 - invested) * c
        turnover = sum(abs(w.get(t, 0.0) - prev.get(t, 0.0)) for t in set(w) | set(prev))
        prev = w
        held.append(w)
        out.append({"period": k, "date": p.date.iat[rows[0]], "gross": gross, "cash": c,
                    "net": gross - turnover * cost, "turnover": turnover, "cost_paid": turnover * cost,
                    "on": invested > 0, "invested_w": invested, "n": len(w)})
    return pd.DataFrame(out).set_index("period"), held


def _window_t(x: np.ndarray, Y: np.ndarray, lo: int, hi: int) -> np.ndarray:
    """t of the OLS intercept of each column of Y on x over rows lo..hi-1."""
    xs, Ys = x[lo:hi], Y[lo:hi]
    n = hi - lo
    sx, sxx = xs.sum(), (xs * xs).sum()
    sy, sxy, syy = Ys.sum(0), (xs[:, None] * Ys).sum(0), (Ys * Ys).sum(0)
    den = n * sxx - sx * sx
    if den <= 0:
        return np.full(Y.shape[1], np.nan)
    b = (n * sxy - sx * sy) / den
    a = (sy - b * sx) / n
    rss = np.maximum(syy - a * sy - b * sxy, 0.0)
    se = np.sqrt(rss / (n - 2) * sxx / den)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(se > 1e-12, a / se, np.nan)


def best_past(ports: dict, held: dict, cash: pd.Series) -> tuple[pd.DataFrame, list, list]:
    """best_past from the other rules' periods: (per-period returns, weights,
    the rule followed each period)."""
    names = [r for r in RULES if r not in ("best_past",)]
    base = ports["universo"]
    idx = base.index
    c = cash.reindex(idx).to_numpy()
    x = base.net.to_numpy() - c
    Y = np.column_stack([ports[r].net.reindex(idx).to_numpy() - c for r in names])
    costs = {r: (SMALL_COST if r == "small" else R.COST_ONE_WAY) for r in names}
    prev: dict[str, float] = {}
    out, wts, chosen = [], [], []
    for i, k in enumerate(idx):
        lo, hi = max(0, i - 1 - BEST_WINDOW), i - 1
        pick = "universo"
        if hi - lo >= BEST_MIN:
            t = _window_t(x, Y, lo, hi)
            if np.isfinite(t).any():
                pick = names[int(np.nanargmax(t))]
        src = ports[pick]
        w = held[pick][i]
        turnover = sum(abs(w.get(s, 0.0) - prev.get(s, 0.0)) for s in set(w) | set(prev))
        gross = float(src.gross.iat[i])
        cost = costs.get(pick, R.COST_ONE_WAY)
        out.append({"period": k, "date": src.date.iat[i], "gross": gross, "cash": float(c[i]),
                    "net": gross - turnover * cost, "turnover": turnover, "cost_paid": turnover * cost,
                    "on": sum(w.values()) > 0, "invested_w": sum(w.values()), "n": len(w)})
        wts.append(w)
        chosen.append(pick)
        prev = w
    return pd.DataFrame(out).set_index("period"), wts, chosen


def run_all(p: pd.DataFrame, flags: dict, cash: pd.Series) -> tuple[dict, dict, list]:
    groups = sorted(p.groupby("period").indices.items())
    ret, tick = p.ret.to_numpy(), p.ticker.to_numpy()
    rmaps = {k: dict(zip(tick[rows], ret[rows])) for k, rows in groups}
    ports, held = {}, {}
    for r, (pick, cost) in rule_set(p, flags).items():
        ports[r], held[r] = run_rule(p, groups, pick, cash, cost, rmaps)
    ports["best_past"], held["best_past"], chosen = best_past(ports, held, cash)
    return ports, held, chosen


# ---------------------------------------------------------------- one market

def study(name: str, assets: dict, index: pd.Series, cash_index: pd.Series, divs: dict, progress=print):
    """Per-grid metrics of every rule and period, yearly excess over the
    yardstick, growth curves, and the full period's per-period excess returns
    for the bootstrap."""
    sig = signal_frame(assets, index, cash_index, divs)
    periods, start = S3.periods_of(name)
    full_label = MARKETS[name]["full"][0]
    rows, years, curves, boot, follow = [], [], [], [], []
    for off in range(R.HOLD):
        dates = R.rebalance_dates(index, start=start or R.START, offset=off)
        p = eligible(R.panel(assets, "equity", index, dates), sig)
        cash = pd.Series(rates.period_cash(cash_index, index.index, dates, R.HOLD), index=np.arange(len(dates)))
        flags = market_flags(index, cash_index, p.groupby("period").date.first(), p)
        ports, _, chosen = run_all(p, flags, cash)
        follow += [{"market": name, "offset": off, "period": int(k), "rule": r} for k, r in zip(ports["universo"].index, chosen)]
        base = ports["universo"]
        for rule, d in ports.items():
            for lab, s, e in periods:
                sel = S._between(d, s, e)
                u = base.net.reindex(sel.index).to_numpy()
                cc = sel.cash.to_numpy()
                a2, t2, _ = S.alpha_t((sel.net - sel.cost_paid).to_numpy() - cc, u - cc)
                rows.append({"market": name, "offset": off, "period": lab, "strategy": rule,
                             "n": float(sel.n[sel.on].median()) if sel.on.any() else 0.0,
                             "turnover": float(sel.turnover.mean()), "invested": float(sel.on.mean()),
                             "weight": float(sel.invested_w.mean()),
                             "alpha_2x": a2 * R.PERIODS_PER_YEAR, "alpha_2x_t": t2,
                             **S2.metrics(sel.net.to_numpy(), u, cc)})
            value = np.concatenate([[1.0], np.cumprod(1 + d.net.to_numpy())[:-1]])
            curves.append(pd.DataFrame({"market": name, "offset": off, "strategy": rule,
                                        "date": d.date.to_numpy(), "value": value}))
            ex = d.net - base.net.reindex(d.index)
            for y, v in ex.groupby(d.date.dt.year):
                years.append({"market": name, "offset": off, "strategy": rule, "year": int(y), "excess": float(v.sum())})
        c = base.cash.to_numpy()
        boot.append({"x": base.net.to_numpy() - c,
                     "y": np.vstack([ports[r].net.reindex(base.index).to_numpy() - c for r in RULES]),
                     "date": base.date.to_numpy()})
        assert full_label == periods[-1][0]
        progress(f"{name}: grade {off + 1}/{R.HOLD}")
    return pd.DataFrame(rows), pd.DataFrame(years), pd.concat(curves, ignore_index=True), boot, pd.DataFrame(follow)


# ---------------------------------------------------------------- inference

def stationary_weights(n: int, draws: int, block: float, rng: np.random.Generator) -> np.ndarray:
    """(n, draws): how many times each of n periods is drawn in each of
    `draws` stationary-bootstrap samples of length n (circular, geometric
    blocks of mean `block`)."""
    W = np.zeros((n, draws))
    p = 1.0 / block
    pos = np.arange(n)
    for b in range(draws):
        jump = rng.random(n) < p
        jump[0] = True
        starts = rng.integers(0, n, size=n)
        seg = np.cumsum(jump) - 1
        first = np.flatnonzero(jump)
        idx = (starts[first][seg] + pos - first[seg]) % n
        W[:, b] = np.bincount(idx, minlength=n)
    return W


def weighted_alpha(W: np.ndarray, X: np.ndarray, Y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """OLS of each Y[g, k] on X[g] with period weights W (n, draws): the
    intercepts and their standard errors, (G, K, draws) each. With W all
    ones this is strategy_search.alpha_t."""
    G, K, J = Y.shape
    n = W.sum(0)
    Sx = (X @ W)[:, None, :]
    Sxx = ((X * X) @ W)[:, None, :]
    Sy = (Y.reshape(G * K, J) @ W).reshape(G, K, -1)
    Sxy = ((Y * X[:, None, :]).reshape(G * K, J) @ W).reshape(G, K, -1)
    Syy = ((Y * Y).reshape(G * K, J) @ W).reshape(G, K, -1)
    den = n * Sxx - Sx ** 2
    b = (n * Sxy - Sx * Sy) / den
    a = (Sy - b * Sx) / n
    rss = np.maximum(Syy - a * Sy - b * Sxy, 0.0)
    se = np.sqrt(rss / (n - 2) * Sxx / den)
    return a, se


def romano_wolf(t_obs: np.ndarray, t_boot: np.ndarray, level: float = FWER) -> tuple[np.ndarray, np.ndarray]:
    """Stepdown adjusted p-values (one side) and the bar each hypothesis was
    held to: the (1 - level) quantile of the largest centred bootstrap
    statistic among the hypotheses not yet rejected at its step."""
    K, B = t_boot.shape
    order = np.argsort(-t_obs, kind="stable")
    p_adj, bar = np.empty(K), np.empty(K)
    running, stop_bar = 0.0, None
    for i, k in enumerate(order):
        mx = t_boot[order[i:]].max(axis=0)
        p = (1 + int(np.sum(mx >= t_obs[k]))) / (1 + B)
        running = max(running, p)
        p_adj[k] = running
        q = float(np.quantile(mx, 1 - level))
        if stop_bar is None and running > level:
            stop_bar = q
        bar[k] = q if stop_bar is None else stop_bar
    return p_adj, bar


def benjamini_hochberg(p: np.ndarray) -> np.ndarray:
    """q-values of Benjamini and Hochberg."""
    m = len(p)
    order = np.argsort(p, kind="stable")
    q = np.empty(m)
    prev = 1.0
    for rank in range(m, 0, -1):
        k = order[rank - 1]
        prev = min(prev, p[k] * m / rank)
        q[k] = prev
    return q


def aligned(boot: list) -> tuple[np.ndarray, np.ndarray]:
    """The periods every grid has: X (G, J), Y (G, K, J)."""
    J = min(len(b["x"]) for b in boot)
    return np.stack([b["x"][:J] for b in boot]), np.stack([b["y"][:, :J] for b in boot])


def inference(boot: list, draws: int = BOOT, block: float = BLOCK, seed: int = SEED, chunk: int = BOOT_CHUNK) -> dict:
    """T, bootstrap p, Romano-Wolf adjusted p and bar, BH q, per rule."""
    X, Y = aligned(boot)
    G, K, J = Y.shape
    a0, se0 = weighted_alpha(np.ones((J, 1)), X, Y)
    t0 = (a0 / se0)[..., 0]
    T = np.median(t0, axis=0)
    rng = np.random.default_rng(seed)
    Tb = np.empty((K, draws))
    for s in range(0, draws, chunk):
        W = stationary_weights(J, min(chunk, draws - s), block, rng)
        a, se = weighted_alpha(W, X, Y)
        with np.errstate(divide="ignore", invalid="ignore"):
            Tb[:, s:s + W.shape[1]] = np.median((a - a0) / se, axis=0)
    Tb = np.nan_to_num(Tb, nan=-np.inf)
    p_boot = (1 + (Tb >= T[:, None]).sum(1)) / (1 + draws)
    p_rw, bar = romano_wolf(T, Tb)
    return {"T": T, "p_boot": p_boot, "p_rw": p_rw, "bar": bar, "q_bh": benjamini_hochberg(p_boot),
            "periods": J, "grids": G, "draws": draws}


def pbo(boot: list, blocks: int = PBO_BLOCKS) -> dict:
    """Probability of backtest overfitting by combinatorially symmetric
    cross-validation on the mean of the grids' period returns."""
    X, Y = aligned(boot)
    x, Ym = X.mean(0), Y.mean(0)
    K, J = Ym.shape
    edges = np.linspace(0, J, blocks + 1).astype(int)
    combos = list(itertools.combinations(range(blocks), blocks // 2))
    M = np.zeros((J, len(combos)))
    for c, combo in enumerate(combos):
        for b in combo:
            M[edges[b]:edges[b + 1], c] = 1.0

    def alphas(Wm):
        n = Wm.sum(0)
        sx, sxx = x @ Wm, (x * x) @ Wm
        sy, sxy = Ym @ Wm, (Ym * x) @ Wm
        b = (n * sxy - sx * sy) / (n * sxx - sx ** 2)
        return (sy - b * sx) / n * R.PERIODS_PER_YEAR

    a_in, a_out = alphas(M), alphas(1.0 - M)
    best = a_in.argmax(0)
    cols = np.arange(len(combos))
    oos = a_out[best, cols]
    omega = ((a_out < oos).sum(0) + 1) / (K + 1)
    logit = np.log(omega / (1 - omega))
    return {"pbo": float((logit <= 0).mean()), "combos": len(combos), "blocks": blocks,
            "best_in_alpha": float(np.median(a_in[best, cols])), "best_out_alpha": float(np.median(oos)),
            "median_out_alpha": float(np.median(np.median(a_out, axis=0))),
            "best_out_rank": float(np.median(omega))}


# ---------------------------------------------------------------- tables

def table(grid: pd.DataFrame) -> pd.DataFrame:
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
                grids=("alpha", "size")).reset_index()
    out["label"] = out.strategy.map(LABELS)
    out["family"] = out.strategy.map(FAMILY).fillna("")
    return out


def verdict(tab: pd.DataFrame, inf: dict, t13: pd.DataFrame | None = None) -> pd.DataFrame:
    """The pass mark of the module docstring, rule by rule, in each market."""
    t = tab.set_index(["market", "period", "strategy"])

    def get(market, period, rule, col):
        key = (market, period, rule)
        return float(t.loc[key, col]) if key in t.index else np.nan

    prior = {}
    if t13 is not None and len(t13):
        prior = {(r.market, r.rule): ("aprovado" if r.passed else "parou na triagem" if not r.pass_screen
                                      else "não se confirmou") for r in t13.itertuples()}
    rows = []
    for home in HOME:
        cfg, other = MARKETS[home], [m for m in HOME if m != home][0]
        full = cfg["full"][0]
        i = inf[home]
        for j, rule in enumerate(RULES):
            sub = {lab: get(home, lab, rule, "alpha_med") for lab, _, _ in cfg["split"]}
            periods_ok = all(v > 0 for v in sub.values())
            rw, fdr = bool(i["p_rw"][j] <= FWER), bool(i["q_bh"][j] <= FDR)
            alpha = get(home, full, rule, "alpha_med")
            status = ("aprovado" if rw and periods_ok else "promissor" if fdr and periods_ok else "não passou")
            if status == "não passou":
                reason = ("abaixo do caixa e da régua" if not alpha > 0 else
                          "perdeu num dos períodos" if (rw or fdr) else "t abaixo do corte")
            else:
                reason = ""
            t_other = float(inf[other]["T"][j]) if other in inf else np.nan
            rows.append({
                "candidate": f"{rule}_{'se' if home == 'Suécia' else 'b3'}", "rule": rule, "label": LABELS[rule],
                "family": FAMILY[rule], "detail": DETAIL[rule], "market": home, "period": full,
                "alpha": alpha, "alpha_min": get(home, full, rule, "alpha_min"), "alpha_max": get(home, full, rule, "alpha_max"),
                "t": float(i["T"][j]), "t_table": get(home, full, rule, "alpha_t_med"),
                "p_boot": float(i["p_boot"][j]), "p_rw": float(i["p_rw"][j]), "t_needed": float(i["bar"][j]),
                "q_bh": float(i["q_bh"][j]),
                **{f"alpha_p{n + 1}": v for n, v in enumerate(sub.values())},
                "sub": " · ".join(f"{lab}: {v * 100:+.1f}%" for lab, v in sub.items()),
                "alpha_2x": get(home, full, rule, "alpha_2x_med"), "t_2x": get(home, full, rule, "alpha_2x_t_med"),
                "p_rw_block3": float(i["p_rw_block3"][j]) if "p_rw_block3" in i else np.nan,
                "p_rw_block12": float(i["p_rw_block12"][j]) if "p_rw_block12" in i else np.nan,
                "beta": get(home, full, rule, "beta"), "max_dd": get(home, full, rule, "max_dd"),
                "turnover": get(home, full, rule, "turnover"), "n_med": get(home, full, rule, "n_med"),
                "pass_rw": rw, "pass_fdr": fdr, "pass_periods": periods_ok,
                "passed": status == "aprovado", "status": status, "reason": reason,
                "t_other": t_other, "t_both": (float(i["T"][j]) + t_other) / math.sqrt(2) if np.isfinite(t_other) else np.nan,
                "in_test13": rule in TEST13, "test13": prior.get((home, rule), ""),
            })
    return pd.DataFrame(rows)


def years_table(years: pd.DataFrame) -> pd.DataFrame:
    y = years[years.strategy != "universo"]
    return y.groupby(["market", "strategy", "year"]).excess.median().reset_index()


def follow_table(follow: pd.DataFrame) -> pd.DataFrame:
    """How often best_past followed each rule, over all grids."""
    f = follow.groupby(["market", "rule"]).size().rename("periods").reset_index()
    f["share"] = f.periods / f.groupby("market").periods.transform("sum")
    return f.sort_values(["market", "periods"], ascending=[True, False])


def divs_for(assets: dict) -> dict[str, pd.DataFrame]:
    return dividends.load([t for t, a in assets.items() if a.cls == "equity" and not t.startswith("^")])


def run(out: Path, refresh: bool = False, draws: int = BOOT) -> dict[str, pd.DataFrame]:
    """Both markets, every rule; writes the tables to `out` as CSV."""
    grids, years, curves, follows, inf, pbos = [], [], [], [], {}, []
    for name in HOME:
        assets, index, cash, _ = S3.load_market(name, refresh)
        g, y, c, boot, follow = study(name, assets, index, cash, divs_for(assets))
        grids.append(g)
        years.append(y)
        curves.append(c)
        follows.append(follow)
        inf[name] = inference(boot, draws=draws)
        for blk in (3, 12):  # robustness, reported only
            inf[name][f"p_rw_block{blk}"] = inference(boot, draws=draws, block=blk)["p_rw"]
        pbos.append({"market": name, **pbo(boot), "periods": inf[name]["periods"], "draws": draws, "block": BLOCK})
        print(f"{name}: {len(assets)} ações", flush=True)
    grid = pd.concat(grids, ignore_index=True)
    tab = table(grid)
    t13 = pd.read_csv("output/strategy_search3/verdict.csv") if Path("output/strategy_search3/verdict.csv").exists() else None
    out_tabs = {"table": tab, "verdict": verdict(tab, inf, t13),
                "years": years_table(pd.concat(years, ignore_index=True)),
                "curves": S.curve_table(pd.concat(curves, ignore_index=True)), "grid": grid,
                "pbo": pd.DataFrame(pbos), "follow": follow_table(pd.concat(follows, ignore_index=True))}
    out.mkdir(parents=True, exist_ok=True)
    for k, v in out_tabs.items():
        v.to_csv(out / f"{k}.csv", index=False)
    return out_tabs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="output/strategy_search4")
    ap.add_argument("--refresh", action="store_true", help="download prices and rates again")
    args = ap.parse_args()
    tabs = run(Path(args.out), args.refresh)
    pd.set_option("display.width", 240)
    v = tabs["verdict"]
    print(v[["candidate", "alpha", "t", "p_rw", "t_needed", "q_bh", "sub", "status"]].to_string())
    print(tabs["pbo"].to_string())
    print(json.dumps({"out": args.out}))


if __name__ == "__main__":
    main()


# ---------------------------------------------------------------- for the dashboards, not part of the test

class Market:
    """A market's prices, cash, dividends and signals, loaded once."""

    def __init__(self, name: str, refresh: bool = False):
        self.name = name
        self.assets, self.index, self.cash, _ = S3.load_market(name, refresh)
        self.divs = divs_for(self.assets)
        self.sig = signal_frame(self.assets, self.index, self.cash, self.divs)
        self.calendar = self.index.index
        self._hist = None

    def history(self):
        """Grid 0's eligible panel and every rule's per-period returns (for
        ml_ridge's fit and best_past's choice)."""
        if self._hist is None:
            start = S3.periods_of(self.name)[1]
            dates = R.rebalance_dates(self.index, start=start or R.START, offset=0)
            p = eligible(R.panel(self.assets, "equity", self.index, dates), self.sig)
            cash = pd.Series(rates.period_cash(self.cash, self.index.index, dates, R.HOLD), index=np.arange(len(dates)))
            flags = market_flags(self.index, self.cash, p.groupby("period").date.first(), p)
            ports, _, _ = run_all(p, flags, cash)
            self._hist = (p, ports, cash)
        return self._hist


def _exit_pos(m: Market, dates: pd.Series) -> np.ndarray:
    """Position of each period's exit close (signal + 1 + 20) in the data's
    calendar."""
    return m.index.index.get_indexer(pd.DatetimeIndex(dates)) + 1 + R.HOLD


def picks_at(m: Market, at, prev: dict | None = None, k: int = 0) -> tuple[pd.DataFrame, dict, dict]:
    """Every rule's weights on a portfolio formed at the close of `at`, from
    data up to that close: (one row per eligible stock with its scores and a
    w_<rule> column per rule, {rule: {ticker: weight}}, market state). prev:
    {rule: weights held} for the rules that keep stocks (rotations, the
    60-session holds); k: the formation's number (holds renew when k % 3 is 0)."""
    at = pd.Timestamp(at)
    prev = prev or {}
    p = m.sig[(m.sig.date == at) & (m.sig.age >= HIST) & np.isfinite(m.sig.beta) & np.isfinite(m.sig.mom)].copy()
    p["period"] = k
    p["ret"] = 0.0
    p = p.reset_index(drop=True)
    flags = market_flags(m.index, m.cash, pd.Series([at], index=[k]), p)
    hp, hports, hcash = m.history()
    pos = m.index.index.get_indexer([at])[0]
    done = _exit_pos(m, hp.groupby("period").date.first())
    known = set(hp.groupby("period").date.first().index[done <= pos])
    # ml_ridge: fitted on grid 0's finished periods, applied to this cross-section
    tr = hp[hp.period.isin(known)]
    rules = rule_set(p, flags)
    rows = np.arange(len(p))
    weights = {}
    for r, (pick, _) in rules.items():
        if r == "ml_ridge":
            continue
        weights[r] = pick(k, rows, prev.get(r, {}))
    if tr.period.nunique() >= ML_MIN:
        byt = tr.groupby("period")
        F = np.column_stack([(byt[f].rank(pct=True) - 0.5).fillna(0.0).to_numpy() for f in ML_FEATURES])
        y = (byt.ret.rank(pct=True) - 0.5).to_numpy()
        with np.errstate(all="ignore"):
            beta = np.linalg.solve(F.T @ F + ML_LAMBDA * len(F) * np.eye(F.shape[1]), F.T @ y)
            Fn = np.column_stack([(p[f].rank(pct=True) - 0.5).fillna(0.0).to_numpy() for f in ML_FEATURES])
            p["ml_score"] = Fn @ beta
        sel = rows[p.ml_score.rank(pct=True).to_numpy() > 2 / 3]
        weights["ml_ridge"] = _equal(p.ticker.to_numpy(), sel)
    else:
        p["ml_score"] = np.nan
        weights["ml_ridge"] = _equal(p.ticker.to_numpy(), rows)
    # best_past: the rule with the best t over grid 0's last 60 finished periods
    order = sorted(known)
    names = [r for r in RULES if r != "best_past"]
    base = hports["universo"].reindex(order)
    c = hcash.reindex(order).to_numpy()
    x = base.net.to_numpy() - c
    Y = np.column_stack([hports[r].net.reindex(order).to_numpy() - c for r in names])
    lo = max(0, len(order) - BEST_WINDOW)
    t = _window_t(x, Y, lo, len(order)) if len(order) - lo >= BEST_MIN else np.full(len(names), np.nan)
    follow = names[int(np.nanargmax(t))] if np.isfinite(t).any() else "universo"
    weights["best_past"] = dict(weights.get(follow, _equal(p.ticker.to_numpy(), rows)))
    tick = p.ticker.to_numpy()
    for r, w in weights.items():
        p["w_" + r] = [w.get(s, 0.0) for s in tick]
    p["rank_mom"] = p.mom.rank(ascending=False, method="first").astype(int)
    ma = float(m.index.rolling(200).mean().loc[at])
    state = {"market": m.name, "date": str(at.date()), "n": int(len(p)), "index": float(m.index.loc[at]),
             "index_ma200": ma, "index_vs_ma200": float(m.index.loc[at] / ma - 1.0), "best_past_follows": follow,
             **{f: (float(v.iloc[0]) if f == "voltarget" else bool(v.iloc[0])) for f, v in flags.items()}}
    return p, weights, state
