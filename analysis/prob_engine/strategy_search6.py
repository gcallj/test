"""Sixth pre-registered batch (test 16): buying a few stocks from the top of
a ranking, each with a target and a stop, on the B3 and in Sweden.

Written and committed before the first run, like strategy_search.py to
strategy_search5.py (tests 10 to 15). Every rule is reported, pass or fail.

Why. The user buys "a few stocks among the best ranked, never a whole
portfolio", wants the ranking to weigh "the chance of the price passing the
target without triggering the stop", to keep away from stocks below an
average, and to use the stage to time the entry. Tests 10 to 15 judged whole
portfolios (thirds, tens of stocks); this one judges what the user does: each
period, the top 3 or top 5 of a ranking, each bought with a target and a stop.

What is known already, so a pass is not expected. The engine's forecasts are
calibrated for how far a price moves, not for where (walk-forward ranking IC
of the analogs' expected return 0.011, t 0.90). On the B3 the GA's "Stage 2
ideal" did worse than the other stages over 20 sessions (t -2.1). Momentum
(B3) and low correlation (Sweden) are the scores with evidence.

The trade, the same for every rule and for the yardstick. Signal at a
session's close; entry at the next close; stop K_STOP x sigma x sqrt(20)
below the entry and target RR times that above it (in log terms), sigma being
the engine's daily volatility forecast at the signal close
(features.build_features); exit at the first touch of either (daily high and
low; the stop when both touch on one day), else at the close 20 sessions
after the entry; 0.55% per round trip. With sigma 2% a day: stop -8.6%,
target +19.6%.

Scores, at the signal close, from data up to it
  palvo   the engine's chance that this trade reaches the target before the
          stop: report.py's plan (multiplier 1.0, 20 sessions) from analogs
          whose outcome was known that day, each market's estimator as on its
          dashboard (B3 base_vol, Sweden blend: the walk-forward's choice)
  ev      the engine's expected return of the trade after costs, same analogs
  metodo  the market's score with evidence: on the B3 12-1 momentum (close 21
          sessions back over close 252 back; higher first, test 13); in Sweden
          the correlation of 252 daily log returns with the equal-weight index
          of the list (lower first, test 14)
  combo   the mean of the percentile ranks of palvo and metodo among the
          stocks that pass the filter
Filters
  todas    every eligible stock
  mm200    close at or above its 200-session average
  estagio  mm200, and the stage is Stage 2 ideal or Stage 2 momentum (the
           GA's COMPRAR; features.minervini_stage_codes)
Rules, 26 per market
  <score>_<filter>_<n>: the n best by the score among the stocks that pass
  the filter (ties by ticker), n = 3 or 5, 1/n of the money each; when fewer
  pass, the rest of the money earns cash
  so_mm200, so_estagio: every stock that passes the filter, equal weights

Eligible: the equities of each dashboard's universe (B3: universe.load_universe
without FIIs, crypto or the index; Sweden: universe.load_universe_se without
the index) with a bar on the signal close, the engine's features and a
forecast (find_neighbours; at least 500 analogs of the stock resolved, as
the walk-forward), the score defined, and the trade's 21 sessions after the
signal in the data.

Measure (the régua of tests 12 to 15). Signals every 20 sessions from
2016-01-04 (the walk-forward's start), 20 grids each starting one session
later. A rule's return in a period is its trades' mean, plus cash on the
money not invested. Jensen's alpha of (rule - cash) on (yardstick - cash),
the yardstick being the same trade on every eligible stock at equal weights,
annualized by 252/20; the median of the 20 grids, with its t. Cash: CDI on
the B3, Riksbank in Sweden. Period 2016–2026; halves 2016–2020 and 2021–2026.

Pass mark, per market, one family of 26 (test 14's machinery). T = the
median t of the grids. Aprovado: Romano and Wolf's stepdown at 5% (one
side), stationary bootstrap of the aligned periods (mean block 6, 20,000
draws, seed 20261219), and alpha above zero in both halves. Promissor:
Benjamini and Hochberg at 10% and both halves. Não passou: the rest.

The dashboard, fixed now. The single dashboard ranks each market's stocks by
its approved rule with the highest T (that rule's score and filter). With
none approved, by the market's score (metodo), leaving out stocks below their
200-session average (the user's protection), with the stage and the engine's
chances beside each stock but not ordering it.

Reported, never a pass mark
  * For every rule and the yardstick: the share of trades that hit the
    target first, that hit the stop first, and the mean trade return.
  * The trade against holding: the yardstick's mean trade return minus the
    mean 20-session buy-and-hold return of the same stocks, after costs.
  * palvo's calibration: the predicted chance against the share of trades
    that hit the target first, by tenths of the prediction, over every
    eligible stock and session; and the mean Spearman correlation, date by
    date on grid 0, between palvo and the trade's return (t of the mean).
  * Every rule with costs doubled; the probability of backtest overfitting.

Seen before. Momentum and low correlation were picked by tests 13 and 14 on
these years; palvo and ev come from an engine whose estimator was chosen on
2016–2026 forecasts; the stage filter was judged in tests 4 to 7
(stage_test.py, stage_rule_test.py) as whole portfolios. A rule that passes
beat 25 others and the yardstick, in sample, among companies listed today.
Three stocks a period make each result noisy; the bootstrap counts that.

Data, counted before any return was computed: the B3 universe has 76
equities with the engine's history, Sweden 106. The code was run end to
end on two made-up markets of 30 stocks of random prices before this file
was committed (timing and plumbing only): about 3 minutes in 8 processes; no
rule was approved there.
"""

