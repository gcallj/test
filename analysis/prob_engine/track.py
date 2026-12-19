"""Real tracking of the dashboards' methods, from the first run on.

Every 20 sessions of a market's calendar, counted from the first formation
in its log, each tracked method forms a portfolio at that close with
strategy_search4.picks_at (strategy_search5's in Sweden, from test 15 on),
from data up to that close only. The log keeps
each formation as formed and is never rewritten: a later run only appends
the formations that came due. A formation is entered at the next close and
held to the entry of the next one (or to the last close while it runs),
after costs: 0.275% per side on the weights changed (twice for small), the
first formation paying to enter. The yardstick (every eligible stock at
equal weights) is formed the same way.

Nothing here enters a test: it is the out-of-sample record the backtests
cannot give. Prices are the adjusted closes of the cache, read at each run.
"""

from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pandas as pd

from analysis.prob_engine import stage_rule_test as R
from analysis.prob_engine import strategy_search4 as S4
from analysis.prob_engine.data import REPO_ROOT

# PROB_ENGINE_TRACK_DIR points a trial run at another folder, leaving the real log alone
TRACK_DIR = Path(os.environ.get("PROB_ENGINE_TRACK_DIR", REPO_ROOT / "output" / "prob_engine_track"))
FILES = {"B3": "b3.csv", "Suécia": "se.csv"}
EVERY = R.HOLD
CASH = "CAIXA"  # the log's row for the weight left in cash
COLUMNS = ["k", "date", "rule", "ticker", "weight"]


def log_path(market: str, root: Path = TRACK_DIR) -> Path:
    return root / FILES[market]


def load_log(market: str, root: Path = TRACK_DIR) -> pd.DataFrame:
    p = log_path(market, root)
    if not p.exists():
        return pd.DataFrame(columns=COLUMNS)
    return pd.read_csv(p, parse_dates=["date"])


def due(calendar: pd.DatetimeIndex, log: pd.DataFrame) -> list[tuple[int, pd.Timestamp]]:
    """(number, date) of the formations that came due: the first at the last
    close; then one every 20 sessions after the log's last formation."""
    last = len(calendar) - 1
    if log.empty:
        return [(0, calendar[last])]
    k = int(log.k.max())
    pos = int(calendar.get_indexer([pd.Timestamp(log[log.k == k].date.iloc[0])])[0])
    out = []
    while pos >= 0 and pos + EVERY <= last:
        pos += EVERY
        k += 1
        out.append((k, calendar[pos]))
    return out


def _held(log: pd.DataFrame, rule: str, k: int) -> dict[str, float]:
    g = log[(log.rule == rule) & (log.k == k) & (log.ticker != CASH)]
    return dict(zip(g.ticker, g.weight.astype(float)))


def _picks(m, at, prev: dict, k: int):
    """The market's own picks_at (strategy_search5.Market has one, with test
    15's rules), else test 14's."""
    own = getattr(m, "picks_at", None)
    return own(at, prev=prev, k=k) if callable(own) else S4.picks_at(m, at, prev=prev, k=k)


def _rows(k: int, at, rules: list[str], weights: dict) -> pd.DataFrame:
    rows = []
    for r in rules:
        w = weights[r]
        rows += [{"k": k, "date": at, "rule": r, "ticker": t, "weight": float(x)} for t, x in sorted(w.items())]
        rest = 1.0 - sum(w.values())
        if rest > 1e-9:
            rows.append({"k": k, "date": at, "rule": r, "ticker": CASH, "weight": rest})
    return pd.DataFrame(rows, columns=COLUMNS)


def update(m: S4.Market, rules: list[str], root: Path = TRACK_DIR) -> pd.DataFrame:
    """Append the formations that came due for `rules` (and the yardstick);
    return the whole log. A rule new to the log joins the latest formation
    while that formation is at the last close in the data (its entry close,
    and so every return it will earn, still unknown); otherwise it starts at
    the next formation. Rows already in the log are never changed."""
    log = load_log(m.name, root)
    rules = list(dict.fromkeys(["universo"] + list(rules)))
    if not log.empty:
        k = int(log.k.max())
        at = pd.Timestamp(log[log.k == k].date.iloc[0])
        missing = [r for r in rules if not ((log.k == k) & (log.rule == r)).any()]
        if missing and int(m.calendar.get_indexer([at])[0]) == len(m.calendar) - 1:
            prev = {r: _held(log, r, k - 1) for r in missing} if k > 0 else {}
            _, weights, _ = _picks(m, at, prev, k)
            log = pd.concat([log, _rows(k, at, missing, weights)], ignore_index=True)
    for k, at in due(m.calendar, log):
        prev = {r: _held(log, r, k - 1) for r in rules} if k > 0 else {}
        _, weights, _ = _picks(m, at, prev, k)
        new = _rows(k, at, rules, weights)
        log = new if log.empty else pd.concat([log, new], ignore_index=True)
    p = log_path(m.name, root)
    p.parent.mkdir(parents=True, exist_ok=True)
    log.to_csv(p, index=False, date_format="%Y-%m-%d")
    return log


