"""Is there a price-based rule that works on the Swedish market?

Searching many rules and keeping the best one finds luck, so the list, the
measure and the pass mark were fixed before the first run, and every rule is
reported, pass or fail.

Candidates: one setting each, as published, using only prices and the index.
  lowvol     lowest third of 252-session volatility            Blitz & van Vliet (2007)
  lowbeta    lowest third of 252-session beta to the index     Frazzini & Pedersen (2014), long leg
  lowmax     lowest third of the largest daily gain of the
             last 21 sessions ("lottery" stocks avoided)       Bali, Cakici & Whitelaw (2011)
  rev1m      lowest third of the last-21-session return        Jegadeesh (1990)
  high52     top third of close / highest close of 252 sessions  George & Hwang (2004)
  resmom     top third of residual momentum 12-1: residuals of
             a 36-month regression on the index, summed over
             months 12 to 2 and divided by their volatility    Blitz, Huij & Martens (2011)
  trend      stocks above their 200-session average            absolute trend
  ma200      all stocks while the index closes above its
             200-session average, cash otherwise               Faber (2007)
  halloween  all stocks from November to April, cash from
             May to October                                    Bouman & Jacobsen (2002)

Yardstick: stage_rule_test's (equal weight, 20-session holds entered the
session after the signal, 0.55% round trip on turnover, all 20 rebalance
grids). Eligible stocks need 777 sessions of history (the 36-month regression
plus the skipped month), the same for every rule, so in Sweden the test starts
in 2003. Cash earns zero, which is against ma200 and halloween.

Index (amended before any result was seen: the first run stopped on it): on
Yahoo Finance the OMXS30 starts in 2010, so for Sweden the market series is
the equal-weight average of the listed stocks (sweden.equal_weight_index),
used for the calendar, beta, residuals and the ma200 rule. It shares the
list's survivorship. A run from 2011 with the real OMXS30 is reported
alongside as a check.

Measure: alpha against the equal-weight portfolio of all eligible stocks
(per-period r = a + b*u, a annualized, with its t), because several rules
take less risk (lower volatility, cash part of the time). Raw excess return,
Sharpe and max drawdown are reported too.

Pass mark, all three:
  1. Sweden 2003–2026, median t of the 20 grids, passes Holm's correction for
     9 rules at 5% (two-sided): the smallest p must be under 0.05/9, the next
     under 0.05/8, and so on, stopping at the first that fails.
  2. Alpha above zero in each Swedish period: 2003–2010, 2011–2018, 2019–2026.
  3. Alpha above zero on the B3 in 2011–2026 (the same code, another market).

Survivorship: both lists are companies listed today. That favours rules that
buy past losers or volatile stocks (the ones that later sank are missing), so
rev1m and lottery-like stocks look better than they were, and lowvol/lowmax
look worse.
"""

from __future__ import annotations

import math
from statistics import NormalDist

import numpy as np
import pandas as pd

from analysis.prob_engine import stage_rule_test as R
from analysis.prob_engine.data import MARKET_TICKER, default_universe, load_prices
from analysis.prob_engine.engine import prepare_asset
from analysis.prob_engine.features import clean_ohlcv

PRICES_FROM = "2000-01-01"  # the engine keeps prices from 2010; the 36-month window needs more
SE_START = "2003-03-01"  # first month with 777 sessions behind the stocks listed since 2000
REG = 756  # 36-month regression for residual momentum
SKIP = 21
MOM = 252
HIST = REG + SKIP
ALPHA_LEVEL = 0.05
SIGNALS = ("vol", "beta", "maxret", "rev", "high52", "resmom", "dist200")
RULES = ("lowvol", "lowbeta", "lowmax", "rev1m", "high52", "resmom", "trend", "ma200", "halloween")
LABELS = {
    "universo": "Todas as ações (régua)",
    "lowvol": "Baixa volatilidade",
    "lowbeta": "Beta baixo",
    "lowmax": "Sem ações-loteria",
    "rev1m": "Reversão de 1 mês",
    "high52": "Perto da máxima de 52 semanas",
    "resmom": "Momento residual 12-1",
    "trend": "Acima da média de 200 pregões",
    "ma200": "Índice acima da média de 200 (senão caixa)",
    "halloween": "Novembro a abril (senão caixa)",
}
DETAIL = {
    "lowvol": "terço com menor volatilidade em 252 pregões",
    "lowbeta": "terço com menor beta ao índice em 252 pregões",
    "lowmax": "terço com menor alta diária nos últimos 21 pregões",
    "rev1m": "terço que mais caiu nos últimos 21 pregões",
    "high52": "terço mais perto da máxima de 252 pregões",
    "resmom": "terço com maior momento 12-1 descontado o índice",
    "trend": "ações com fechamento acima da média de 200 pregões",
    "ma200": "todas as ações quando o índice está acima da média de 200; senão caixa",
    "halloween": "todas as ações de novembro a abril; caixa de maio a outubro",
}
SE_PERIODS = (("2003–2010", None, "2011-01-01"), ("2011–2018", "2011-01-01", R.SPLIT),
              ("2019–2026", R.SPLIT, None), ("2003–2026", None, None))
