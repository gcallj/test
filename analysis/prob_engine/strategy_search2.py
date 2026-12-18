"""Second pre-registered batch: momentum with low beta, momentum on other
markets, and alpha net of cash.

Written and committed before the first run, like strategy_search.py (test
10). Every candidate is reported, pass or fail.

Questions
  * Does momentum keep its gain on the B3 with less risk when it is taken
    only among low-beta stocks? Does that work in Sweden too?
  * Momentum beat the B3's equal-weight portfolio but not Sweden's. Which
    market is the odd one: does it work in the USA and in Germany + France?
  * How much of the alphas found so far was cash earning zero?

Candidates, four, one setting each:
  lowbeta_mom_b3  B3: the top third by 12-1 momentum within the lowest third
                  by beta (about a ninth of the eligible stocks)
  lowbeta_mom_se  the same rule with Sweden as the main market
  mom_us          USA (S&P 100 list): the top third by 12-1 momentum
  mom_eu          Germany + France (DAX 40 + CAC 40 lists): the same
  12-1 momentum: the close 21 sessions ago over the close 252 sessions ago,
  minus one (momentum_test). Beta: 252 sessions of daily log returns against
  the market series (strategy_search).

Measure, changed from test 10 before any run: Jensen's alpha, the intercept
of (r - c) = a + b (u - c) over 20-session periods, where r is the rule's
net return, u the equal-weight portfolio of all eligible stocks of the same
market (the yardstick) and c what cash earned over the same sessions
(rates.py: the CDI on the B3, the Riksbank policy rate in Sweden, the
13-week T-bill in the USA, the ECB deposit rate in Europe). Annualized by
252/20, with the t of the same regression; the median of the 20 rebalance
grids. With c = 0 it is test 10's measure, reported alongside as raw alpha.
Why: under the CAPM a portfolio with beta b earns (1 - b) c on top of b u, so
the raw measure books that as alpha. With the CDI near 10% a year since 2011
this is about 4 points a year for a portfolio of beta 0.6 on the B3; in
Sweden, with rates near zero, a few tenths.

Yardstick, as in stage_rule_test: equal weight, 20-session holds entered at
the close after the signal, 0.55% round trip on turnover, all 20 grids. A
rule that is out of the market holds cash at the local rate (no longer at
zero); leaving and coming back are turnover like any other trade.
Eligibility as in test 10: 777 sessions of history before the signal day,
so the low-beta third is the rule that passed there. Sharpe is on returns
above cash.

Markets and periods (first rebalance on or after 2003-03-01 outside the B3):
  B3      Ibovespa: calendar, beta, ma200    2011–2026: 2011–2018, 2019–2026
  Sweden  equal-weight index of the list     2003–2026: 2003–2010, 2011–2018,
          (test 10's amendment)                         2019–2026
  USA     S&P 500                            as Sweden
  Europe  sessions both the DAX and the      as Sweden
          CAC 40 closed (markets.py)

Pass mark, all three, per candidate:
  1. Main market, full period: the median t passes Holm's correction for the
     4 candidates at 5% two-sided (a negative t never passes): the smallest
     p under 0.05/4 (t above 2.50), the next under 0.05/3 (2.39), then
     0.05/2 (2.24) and 0.05 (1.96), stopping at the first that fails.
  2. Alpha above zero in each sub-period of the main market.
  3. Alpha above zero over the full period of the replication market:
     Sweden for lowbeta_mom_b3; the B3 for lowbeta_mom_se, mom_us, mom_eu.

Checks, run with the same code in every market and never candidates (none
can replace one that failed):
  lowbeta, mom (top third) and mom_bot (bottom third), and mom over mom_bot;
  lowbeta_and_mom: low-beta third and top momentum third, sorted apart;
  lowbeta_mom over lowbeta: does momentum add anything within low beta;
  ma200 and halloween (test 10's rules) with cash at the local rate;
  the raw alpha of every rule.

Why ma200 and halloween with the CDI are checks and not candidates: test 10
already ran them on the B3 with cash at zero, raw alpha -3.2% (t -1.07) and
-0.9% (t -0.30), in the market 61% and 48% of the time with betas of 0.59
and 0.54. Paying the CDI on cash and subtracting it from both sides nearly
cancel, so their Jensen alpha is about those raw numbers, far from any
pass mark. Two more Holm tests would only weaken the other four.

Caveats
  lowbeta_mom is made of two pieces that worked in these same samples
  (momentum on the B3, low beta in Sweden), so a pass is weaker evidence
  than its t says; "over lowbeta" shows whether momentum adds anything.
  All four lists are companies that are large today. Past winners that grew
  into them are in, losers that shrank or were delisted are out, which
  favours momentum (markets.py).
  The low-beta and momentum third of the third is small: a median of 7
  stocks on the B3 and 9 in Sweden (11 in the USA, 8 in Europe).

Data, counted before the pre-registration was committed (no returns were
computed): eligible stocks grow from 46 (2011) to 76 on the B3, from 62
(2003) to 106 in Sweden, from 82 to 101 in the USA (BK has no data on
Yahoo) and from 60 to 81 in Europe. Cash over the test periods: 9.7% a year
on the B3, 1.4% in Sweden, 1.8% in the USA, 0.9% in Europe. As in test 10,
a few rebalance dates find few quoted stocks (21 of 3,936 periods on the B3,
mostly in 2011; 4 of 5,955 in Sweden, the first days of March 2003); they
are kept, so the yardstick is test 10's.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from statistics import NormalDist

import numpy as np
import pandas as pd

from analysis.prob_engine import markets, rates
from analysis.prob_engine import stage_rule_test as R
from analysis.prob_engine import strategy_search as S

HIST = S.HIST  # 777 sessions, as test 10
MOM = 252
SKIP = 21
OUT_START = "2003-03-01"
ALPHA_LEVEL = 0.05
SE_SPLIT = (("2003–2010", None, "2011-01-01"), ("2011–2018", "2011-01-01", R.SPLIT), ("2019–2026", R.SPLIT, None))
MARKETS = {
    "B3": {"cash": "cdi", "start": None, "full": ("2011–2026", None, None),
           "split": (("2011–2018", None, R.SPLIT), ("2019–2026", R.SPLIT, None))},
    "Suécia": {"cash": "riksbank", "start": OUT_START, "full": ("2003–2026", None, None), "split": SE_SPLIT},
    "EUA": {"cash": "tbill", "start": OUT_START, "full": ("2003–2026", None, None), "split": SE_SPLIT},
    "Europa": {"cash": "ecb", "start": OUT_START, "full": ("2003–2026", None, None), "split": SE_SPLIT},
}
CANDIDATES = {  # key: (rule, main market, replication market)
    "lowbeta_mom_b3": ("lowbeta_mom", "B3", "Suécia"),
    "lowbeta_mom_se": ("lowbeta_mom", "Suécia", "B3"),
    "mom_us": ("mom", "EUA", "B3"),
    "mom_eu": ("mom", "Europa", "B3"),
}
CANDIDATE_LABELS = {
    "lowbeta_mom_b3": "Beta baixo + momento (B3)",
    "lowbeta_mom_se": "Beta baixo + momento (Suécia)",
    "mom_us": "Momento 12-1 nos EUA",
    "mom_eu": "Momento 12-1 na Alemanha + França",
}
LABELS = {
    "universo": "Todas as ações (régua)",
    "lowbeta_mom": "Beta baixo + momento",
    "mom": "Terço com maior momento 12-1",
    "mom_bot": "Terço com menor momento 12-1",
    "lowbeta": "Beta baixo",
    "lowbeta_and_mom": "Beta baixo e momento, ordenados à parte",
    "ma200": "Índice acima da média de 200 (senão caixa com juro)",
    "halloween": "Novembro a abril (senão caixa com juro)",
}
DETAIL = {
    "lowbeta_mom": "terço com maior momento 12-1 dentro do terço com menor beta",
    "mom": "terço com maior momento 12-1",
}
REF = {"lowbeta_mom": "lowbeta", "mom": "mom_bot"}  # excess over this rule, as a check
CURVES = ("universo", "lowbeta_mom", "mom", "lowbeta")


def load_market(name: str, refresh: bool = False):
    """(assets, market series, cash index, skipped tickers) of one market,
    prices kept from 2000."""
    if name == "B3":
        assets, index = S.load_b3()
        skipped = {}
    elif name == "Suécia":
        assets, index, _ = S.load_se()
        skipped = {}
    elif name == "EUA":
        assets, index, skipped = markets.load_us(refresh=refresh, start=S.PRICES_FROM)
    elif name == "Europa":
        assets, index, skipped = markets.load_eu(refresh=refresh, start=S.PRICES_FROM)
    else:
        raise KeyError(name)
    # the last published rate carries to the last session (the CDI comes out a day late)
    return assets, index, rates.load_cash(MARKETS[name]["cash"], refresh, extend_to=index.index[-1]), skipped


def signal_frame(assets: dict, index: pd.Series) -> pd.DataFrame:
    """Beta, 12-1 momentum and the number of sessions before each bar, from
    prices up to that close."""
    lidx = np.log(index.astype(float))
    rows = []
    for t, a in assets.items():
        if a.cls != "equity" or t.startswith("^"):
            continue
        c = a.px["Close"].astype(float)
        r = np.log(c).diff()
        m = lidx.reindex(c.index).ffill().diff()
        mp = MOM - 12
        rows.append(pd.DataFrame({
            "ticker": t, "date": c.index,
            "beta": (r.rolling(MOM, min_periods=mp).cov(m) / m.rolling(MOM, min_periods=mp).var()).to_numpy(),
            "mom": (c.shift(SKIP) / c.shift(MOM) - 1.0).to_numpy(),
            "age": np.arange(len(c)),
        }))
    return pd.concat(rows, ignore_index=True)


def eligible(p: pd.DataFrame, sig: pd.DataFrame) -> pd.DataFrame:
    q = p.merge(sig, on=["ticker", "date"], how="left")
    q = q[(q.age >= HIST) & np.isfinite(q.beta) & np.isfinite(q.mom)]
    return q.reset_index(drop=True)


def rules(p: pd.DataFrame, index: pd.Series) -> dict[str, tuple[pd.Series, pd.Series | None]]:
    """(stock mask, invested flag per period or None) of every rule."""
    by = p.groupby("period")
    rb = by.beta.rank(pct=True)
    rm = by.mom.rank(pct=True)
    low = rb <= 1 / 3
    rm_low = p[low].groupby("period").mom.rank(pct=True).reindex(p.index)
    allm = pd.Series(True, index=p.index)
    dates = by.date.first()
    ma = index.rolling(200).mean()
    above = pd.Series(index.reindex(dates).to_numpy() > ma.reindex(dates).to_numpy(), index=dates.index)
    winter = pd.Series(dates.dt.month.isin([11, 12, 1, 2, 3, 4]).to_numpy(), index=dates.index)
    return {
        "universo": (allm, None),
        "lowbeta_mom": (low & (rm_low > 2 / 3), None),
        "mom": (rm > 2 / 3, None),
        "mom_bot": (rm <= 1 / 3, None),
        "lowbeta": (low, None),
        "lowbeta_and_mom": (low & (rm > 2 / 3), None),
        "ma200": (allm, above),
        "halloween": (allm, winter),
    }


def portfolio(p: pd.DataFrame, mask: pd.Series, invested: pd.Series | None, cash: pd.Series) -> pd.DataFrame:
    """Per-period net return and the cash return of the period. Out of the
    market the portfolio earns `cash`; a rule that picks nothing holds every
    eligible stock (as stage_rule_test)."""
    prev: dict[str, float] = {}
    out = []
    for k in np.sort(p.period.unique()):
        g = p[p.period == k]
        on = True if invested is None else bool(invested.get(k, True))
        c = float(cash.loc[k])
        if on:
            sel = g[mask.loc[g.index]]
            if sel.empty:
                sel = g
            w = {t: 1.0 / len(sel) for t in sel.ticker}
            gross = float(sel.ret.mean())
        else:
            w, gross = {}, c
        turnover = sum(abs(w.get(t, 0.0) - prev.get(t, 0.0)) for t in set(w) | set(prev))
        prev = w
        out.append({"period": k, "date": g.date.iloc[0], "gross": gross, "cash": c,
                    "net": gross - turnover * R.COST_ONE_WAY, "turnover": turnover, "on": on,
                    "n": len(w)})
    return pd.DataFrame(out)


def metrics(r: np.ndarray, u: np.ndarray, c: np.ndarray) -> dict:
    """Jensen's alpha (on returns above cash) and the raw alpha of test 10."""
    a, at, b = S.alpha_t(r - c, u - c)
    ar, art, _ = S.alpha_t(r, u)
    x = r - c
    years = len(r) / R.PERIODS_PER_YEAR
    sd = x.std(ddof=1)
    return {"alpha": a * R.PERIODS_PER_YEAR, "alpha_t": at, "beta": b,
            "alpha_raw": ar * R.PERIODS_PER_YEAR, "alpha_raw_t": art,
            "vs": float((r - u).mean() * R.PERIODS_PER_YEAR), "vs_t": R._t(r - u),
            "cagr": float(np.prod(1 + r) ** (1 / years) - 1) if years > 0 else np.nan,
            "vol": float(r.std(ddof=1) * np.sqrt(R.PERIODS_PER_YEAR)),
            "sharpe": float(x.mean() / sd * np.sqrt(R.PERIODS_PER_YEAR)) if sd > 0 else np.nan,
            "max_dd": R._max_dd(r), "cash": float(c.mean() * R.PERIODS_PER_YEAR)}