def performance(m: S4.Market, log: pd.DataFrame) -> pd.DataFrame:
    """One row per rule and formation: entry, exit, return after costs, the
    yardstick's, cash's, and the running totals."""
    cal = m.calendar
    last = len(cal) - 1
    closes = {t: a.px["Close"].astype(float) for t, a in m.assets.items()}
    cash = S4.S3._on(m.cash, cal)
    dates = log.groupby("k").date.first().map(pd.Timestamp).to_dict()
    out = []
    for rule, g in log.groupby("rule", sort=False):
        prev: dict[str, float] = {}
        cost = S4.SMALL_COST if rule == "small" else R.COST_ONE_WAY
        for k in sorted(g.k.unique()):
            rows = g[g.k == k]
            w = {t: float(x) for t, x in zip(rows.ticker, rows.weight) if t != CASH}
            pos = int(cal.get_indexer([dates[k]])[0])
            entry = pos + 1
            nxt = dates.get(k + 1)
            exit_ = int(cal.get_indexer([nxt])[0]) + 1 if nxt is not None else last
            status = "aguardando a entrada" if entry > last else ("em curso" if nxt is None else "fechada")
            turnover = sum(abs(w.get(t, 0.0) - prev.get(t, 0.0)) for t in set(w) | set(prev))
            prev = w
            if entry > last:
                turnover = 0.0  # paid at the entry, which has not come yet
            if entry > last or exit_ <= entry:
                gross, c = 0.0, 0.0
            else:
                d0, d1 = cal[entry], cal[min(exit_, last)]
                c = float(cash.loc[d1] / cash.loc[d0] - 1.0)
                gross = sum(x * (float(closes[t].asof(d1) / closes[t].asof(d0)) - 1.0) for t, x in w.items())
                gross += (1.0 - sum(w.values())) * c
            out.append({"rule": rule, "k": int(k), "date": dates[k], "entry": cal[entry] if entry <= last else pd.NaT,
                        "exit": cal[min(exit_, last)] if entry <= last else pd.NaT, "status": status,
                        "gross": gross, "cost": turnover * cost, "ret": gross - turnover * cost, "cash": c,
                        "n": len(w), "cash_weight": 1.0 - sum(w.values())})
    perf = pd.DataFrame(out)
    if perf.empty:
        return perf
    base = perf[perf.rule == "universo"].set_index("k").ret
    perf["yardstick"] = perf.k.map(base)
    perf["excess"] = perf.ret - perf.yardstick
    perf["total"] = perf.groupby("rule").ret.transform(lambda r: (1 + r).cumprod() - 1)
    perf["total_yardstick"] = perf.groupby("rule").yardstick.transform(lambda r: (1 + r).cumprod() - 1)
    return perf


def portfolio_of(log: pd.DataFrame, rule: str) -> tuple[pd.DataFrame, int | None]:
    """The rule's latest formation, each stock marked comprar / manter /
    vender against the formation before (vender: held before, not now)."""
    g = log[log.rule == rule]
    if g.empty:
        return pd.DataFrame(columns=["ticker", "weight", "action"]), None
    k = int(g.k.max())
    now, before = _held(log, rule, k), (_held(log, rule, k - 1) if k > 0 else {})
    rows = [{"ticker": t, "weight": w, "action": "manter" if t in before else "comprar"} for t, w in now.items()]
    rows += [{"ticker": t, "weight": 0.0, "action": "vender"} for t in before if t not in now]
    return pd.DataFrame(rows), k


def next_date(calendar: pd.DatetimeIndex, date: pd.Timestamp) -> pd.Timestamp:
    """The next formation's date: 20 sessions after `date`, counting future
    sessions as business days (holidays not known yet)."""
    pos = int(calendar.get_indexer([pd.Timestamp(date)])[0])
    ahead = pos + EVERY - (len(calendar) - 1)
    if ahead <= 0:
        return calendar[pos + EVERY]
    return pd.Timestamp(np.busday_offset(calendar[-1].date(), ahead, roll="forward"))
