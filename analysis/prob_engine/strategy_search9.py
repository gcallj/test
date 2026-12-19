"""Ninth pre-registered batch (test 19): better strategies for the B3 than
picking stocks alone: spreading the money over what one buys on the B3
(Brazilian stocks through BOVA11, the S&P 500 through IVVB11, gold through
GOLD11) and the CDI, with and without momentum, and the stock momentum
portfolio with a switch to the CDI. B3 only.

Written and committed before the first run, like strategy_search.py to
strategy_search8.py (tests 10 to 18). Every rule is reported, pass or fail.

Why. The user asked to "look for better strategies for the B3". Tests 12 to
18 searched B3 stocks (about 150 rules: momentum, low risk, dividends, the
engine's chances, portfolios of 3 to 10 stocks): none passed, and in
2021–2026 every few-stock rule made less than the CDI (11.6% a year). This
batch looks where those did not: which assets to hold, and when to hold the
CDI instead.

What is known already. 2016–2026, in reais: BOVA11 13.4% a year, IVVB11
16.9%, gold about 15.6%, the CDI 9.9%. Holding the Ibovespa only above its
200-session average did not help (test 12: -3.4% a year against the CDI).
Stock momentum reached t 2.41 as a portfolio (test 14) and t 2.36 as the top
3 (tests 17 and 18), never approved. The S&P 500 and gold had a strong
decade in reais (the dollar rose about 3% a year since 2016 and 4% since
2006): the rules that hold them start with that tailwind, known today.
Brazilian real estate funds (FIIs) are left out: Yahoo has about half of
their monthly payouts, so their returns would read 3 to 6 points a year low.

Assets, daily total-return indices in reais on the B3 calendar (the
Ibovespa's sessions; foreign closes carried to the next B3 session):
  brasil  the Ibovespa (^BVSP, with dividends) less 0.10% a year, and from
          2009-01-01 BOVA11 (adjusted)
  eua     the S&P 500 with dividends (^SP500TR) times the dollar (BRL=X)
          less 1.1% a year (fee and withholding: IVVB11's gap to it since
          2014), and from 2014-05-01 IVVB11
  ouro    gold (GC=F) times the dollar less 0.30% a year, and from
          2021-01-01 GOLD11
  cdi     the CDI (rates.py; Tesouro Selic is close to it)
Signals every 20 B3 sessions from 2006-01-02 in 20 grids (each one session
later), entry at the next close, held 20 sessions. At a signal an asset's
momentum is its return over the last 252 sessions (126 for gem3_6m),
compared with the CDI's over the same sessions; its volatility is the
standard deviation of its last 252 daily returns, annualized. Costs: 0.275%
of each real bought or sold at a signal (weights against the last ones;
the CDI is free).

Rules, 15:
  eq3        a third each in brasil, eua and ouro, at every signal
  perm4      a quarter each in brasil, eua, ouro and the cdi
  rp3        brasil, eua and ouro in inverse proportion to their volatility
  abs_br     brasil while its momentum beats the CDI's, else the cdi
  gem        the better of brasil and eua by momentum while it beats the
             CDI's, else the cdi
  gem3       the best of brasil, eua and ouro by momentum while it beats the
             CDI's, else the cdi
  gem3_6m    the same with 6-month momentum
  top2       the two best of the three by momentum, half each, each while
             its momentum beats the CDI's (else that half in the cdi)
  ts3        a third each in brasil, eua and ouro, each while its momentum
             beats the CDI's (else that third in the cdi)
  ts3_rp     rp3's weights, each kept while its momentum beats the CDI's
  br_vt      brasil with the share min(1, 15% / its annualized volatility
             over the last 63 sessions), the rest in the cdi
  eq3_vt     eq3 with the share min(1, 10% / its annualized volatility from
             the three's covariance over the last 252 sessions), the rest
             in the cdi
  mom10      the 10 B3 stocks with the highest 12-month return, equal
             weights: the equities of the dashboard's list (no FIIs, ETFs
             or crypto) with 253 sessions of history at the signal
  mom10_abs  mom10 while brasil's momentum beats the CDI's, else the cdi
  mom10_gem  mom10 while brasil beats eua and the CDI by momentum; eua while
             eua is the best and beats the CDI; else the cdi
Reported, never judged: each asset held alone (brasil, eua, ouro) and the
cdi.

Measure: Jensen's alpha of (rule - CDI) on (brasil - CDI), annualized, the
median of the 20 grids, with its t. A positive alpha means the rule raises
the Sharpe ratio of money held in the Ibovespa. Pass mark: Romano and Wolf's
stepdown at 5% (one side) over the 15, on the stationary bootstrap of the
periods (mean block 6, 20,000 draws, seed 20261219), and alpha above zero
in 2006–2015 and in 2016–2026. Promissor: Benjamini and Hochberg at 10% and
both halves.

Reported, never a pass mark: each rule's compounded annual return,
volatility, Sharpe ratio over the CDI and worst fall (strategy_returns.py),
for 2006–2026 and its halves; its average share in the cdi and its turnover
a year; costs doubled; the probability of backtest overfitting; today's
weights of each rule.

The dashboard, fixed now (the user's choice, with the approval of this list,
before the run): if a rule is approved, the B3 strategy card shows the
approved rule with the highest Sharpe ratio, with today's weights (BOVA11,
IVVB11, GOLD11, the CDI or the stocks) and its annual return; with none
approved, the card stays as it is (test 18's).

Seen before. The assets were chosen as the plain choices a Brazilian
investor has on the B3, but their 2016–2026 returns are known; the
momentum rules are the textbook ones (absolute and dual momentum, 12 months);
the stocks and years overlap tests 12 to 18. Only companies listed today
(the stock rules); the foreign assets before their ETFs are indices, not
trades. A pass is in sample.

Data, counted before any return of this batch was computed: Yahoo closes
downloaded on 2026-12-19 into output/prob_engine_assets (^BVSP, BOVA11,
^SP500TR, IVVB11, GC=F, GOLD11, BRL=X), on 8,335 B3 sessions to 2026-12-18
(eua and ouro from 2003-12-01, with the dollar); signals from 2006-01-02 to
2026-11-04, 259 periods a grid; the dashboard's price cache has 75 of the 78
B3 equities of the list, 32 with a year of history at the first signal and
74 at the last. The code was run end to end on made-up prices before this
file was committed (plumbing only; about 6 seconds).
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from analysis.prob_engine import rates
from analysis.prob_engine import stage_rule_test as R
from analysis.prob_engine import strategy_returns as SR
from analysis.prob_engine import strategy_search as S
from analysis.prob_engine import strategy_search4 as S4

START = "2006-01-01"
Z = 20
COST1 = R.COST_ONE_WAY
SEED = 20261219
LOOK, LOOK6, VOL_LOOK, VT_LOOK = 252, 126, 252, 63
BR_VT, EQ_VT = 0.15, 0.10
TOP = 10
SPLIT = (("2006–2015", None, "2016-01-01"), ("2016–2026", "2016-01-01", None))
FULL = ("2006–2026", None, None)
ASSETS = ("brasil", "eua", "ouro")
RULES = ("eq3", "perm4", "rp3", "abs_br", "gem", "gem3", "gem3_6m", "top2", "ts3", "ts3_rp", "br_vt", "eq3_vt",
         "mom10", "mom10_abs", "mom10_gem")
REFS = ("brasil", "eua", "ouro", "cdi")
SPLICE = {"brasil": ("^BVSP", None, "BOVA11.SA", "2009-01-01", 0.0010),
          "eua": ("^SP500TR", "BRL=X", "IVVB11.SA", "2014-05-01", 0.011),
          "ouro": ("GC=F", "BRL=X", "GOLD11.SA", "2021-01-01", 0.0030)}
LABEL = {
    "eq3": "Um terço em cada: Brasil, EUA e ouro",
    "perm4": "Um quarto em cada: Brasil, EUA, ouro e CDI",
    "rp3": "Brasil, EUA e ouro pelo inverso do risco",
    "abs_br": "Brasil enquanto rende mais que o CDI em 12 meses, senão CDI",
    "gem": "O melhor entre Brasil e EUA em 12 meses, se render mais que o CDI",
    "gem3": "O melhor entre Brasil, EUA e ouro em 12 meses, se render mais que o CDI",
    "gem3_6m": "O melhor entre Brasil, EUA e ouro em 6 meses, se render mais que o CDI",
    "top2": "Os 2 melhores entre Brasil, EUA e ouro em 12 meses, cada um se render mais que o CDI",
    "ts3": "Um terço em cada, só nos que rendem mais que o CDI em 12 meses",
    "ts3_rp": "Pelo inverso do risco, só nos que rendem mais que o CDI em 12 meses",
    "br_vt": "Brasil com a parte investida para 15% de oscilação ao ano, o resto no CDI",
    "eq3_vt": "Um terço em cada, com a parte investida para 10% de oscilação ao ano",
    "mom10": "10 ações de maior momento de 12 meses",
    "mom10_abs": "10 ações de maior momento, só com o Brasil rendendo mais que o CDI",
    "mom10_gem": "10 ações de maior momento, ou EUA, ou CDI: o melhor em 12 meses",
    "brasil": "Só Brasil (BOVA11)", "eua": "Só EUA (IVVB11)", "ouro": "Só ouro (GOLD11)", "cdi": "Só CDI",
}
ASSET_CACHE_NAME = "prob_engine_assets"


# ---------------------------------------------------------------- data

def splice(proxy: pd.Series, etf: pd.Series | None, switch: str, drag: float, cal: pd.DatetimeIndex) -> pd.Series:
    """A daily total-return index on the B3 calendar: the proxy's returns
    less `drag` a year before `switch`, the ETF's from it on."""
    p = proxy.sort_index().reindex(cal, method="ffill")
    r = p.pct_change() - drag / 252.0
    if etf is not None and len(etf):
        e = etf.sort_index().reindex(cal, method="ffill").pct_change()
        r = r.where(cal < pd.Timestamp(switch), e)
    return (1.0 + r.fillna(0.0)).cumprod().where(p.notna())