from __future__ import annotations

import argparse
import json
import math
import os
from multiprocessing import get_context
from pathlib import Path

import numpy as np
import pandas as pd

from analysis.prob_engine import rates
from analysis.prob_engine import stage_rule_test as R
from analysis.prob_engine import strategy_search as S
from analysis.prob_engine import strategy_search4 as S4
from analysis.prob_engine.engine import find_neighbours, resolved_masks, usable_rows
from analysis.prob_engine.features import STAGE_LABELS, first_hit_outcome

HOME = ("B3", "Suécia")
START = "2016-01-01"
Z = R.HOLD  # 20 sessions
K_STOP = 1.0
RR = 2.0
COST = 2 * R.COST_ONE_WAY  # 0.55% round trip
TOPS = (3, 5)
BUY_STAGES = (3, 4)  # Stage 2 Alta - ideal, Stage 2 Alta - momentum
MIN_RESOLVED = 500
SEED = 20261219
ESTIMATOR = {"B3": "base_vol", "Suécia": "blend"}
CASH = {"B3": "cdi", "Suécia": "riksbank"}
SCORES = ("palvo", "ev", "metodo", "combo")
FILTERS = ("todas", "mm200", "estagio")
RULES = tuple(f"{s}_{f}_{n}" for s in SCORES for f in FILTERS for n in TOPS) + ("so_mm200", "so_estagio")
SPLIT = (("2016–2020", None, "2021-01-01"), ("2021–2026", "2021-01-01", None))
FULL = ("2016–2026", None, None)
COLS = ["date", "ticker", "p_alvo", "p_stop", "ev", "code", "ret", "hold", "stage", "above", "score", "dist200",
        "sigma"]
SCORE_LABEL = {"palvo": "chance de bater o alvo antes do stop", "ev": "retorno esperado do plano",
               "metodo": "nota do método do mercado", "combo": "chance + nota do método"}
FILTER_LABEL = {"todas": "todas as ações", "mm200": "só acima da média de 200",
                "estagio": "só acima da média de 200 e no estágio de compra"}


def label(rule: str) -> str:
    if rule == "so_mm200":
        return "Todas acima da média de 200"
    if rule == "so_estagio":
        return "Todas no estágio de compra"
    s, f, n = rule.split("_")
    return f"{n} primeiras por {SCORE_LABEL[s]}, {FILTER_LABEL[f]}"


# ---------------------------------------------------------------- the engine's plan

def components(pool, q, est: str, z: int):
    """report.components: the analog sets an estimator uses."""
    if est == "knn_tk":
        return [q.tk_rows[z]]
    if est == "knn_pool":
        return [q.pool_rows[z]]
    if est == "blend":
        return [q.tk_rows[z], q.pool_rows[z]]
    return [q.tk_valid[z]]