B3_PERIODS = (("2011–2018", None, R.SPLIT), ("2019–2026", R.SPLIT, None), ("2011–2026", None, None))
OMX_PERIODS = (("2013–2018", None, R.SPLIT), ("2019–2026", R.SPLIT, None), ("2013–2026", None, None))
OMX_START = "2011-01-01"  # the OMXS30 starts in 2010; with 36 months of it, signals exist from 2013
CURVES = ("universo", "lowbeta")
SE_FULL = "2003–2026"
B3_FULL = "2011–2026"


def load_b3(start: str = PRICES_FROM) -> tuple[dict, pd.Series]:
    """The GA universe's stocks and the Ibovespa, with prices kept from `start`."""
    tickers = default_universe()
    raw = load_prices(tickers + [MARKET_TICKER])
    ibov = clean_ohlcv(raw[MARKET_TICKER], MARKET_TICKER, start)[0]["Close"]
    assets = {}
    for t in tickers:
        if t in raw:
            a = prepare_asset(t, raw[t], {"b3": ibov}, start)
            if a is not None and a.cls == "equity":
                assets[t] = a
    return assets, ibov


def load_se(start: str = PRICES_FROM) -> tuple[dict, pd.Series, pd.Series]:
    """Swedish stocks from `start`, their equal-weight index (the market
    series of the search) and the OMXS30 (from 2010, for the check)."""
    from analysis.prob_engine import sweden
    assets, omx, _ = sweden.load_sweden(start=start)
    return assets, sweden.equal_weight_index(assets), omx


def signal_frame(assets: dict, index: pd.Series, cls: str = "equity",
                 beta_windows: tuple[int, ...] = ()) -> pd.DataFrame:
    """Every signal at every bar of every stock, from prices up to that close.
    `beta_windows` adds beta over other windows (beta_<n>), for the checks."""
    lidx = np.log(index.astype(float))
    rows = []
    for t, a in assets.items():
        if a.cls != cls or t.startswith("^"):
            continue
        c = a.px["Close"].astype(float)
        r = np.log(c).diff()
        m = lidx.reindex(c.index).ffill().diff()
        d = pd.DataFrame({"ticker": t, "date": c.index})
        d["vol"] = r.rolling(MOM, min_periods=MOM - 12).std().to_numpy()
        d["beta"] = (r.rolling(MOM, min_periods=MOM - 12).cov(m) / m.rolling(MOM, min_periods=MOM - 12).var()).to_numpy()
        d["maxret"] = c.pct_change().rolling(SKIP).max().to_numpy()
        d["rev"] = (c / c.shift(SKIP) - 1.0).to_numpy()
        d["high52"] = (c / c.rolling(MOM).max()).to_numpy()
        d["dist200"] = (c / c.rolling(200).mean() - 1.0).to_numpy()
        d["resmom"] = residual_momentum(r, m).to_numpy()
        for w in beta_windows:
            mp = int(w * 0.95)
            d[f"beta_{w}"] = (r.rolling(w, min_periods=mp).cov(m) / m.rolling(w, min_periods=mp).var()).to_numpy()
        rows.append(d)
    return pd.concat(rows, ignore_index=True)


def residual_momentum(r: pd.Series, m: pd.Series, reg: int = REG, mom: int = MOM, skip: int = SKIP) -> pd.Series:
    """Sum of the residuals of r on m over sessions t-mom+1 .. t-skip, divided by
    their standard deviation. Alpha and beta come from the `reg` sessions
    ending at t-skip, so the sum is not zero by construction."""
    r1, m1 = r.shift(skip), m.shift(skip)
    b = r1.rolling(reg).cov(m1) / m1.rolling(reg).var()
    a = r1.rolling(reg).mean() - b * m1.rolling(reg).mean()
    n = mom - skip
    sr, sm = r1.rolling(n).sum(), m1.rolling(n).sum()
    srr, smm, srm = (r1 * r1).rolling(n).sum(), (m1 * m1).rolling(n).sum(), (r1 * m1).rolling(n).sum()
    e = sr - n * a - b * sm
    ee = srr + n * a * a + b * b * smm - 2 * a * sr - 2 * b * srm + 2 * a * b * sm
    var = (ee - e * e / n) / (n - 1)
    return e / np.sqrt(var.where(var > 0))