def load_assets(fake: bool = False):
    """(B3 calendar, asset indices brasil/eua/ouro, the CDI index on the same
    calendar, stock closes)."""
    if fake:
        return fake_assets()
    from analysis.prob_engine.data import REPO_ROOT, default_universe, load_prices
    from ticker_metadata import get_ticker_meta
    cache = REPO_ROOT / "output" / ASSET_CACHE_NAME
    raw = load_prices(["^BVSP", "BOVA11.SA", "^SP500TR", "IVVB11.SA", "GC=F", "GOLD11.SA", "BRL=X"], cache)
    close = {t: d["Close"].dropna() for t, d in raw.items() if d is not None and len(d)}
    cal = close["^BVSP"].index
    fx = close["BRL=X"].reindex(cal, method="ffill")
    idx = {}
    for name, (src, cur, etf, switch, drag) in SPLICE.items():
        proxy = close[src].reindex(cal, method="ffill")
        if cur:
            proxy = proxy * fx
        idx[name] = splice(proxy, close.get(etf), switch, drag, cal)
    cdi = rates.load_cash("cdi", extend_to=cal[-1]).reindex(cal, method="ffill")
    eq = [t for t in default_universe() if get_ticker_meta(t).get("asset_class", "") == "equity"]
    px = load_prices(eq)
    stocks = pd.DataFrame({t: d["Close"] for t, d in px.items() if d is not None and len(d)}).sort_index()
    stocks = stocks.reindex(cal).ffill(limit=5)
    return cal, pd.DataFrame(idx), cdi, stocks