def study(name: str, assets: dict, index: pd.Series, cash_index: pd.Series):
    """Per-grid metrics of every rule and period of one market, each rule's
    excess over all stocks year by year, and growth curves."""
    cfg = MARKETS[name]
    sig = signal_frame(assets, index)
    periods = cfg["split"] + (cfg["full"],)
    rows, years, curves = [], [], []
    for off in range(R.HOLD):
        dates = R.rebalance_dates(index, start=cfg["start"] or R.START, offset=off)
        p = eligible(R.panel(assets, "equity", index, dates), sig)
        cash = pd.Series(rates.period_cash(cash_index, index.index, dates, R.HOLD), index=np.arange(len(dates)))
        ports = {k: portfolio(p, m, inv, cash).set_index("period") for k, (m, inv) in rules(p, index).items()}
        base = ports["universo"]
        for rule, d in ports.items():
            ref = ports.get(REF.get(rule, ""))
            for lab, s, e in periods:
                sel = S._between(d, s, e)
                u = base.net.reindex(sel.index).to_numpy()
                row = {"market": name, "offset": off, "period": lab, "strategy": rule,
                       "n": float(sel.n[sel.on].median()) if sel.on.any() else 0.0,
                       "turnover": float(sel.turnover.mean()), "invested": float(sel.on.mean()),
                       **metrics(sel.net.to_numpy(), u, sel.cash.to_numpy())}
                if ref is not None:
                    diff = sel.net.to_numpy() - ref.net.reindex(sel.index).to_numpy()
                    row.update(vs_ref=float(diff.mean() * R.PERIODS_PER_YEAR), vs_ref_t=R._t(diff))
                rows.append(row)
            if rule in CURVES:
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
                invested=("invested", "median"), n_med=("n", "median"), grids=("alpha", "size"),
                vs_ref_med=("vs_ref", "median"), vs_ref_t_med=("vs_ref_t", "median")).reset_index()
    out["label"] = out.strategy.map(LABELS)
    return out


