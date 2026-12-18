"""Does dropping the bottom third by 12-month momentum improve the GA's buys?

Two views, because neither is enough alone:

A. Long history (2011-2026), using the GA's stage rule for COMPRAR (Stage 2
   ideal + momentum) as a stand-in for its buy decisions. Same yardstick as
   stage_rule_test: equal weight, 20-session holds entered the session after
   the signal, 0.55% round trip on turnover, all 20 rebalance grids. The
   bottom third is ranked across every eligible stock that day, not only
   among the GA's picks.

B. The GA's real BUY signals committed in Mar-Apr/2026, split by where the
   stock stood in the 12-month momentum ranking on the signal day. Few
   weeks of signals in one market regime: descriptive, not proof.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from analysis.prob_engine import momentum_test as M, signal_audit, stage_rule_test as R

SHOWN = ("ga_comprar", "ga_sem_bot", "ga_so_bot", "sem_bot_12m")
LABELS = {
    "ga_comprar": "Regra do GA: COMPRAR",
    "ga_sem_bot": "COMPRAR do GA sem o terço de menor momento",
    "ga_so_bot": "Só as COMPRAS do GA no terço de menor momento",
    "sem_bot_12m": "Todas as ações menos o terço de menor momento",
}
GA_BUY_STAGES = (R.IDEAL, R.MOMENTUM)
FULL = ("2011–2026", None, None)


def masks(p: pd.DataFrame) -> dict[str, pd.Series]:
    bottom = p.groupby("period")["mom_12m"].rank(pct=True) <= 1 / 3
    ga = p.stage.isin(GA_BUY_STAGES)
    return {"ga_sem_bot": ga & ~bottom, "ga_so_bot": ga & bottom, "sem_bot_12m": ~bottom}


def study(assets: dict, ibov: pd.Series) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Per-grid summaries (as offset_study) and, per grid and period, the
    paired difference 'GA without the bottom third' minus 'GA as is', with the
    share of GA picks the filter removes."""
    prep = M.make_prep(M.momentum_frame(assets))
    rows, pair = [], []
    for off in range(R.HOLD):
        p = prep(R.panel(assets, "equity", ibov, R.rebalance_dates(ibov, offset=off)))
        long, _ = R.portfolios(p, masks(p), adaptive=False)
        w = long.pivot(index="period", columns="strategy", values="net")
        dates = long[long.strategy == "universo"].set_index("period").date
        ga = p[p.stage.isin(GA_BUY_STAGES)]
        bottom = p.groupby("period")["mom_12m"].rank(pct=True) <= 1 / 3
        removed = bottom[ga.index].groupby(ga.period).mean()
        for lab, s, e in R.PERIODS + (FULL,):
            for _, r in R.summarize(long, s, e).iterrows():
                rows.append({"offset": off, "period": lab, "strategy": r.strategy,
                             "vs": r.vs_universo, "t": r.vs_universo_t, "n_med": r.n_med,
                             "empty_share": r.empty_share, "turnover": r.turnover,
                             "alpha": r.alpha_ibov, "beta": r.beta_ibov, "max_dd": r.max_dd})
            m = pd.Series(True, index=w.index)
            if s:
                m &= dates >= s
            if e:
                m &= dates < e
            d = (w.ga_sem_bot - w.ga_comprar)[m].to_numpy()
            pair.append({"offset": off, "period": lab, "diff": d.mean() * R.PERIODS_PER_YEAR, "t": R._t(d),
                         "removed": float(removed.reindex(w.index[m]).mean())})
    return pd.DataFrame(rows), pd.DataFrame(pair)


def table(grid: pd.DataFrame) -> pd.DataFrame:
    return R.offset_table(grid[grid.period != FULL[0]], shown=SHOWN, labels=LABELS)


def pair_table(pair: pd.DataFrame) -> pd.DataFrame:
    return pair.groupby("period", sort=False).agg(
        diff_med=("diff", "median"), diff_min=("diff", "min"), diff_max=("diff", "max"),
        pos_share=("diff", lambda x: float((x > 0).mean())), t_med=("t", "median"),
        removed=("removed", "median")).reset_index()


def momentum_rank_on(mom: pd.DataFrame, cal: pd.DatetimeIndex) -> pd.DataFrame:
    """12-month momentum percentile of each stock among all stocks, per session."""
    wide = mom.pivot(index="date", columns="ticker", values="mom_12m").reindex(cal)
    return wide.rank(axis=1, pct=True)


def real_signals(signals: pd.DataFrame, assets: dict, ibov: pd.Series, start: str = "2026-03-20") -> pd.DataFrame:
    """Every committed BUY with its outcome and its momentum third that day
    (all rows; real_table dedupes the way signal_audit.summarize does)."""
    sig = signals[(signals.Date >= start) & (signals.signal == "buy")]
    aud = signal_audit.audit(sig, assets, ibov)
    mom = M.momentum_frame(assets)
    ranks = momentum_rank_on(mom, ibov.index)
    day = ibov.index[ibov.index.searchsorted(pd.to_datetime(aud.Date), side="right") - 1]
    aud["mom_rank"] = [ranks.at[d, t] if t in ranks.columns else np.nan for d, t in zip(day, aud.ticker)]
    aud = aud[np.isfinite(aud.mom_rank)].copy()
    aud["third"] = np.where(aud.mom_rank <= 1 / 3, "menor", np.where(aud.mom_rank > 2 / 3, "maior", "meio"))
    return aud.reset_index(drop=True)


REAL_GROUPS = (("todas", None), ("menor", ("menor",)), ("sem_menor", ("meio", "maior")),
               ("meio", ("meio",)), ("maior", ("maior",)))


def real_table(aud: pd.DataFrame) -> pd.DataFrame:
    """Trades: filled and finished BUYs, first per ticker per 20 days (as in
    signal_audit.summarize). Forward excess return: first BUY per ticker per
    20 days, filled or not."""
    done = aud[(aud.get("filled") == True) & (aud.get("trade_complete") == True)]  # noqa: E712
    trades = signal_audit.dedupe_trades(done) if len(done) else done
    fwd = signal_audit.dedupe_trades(aud)
    rows = []
    for name, thirds in REAL_GROUPS:
        tr = trades if thirds is None else trades[trades.third.isin(thirds)]
        fw = fwd if thirds is None else fwd[fwd.third.isin(thirds)]
        rec = {"group": name, "n_signals": int(len(fw)), "n_tickers": int(fw.ticker.nunique()),
               "n_trades": int(len(tr)),
               "win_rate": float((tr.trade_ret > 0).mean()) if len(tr) else np.nan,
               "trade_ret": float(tr.trade_ret.mean()) if len(tr) else np.nan,
               "trade_ret_se": float(tr.trade_ret.std(ddof=1) / np.sqrt(len(tr))) if len(tr) > 2 else np.nan}
        for z in (20, 60):
            x = fw[f"exc{z}"].dropna()
            rec[f"exc{z}"] = float(x.mean()) if len(x) else np.nan
            rec[f"exc{z}_se"] = float(x.std(ddof=1) / np.sqrt(len(x))) if len(x) > 2 else np.nan
        rows.append(rec)
    return pd.DataFrame(rows)