def make_prep(sig: pd.DataFrame):
    cols = list(SIGNALS)

    def prep(p: pd.DataFrame) -> pd.DataFrame:
        q = p.merge(sig, on=["ticker", "date"], how="left")
        q = q[np.isfinite(q[cols]).all(axis=1)]
        return q.reset_index(drop=True)

    return prep


def rules(p: pd.DataFrame, index: pd.Series) -> dict[str, tuple[pd.Series, pd.Series | None]]:
    """(stock mask, invested flag per period or None) for every rule."""
    rank = lambda col: p.groupby("period")[col].rank(pct=True)  # noqa: E731
    allm = pd.Series(True, index=p.index)
    dates = p.groupby("period").date.first()
    ma = index.rolling(200).mean()
    above = pd.Series(index.reindex(dates).to_numpy() > ma.reindex(dates).to_numpy(), index=dates.index)
    winter = pd.Series(dates.dt.month.isin([11, 12, 1, 2, 3, 4]).to_numpy(), index=dates.index)
    return {
        "universo": (allm, None),
        "lowvol": (rank("vol") <= 1 / 3, None),
        "lowbeta": (rank("beta") <= 1 / 3, None),
        "lowmax": (rank("maxret") <= 1 / 3, None),
        "rev1m": (rank("rev") <= 1 / 3, None),
        "high52": (rank("high52") > 2 / 3, None),
        "resmom": (rank("resmom") > 2 / 3, None),
        "trend": (p["dist200"] > 0, None),
        "ma200": (allm, above),
        "halloween": (allm, winter),
    }


def portfolio(p: pd.DataFrame, mask: pd.Series, invested: pd.Series | None = None) -> pd.DataFrame:
    """Per-period net return. Out of the market the portfolio is cash earning
    zero; leaving and coming back are turnover like any other trade. A rule
    that picks nothing holds every eligible stock, as in stage_rule_test."""
    prev: dict[str, float] = {}
    out = []
    for k in np.sort(p.period.unique()):
        g = p[p.period == k]
        on = True if invested is None else bool(invested.get(k, True))
        if on:
            sel = g[mask.loc[g.index]]
            if sel.empty:
                sel = g
            w = {t: 1.0 / len(sel) for t in sel.ticker}
            gross = float(sel.ret.mean())
        else:
            w, gross = {}, 0.0
        turnover = sum(abs(w.get(t, 0.0) - prev.get(t, 0.0)) for t in set(w) | set(prev))
        prev = w
        out.append({"period": k, "date": g.date.iloc[0], "gross": gross,
                    "net": gross - turnover * R.COST_ONE_WAY, "turnover": turnover, "on": on})
    return pd.DataFrame(out)


def alpha_t(r: np.ndarray, u: np.ndarray) -> tuple[float, float, float]:
    """OLS of r on u: (alpha per period, its t, beta)."""
    n = len(r)
    if n < 6 or np.var(u) == 0:
        return np.nan, np.nan, np.nan
    b = float(np.cov(r, u, ddof=1)[0, 1] / np.var(u, ddof=1))
    a = float(r.mean() - b * u.mean())
    e = r - a - b * u
    s2 = float(e @ e) / (n - 2)
    se = math.sqrt(s2 * (1.0 / n + u.mean() ** 2 / float(((u - u.mean()) ** 2).sum())))
    return a, (a / se if se > 1e-12 else np.nan), b


def metrics(r: np.ndarray, u: np.ndarray) -> dict:
    a, at, b = alpha_t(r, u)
    years = len(r) / R.PERIODS_PER_YEAR
    sd = r.std(ddof=1)
    return {"alpha": a * R.PERIODS_PER_YEAR, "alpha_t": at, "beta": b,
            "vs": float((r - u).mean() * R.PERIODS_PER_YEAR), "vs_t": R._t(r - u),
            "cagr": float(np.prod(1 + r) ** (1 / years) - 1) if years > 0 else np.nan,
            "vol": float(sd * math.sqrt(R.PERIODS_PER_YEAR)),
            "sharpe": float(r.mean() / sd * math.sqrt(R.PERIODS_PER_YEAR)) if sd > 0 else np.nan,
            "max_dd": R._max_dd(r)}


def _between(d: pd.DataFrame, start: str | None, end: str | None) -> pd.DataFrame:
    if start:
        d = d[d.date >= start]
    if end:
        d = d[d.date < end]
    return d