def scaled_paths(pool, rows, sigma_now: float, z: int, raw: bool = False):
    """report.scaled_paths: analog paths on today's volatility scale."""
    s = pool.sigma[rows][:, None] if raw else sigma_now
    return pool.upn[rows, :z] * s, pool.downn[rows, :z] * s, pool.retn[rows, :z] * s


def levels(sigma: float) -> tuple[float, float]:
    """(target, stop) of the trade in log terms."""
    stop = K_STOP * sigma * math.sqrt(Z)
    return RR * stop, stop


def plan_probs(pool, q, est: str, sigma: float) -> tuple[float, float, float]:
    """(chance of the target first, of the stop first, expected return after
    costs) of the trade, as report.py's plan."""
    tgt, stp = levels(sigma)
    comps = components(pool, q, est, Z)
    p_alvo = p_stop = ev = 0.0
    for c in comps:
        up, dn, rt = scaled_paths(pool, c, sigma, Z, raw=(est == "base"))
        res, code = first_hit_outcome(up, dn, rt, tgt, stp, Z)
        w = 1.0 / len(comps)
        p_alvo += w * float(np.mean(code == 1))
        p_stop += w * float(np.mean(code == -1))
        ev += w * float(np.mean(np.expm1(res)))
    return p_alvo, p_stop, ev - COST


def realized(a, i: int) -> tuple[int, float, float]:
    """(code, trade return after costs, buy-and-hold return after costs) of
    the trade signalled at row i: entry at the close of row i + 1."""
    tgt, stp = levels(float(a.sigma[i]))
    j = slice(i + 1, i + 2)
    res, code = first_hit_outcome(a.up[j], a.down[j], a.ret[j], tgt, stp, Z)
    return int(code[0]), float(np.expm1(res[0])) - COST, float(np.expm1(a.ret[i + 1, Z - 1])) - COST


# ---------------------------------------------------------------- markets

