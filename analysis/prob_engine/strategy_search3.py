"""Third pre-registered batch (test 13): twenty-three methods, screened at
home and confirmed on markets never used.

Written and committed before the first run, like strategy_search.py (test
10) and strategy_search2.py (test 12). Every rule is reported in every
market, pass or fail.

Why two stages. Test 12 held four candidates to Holm's correction in the
market where each was found. With twenty-three rules in two home markets
that bar would be a t of about 3.3 for the best of them, out of reach for
a real gain of a few points a year over 15 to 23 years. So the home
market only chooses what is worth confirming, and the confirmation is held
to Holm's correction on data none of the rules has touched:
  Suécia -> Norway + Denmark + Finland, pooled ("Nórdicos")
  B3     -> Mexico + Chile, pooled ("América Latina")
The probability engine never used these five markets (markets.py). The
Nordic lists were used once, in December 2026, by active_rr's check of
rotation rules (Sharpe only); of the rules below only rot_mom was in it.

Rules, one setting each. A "third" is a third of the period's eligible
stocks by percentile rank, among those whose score is defined.
  Momentum
    mom            top third by 12-1 momentum: the close 21 sessions ago over
                   the close 252 sessions ago, minus one (tests 10 and 12)
    mom6           top third by 6-1 momentum: close 21 ago over close 126 ago
    mom_vol        top third by 12-1 momentum over the standard deviation of
                   the daily log returns of the last 252 sessions
    resid_mom      top third by residual momentum 12-1, as test 10: the
                   residuals of a 36-month regression on the market series,
                   summed over months 12 to 2, over their volatility
    high52         top third by the close over its highest close of 252
                   sessions (test 10)
    rot_mom        the 10 highest by 12-1 momentum; a stock held stays while
                   it is among the 20 highest (active_rr's Swedish rule)
    rot_mom_ma200  rot_mom while the market series is above its 200-session
                   average, else cash (active_rr's protected version)
  Low risk
    lowbeta        bottom third by beta, 252 sessions of daily log returns
                   against the market series (tests 10 and 12)
    lowvol         bottom third by the standard deviation of the daily log
                   returns of 252 sessions (test 10)
    lowivol        bottom third by the standard deviation over 252 sessions
                   of the daily residuals e = r - beta m, each day's beta
                   from the 252 sessions up to it, as lowbeta
    lowmax         bottom third by the largest daily gain of the last 21
                   sessions (test 10)
  Reversal
    strev          bottom third by the return of the last 21 sessions (test 10)
    ltrev          bottom third by the return from 756 to 252 sessions ago
  Seasonality
    season         top third by the mean return of the same 20 sessions one,
                   two and three years earlier (from the close 251, 503 and
                   755 sessions ago, 20 sessions each)
  Dividends
    divyield       top third by the dividends with ex-day in the last 252
                   sessions over the close (dividends.py)
  Trend
    above200       every stock whose close is above its 200-session average
                   (test 10)
    tendencia      active_rr's Brazilian filter without its breakout
                   trigger: close above the 200-session average, the 50
                   above the 200, the 126-session return above what cash
                   earned over the same sessions, and that return over (the
                   standard deviation of 126 daily returns x sqrt 126) at
                   1.0 or more
  Combinations
    lowbeta_mom    top 12-1 momentum third within the bottom beta third (test 12)
    mom_lowvol     top third by the mean of the percentile ranks of 12-1
                   momentum and of low volatility
    multi          top third by the mean of the ranks of 12-1 momentum, low
                   volatility and dividend yield
  Timing: every eligible stock, or cash
    ma200          the market series above its 200-session average (tests 10, 12)
    halloween      November to April (tests 10, 12)
    absmom         the market series' 252-session return above what cash
                   earned over the same sessions

Measure, as test 12: Jensen's alpha, the intercept of (r - c) = a + b (u - c)
over 20-session periods, where u is the equal-weight portfolio of every
eligible stock of the market (the yardstick) and c is cash; annualized by
252/20, the median of the 20 rebalance grids, with the t of the same
regression. Eligibility (777 sessions of history, beta and 12-1 momentum
defined), costs (0.55% round trip on turnover), 20-session holds entered at
the next close, cash at the local rate out of the market, and a rule that
picks nothing holding every eligible stock: all as test 12, so mom,
lowbeta, lowbeta_mom, ma200 and halloween repeat test 12's B3 and Swedish
numbers (a check of the code).

Markets
  B3              Ibovespa (calendar, market series), CDI as cash.
                  2011–2026; 2011–2018 and 2019–2026.
  Suécia          equal-weight index of the list (test 10's amendment),
                  Riksbank rate. 2003–2026; 2003–2010, 2011–2018, 2019–2026.
  Nórdicos        Norway (Oslo), Denmark (Copenhagen), Finland (Helsinki),
                  as one market. Every price is divided by the value of
                  local cash (3-month interbank rate for Norway and Denmark,
                  the ECB deposit rate for Finland; rates.py), so returns
                  are above local cash, the view of an investor who hedges
                  the currency, and cash earns zero. Calendar: the sessions
                  on which all three exchanges traded; market series: the
                  equal-weight index of the pooled stocks on that calendar.
                  2003–2026; 2003–2010, 2011–2018, 2019–2026.
  América Latina  Mexico and Chile, the same way (3-month interbank rates).
                  2003–2026; 2003–2010, 2011–2018, 2019–2026.
  Both pools start like Sweden, at the first rebalance on or after
  2003-03-01: the coverage below was counted first, nothing else.

Seen before. At home, eleven of the rules were run by earlier tests, with
raw alpha and cash at zero: lowvol, lowbeta, lowmax, strev, high52,
resid_mom, above200, ma200 and halloween (test 10, Sweden and the B3), mom
(tests 8, 9, 12) and lowbeta_mom (test 12). Their home numbers are known;
the pools are not, and the pools decide.

Pass mark, per candidate (a rule and a home market, 46 candidates):
  1. Screen, home market: the full-period median t at 1.65 or more, and
     alpha above zero in each sub-period. Lenient on purpose: it only
     decides what is confirmed. The five rules seen before at home run it
     like the others; their home numbers are known, which is why stage 2
     decides.
  2. Confirmation, on the home market's pool, for the candidates that
     passed the screen and only those: the pool's full-period median t
     passes Holm's correction at 5%, two-sided, over the number of
     candidates of that home market that passed the screen (a negative t
     never passes); and alpha above zero in each sub-period of the pool.
  A candidate passes when both hold. Every rule runs in every market and
  every number is reported; the pool numbers of rules that failed the
  screen are not used.

What a pass would and would not say. The Nordic markets move with Sweden
and Mexico and Chile with Brazil, so the confirmation is not independent of
the screen; a pass says the rule worked in a similar market the search did
not see. All lists are companies listed today (survivorship bias), which
favours buying past winners. Flat costs favour rules that trade small,
illiquid stocks; size and liquidity rules were left out for that reason.
Dividends are Yahoo's dividend column (dividends.py); where Yahoo misses a
dividend the yield is understated. For 33 of 428 stocks, nearly all paying
in another currency, Yahoo's adjusted close under-adjusts, so their total
return is understated in every test, this one included.

Data, counted before the pre-registration was committed (no returns were
computed). Stocks with 777 sessions of history at the start of 2004 and of
2026: Sweden 62 -> 106, the B3 17 -> 76 (42 in 2011), Nordic pool 79 -> 137
(Norway 57, Finland 43, Denmark 37 by the end), Latin American pool 51 -> 98
(Mexico 53, Chile 45). Without data on Yahoo, left out: Norway GOGL, SCHA,
XXL, CRAYN, RECSI, OLT; Denmark PER, SYDB; Finland OKDBV, STOCKA, KOJAMO;
Mexico ALFAA, ELEKTRA, GSANBORB-1, LALAB, GMXT; Chile SECURITY, AESANDES.
Dividend columns downloaded for every stock with prices (101 of 106 in
Sweden, 75 of 76 on the B3, 129 of 137 and 95 of 98 in the pools paid at
least one). Cash: the FRED monthly series end in November 2026 and the last
value is carried to today.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from statistics import NormalDist

import numpy as np
import pandas as pd

from analysis.prob_engine import dividends, markets, rates
from analysis.prob_engine import stage_rule_test as R
from analysis.prob_engine import strategy_search as S
from analysis.prob_engine import strategy_search2 as S2

HIST = S.HIST  # 777 sessions
MOM, SKIP = 252, 21
SCREEN_T = 1.65
ALPHA_LEVEL = 0.05
ROT_N, ROT_HOLD = 10, 20
POOL_PERIODS = {  # from the data coverage only (module docstring)
    pool: {"start": S2.OUT_START, "full": ("2003–2026", None, None), "split": S2.SE_SPLIT}
    for pool in ("Nórdicos", "América Latina")
}
MARKETS = {
    "B3": {"cash": "cdi", "start": None, "full": S2.MARKETS["B3"]["full"], "split": S2.MARKETS["B3"]["split"],
           "pool": "América Latina"},
    "Suécia": {"cash": "riksbank", "start": S2.OUT_START, "full": S2.MARKETS["Suécia"]["full"],
               "split": S2.SE_SPLIT, "pool": "Nórdicos"},
}
HOME = ("Suécia", "B3")
RULES = ("mom", "mom6", "mom_vol", "resid_mom", "high52", "rot_mom", "rot_mom_ma200",
         "lowbeta", "lowvol", "lowivol", "lowmax", "strev", "ltrev", "season", "divyield",
         "above200", "tendencia", "lowbeta_mom", "mom_lowvol", "multi", "ma200", "halloween", "absmom")
FAMILY = {
    "mom": "Momento", "mom6": "Momento", "mom_vol": "Momento", "resid_mom": "Momento", "high52": "Momento",
    "rot_mom": "Momento", "rot_mom_ma200": "Momento",
    "lowbeta": "Baixo risco", "lowvol": "Baixo risco", "lowivol": "Baixo risco", "lowmax": "Baixo risco",
    "strev": "Reversão", "ltrev": "Reversão", "season": "Sazonalidade", "divyield": "Dividendos",
    "above200": "Tendência", "tendencia": "Tendência",
    "lowbeta_mom": "Combinação", "mom_lowvol": "Combinação", "multi": "Combinação",
    "ma200": "Entrar e sair", "halloween": "Entrar e sair", "absmom": "Entrar e sair",
}
LABELS = {
    "universo": "Todas as ações (régua)",
    "mom": "Momento 12-1",
    "mom6": "Momento 6-1",
    "mom_vol": "Momento 12-1 por volatilidade",
    "resid_mom": "Momento residual",
    "high52": "Perto da máxima de 52 semanas",
    "rot_mom": "Rotação: 10 de maior momento",
    "rot_mom_ma200": "Rotação com média de 200 do índice",
    "lowbeta": "Beta baixo",
    "lowvol": "Volatilidade baixa",
    "lowivol": "Volatilidade própria baixa",
    "lowmax": "Sem dias de bilhete (MAX baixo)",
    "strev": "Perdedoras do último mês",
    "ltrev": "Perdedoras de 3 anos",
    "season": "Mesmo mês em anos anteriores",
    "divyield": "Dividendos altos",
    "above200": "Acima da própria média de 200",
    "tendencia": "Tendência (filtro do painel antigo)",
    "lowbeta_mom": "Beta baixo + momento",
    "mom_lowvol": "Momento + volatilidade baixa",
    "multi": "Momento + vol. baixa + dividendos",
    "ma200": "Índice acima da média de 200",
    "halloween": "Novembro a abril",
    "absmom": "Índice subiu mais que o caixa em 12 meses",
}
DETAIL = {
    "mom": "terço com maior retorno de 12 meses, sem o último mês",
    "mom6": "terço com maior retorno de 6 meses, sem o último mês",
    "mom_vol": "terço com maior momento 12-1 dividido pela volatilidade de 1 ano",
    "resid_mom": "terço com maior momento de 12 meses depois de tirar o efeito do mercado",
    "high52": "terço com o preço mais perto da máxima de 1 ano",
    "rot_mom": "10 ações de maior momento 12-1; quem já está fica enquanto estiver entre as 20",
    "rot_mom_ma200": "a rotação, só com o índice acima da média de 200 dias; senão caixa",
    "lowbeta": "terço que menos acompanha o mercado (beta de 1 ano)",
    "lowvol": "terço que menos oscila (1 ano)",
    "lowivol": "terço que menos oscila por conta própria, sem o mercado (1 ano)",
    "lowmax": "terço cuja maior alta diária do último mês foi a menor",
    "strev": "terço que mais caiu no último mês",
    "ltrev": "terço que mais caiu entre 3 anos e 1 ano atrás",
    "season": "terço que mais subiu nestas mesmas semanas nos 3 anos anteriores",
    "divyield": "terço com maior dividendo pago em 1 ano sobre o preço",
    "above200": "toda ação com preço acima da sua média de 200 dias",
    "tendencia": "preço acima da média de 200, média de 50 acima da de 200, 6 meses acima do caixa com força",
    "lowbeta_mom": "terço de maior momento dentro do terço de beta baixo",
    "mom_lowvol": "terço com a melhor nota média de momento e de volatilidade baixa",
    "multi": "terço com a melhor nota média de momento, volatilidade baixa e dividendos",
    "ma200": "todas as ações com o índice acima da média de 200 dias; senão caixa",
    "halloween": "todas as ações de novembro a abril; senão caixa",
    "absmom": "todas as ações quando o índice rendeu mais que o caixa em 12 meses; senão caixa",
}
CURVES = RULES


def load_market(name: str, refresh: bool = False):
    """(assets, market series, cash index, skipped) of a home market or pool,
    prices kept from 2000."""
    if name in MARKETS:
        return S2.load_market(name, refresh)
    assets, index, skipped = markets.load_pool(name, refresh=refresh, start=S.PRICES_FROM)
    return assets, index, pd.Series(1.0, index=index.index), skipped


def _on(series: pd.Series, dates: pd.Index) -> pd.Series:
    """`series` on `dates`, the last value carried over."""
    return series.reindex(series.index.union(dates)).ffill().reindex(dates)


def stock_signals(c: pd.Series, lidx: pd.Series, cash: pd.Series, yld: pd.Series | None) -> pd.DataFrame:
    """Every score of one stock on each of its bars, from closes up to that bar."""
    c = c.astype(float)
    r = np.log(c).diff()
    simple = c.pct_change()
    m = _on(lidx, c.index).diff()
    mp = MOM - 12
    beta = r.rolling(MOM, min_periods=mp).cov(m) / m.rolling(MOM, min_periods=mp).var()
    e = r - beta * m
    vol = r.rolling(MOM, min_periods=mp).std()
    mom = c.shift(SKIP) / c.shift(MOM) - 1.0
    ma50 = c.rolling(50, min_periods=40).mean()
    ma200 = c.rolling(200, min_periods=160).mean()
    cv = _on(cash, c.index)
    mom126 = c / c.shift(126) - 1.0
    score126 = mom126 / (simple.rolling(126, min_periods=100).std() * math.sqrt(126))
    season = sum(c.shift(252 * k - 21) / c.shift(252 * k - 1) - 1.0 for k in (1, 2, 3)) / 3.0
    return pd.DataFrame({
        "date": c.index,
        "beta": beta.to_numpy(),
        "mom": mom.to_numpy(),
        "mom6": (c.shift(SKIP) / c.shift(126) - 1.0).to_numpy(),
        "vol": vol.to_numpy(),
        "mom_vol": (mom / vol).to_numpy(),
        "resid_mom": S.residual_momentum(r, m).to_numpy(),
        "ivol": e.rolling(MOM, min_periods=mp).std().to_numpy(),
        "high52": (c / c.rolling(MOM).max()).to_numpy(),
        "maxret": simple.rolling(SKIP).max().to_numpy(),
        "strev": (c / c.shift(SKIP) - 1.0).to_numpy(),
        "ltrev": (c.shift(252) / c.shift(756) - 1.0).to_numpy(),
        "season": season.to_numpy(),
        "divyield": (_on(yld, c.index).to_numpy() if yld is not None else np.full(len(c), np.nan)),
        "above200": (c > c.rolling(200).mean()).to_numpy(),
        "tendencia": ((c > ma200) & (ma50 > ma200) & (mom126 > cv / cv.shift(126) - 1.0) & (score126 >= 1.0)).to_numpy(),
        "age": np.arange(len(c)),
    })


def signal_frame(assets: dict, index: pd.Series, cash: pd.Series, yields: dict) -> pd.DataFrame:
    lidx = np.log(index.astype(float))
    rows = []
    for t, a in assets.items():
        if a.cls != "equity" or t.startswith("^"):
            continue
        f = stock_signals(a.px["Close"], lidx, cash, yields.get(t))
        f.insert(0, "ticker", t)
        rows.append(f)
    return pd.concat(rows, ignore_index=True)


def eligible(p: pd.DataFrame, sig: pd.DataFrame) -> pd.DataFrame:
    """As test 12: 777 sessions of history, beta and 12-1 momentum defined."""
    q = p.merge(sig, on=["ticker", "date"], how="left")
    q = q[(q.age >= HIST) & np.isfinite(q.beta) & np.isfinite(q.mom)]
    return q.reset_index(drop=True)


def market_flags(index: pd.Series, cash: pd.Series, dates: pd.Series) -> dict[str, pd.Series]:
    """Per period: market series above its 200-session average, November to
    April, and the series' 252-session return above cash's."""
    ma = index.rolling(200).mean()
    cv = _on(cash, index.index)
    absm = (index / index.shift(MOM)) > (cv / cv.shift(MOM))
    d = dates.to_numpy()
    return {
        "ma200": pd.Series(index.reindex(d).to_numpy() > ma.reindex(d).to_numpy(), index=dates.index),
        "halloween": pd.Series(pd.DatetimeIndex(d).month.isin([11, 12, 1, 2, 3, 4]), index=dates.index),
        "absmom": pd.Series(absm.reindex(d).fillna(False).to_numpy(dtype=bool), index=dates.index),
    }


def masks(p: pd.DataFrame) -> dict[str, np.ndarray]:
    """Stock masks of the rules that pick a set of stocks each period."""
    by = p.groupby("period")

    def pct(col, ascending=True):
        return by[col].rank(pct=True, ascending=ascending)

    top = lambda col: (pct(col) > 2 / 3).to_numpy()
    bottom = lambda col: (pct(col) <= 1 / 3).to_numpy()
    low = pct("beta") <= 1 / 3
    rm_low = p[low].groupby("period").mom.rank(pct=True).reindex(p.index)
    q = p.assign(ml=(pct("mom") + pct("vol", ascending=False)) / 2.0,
                 mlv=(pct("mom") + pct("vol", ascending=False) + pct("divyield")) / 3.0)
    byq = q.groupby("period")
    return {
        "mom": top("mom"), "mom6": top("mom6"), "mom_vol": top("mom_vol"), "resid_mom": top("resid_mom"),
        "high52": top("high52"),
        "lowbeta": low.to_numpy(), "lowvol": bottom("vol"), "lowivol": bottom("ivol"), "lowmax": bottom("maxret"),
        "strev": bottom("strev"), "ltrev": bottom("ltrev"), "season": top("season"), "divyield": top("divyield"),
        "above200": p.above200.fillna(False).to_numpy(dtype=bool),
        "tendencia": p.tendencia.fillna(False).to_numpy(dtype=bool),
        "lowbeta_mom": (low & (rm_low > 2 / 3)).to_numpy(),
        "mom_lowvol": (byq.ml.rank(pct=True) > 2 / 3).to_numpy(),
        "multi": (byq.mlv.rank(pct=True) > 2 / 3).to_numpy(),
    }


def rotation_pick(mom: np.ndarray, tick: np.ndarray, rows: np.ndarray, held: set) -> np.ndarray:
    """rot_mom on one period: keep held stocks ranked within ROT_HOLD, fill to
    ROT_N with the best of the rest."""
    m = mom[rows]
    ok = np.isfinite(m)
    order = rows[ok][np.argsort(-m[ok], kind="stable")]
    keep = [i for i in order[:ROT_HOLD] if tick[i] in held]
    for i in order:
        if len(keep) >= ROT_N:
            break
        if i not in keep:
            keep.append(i)
    return np.array(sorted(keep), dtype=int)


def portfolio(p: pd.DataFrame, groups: list, pick, invested: pd.Series | None, cash: pd.Series) -> pd.DataFrame:
    """Per-period net return, as strategy_search2.portfolio, with the stock
    choice as a function of (rows of the period, stocks held before)."""
    ret, tick = p.ret.to_numpy(), p.ticker.to_numpy()
    prev: dict[str, float] = {}
    out = []
    for k, rows in groups:
        on = True if invested is None else bool(invested.get(k, True))
        c = float(cash.loc[k])
        if on:
            sel = pick(rows, set(prev))
            if len(sel) == 0:
                sel = rows
            w = {t: 1.0 / len(sel) for t in tick[sel]}
            gross = float(ret[sel].mean())
        else:
            w, gross = {}, c
        turnover = sum(abs(w.get(t, 0.0) - prev.get(t, 0.0)) for t in set(w) | set(prev))
        prev = w
        out.append({"period": k, "date": p.date.iat[rows[0]], "gross": gross, "cash": c,
                    "net": gross - turnover * R.COST_ONE_WAY, "turnover": turnover, "on": on, "n": len(w)})
    return pd.DataFrame(out).set_index("period")


def rule_set(p: pd.DataFrame, flags: dict) -> dict:
    """{rule: (pick, invested)} for every rule and the yardstick."""
    mk = masks(p)
    mom, tick = p.mom.to_numpy(), p.ticker.to_numpy()
    by_mask = lambda m: (lambda rows, held: rows[m[rows]])
    allm = lambda rows, held: rows
    rot = lambda rows, held: rotation_pick(mom, tick, rows, held)
    out = {"universo": (allm, None)}
    for r in RULES:
        if r in mk:
            out[r] = (by_mask(mk[r]), None)
    out["rot_mom"] = (rot, None)
    out["rot_mom_ma200"] = (rot, flags["ma200"])
    for r in ("ma200", "halloween", "absmom"):
        out[r] = (allm, flags[r])
    return {k: out[k] for k in ("universo",) + RULES}


def periods_of(name: str) -> tuple:
    cfg = MARKETS.get(name) or POOL_PERIODS[name]
    return cfg["split"] + (cfg["full"],), cfg["start"]


def study(name: str, assets: dict, index: pd.Series, cash_index: pd.Series, yields: dict):
    """Per-grid metrics of every rule and period of one market, each rule's
    excess over the yardstick year by year, and growth curves."""
    sig = signal_frame(assets, index, cash_index, yields)
    periods, start = periods_of(name)
    rows, years, curves = [], [], []
    for off in range(R.HOLD):
        dates = R.rebalance_dates(index, start=start or R.START, offset=off)
        p = eligible(R.panel(assets, "equity", index, dates), sig)
        groups = sorted(p.groupby("period").indices.items())
        cash = pd.Series(rates.period_cash(cash_index, index.index, dates, R.HOLD), index=np.arange(len(dates)))
        flags = market_flags(index, cash_index, p.groupby("period").date.first())
        ports = {k: portfolio(p, groups, pick, inv, cash) for k, (pick, inv) in rule_set(p, flags).items()}
        base = ports["universo"]
        for rule, d in ports.items():
            for lab, s, e in periods:
                sel = S._between(d, s, e)
                u = base.net.reindex(sel.index).to_numpy()
                rows.append({"market": name, "offset": off, "period": lab, "strategy": rule,
                             "n": float(sel.n[sel.on].median()) if sel.on.any() else 0.0,
                             "turnover": float(sel.turnover.mean()), "invested": float(sel.on.mean()),
                             **S2.metrics(sel.net.to_numpy(), u, sel.cash.to_numpy())})
            value = np.concatenate([[1.0], np.cumprod(1 + d.net.to_numpy())[:-1]])
            curves.append(pd.DataFrame({"market": name, "offset": off, "strategy": rule,
                                        "date": d.date.to_numpy(), "value": value}))
            ex = d.net - base.net.reindex(d.index)
            for y, v in ex.groupby(d.date.dt.year):
                years.append({"market": name, "offset": off, "strategy": rule, "year": int(y), "excess": float(v.sum())})
    return pd.DataFrame(rows), pd.DataFrame(years), pd.concat(curves, ignore_index=True)


def table(grid: pd.DataFrame) -> pd.DataFrame:
    """Medians across the 20 grids, with the range of alpha."""
    g = grid.groupby(["market", "period", "strategy"], sort=False)
    out = g.agg(alpha_med=("alpha", "median"), alpha_min=("alpha", "min"), alpha_max=("alpha", "max"),
                alpha_t_med=("alpha_t", "median"), alpha_pos_share=("alpha", lambda x: float((x > 0).mean())),
                alpha_raw_med=("alpha_raw", "median"), alpha_raw_t_med=("alpha_raw_t", "median"),
                vs_med=("vs", "median"), vs_t_med=("vs_t", "median"), beta=("beta", "median"),
                cagr=("cagr", "median"), vol=("vol", "median"), sharpe=("sharpe", "median"),
                max_dd=("max_dd", "median"), cash=("cash", "median"), turnover=("turnover", "median"),
                invested=("invested", "median"), n_med=("n", "median"), grids=("alpha", "size")).reset_index()
    out["label"] = out.strategy.map(LABELS)
    out["family"] = out.strategy.map(FAMILY).fillna("")
    return out


def verdict(tab: pd.DataFrame) -> pd.DataFrame:
    """The pass mark of the module docstring, candidate by candidate."""
    t = tab.set_index(["market", "period", "strategy"])

    def get(market, period, rule, col):
        key = (market, period, rule)
        return float(t.loc[key, col]) if key in t.index else np.nan

    rows = []
    for home in HOME:
        cfg, pool = MARKETS[home], MARKETS[home]["pool"]
        pcfg = POOL_PERIODS[pool]
        full, pfull = cfg["full"][0], pcfg["full"][0]
        screen = {}
        for rule in RULES:
            sub = {lab: get(home, lab, rule, "alpha_med") for lab, _, _ in cfg["split"]}
            tt = get(home, full, rule, "alpha_t_med")
            screen[rule] = (tt, sub, bool(tt >= SCREEN_T) and all(v > 0 for v in sub.values()))
        surv = [r for r in RULES if screen[r][2]]
        pt = {r: get(pool, pfull, r, "alpha_t_med") for r in RULES}
        h = S.holm({r: S.p_two_sided(pt[r]) if pt[r] > 0 else 1.0 for r in surv}, ALPHA_LEVEL) if surv else {}
        for rule in RULES:
            tt, sub, ok = screen[rule]
            psub = {lab: get(pool, lab, rule, "alpha_med") for lab, _, _ in pcfg["split"]}
            thr, ph = h.get(rule, (np.nan, False))
            psub_ok = all(v > 0 for v in psub.values())
            rows.append({
                "candidate": f"{rule}_{'se' if home == 'Suécia' else 'b3'}", "rule": rule, "label": LABELS[rule],
                "family": FAMILY[rule], "detail": DETAIL[rule], "market": home, "period": full,
                "alpha": get(home, full, rule, "alpha_med"), "t": tt,
                "sub": " · ".join(f"{lab}: {v * 100:+.1f}%" for lab, v in sub.items()),
                "pass_screen": ok, "survivors": len(surv), "pool": pool, "pool_period": pfull,
                "alpha_pool": get(pool, pfull, rule, "alpha_med"), "t_pool": pt[rule],
                "p_pool": S.p_two_sided(pt[rule]), "holm_threshold": thr,
                "t_needed": float(NormalDist().inv_cdf(1 - thr / 2)) if np.isfinite(thr) else np.nan,
                "pool_sub": " · ".join(f"{lab}: {v * 100:+.1f}%" for lab, v in psub.items()),
                "pass_holm": bool(ok and ph), "pass_pool_periods": bool(ok and psub_ok),
                "passed": bool(ok and ph and psub_ok),
            })
    return pd.DataFrame(rows)


def years_table(years: pd.DataFrame) -> pd.DataFrame:
    y = years[years.strategy != "universo"]
    return y.groupby(["market", "strategy", "year"]).excess.median().reset_index()


def yields_for(assets: dict) -> dict[str, pd.Series]:
    got = dividends.load(list(assets))
    return {t: dividends.trailing_yield(df) for t, df in got.items()}


def run(out: Path, refresh: bool = False) -> dict[str, pd.DataFrame]:
    """Every market, every rule; writes the tables to `out` as CSV."""
    grids, years, curves, skipped = [], [], [], []
    for name in HOME + tuple(POOL_PERIODS):
        assets, index, cash, skip = load_market(name, refresh)
        skipped += [{"market": name, "ticker": k, "reason": v} for k, v in sorted(skip.items())]
        g, y, c = study(name, assets, index, cash, yields_for(assets))
        grids.append(g)
        years.append(y)
        curves.append(c)
        print(f"{name}: {len(assets)} ações, {g.groupby('offset').size().iloc[0]} linhas por grade", flush=True)
    grid = pd.concat(grids, ignore_index=True)
    tab = table(grid)
    out_tabs = {"table": tab, "verdict": verdict(tab), "years": years_table(pd.concat(years, ignore_index=True)),
                "curves": S.curve_table(pd.concat(curves, ignore_index=True)), "grid": grid,
                "skipped": pd.DataFrame(skipped, columns=["market", "ticker", "reason"])}
    out.mkdir(parents=True, exist_ok=True)
    for k, v in out_tabs.items():
        v.to_csv(out / f"{k}.csv", index=False)
    return out_tabs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="output/strategy_search3")
    ap.add_argument("--refresh", action="store_true", help="download prices and rates again")
    args = ap.parse_args()
    tabs = run(Path(args.out), args.refresh)
    pd.set_option("display.width", 220)
    v = tabs["verdict"]
    print(v[["candidate", "alpha", "t", "pass_screen", "alpha_pool", "t_pool", "t_needed", "passed"]].to_string())
    print(json.dumps({"out": args.out}))


if __name__ == "__main__":
    main()


def today(name: str) -> tuple[pd.DataFrame, dict]:
    """For the dashboards, not part of the test: every eligible stock's scores
    at the market's last close and whether each rule would hold it in a new
    portfolio formed today (column in_<rule>; rot_mom: the 10 best, and a
    stock already held stays while its momentum rank is 20 or better), and
    the market's timing flags."""
    assets, index, cash, _ = load_market(name)
    sig = signal_frame(assets, index, cash, yields_for(assets))
    last = index.index[-1]
    p = sig[(sig.date == last) & (sig.age >= HIST) & np.isfinite(sig.beta) & np.isfinite(sig.mom)].copy()
    p["period"] = 0
    p = p.reset_index(drop=True)
    mk = masks(p)
    p["rank_mom"] = p.mom.rank(ascending=False, method="first").astype(int)
    flags = market_flags(index, cash, pd.Series([last]))
    on = {k: bool(v.iloc[0]) for k, v in flags.items()}
    for r in RULES:  # in_<rule>: the scores keep their own names
        if r in mk:
            p["in_" + r] = mk[r]
    p["in_rot_mom"] = p.rank_mom <= ROT_N
    p["in_rot_mom_ma200"] = p.in_rot_mom & on["ma200"]
    for r in ("ma200", "halloween", "absmom"):
        p["in_" + r] = on[r]
    ma = float(index.rolling(200).mean().iloc[-1])
    state = {"market": name, "date": str(last.date()), "n": int(len(p)), "index": float(index.iloc[-1]),
             "index_ma200": ma, "index_vs_ma200": float(index.iloc[-1] / ma - 1.0), **on}
    return p, state