def verdict(tab: pd.DataFrame) -> pd.DataFrame:
    """The pass mark of the module docstring, candidate by candidate."""
    t = tab.set_index(["market", "period", "strategy"])

    def get(market, period, rule, col):
        key = (market, period, rule)
        return float(t.loc[key, col]) if key in t.index else np.nan

    t_main = {k: get(m, MARKETS[m]["full"][0], rule, "alpha_t_med") for k, (rule, m, _) in CANDIDATES.items()}
    h = S.holm({k: S.p_two_sided(v) if v > 0 else 1.0 for k, v in t_main.items()}, ALPHA_LEVEL)
    rows = []
    for k, (rule, m, rep) in CANDIDATES.items():
        full = MARKETS[m]["full"][0]
        sub = {lab: get(m, lab, rule, "alpha_med") for lab, _, _ in MARKETS[m]["split"]}
        rep_a = get(rep, MARKETS[rep]["full"][0], rule, "alpha_med")
        c1, c2, c3 = h[k][1], all(v > 0 for v in sub.values()), bool(rep_a > 0)
        rows.append({"candidate": k, "label": CANDIDATE_LABELS[k], "rule": rule, "detail": DETAIL[rule],
                     "market": m, "period": full, "alpha": get(m, full, rule, "alpha_med"), "t": t_main[k],
                     "p": S.p_two_sided(t_main[k]), "holm_threshold": h[k][0],
                     "t_needed": NormalDist().inv_cdf(1 - h[k][0] / 2),
                     "alpha_raw": get(m, full, rule, "alpha_raw_med"),
                     "sub": " · ".join(f"{lab}: {v * 100:+.1f}%" for lab, v in sub.items()),
                     "replication": rep, "alpha_rep": rep_a, "t_rep": get(rep, MARKETS[rep]["full"][0], rule, "alpha_t_med"),
                     "pass_holm": c1, "pass_periods": c2, "pass_rep": c3, "passed": c1 and c2 and c3})
    return pd.DataFrame(rows)


def years_table(years: pd.DataFrame) -> pd.DataFrame:
    y = years[years.strategy != "universo"]
    return y.groupby(["market", "strategy", "year"]).excess.median().reset_index()


def run(out: Path, refresh: bool = False) -> dict[str, pd.DataFrame]:
    """Every market, every rule; writes the tables to `out` as CSV."""
    grids, years, curves, skipped = [], [], [], []
    for name in MARKETS:
        assets, index, cash, skip = load_market(name, refresh)
        skipped += [{"market": name, "ticker": k, "reason": v} for k, v in sorted(skip.items())]
        g, y, c = study(name, assets, index, cash)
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
    ap.add_argument("--out", default="output/strategy_search2")
    ap.add_argument("--refresh", action="store_true", help="download the US/Europe prices and the rates again")
    args = ap.parse_args()
    tabs = run(Path(args.out), args.refresh)
    pd.set_option("display.width", 200)
    print(tabs["verdict"].drop(columns=["detail"]).to_string())
    print(json.dumps({"out": args.out}))


if __name__ == "__main__":
    main()