def fake_assets(seed: int = 19):
    """Made-up prices for the dry run and the unit tests."""
    rng = np.random.default_rng(seed)
    cal = pd.bdate_range("2004-01-02", "2026-12-18")
    n = len(cal)
    drift = {"brasil": 0.0004, "eua": 0.0005, "ouro": 0.0004}
    idx = pd.DataFrame({k: 100 * np.exp(np.cumsum(rng.normal(m, 0.013, n))) for k, m in drift.items()}, index=cal)
    cdi = pd.Series(np.exp(np.cumsum(np.full(n, 0.0004))), index=cal, name="cash")
    common = np.diff(np.log(idx.brasil.to_numpy()), prepend=np.log(100))
    stocks = {}
    for k in range(40):
        start = int(rng.integers(0, n // 3))
        r = rng.uniform(0.5, 1.3) * common + rng.normal(0, 0.018, n)
        s = pd.Series(50 * np.exp(np.cumsum(r)), index=cal)
        s.iloc[:start] = np.nan
        stocks[f"FK{k:02d}.SA"] = s
    return cal, idx, cdi, pd.DataFrame(stocks)


# ---------------------------------------------------------------- rules

def signals(cal, idx, cdi, stocks, j: int) -> dict:
    """What every rule needs at the signal close of session j."""
    a = idx.iloc[: j + 1]
    c = cdi.iloc[: j + 1]
    mom = {k: float(a[k].iloc[-1] / a[k].iloc[-1 - LOOK] - 1.0) for k in ASSETS}
    mom6 = {k: float(a[k].iloc[-1] / a[k].iloc[-1 - LOOK6] - 1.0) for k in ASSETS}
    cmom = float(c.iloc[-1] / c.iloc[-1 - LOOK] - 1.0)
    cmom6 = float(c.iloc[-1] / c.iloc[-1 - LOOK6] - 1.0)
    rets = a.iloc[-VOL_LOOK - 1:].pct_change().dropna()
    vol = {k: float(rets[k].std(ddof=1) * math.sqrt(252)) for k in ASSETS}
    cov = rets[list(ASSETS)].cov().to_numpy() * 252
    br63 = float(a["brasil"].iloc[-VT_LOOK - 1:].pct_change().dropna().std(ddof=1) * math.sqrt(252))
    s = stocks.iloc[: j + 1]
    m12 = (s.iloc[-1] / s.iloc[-1 - LOOK] - 1.0)
    m12 = m12[np.isfinite(m12)]
    top = list(m12.sort_values(ascending=False, kind="mergesort").index[:TOP])  # ties: the list's order
    return {"mom": mom, "mom6": mom6, "cmom": cmom, "cmom6": cmom6, "vol": vol, "cov": cov, "br63": br63, "top": top}


def weights(rule: str, sg: dict) -> dict[str, float]:
    """A rule's weights at a signal: assets, stocks ("s:<ticker>") and cdi."""
    mom, cm = sg["mom"], sg["cmom"]
    w: dict[str, float] = {}

    def add(k, x):
        if x:
            w[k] = w.get(k, 0.0) + x

    inv = {k: 1.0 / sg["vol"][k] for k in ASSETS}
    tot = sum(inv.values())
    rp = {k: inv[k] / tot for k in ASSETS}
    stocks = {f"s:{t}": 1.0 / TOP for t in sg["top"]}
    stock_cash = 1.0 - len(sg["top"]) / TOP
    if rule == "eq3":
        for k in ASSETS:
            add(k, 1 / 3)
    elif rule == "perm4":
        for k in ASSETS + ("cdi",):
            add(k, 0.25)
    elif rule == "rp3":
        for k in ASSETS:
            add(k, rp[k])
    elif rule == "abs_br":
        add("brasil" if mom["brasil"] > cm else "cdi", 1.0)
    elif rule in ("gem", "gem3", "gem3_6m"):
        m, c = (sg["mom6"], sg["cmom6"]) if rule == "gem3_6m" else (mom, cm)
        menu = ("brasil", "eua") if rule == "gem" else ASSETS
        b = max(menu, key=lambda k: (m[k], -menu.index(k)))
        add(b if m[b] > c else "cdi", 1.0)
    elif rule == "top2":
        for k in sorted(ASSETS, key=lambda k: (-mom[k], ASSETS.index(k)))[:2]:
            add(k if mom[k] > cm else "cdi", 0.5)
    elif rule == "ts3":
        for k in ASSETS:
            add(k if mom[k] > cm else "cdi", 1 / 3)
    elif rule == "ts3_rp":
        for k in ASSETS:
            add(k if mom[k] > cm else "cdi", rp[k])
    elif rule == "br_vt":
        e = min(1.0, BR_VT / sg["br63"]) if sg["br63"] > 0 else 1.0
        add("brasil", e)
        add("cdi", 1.0 - e)
    elif rule == "eq3_vt":
        v = np.full(3, 1 / 3)
        sd = float(math.sqrt(v @ sg["cov"] @ v))
        e = min(1.0, EQ_VT / sd) if sd > 0 else 1.0
        for k in ASSETS:
            add(k, e / 3)
        add("cdi", 1.0 - e)
    elif rule in ("mom10", "mom10_abs", "mom10_gem"):
        on = True if rule == "mom10" else mom["brasil"] > cm
        if rule == "mom10_gem":
            on = mom["brasil"] >= mom["eua"] and mom["brasil"] > cm
            if not on and mom["eua"] > mom["brasil"] and mom["eua"] > cm:
                add("eua", 1.0)
                return w
        if on:
            for k, x in stocks.items():
                add(k, x)
            add("cdi", stock_cash)
        else:
            add("cdi", 1.0)
    elif rule in REFS:
        add(rule, 1.0)
    else:
        raise KeyError(rule)
    return w


def forward(cal, idx, cdi, stocks, j: int) -> dict[str, float]:
    """Each asset's and stock's return from the close after session j to 20
    sessions later, and the CDI's."""
    a, b = j + 1, j + 1 + Z
    out = {k: float(idx[k].iloc[b] / idx[k].iloc[a] - 1.0) for k in ASSETS}
    out["cdi"] = float(cdi.iloc[b] / cdi.iloc[a] - 1.0)
    s = stocks.iloc[b] / stocks.iloc[a] - 1.0
    out.update({f"s:{t}": float(x) for t, x in s.items() if np.isfinite(x)})
    return out


def turnover(w: dict, prev: dict) -> float:
    keys = (set(w) | set(prev)) - {"cdi"}
    return float(sum(abs(w.get(k, 0.0) - prev.get(k, 0.0)) for k in keys))


def period(w: dict, fwd: dict, prev: dict, cost: float = COST1) -> float:
    """A rule's return over one period, after the costs of getting to w."""
    r = sum(x * fwd.get(k, fwd["cdi"]) for k, x in w.items())
    return float(r - cost * turnover(w, prev))


def signal_index(cal: pd.DatetimeIndex, off: int) -> np.ndarray:
    """The sessions of a grid's signals: every Z sessions from START,
    keeping the history the momentum needs and the Z + 1 sessions after."""
    first = max(int(cal.searchsorted(pd.Timestamp(START))), LOOK + VOL_LOOK // 4 + 1) + off
    return np.arange(first, len(cal) - Z - 1, Z)


def evaluate(cal, idx, cdi, stocks, progress=None):
    """Per grid: each rule's and reference's period returns (and with costs
    doubled), the alphas per period of the split, the bootstrap input, the
    average share in the cdi and the turnover."""
    keys = RULES + REFS
    rows, boot, grids, mix = [], [], [], []
    ppy = R.PERIODS_PER_YEAR
    for off in range(Z):
        js = signal_index(cal, off)
        dates = cal[js]
        per = {k: [] for k in keys}
        per2 = {k: [] for k in keys}
        prev = {k: {} for k in keys}
        cashw = {k: [] for k in keys}
        turn = {k: [] for k in keys}
        for j in js:
            sg = signals(cal, idx, cdi, stocks, j)
            fwd = forward(cal, idx, cdi, stocks, j)
            for k in keys:
                w = weights(k, sg)
                if k in REFS and prev[k]:
                    prev[k] = w  # a reference is held, not traded again
                per[k].append(period(w, fwd, prev[k]))
                per2[k].append(period(w, fwd, prev[k], 2 * COST1))
                turn[k].append(turnover(w, prev[k]))
                cashw[k].append(w.get("cdi", 0.0))
                prev[k] = w
        per = {k: np.array(v) for k, v in per.items()}
        per2 = {k: np.array(v) for k, v in per2.items()}
        c, x = per["cdi"], per["brasil"]
        for lab, s, e in SPLIT + (FULL,):
            m = np.ones(len(dates), bool)
            if s:
                m &= dates >= pd.Timestamp(s)
            if e:
                m &= dates < pd.Timestamp(e)
            for k in keys:
                a, t, b = S.alpha_t(per[k][m] - c[m], x[m] - c[m])
                a2, t2, _ = S.alpha_t(per2[k][m] - c[m], x[m] - c[m])
                rows.append({"offset": off, "period": lab, "rule": k, "alpha": a * ppy, "alpha_t": t, "beta": b,
                             "alpha_2x": a2 * ppy, "alpha_2x_t": t2})
        for k in keys:
            mix.append({"offset": off, "rule": k, "cash_share": float(np.mean(cashw[k])),
                        "turnover_year": float(np.sum(turn[k]) / (len(dates) / ppy))})
        boot.append({"x": x - c, "y": np.vstack([per[k] - c for k in RULES]), "date": dates.to_numpy()})
        grids.append((dates, {"universo": x, "caixa": c, "indice": x, **per}))
        if progress:
            progress(f"grade {off + 1}/{Z}")
    return pd.DataFrame(rows), boot, grids, pd.DataFrame(mix)


def summary(grids: list, cal: pd.DatetimeIndex) -> pd.DataFrame:
    """Annual return, volatility, Sharpe and worst fall, medians of the grids
    (SR.stats), for the whole span and its halves."""
    rows = []
    for k in RULES + REFS:
        row = {"rule": k}
        for lab, s, e in ((None, None, None),) + SPLIT:
            st = []
            for dates, per in grids:
                m = np.ones(len(dates), bool)
                if s:
                    m &= dates >= pd.Timestamp(s)
                if e:
                    m &= dates < pd.Timestamp(e)
                st.append(SR.stats(per[k][m], per["caixa"][m]))
            sfx = "" if lab is None else ("_h1" if lab == SPLIT[0][0] else "_h2")
            for mtr in SR.METRICS if lab is None else ("cagr",):
                row[mtr + sfx] = float(np.median([x[mtr] for x in st]))
        rows.append(row)
    out = pd.DataFrame(rows)
    out["start"] = str(min(d[0] for d, _ in grids).date())
    out["end"] = str(cal[-1].date())
    return out


def verdict(grid: pd.DataFrame, inf: dict, ret: pd.DataFrame, mix: pd.DataFrame) -> pd.DataFrame:
    t = grid.groupby(["period", "rule"]).agg(alpha=("alpha", "median"), alpha_2x=("alpha_2x", "median"),
                                             beta=("beta", "median"))
    rt = ret.set_index("rule")
    mx = mix.groupby("rule").median(numeric_only=True)
    rows = []
    for j, k in enumerate(RULES + REFS):
        get = lambda p, col: float(t.loc[(p, k), col]) if (p, k) in t.index else np.nan
        halves = [get(lab, "alpha") for lab, _, _ in SPLIT]
        alpha = get(FULL[0], "alpha")
        if k in RULES:
            rw, fdr = bool(inf["p_rw"][j] <= S4.FWER), bool(inf["q_bh"][j] <= S4.FDR)
            ok = all(h > 0 for h in halves)
            status = "aprovado" if rw and ok else "promissor" if fdr and ok else "não passou"
            tt, bar, prw, qbh = float(inf["T"][j]), float(inf["bar"][j]), float(inf["p_rw"][j]), float(inf["q_bh"][j])
        else:
            status, tt, bar, prw, qbh = "referência", np.nan, np.nan, np.nan, np.nan
        r = rt.loc[k]
        rows.append({"rule": k, "label": LABEL[k], "alpha": alpha, "t": tt, "t_needed": bar, "p_rw": prw, "q_bh": qbh,
                     "alpha_h1": halves[0], "alpha_h2": halves[1], "alpha_2x": get(FULL[0], "alpha_2x"),
                     "beta": get(FULL[0], "beta"), **{m: float(r[m]) for m in ("cagr", "vol", "sharpe", "maxdd", "cagr_h1", "cagr_h2")},
                     "cash_share": float(mx.loc[k, "cash_share"]), "turnover_year": float(mx.loc[k, "turnover_year"]),
                     "status": status})
    v = pd.DataFrame(rows)
    v["basis"] = False
    ok = v[v.status == "aprovado"].sort_values("sharpe", ascending=False)
    if len(ok):
        v.loc[ok.index[0], "basis"] = True
    return v


def today(cal, idx, cdi, stocks) -> pd.DataFrame:
    """Each rule's weights at the last close of the data (for the dashboard)."""
    sg = signals(cal, idx, cdi, stocks, len(cal) - 1)
    rows = []
    for k in RULES:
        for a, x in weights(k, sg).items():
            rows.append({"rule": k, "asset": a.replace("s:", ""), "kind": "acao" if a.startswith("s:") else a,
                         "weight": x, "date": str(cal[-1].date())})
    mom = {**{f"mom_{k}": v for k, v in sg["mom"].items()}, "mom_cdi": sg["cmom"]}
    return pd.DataFrame(rows).assign(**mom)


def run(out: Path, fake: bool = False, draws: int = S4.BOOT) -> dict[str, pd.DataFrame]:
    cal, idx, cdi, stocks = load_assets(fake)
    print(f"B3: {len(cal)} pregões, ativos {list(idx.columns)}, {stocks.shape[1]} ações", flush=True)
    grid, boot, grids, mix = evaluate(cal, idx, cdi, stocks)
    inf = S4.inference(boot, draws=draws, seed=SEED)
    ret = summary(grids, cal)
    tabs = {"verdict": verdict(grid, inf, ret, mix), "returns": ret,
            "pbo": pd.DataFrame([{**S4.pbo(boot), "periods": inf["periods"]}]), "today": today(cal, idx, cdi, stocks)}
    out.mkdir(parents=True, exist_ok=True)
    for k, v in tabs.items():
        v.to_csv(out / f"{k}.csv", index=False)
    return tabs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="output/strategy_search9")
    ap.add_argument("--fake", action="store_true", help="made-up prices (dry run of the code only)")
    ap.add_argument("--draws", type=int, default=S4.BOOT)
    args = ap.parse_args()
    tabs = run(Path(args.out), args.fake, args.draws)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_rows", 100)
    print(tabs["verdict"].sort_values("t", ascending=False)[["rule", "alpha", "t", "t_needed", "alpha_h1", "alpha_h2", "cagr",
                                                             "cagr_h1", "cagr_h2", "vol", "sharpe", "maxdd", "cash_share",
                                                             "turnover_year", "status", "basis"]].round(3).to_string())
    print(tabs["pbo"].to_string())
    print(json.dumps({"out": args.out}))


if __name__ == "__main__":
    main()


# ---------------------------------------------------------------- for the dashboard, not part of the test

def survivor_check(cal, idx, cdi, stocks) -> pd.DataFrame:
    """Outside the test, for the reading: the equal-weight of every stock of
    the list with a year of history, alone ("ew") and with mom10_gem's switch
    to eua or the cdi ("ew_gem"), next to mom10 and mom10_gem. The list holds
    only companies listed today, weighted equally: what "ew" makes over the
    Ibovespa is that, not a rule."""
    keys = ("ew", "ew_gem", "mom10", "mom10_gem")
    res = {k: [] for k in keys}
    for off in range(Z):
        js = signal_index(cal, off)
        dates = cal[js]
        per = {k: [] for k in keys + ("cdi",)}
        prev = {k: {} for k in keys}
        for j in js:
            sg = signals(cal, idx, cdi, stocks, j)
            fwd = forward(cal, idx, cdi, stocks, j)
            s = stocks.iloc[: j + 1]
            m12 = s.iloc[-1] / s.iloc[-1 - LOOK] - 1.0
            elig = [t for t, x in m12.items() if np.isfinite(x)]
            ew = {f"s:{t}": 1.0 / len(elig) for t in elig}
            mom, cm = sg["mom"], sg["cmom"]
            if mom["brasil"] >= mom["eua"] and mom["brasil"] > cm:
                ewg = ew
            elif mom["eua"] > mom["brasil"] and mom["eua"] > cm:
                ewg = {"eua": 1.0}
            else:
                ewg = {"cdi": 1.0}
            for k, w in (("ew", ew), ("ew_gem", ewg), ("mom10", weights("mom10", sg)), ("mom10_gem", weights("mom10_gem", sg))):
                per[k].append(period(w, fwd, prev[k]))
                prev[k] = w
            per["cdi"].append(fwd["cdi"])
        c = np.array(per["cdi"])
        late = dates >= pd.Timestamp(SPLIT[1][1])
        for k in keys:
            r = np.array(per[k])
            st = SR.stats(r, c)
            st["cagr_h1"], st["cagr_h2"] = SR.stats(r[~late], c[~late])["cagr"], SR.stats(r[late], c[late])["cagr"]
            res[k].append(st)
    return pd.DataFrame([{"rule": k, **{m: float(np.median([x[m] for x in v])) for m in v[0]}} for k, v in res.items()])


def write_check(out: Path = Path("output/strategy_search9")) -> pd.DataFrame:
    cal, idx, cdi, stocks = load_assets()
    tab = survivor_check(cal, idx, cdi, stocks)
    tab.to_csv(out / "check.csv", index=False)
    return tab


ASSET_TICKERS = ("^BVSP", "BOVA11.SA", "^SP500TR", "IVVB11.SA", "GC=F", "GOLD11.SA", "BRL=X")


def write_today(out: Path = Path("output/strategy_search9"), refresh: bool = False) -> pd.DataFrame:
    """Today's weights of every rule (today.csv), for the dashboard after new
    prices; with refresh, the assets' closes are downloaded again first. The
    test's tables are left as the run made them."""
    if refresh:
        from analysis.prob_engine.data import REPO_ROOT, load_prices
        load_prices(list(ASSET_TICKERS), REPO_ROOT / "output" / ASSET_CACHE_NAME, refresh=True)
    cal, idx, cdi, stocks = load_assets()
    tab = today(cal, idx, cdi, stocks)
    tab.to_csv(out / "today.csv", index=False)
    return tab


def history(cal, idx, cdi, stocks, rule: str = "mom10_gem") -> pd.DataFrame:
    """How the rule's stock part did with each stock, 2006–2026: every
    signal of the 20 grids where it held stocks, per stock the share of
    signals it was held, the mean 20-session return before costs and the
    share that gained."""
    rows, n = [], 0
    for off in range(Z):
        for j in signal_index(cal, off):
            n += 1
            w = weights(rule, signals(cal, idx, cdi, stocks, j))
            held = [k[2:] for k in w if k.startswith("s:")]
            if not held:
                continue
            fwd = forward(cal, idx, cdi, stocks, j)
            rows += [(t, fwd.get(f"s:{t}", np.nan)) for t in held]
    t = pd.DataFrame(rows, columns=["ticker", "ret"]).dropna()
    out = t.groupby("ticker").agg(n=("ret", "size"), mean=("ret", "mean"),
                                  win=("ret", lambda s: float((s > 0).mean()))).reset_index()
    out["share"] = out.n / n
    return out