def study(assets: dict, index: pd.Series, market: str, start: str | None = None,
          periods=SE_PERIODS, cls: str = "equity") -> tuple[pd.DataFrame, pd.DataFrame]:
    """Per-grid metrics of every rule and period, and each rule's excess
    return over all stocks year by year (per grid)."""
    prep = make_prep(signal_frame(assets, index, cls))
    rows, years, curves = [], [], []
    for off in range(R.HOLD):
        dates = R.rebalance_dates(index, start=start or R.START, offset=off)
        p = prep(R.panel(assets, cls, index, dates))
        ports = {name: portfolio(p, m, inv) for name, (m, inv) in rules(p, index).items()}
        base = ports["universo"].set_index("period")
        for name, d in ports.items():
            d = d.set_index("period")
            for lab, s, e in periods:
                sel = _between(d, s, e)
                u = base.net.reindex(sel.index).to_numpy()
                rows.append({"market": market, "offset": off, "period": lab, "strategy": name,
                             "n": int(p[p.period.isin(sel.index)].groupby("period").size().median()),
                             "turnover": float(sel.turnover.mean()), "invested": float(sel.on.mean()),
                             **metrics(sel.net.to_numpy(), u)})
            if name in CURVES:
                value = np.concatenate([[1.0], np.cumprod(1 + d.net.to_numpy())[:-1]])
                curves.append(pd.DataFrame({"market": market, "offset": off, "strategy": name,
                                            "date": d.date.to_numpy(), "value": value}))
            ex = d.net - base.net.reindex(d.index)
            for y, v in ex.groupby(d.date.dt.year):
                years.append({"market": market, "offset": off, "strategy": name, "year": int(y), "excess": float(v.sum())})
    return pd.DataFrame(rows), pd.DataFrame(years), pd.concat(curves, ignore_index=True)


def curve_table(curves: pd.DataFrame) -> pd.DataFrame:
    """Growth of 1 at each month end, median across the 20 grids. Each grid's
    value is the one at its last rebalance in the month."""
    out = []
    for (mk, st), g in curves.groupby(["market", "strategy"], sort=False):
        w = g.pivot_table(index="date", columns="offset", values="value").sort_index()
        m = w.ffill().resample("ME").last().dropna()
        med = m.median(axis=1)
        out.append(pd.DataFrame({"market": mk, "strategy": st, "date": med.index, "value": (med / med.iloc[0]).to_numpy()}))
    return pd.concat(out, ignore_index=True)


def table(grid: pd.DataFrame) -> pd.DataFrame:
    """Medians across the 20 grids, with the range of alpha."""
    g = grid.groupby(["market", "period", "strategy"], sort=False)
    out = g.agg(alpha_med=("alpha", "median"), alpha_min=("alpha", "min"), alpha_max=("alpha", "max"),
                alpha_t_med=("alpha_t", "median"), alpha_pos_share=("alpha", lambda x: float((x > 0).mean())),
                vs_med=("vs", "median"), vs_t_med=("vs_t", "median"), beta=("beta", "median"),
                cagr=("cagr", "median"), vol=("vol", "median"), sharpe=("sharpe", "median"),
                max_dd=("max_dd", "median"), turnover=("turnover", "median"), invested=("invested", "median"),
                n_med=("n", "median"), grids=("alpha", "size")).reset_index()
    out["label"] = out.strategy.map(LABELS)
    return out


def p_two_sided(t: float) -> float:
    return float(math.erfc(abs(t) / math.sqrt(2))) if np.isfinite(t) else 1.0


def holm(pvals: dict[str, float], level: float = ALPHA_LEVEL) -> dict[str, tuple[float, bool]]:
    """Holm step-down: (threshold each p was held to, passed)."""
    order = sorted(pvals, key=pvals.get)
    m = len(order)
    out, going = {}, True
    for i, k in enumerate(order):
        thr = level / (m - i)
        ok = going and pvals[k] <= thr
        going = ok
        out[k] = (thr, ok)
    return out