def fake_market(name: str, n_stocks: int = 30, seed: int = 7):
    """A made-up market of random prices with the real engine on top, for
    the dry run and the unit tests only."""
    from analysis.prob_engine.engine import build_pool, feature_scale, prepare_asset
    rng = np.random.default_rng(seed + (0 if name == "B3" else 1))
    idx = pd.bdate_range("2010-01-04", "2026-12-17")
    n = len(idx)
    mkt = np.cumsum(rng.normal(0.0003, 0.012, n))
    index = pd.Series(100 * np.exp(mkt), index=idx, name="index")
    market = {"b3": index}
    assets = {}
    for k in range(n_stocks):
        start = int(rng.integers(0, n // 4))
        r = rng.uniform(0.3, 1.4) * np.diff(mkt, prepend=0) + rng.normal(0, 0.015, n)
        c = 50 * np.exp(np.cumsum(r))
        hi = c * np.exp(np.abs(rng.normal(0, 0.008, n)))
        lo = c * np.exp(-np.abs(rng.normal(0, 0.008, n)))
        df = pd.DataFrame({"Open": c, "High": hi, "Low": lo, "Close": c,
                           "Volume": rng.integers(10_000, 1_000_000, n).astype(float)}, index=idx).iloc[start:]
        a = prepare_asset(f"FK{k:02d}.ST", df, market)
        if a is not None:
            a.cls = "equity"
            assets[a.ticker] = a
    scale = feature_scale(list(assets.values()))
    pool = build_pool("equity", list(assets.values()), scale)
    return assets, pool, scale, index, pd.Series(np.exp(np.cumsum(np.full(n, 0.0001))), index=idx)


def load(name: str, fake: bool = False):
    """(stocks, equity pool, feature scale, market close, cash index)."""
    if fake:
        return fake_market(name)
    from analysis.prob_engine import universe
    if name == "B3":
        assets, pools, scale, _, market = universe.load_universe()
    else:
        assets, pools, scale, _, market = universe.load_universe_se()
    index = market["b3"]  # Ibovespa or OMXS30: the calendar
    stocks = {t: a for t, a in assets.items() if a.cls == "equity" and not t.startswith("^")}
    return stocks, pools["equity"], scale, index, rates.load_cash(CASH[name], extend_to=index.index[-1])


def method_score(name: str, stocks: dict) -> dict[str, np.ndarray]:
    """Each stock's metodo score on each of its rows, signed so that higher
    is better: 12-1 momentum on the B3, minus the 252-session correlation
    with the equal-weight index of the list in Sweden."""
    out = {}
    if name == "B3":
        for t, a in stocks.items():
            c = a.px["Close"].astype(float)
            out[t] = (c.shift(21) / c.shift(252) - 1.0).to_numpy()
        return out
    closes = pd.DataFrame({t: a.px["Close"] for t, a in stocks.items()}).sort_index()
    r = np.log(closes).diff()
    keep = closes.notna().sum(axis=1) >= min(20, max(2, closes.shape[1] // 2))
    m = r[keep].mean(axis=1, skipna=True).reindex(closes.index)
    for t, a in stocks.items():
        rt = np.log(a.px["Close"].astype(float)).diff()
        mt = m.reindex(rt.index)
        out[t] = -rt.rolling(252, min_periods=240).corr(mt).to_numpy()
    return out


def prep(name: str, stocks: dict, pool, scale) -> dict:
    """What a worker needs for every signal date."""
    score = method_score(name, stocks)
    w = {"stocks": stocks, "pool": pool, "scale": scale, "est": ESTIMATOR[name], "score": score, "name": name,
         "pos": {}, "usable": {}, "stage": {}, "dist200": {}}
    for t, a in stocks.items():
        w["pos"][t] = {int(d): i for i, d in enumerate(a.day)}
        w["usable"][t] = set(usable_rows(a).tolist())
        w["stage"][t] = a.feats["stage"].to_numpy()
        w["dist200"][t] = a.feats["dist_ma200"].to_numpy()
    return w


def rows_for_date(w: dict, D: pd.Timestamp) -> list[tuple]:
    """One row per eligible stock signalled at the close of D."""
    pool, scale, est = w["pool"], w["scale"], w["est"]
    dnum = int(np.datetime64(pd.Timestamp(D).date(), "D").astype(np.int64))
    masks = resolved_masks(pool, dnum)
    out = []
    for t, a in w["stocks"].items():
        i = w["pos"][t].get(dnum)
        if i is None or i + 1 + Z >= a.n or i not in w["usable"][t] or t not in pool.offsets:
            continue
        lo, hi = pool.offsets[t]
        if int(masks[60][lo:hi].sum()) < MIN_RESOLVED:
            continue
        sc = w["score"][t][i]
        if not np.isfinite(sc):
            continue
        sigma = float(a.sigma[i])
        q = find_neighbours(pool, t, a.X[i] / scale, sigma, dnum, masks=masks)
        if q is None:
            continue
        p_alvo, p_stop, ev = plan_probs(pool, q, est, sigma)
        code, ret, hold = realized(a, i)
        d200 = float(w["dist200"][t][i])
        out.append((pd.Timestamp(D), t, p_alvo, p_stop, ev, code, ret, hold, int(w["stage"][t][i]),
                    bool(np.isfinite(d200) and d200 >= 0), float(sc), d200, sigma))
    return out


_W: dict = {}


def _worker_init(name: str, fake: bool):
    stocks, pool, scale, _, _ = load(name, fake)
    _W.update(prep(name, stocks, pool, scale))


def _worker(dates: list) -> list:
    out = []
    for D in dates:
        out += rows_for_date(_W, D)
    return out


def signal_dates(index: pd.Series) -> list[pd.Timestamp]:
    cal = index.index
    lo = int(cal.searchsorted(pd.Timestamp(START)))
    return list(cal[lo:len(cal) - Z - 2])


def panel(name: str, workers: int = 8, fake: bool = False, progress=print) -> tuple[pd.DataFrame, pd.Series, pd.Series]:
    """Every eligible stock on every signal date, with its scores and its
    trade's outcome, computed in `workers` processes."""
    stocks, pool, scale, index, cash = load(name, fake)
    dates = signal_dates(index)
    n_chunks = max(1, workers * 6)
    chunks = [dates[k::n_chunks] for k in range(n_chunks)]
    if workers <= 1:
        _W.update(prep(name, stocks, pool, scale))
        parts = [_worker(c) for c in chunks]
    else:
        with get_context("spawn").Pool(workers, initializer=_worker_init, initargs=(name, fake)) as p:
            parts = []
            for k, part in enumerate(p.imap_unordered(_worker, chunks)):
                parts.append(part)
                if progress and (k + 1) % workers == 0:
                    progress(f"{name}: {k + 1}/{len(chunks)} blocos de datas")
    rows = [r for part in parts for r in part]
    df = pd.DataFrame(rows, columns=COLS).sort_values(["date", "ticker"]).reset_index(drop=True)
    return df, index, cash


# ---------------------------------------------------------------- rules

def picks(g: pd.DataFrame, rule: str) -> tuple[pd.DataFrame, int]:
    """The stocks a rule buys from one date's rows, and the number of slots
    (n; the money is split in n parts, the empty ones in cash)."""
    above = g.above.astype(bool)
    stage_ok = g.stage.isin(BUY_STAGES)
    if rule in ("so_mm200", "so_estagio"):
        h = g[above] if rule == "so_mm200" else g[above & stage_ok]
        return h, len(h)
    s, f, n = rule.split("_")
    n = int(n)
    h = g if f == "todas" else g[above] if f == "mm200" else g[above & stage_ok]
    if not len(h):
        return h, n
    if s == "palvo":
        key = h.p_alvo
    elif s == "ev":
        key = h.ev
    elif s == "metodo":
        key = h.score
    else:
        key = (h.p_alvo.rank(pct=True) + h.score.rank(pct=True)) / 2.0
    order = h.assign(_k=key.to_numpy()).sort_values(["_k", "ticker"], ascending=[False, True])
    return order.head(n), n


def period_return(g: pd.DataFrame, rule: str, cash: float, col: str = "ret") -> tuple[float, list[int]]:
    """A rule's return in one period and the codes of its trades."""
    h, n = picks(g, rule)
    if n == 0:
        return cash, []
    invested = len(h) / n
    r = float(h[col].sum()) / n + (1.0 - invested) * cash
    return r, h.code.tolist()


def evaluate(df: pd.DataFrame, index: pd.Series, cash_index: pd.Series, name: str, progress=print):
    """Per grid and period, each rule's metrics; the bootstrap input; trade
    outcome counts."""
    by_date = {d: g for d, g in df.groupby("date")}
    rows, boot, codes = [], [], []
    for off in range(R.HOLD):
        dates = R.rebalance_dates(index, start=START, offset=off)
        dates = pd.DatetimeIndex([d for d in dates if d in by_date])
        cash = rates.period_cash(cash_index, index.index, dates, Z)
        yard = np.array([float(by_date[d].ret.mean()) for d in dates])
        yard2 = yard - COST
        hold = np.array([float(by_date[d].hold.mean()) for d in dates])
        per = {"universo": yard}
        per2 = {"universo": yard2}
        for rule in RULES:
            rr, rr2 = [], []
            for d, c in zip(dates, cash):
                r, cd = period_return(by_date[d], rule, float(c))
                rr.append(r)
                h, n = picks(by_date[d], rule)
                rr2.append(r - (len(h) / n * COST if n else 0.0))
                if off == 0:
                    codes += [{"market": name, "rule": rule, "code": x} for x in cd]
            per[rule], per2[rule] = np.array(rr), np.array(rr2)
        if off == 0:
            codes += [{"market": name, "rule": "universo", "code": int(x)} for d in dates for x in by_date[d].code]
        frame = pd.DataFrame({"date": dates, "cash": cash})
        for lab, s, e in SPLIT + (FULL,):
            m = np.ones(len(dates), bool)
            if s:
                m &= dates >= pd.Timestamp(s)
            if e:
                m &= dates < pd.Timestamp(e)
            for rule in ("universo",) + RULES:
                y, x, c = per[rule][m], yard[m], cash[m]
                a, t, b = S.alpha_t(y - c, x - c)
                a2, t2, _ = S.alpha_t(per2[rule][m] - c, yard2[m] - c)
                rows.append({"market": name, "offset": off, "period": lab, "rule": rule,
                             "alpha": a * R.PERIODS_PER_YEAR, "alpha_t": t, "beta": b,
                             "alpha_2x": a2 * R.PERIODS_PER_YEAR, "alpha_2x_t": t2,
                             "mean": float(y.mean()), "yard_mean": float(x.mean()),
                             "plan_vs_hold": float((x - hold[m]).mean()), "periods": int(m.sum())})
        boot.append({"x": yard - cash, "y": np.vstack([per[r] - cash for r in RULES]), "date": dates.to_numpy()})
        if progress:
            progress(f"{name}: grade {off + 1}/{R.HOLD}")
    return pd.DataFrame(rows), boot, pd.DataFrame(codes)


def calibration(df: pd.DataFrame, name: str) -> pd.DataFrame:
    """palvo against the share of trades that hit the target first, by
    tenths of the prediction."""
    q = df.assign(hit=(df.code == 1).astype(float), bin=np.minimum((df.p_alvo * 10).astype(int), 9))
    out = q.groupby("bin").agg(p_mean=("p_alvo", "mean"), freq=("hit", "mean"), n=("hit", "size")).reset_index()
    out.insert(0, "market", name)
    return out


def rank_ic(df: pd.DataFrame, index: pd.Series, name: str) -> dict:
    """Mean Spearman correlation between palvo and the trade's return, date
    by date on grid 0 (non-overlapping trades)."""
    dates = set(R.rebalance_dates(index, start=START, offset=0))
    ics = []
    for d, g in df[df.date.isin(dates)].groupby("date"):
        if len(g) >= 10:
            r = g.p_alvo.rank().corr(g.ret.rank())
            if np.isfinite(r):
                ics.append(r)
    s = pd.Series(ics, dtype=float)
    t = float(s.mean() / (s.std(ddof=1) / math.sqrt(len(s)))) if len(s) > 2 else np.nan
    return {"market": name, "mean_ic": float(s.mean()) if len(s) else np.nan, "t": t, "dates": int(len(s))}


def table(grid: pd.DataFrame) -> pd.DataFrame:
    g = grid.groupby(["market", "period", "rule"], sort=False)
    out = g.agg(alpha_med=("alpha", "median"), alpha_min=("alpha", "min"), alpha_max=("alpha", "max"),
                alpha_t_med=("alpha_t", "median"), beta=("beta", "median"), alpha_2x=("alpha_2x", "median"),
                mean=("mean", "median"), yard_mean=("yard_mean", "median"), plan_vs_hold=("plan_vs_hold", "median"),
                periods=("periods", "median")).reset_index()
    out["label"] = out.rule.map(lambda r: "Todas as ações (régua)" if r == "universo" else label(r))
    return out


def verdict(tab: pd.DataFrame, inf: dict, codes: pd.DataFrame) -> pd.DataFrame:
    t = tab.set_index(["market", "period", "rule"])
    rows = []
    for name in inf:
        i = inf[name]
        c = codes[codes.market == name]
        rate = lambda rule, v: float((c[c.rule == rule].code == v).mean()) if (c.rule == rule).any() else np.nan
        for j, rule in enumerate(RULES):
            get = lambda p, col: float(t.loc[(name, p, rule), col]) if (name, p, rule) in t.index else np.nan
            halves = [get(lab, "alpha_med") for lab, _, _ in SPLIT]
            ok_halves = all(h > 0 for h in halves)
            rw, fdr = bool(i["p_rw"][j] <= S4.FWER), bool(i["q_bh"][j] <= S4.FDR)
            alpha = get(FULL[0], "alpha_med")
            status = "aprovado" if rw and ok_halves else "promissor" if fdr and ok_halves else "não passou"
            reason = "" if status != "não passou" else (
                "abaixo da régua" if not alpha > 0 else "perdeu numa das metades" if (rw or fdr) else "t abaixo do corte")
            rows.append({"market": name, "rule": rule, "label": label(rule), "alpha": alpha, "t": float(i["T"][j]),
                         "t_needed": float(i["bar"][j]), "p_rw": float(i["p_rw"][j]), "q_bh": float(i["q_bh"][j]),
                         "alpha_h1": halves[0], "alpha_h2": halves[1], "alpha_2x": get(FULL[0], "alpha_2x"),
                         "mean": get(FULL[0], "mean"), "yard_mean": get(FULL[0], "yard_mean"),
                         "hit": rate(rule, 1), "stop": rate(rule, -1), "hit_yard": rate("universo", 1),
                         "stop_yard": rate("universo", -1), "status": status, "reason": reason})
    v = pd.DataFrame(rows)
    v["basis"] = False
    for name in inf:
        ok = v[(v.market == name) & (v.status == "aprovado")].sort_values("t", ascending=False)
        if len(ok):
            v.loc[ok.index[0], "basis"] = True
    return v


def run(out: Path, workers: int = 8, fake: bool = False, draws: int = S4.BOOT) -> dict[str, pd.DataFrame]:
    grids, codes, cals, ics, pbos, inf, panels = [], [], [], [], [], {}, []
    for name in HOME:
        df, index, cash = panel(name, workers, fake)
        print(f"{name}: {len(df)} linhas, {df.date.nunique()} datas, {df.ticker.nunique()} ações", flush=True)
        grid, boot, cd = evaluate(df, index, cash, name, progress=None)
        grids.append(grid)
        codes.append(cd)
        cals.append(calibration(df, name))
        ics.append(rank_ic(df, index, name))
        inf[name] = S4.inference(boot, draws=draws, seed=SEED)
        pbos.append({"market": name, **S4.pbo(boot), "periods": inf[name]["periods"]})
        panels.append(df.assign(market=name))
    tab = table(pd.concat(grids, ignore_index=True))
    tabs = {"table": tab, "verdict": verdict(tab, inf, pd.concat(codes, ignore_index=True)),
            "calibration": pd.concat(cals, ignore_index=True), "ic": pd.DataFrame(ics), "pbo": pd.DataFrame(pbos)}
    out.mkdir(parents=True, exist_ok=True)
    for k, v in tabs.items():
        v.to_csv(out / f"{k}.csv", index=False)
    pd.concat(panels, ignore_index=True).to_pickle(out / "panel.pkl")
    return tabs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="output/strategy_search6")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument("--fake", action="store_true", help="a made-up market (dry run of the code only)")
    ap.add_argument("--draws", type=int, default=S4.BOOT)
    args = ap.parse_args()
    tabs = run(Path(args.out), args.workers, args.fake, args.draws)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_rows", 100)
    v = tabs["verdict"].sort_values(["market", "t"], ascending=[True, False])
    print(v[["market", "rule", "alpha", "t", "t_needed", "p_rw", "alpha_h1", "alpha_h2", "hit", "stop", "hit_yard",
             "status"]].round(3).to_string())
    print(tabs["ic"].to_string())
    print(tabs["pbo"].to_string())
    print(json.dumps({"out": args.out}))


if __name__ == "__main__":
    main()


# ---------------------------------------------------------------- for the dashboard, not part of the test

def today(name: str, stocks: dict, pool, scale) -> pd.DataFrame:
    """Every eligible stock at the last close with the test's scores and the
    trade's levels: the dashboard's ranking (no outcome yet)."""
    w = prep(name, stocks, pool, scale)
    rows = []
    for t, a in stocks.items():
        i = a.n - 1
        sc = w["score"][t][i]
        if t not in pool.offsets or not np.isfinite(sc) or not np.isfinite(a.X[i]).all() or not a.sigma[i] > 0:
            continue
        sigma = float(a.sigma[i])
        q = find_neighbours(pool, t, a.X[i] / scale, sigma, int(a.day[i]))
        if q is None:
            continue
        p_alvo, p_stop, ev = plan_probs(pool, q, w["est"], sigma)
        tgt, stp = levels(sigma)
        close = float(a.px["Close"].iloc[i])
        d200 = float(w["dist200"][t][i])
        st = int(w["stage"][t][i])
        rows.append({"ticker": t, "date": a.px.index[i], "close": close, "p_alvo": p_alvo, "p_stop": p_stop,
                     "p_prazo": 1.0 - p_alvo - p_stop, "ev": ev, "alvo": math.expm1(tgt), "stop": -math.expm1(-stp),
                     "alvo_price": close * math.exp(tgt), "stop_price": close * math.exp(-stp), "score": float(sc),
                     "stage": st, "stage_label": STAGE_LABELS[st], "above": bool(np.isfinite(d200) and d200 >= 0),
                     "dist200": d200, "buy_stage": st in BUY_STAGES})
    return pd.DataFrame(rows)