def verdict(tab: pd.DataFrame) -> pd.DataFrame:
    """The pass mark of the module docstring, rule by rule."""
    se = tab[tab.market == "Suécia"].set_index(["period", "strategy"])
    b3 = tab[tab.market == "B3"].set_index(["period", "strategy"])
    t_full = {s: float(se.loc[(SE_FULL, s), "alpha_t_med"]) for s in RULES}
    h = holm({s: p_two_sided(t) if t > 0 else 1.0 for s, t in t_full.items()})
    rows = []
    for s in RULES:
        sub = [float(se.loc[(lab, s), "alpha_med"]) for lab, _, _ in SE_PERIODS[:3]]
        b3a = float(b3.loc[(B3_FULL, s), "alpha_med"]) if (B3_FULL, s) in b3.index else np.nan
        c1, c2, c3 = h[s][1], all(x > 0 for x in sub), bool(b3a > 0)
        rows.append({"strategy": s, "label": LABELS[s], "detail": DETAIL[s],
                     "alpha_se": float(se.loc[(SE_FULL, s), "alpha_med"]), "t_se": t_full[s],
                     "p_se": p_two_sided(t_full[s]), "holm_threshold": h[s][0],
                     "t_needed": NormalDist().inv_cdf(1 - h[s][0] / 2),
                     "alpha_p1": sub[0], "alpha_p2": sub[1], "alpha_p3": sub[2], "alpha_b3": b3a,
                     "t_b3": float(b3.loc[(B3_FULL, s), "alpha_t_med"]) if (B3_FULL, s) in b3.index else np.nan,
                     "pass_holm": c1, "pass_periods": c2, "pass_b3": c3, "passed": c1 and c2 and c3})
    return pd.DataFrame(rows)


def years_table(years: pd.DataFrame) -> pd.DataFrame:
    """Excess over all stocks per rule and year, median across grids."""
    y = years[years.strategy != "universo"]
    return y.groupby(["market", "strategy", "year"]).excess.median().reset_index()


CHECK_WINDOWS = (126, 504)
CHECK_LABELS = {
    "lowbeta": "Beta baixo (como testado: 252 pregões, terço)",
    "lowbeta_126": "Beta em 126 pregões",
    "lowbeta_504": "Beta em 504 pregões",
    "lowbeta_q20": "Quinto de menor beta",
    "lowbeta_q50": "Metade de menor beta",
    "lowbeta_lowvol": "Terço de menor beta e menor volatilidade",
}


def check_rules(p: pd.DataFrame) -> dict[str, tuple[pd.Series, None]]:
    """Neighbours of the rule that passed, to see whether the result hangs on
    its exact setting. Not a search: none of these can replace it."""
    rank = lambda col: p.groupby("period")[col].rank(pct=True)  # noqa: E731
    rb = rank("beta")
    return {
        "universo": (pd.Series(True, index=p.index), None),
        "lowbeta": (rb <= 1 / 3, None),
        "lowbeta_126": (rank("beta_126") <= 1 / 3, None),
        "lowbeta_504": (rank("beta_504") <= 1 / 3, None),
        "lowbeta_q20": (rb <= 0.2, None),
        "lowbeta_q50": (rb <= 0.5, None),
        "lowbeta_lowvol": ((rb <= 1 / 3) & (rank("vol") <= 1 / 3), None),
    }


def check_study(assets: dict, index: pd.Series, market: str, start: str | None, periods) -> pd.DataFrame:
    """The neighbours of check_rules on all grids, same metrics as study()."""
    sig = signal_frame(assets, index, beta_windows=CHECK_WINDOWS)
    cols = list(SIGNALS) + [f"beta_{w}" for w in CHECK_WINDOWS]
    rows = []
    for off in range(R.HOLD):
        dates = R.rebalance_dates(index, start=start or R.START, offset=off)
        p = R.panel(assets, "equity", index, dates).merge(sig, on=["ticker", "date"], how="left")
        p = p[np.isfinite(p[cols]).all(axis=1)].reset_index(drop=True)
        ports = {k: portfolio(p, m) for k, (m, _) in check_rules(p).items()}
        base = ports["universo"].set_index("period")
        for name, d in ports.items():
            d = d.set_index("period")
            for lab, s, e in periods:
                sel = _between(d, s, e)
                rows.append({"market": market, "offset": off, "period": lab, "strategy": name,
                             "turnover": float(sel.turnover.mean()), "invested": 1.0, "n": 0,
                             **metrics(sel.net.to_numpy(), base.net.reindex(sel.index).to_numpy())})
    return pd.DataFrame(rows)


def current(assets: dict, index: pd.Series, cls: str = "equity") -> pd.DataFrame:
    """Each stock's beta, volatility and third at the latest close, with the
    same eligibility as the test (777 sessions)."""
    sig = signal_frame(assets, index, cls)
    last = sig.groupby("ticker").date.max()
    day = last.max()
    s = sig[(sig.date == day)].copy()
    s = s[np.isfinite(s[list(SIGNALS)]).all(axis=1)]
    s["beta_pct"] = s.beta.rank(pct=True)
    s["low_beta"] = s.beta_pct <= 1 / 3
    return s[["ticker", "date", "beta", "vol", "beta_pct", "low_beta"]].sort_values("beta").reset_index(drop=True)
