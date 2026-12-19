"""Build the dashboard datasets (JSON {rows, meta}) from the probability engine.

Usage:
    python -m analysis.prob_engine.report --out output/prob_engine_report \
        --walkforward output/prob_engine_report/wf.pkl
    python -m analysis.prob_engine.report --only-search2   # test 12 only, from the cache
    python -m analysis.prob_engine.report --only-search3   # test 13 for both dashboards, from the last run
    python -m analysis.prob_engine.report --market se --out output/prob_engine_report_se   # the Swedish dashboard
    python -m analysis.prob_engine.report --only-search4   # test 14, portfolios and tracking, both dashboards

Every file carries this module's own source in `meta` so a reader can see how
each number was produced. Prices: Yahoo Finance daily bars, dividend/split
adjusted (auto_adjust=True).
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import pickle
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from analysis.prob_engine import ga_filter_test, momentum_test, signal_audit, stage_rule_test, stage_test, stop_test, strategy_search, sweden, walkforward as wf
from analysis.prob_engine.engine import (
    ESTIMATORS,
    YS,
    ZS,
    Query,
    close_up_probs,
    find_neighbours,
    n_episodes,
    pool_episodes,
    touch_probs,
    wilson,
)
from analysis.prob_engine.features import STAGE_LABELS, first_hit_outcome
from analysis.prob_engine.universe import load_universe, load_universe_se

import momentum_filter

COST = 0.0055
SETUPS = ((0.05, 0.05), (0.10, 0.05), (0.10, 0.10), (0.20, 0.10))
SETUP_ZS = (20, 60)
# Volatility-sized trade plan: stop at k standard deviations of the horizon's
# return, target at twice the stop (reward:risk 2:1). In the momentum portfolio
# every stop cost return (stop_test.py), the tighter the more, so the dashboard
# shows the widest one as an optional protective stop.
PLAN_MULTS = (0.5, 1.0, 1.5)
PLAN_RR = 2.0
PLAN_DEFAULT = 1.5
LADDER_LEVELS = tuple(range(1, 21)) + (25, 30, 40, 50)  # percent moves in the touch ladder
PRICE_SESSIONS = 252  # price history shown on the dashboard
STAGE_ACTION = {
    "Stage 1 Base": "OBSERVAR",
    "Stage 2 Alta - cedo": "COMPRAR cautela",
    "Stage 2 Alta - ideal": "COMPRAR",
    "Stage 2 Alta - momentum": "COMPRAR",
    "Stage 2 Alta - atrasado": "AGUARDAR",
    "Stage 2 Alta - pullback": "COMPRAR cautela",
    "Stage 3 Topo": "AGUARDAR",
    "Stage 4 Queda": "EVITAR",
    "Indefinido": "OBSERVAR",
}
CLASS_LABEL = {"equity": "Ação", "fii": "FII", "crypto": "Cripto"}

# ---------------------------------------------------------------- factors

FACTORS = [
    ("stage", "Estágio Minervini"),
    ("rsi", "RSI 14"),
    ("mom", "Momento 20 pregões"),
    ("vol", "Volatilidade recente"),
    ("dd52", "Distância da máxima 52 sem."),
    ("mkt", "Mercado vs MM200"),
]


FACTOR_COLUMN = {"stage": "stage", "rsi": "rsi14", "mom": "mom20_z", "vol": "vol_ratio",
                 "dd52": "dd52", "mkt": "mkt_dist_ma200"}


def factor_buckets(f: pd.DataFrame, mkt_name: str) -> dict[str, tuple[np.ndarray, list[str]]]:
    """Bucket index per row and the human label of each bucket, per factor."""
    out = {}
    out["stage"] = (f["stage"].to_numpy().astype(int), list(STAGE_LABELS))
    rsi_edges = [-np.inf, 30, 45, 55, 70, np.inf]
    out["rsi"] = (np.digitize(f["rsi14"].to_numpy(), rsi_edges[1:-1]),
                  ["RSI abaixo de 30 (sobrevendido)", "RSI entre 30 e 45", "RSI entre 45 e 55",
                   "RSI entre 55 e 70", "RSI acima de 70 (sobrecomprado)"])
    out["mom"] = (np.digitize(f["mom20_z"].to_numpy(), [-1.5, -0.5, 0.5, 1.5]),
                  ["queda forte nos últimos 20 pregões", "queda nos últimos 20 pregões",
                   "lateral nos últimos 20 pregões", "alta nos últimos 20 pregões",
                   "alta forte nos últimos 20 pregões"])
    out["vol"] = (np.digitize(f["vol_ratio"].to_numpy(), [0.8, 1.25, 1.75]),
                  ["volatilidade abaixo do normal do ativo", "volatilidade normal do ativo",
                   "volatilidade acima do normal do ativo", "volatilidade muito acima do normal do ativo"])
    out["dd52"] = (np.digitize(f["dd52"].to_numpy(), [-0.30, -0.15, -0.05]),
                   ["mais de 30% abaixo da máxima de 52 semanas", "15% a 30% abaixo da máxima de 52 semanas",
                    "5% a 15% abaixo da máxima de 52 semanas", "a menos de 5% da máxima de 52 semanas"])
    out["mkt"] = (np.digitize(f["mkt_dist_ma200"].to_numpy(), [-0.05, 0.05]),
                  [f"{mkt_name} mais de 5% abaixo da MM200", f"{mkt_name} perto da MM200 (±5%)",
                   f"{mkt_name} mais de 5% acima da MM200"])
    return out


# ---------------------------------------------------------------- helpers

def _pct(x, nd=1):
    return None if x is None or not np.isfinite(x) else round(float(x) * 100, nd)


def _num(x, nd=4):
    return None if x is None or not np.isfinite(x) else round(float(x), nd)


def _sig(x, digits=6):
    return None if x is None or not np.isfinite(x) else float(f"{float(x):.{digits}g}")



def _ga_asset_class(ticker: str) -> str:
    from ticker_metadata import get_ticker_meta
    return get_ticker_meta(ticker).get("asset_class", "")


def momentum_now(assets: dict, class_of=_ga_asset_class) -> list[dict]:
    """Today's 12-1 momentum ranking among stocks, computed by the same
    momentum_filter module that ga_run.py uses to demote BUY signals. Stocks
    are picked by ticker_metadata, as ga_run.py does, so SAPR11 and IVVB11
    (equities for this engine) stay out."""
    series = {t: (a.px.index, a.px["Close"].to_numpy(float), class_of(t))
              for t, a in assets.items() if not t.startswith("^")}
    pcts = momentum_filter.momentum_percentiles(series, last_n=1)
    if not pcts:
        return []
    day = max(pcts)
    ranked = sorted(pcts[day].items(), key=lambda kv: -kv[1])
    rows = []
    for k, (t, p) in enumerate(ranked, start=1):
        close = series[t][1]
        m = momentum_filter.momentum_12_1(close, len(close) - 1)
        third = ("inferior" if p <= momentum_filter.BOTTOM_FRACTION
                 else "superior" if p > 2 / 3 else "meio")
        rows.append({"ticker": t.replace(".SA", ""), "date": str(day.date()), "mom_12m": _pct(m, 1),
                     "pct": int(np.floor(p * 100 + 0.5)), "third": third, "rank": k})
    return rows


def choose_estimators(meta, P, Y) -> dict[str, str]:
    """Per asset class, the touch estimator with the best mean out-of-sample
    Brier skill. Only 5 candidates over ~11k forecasts, so the selection
    itself adds little optimism."""
    out = {}
    for cls in sorted(meta.cls.unique()):
        m = (meta.cls == cls).values
        s = wf.summarize(meta[m], P[m], Y[m])
        s = s[s.dir != "close"]
        out[cls] = s.groupby("estimator").bss_vs_base.mean().idxmax()
    return out


def _weighted_quantiles(vals_list, qs):
    """Average of each component's quantiles (equal weight per component)."""
    arr = [np.nanquantile(v, qs) for v in vals_list if len(v)]
    return np.mean(arr, axis=0) if arr else np.full(len(qs), np.nan)


def components(pool, q: Query, est: str, z: int):
    """Analog components used by an estimator: list of (pool indices, kind)."""
    if est in ("knn_tk",):
        return [q.tk_rows[z]]
    if est in ("knn_pool",):
        return [q.pool_rows[z]]
    if est == "blend":
        return [q.tk_rows[z], q.pool_rows[z]]
    return [q.tk_valid[z]]  # base / base_vol: the ticker's whole history


def scaled_paths(pool, rows, sigma_now, z, raw=False):
    """Analog paths on today's volatility scale (or as they happened, raw=True)."""
    s = pool.sigma[rows][:, None] if raw else sigma_now
    return (pool.upn[rows, :z] * s, pool.downn[rows, :z] * s, pool.retn[rows, :z] * s)


# ---------------------------------------------------------------- main build

def search10_files() -> dict:
    """Test 10, the first pre-registered search (strategy_search.py): Sweden
    as the main market, the B3 as the replication, cash at zero."""
    S = strategy_search
    s_se, s_ew, s_omx = S.load_se()
    s_b3, s_ibov = S.load_b3()
    g_se, y_se, c_se = S.study(s_se, s_ew, "Suécia", start=S.SE_START, periods=S.SE_PERIODS)
    g_b3, y_b3, c_b3 = S.study(s_b3, s_ibov, "B3", periods=S.B3_PERIODS)
    g_omx, _, _ = S.study(s_se, s_omx, "Suécia (OMXS30)", start=S.OMX_START, periods=S.OMX_PERIODS)
    s_tab = S.table(pd.concat([g_se, g_b3, g_omx], ignore_index=True))
    s_ver = S.verdict(s_tab)
    s_chk = S.table(pd.concat([S.check_study(s_se, s_ew, "Suécia", S.SE_START, S.SE_PERIODS),
                               S.check_study(s_b3, s_ibov, "B3", None, S.B3_PERIODS)], ignore_index=True))

    def search_row(r, labels):
        return {"market": r.market, "period": r.period, "strategy": r.strategy,
                "label": labels.get(r.strategy, r.strategy),
                "alpha_med": _pct(r.alpha_med, 1), "alpha_min": _pct(r.alpha_min, 1), "alpha_max": _pct(r.alpha_max, 1),
                "alpha_t": _num(r.alpha_t_med, 2), "alpha_pos_share": _pct(r.alpha_pos_share, 0),
                "vs_med": _pct(r.vs_med, 1), "beta": _num(r.beta, 2), "cagr": _pct(r.cagr, 1), "vol": _pct(r.vol, 1),
                "sharpe": _num(r.sharpe, 2), "max_dd": _pct(r.max_dd, 1), "turnover": _pct(r.turnover, 0),
                "invested": _pct(r.invested, 0), "grids": int(r.grids)}

    search_rows = [search_row(r, S.LABELS) for _, r in s_tab.iterrows()]
    search_checks = [search_row(r, S.CHECK_LABELS) for _, r in s_chk.iterrows()]
    search_verdict = [{"strategy": r.strategy, "label": r.label, "detail": r.detail,
                       "alpha_se": _pct(r.alpha_se, 1), "t_se": _num(r.t_se, 2), "p_se": _num(r.p_se, 5),
                       "holm_threshold": _num(r.holm_threshold, 5), "t_needed": _num(r.t_needed, 2), "alpha_p1": _pct(r.alpha_p1, 1),
                       "alpha_p2": _pct(r.alpha_p2, 1), "alpha_p3": _pct(r.alpha_p3, 1),
                       "alpha_b3": _pct(r.alpha_b3, 1), "t_b3": _num(r.t_b3, 2), "pass_holm": bool(r.pass_holm),
                       "pass_periods": bool(r.pass_periods), "pass_b3": bool(r.pass_b3), "passed": bool(r.passed)}
                      for _, r in s_ver.iterrows()]
    search_curve = [{"market": r.market, "strategy": r.strategy, "label": S.LABELS[r.strategy],
                     "date": r.date.strftime("%Y-%m-%d"), "value": _num(r.value, 4)}
                    for _, r in S.curve_table(pd.concat([c_se, c_b3], ignore_index=True)).iterrows()]
    search_years = [{"market": r.market, "strategy": r.strategy, "label": S.LABELS[r.strategy], "year": int(r.year),
                     "excess": _pct(r.excess, 1)}
                    for _, r in S.years_table(pd.concat([y_se, y_b3], ignore_index=True)).iterrows()]
    se_now = S.current(s_se, s_ew)
    lowbeta_now = [{"ticker": r.ticker.replace(".ST", ""), "date": r.date.strftime("%Y-%m-%d"), "beta": _num(r.beta, 2),
                    "vol_year": _pct(r.vol * np.sqrt(252), 1), "beta_pct": _pct(r.beta_pct, 0),
                    "low_beta": bool(r.low_beta)} for _, r in se_now.iterrows()]

    code = (Path(__file__).parent / "strategy_search.py").read_text()
    return {"se_search": (search_rows, [{"label": "strategy_search.py", "value": code, "type": "code", "lang": "python"}]),
            "se_search_verdict": (search_verdict, []), "se_search_checks": (search_checks, []),
            "se_search_curve": (search_curve, []), "se_search_years": (search_years, []),
            "se_lowbeta_now": (lowbeta_now, [])}

def _short(t: str) -> str:
    return t.replace(".SA", "").replace(".ST", "")


def build(out_dir: Path, wf_path: Path | None, signals_path: Path | None, home: str = "B3"):
    """Every dataset of one market's dashboard. The B3 has FIIs, crypto and
    the GA's tests; Sweden has its stocks and the OMXS30, with the same
    engine, validation, momentum, stop and strategy tests."""
    out_dir.mkdir(parents=True, exist_ok=True)
    b3 = home == "B3"
    assets, pools, scale, skipped, market = load_universe() if b3 else load_universe_se()
    index_name = "IBOV" if b3 else "OMXS30"
    if wf_path and wf_path.exists():
        d = pickle.load(open(wf_path, "rb"))
        wmeta, P, Y = d["meta"], d["P"], d["Y"]
    else:
        wmeta, P, Y = wf.run(assets, pools, scale)
        pickle.dump({"meta": wmeta, "P": P, "Y": Y}, open(out_dir / "wf.pkl", "wb"))
    chosen = choose_estimators(wmeta, P, Y)
    est_idx = {e: i for i, e in enumerate(ESTIMATORS)}

    # per-ticker out-of-sample skill of the chosen estimator vs base
    tk_skill = {}
    for cls, est in chosen.items():
        m = (wmeta.cls == cls).values
        sk = wf.per_ticker_skill(wmeta[m].reset_index(drop=True), P[m], Y[m], est=est)
        tk_skill.update(sk)

    snap, tick, fac, dist, setups = [], [], [], [], []
    prices, ladder, plan = [], [], []
    for t, a in sorted(assets.items()):
        pool = pools[a.cls]
        if t not in pool.offsets:
            continue
        i = a.n - 1
        f = a.feats.iloc[i]
        dnum = int(a.day[i])
        x = a.X[i] / scale
        if not np.isfinite(x).all() or not np.isfinite(a.sigma[i]):
            skipped[t] = "indicadores incompletos no último pregão"
            continue
        q = find_neighbours(pool, t, x, float(a.sigma[i]), dnum)
        if q is None:
            skipped[t] = "histórico resolvido insuficiente"
            continue
        est = chosen[a.cls]
        short = _short(t)
        mkt_name = "BTC" if a.cls == "crypto" else index_name

        # ---- touch probabilities grid
        for z in ZS:
            for y in YS:
                tp = touch_probs(pool, q, y, z)
                row = {"ticker": short, "cls": CLASS_LABEL[a.cls], "y": int(round(y * 100)), "z": z,
                       "method": est}
                for dname in ("up", "down"):
                    r = tp[dname]
                    p = r[est]
                    if est == "blend":
                        ne = max(r["ne_tk"], r["ne_pool"])
                    elif est == "knn_pool":
                        ne = r["ne_pool"]
                    elif est == "knn_tk":
                        ne = r["ne_tk"]
                    else:
                        ne = r["n_base"] / z
                    lo, hi = wilson(p, ne)
                    row[f"p_{dname}"] = _pct(p)
                    row[f"p_{dname}_lo"] = _pct(lo)
                    row[f"p_{dname}_hi"] = _pct(hi)
                    row[f"base_{dname}"] = _pct(r["base"])
                    row[f"n_{dname}"] = int(r["n_tk"] + (r["n_pool"] if est in ("blend", "knn_pool") else 0))
                    row[f"ne_{dname}"] = int(ne)
                    # second opinion: similar-situation analogs (ticker + same class)
                    row[f"analog_{dname}"] = _pct(r["blend"])
                row["analog_n"] = int(tp["up"]["n_tk"] + tp["up"]["n_pool"])
                row["analog_ne"] = int(max(tp["up"]["ne_tk"], tp["up"]["ne_pool"]))
                row["analog_n_tk"] = int(tp["up"]["n_tk"])
                row["saldo"] = _num(row["p_up"] - row["p_down"], 1) if row["p_up"] is not None else None
                snap.append(row)

        # ---- return distribution + direction
        for z in ZS:
            comps = components(pool, q, est, z)
            col = z - 1
            raw = est == "base"
            vals = [np.expm1(pool.retn[c, col] * (pool.sigma[c] if raw else a.sigma[i])) for c in comps]
            qs = _weighted_quantiles(vals, [0.1, 0.25, 0.5, 0.75, 0.9])
            base_vals = np.expm1(pool.retn[q.tk_valid[z], col] * pool.sigma[q.tk_valid[z]])
            bq = np.nanquantile(base_vals, [0.1, 0.25, 0.5, 0.75, 0.9])
            cu = close_up_probs(pool, q, z)
            dist.append({
                "ticker": short, "z": z,
                **{f"q{k}": _pct(v) for k, v in zip((10, 25, 50, 75, 90), qs)},
                **{f"base_q{k}": _pct(v) for k, v in zip((10, 25, 50, 75, 90), bq)},
                "p_close_up": _pct(cu["base"]),
                "p_close_up_analog": _pct(cu[est] if est in cu else cu["blend"]),
            })

        # ---- target/stop setups (EV net of round-trip costs)
        for z in SETUP_ZS:
            comps = components(pool, q, est, z)
            for tgt, stp in SETUPS:
                res_list, codes_list = [], []
                for c in comps:
                    up, dn, rt = scaled_paths(pool, c, float(a.sigma[i]), z, raw=(est == "base"))
                    res, code = first_hit_outcome(up, dn, rt, np.log1p(tgt), -np.log1p(-stp), z)
                    res_list.append(np.expm1(res))
                    codes_list.append(code)
                w = [1.0 / len(comps)] * len(comps)
                p_alvo = sum(wi * float(np.mean(cd == 1)) for wi, cd in zip(w, codes_list))
                p_stop = sum(wi * float(np.mean(cd == -1)) for wi, cd in zip(w, codes_list))
                ev = sum(wi * float(np.mean(r)) for wi, r in zip(w, res_list)) - COST
                # unconditional (ticker's own history, raw)
                vt = q.tk_valid[z]
                up_b = pool.upn[vt, :z] * pool.sigma[vt][:, None]
                dn_b = pool.downn[vt, :z] * pool.sigma[vt][:, None]
                rt_b = pool.retn[vt, :z] * pool.sigma[vt][:, None]
                res_b, code_b = first_hit_outcome(up_b, dn_b, rt_b, np.log1p(tgt), -np.log1p(-stp), z)
                setups.append({
                    "ticker": short, "setup": f"alvo +{int(tgt*100)}% / stop -{int(stp*100)}%",
                    "alvo": int(tgt * 100), "stop": int(stp * 100), "z": z,
                    "p_alvo": _pct(p_alvo), "p_stop": _pct(p_stop), "p_prazo": _pct(1 - p_alvo - p_stop),
                    "ev": _pct(ev, 2), "p_alvo_base": _pct(float(np.mean(code_b == 1))),
                    "ev_base": _pct(float(np.mean(np.expm1(res_b))) - COST, 2),
                    "breakeven": _pct((stp + COST) / (tgt + stp)),
                })

        # ---- volatility-sized trade plan (long), stop first when both levels touch the same day
        close_now = float(a.px["Close"].iloc[i])
        for z in ZS:
            comps = components(pool, q, est, z)
            sig_z = float(a.sigma[i]) * np.sqrt(z)  # std of the z-session log return
            for k in PLAN_MULTS:
                stop_log, tgt_log = k * sig_z, PLAN_RR * k * sig_z
                stp, tgt = -np.expm1(-stop_log), np.expm1(tgt_log)
                res_list, codes_list = [], []
                for c in comps:
                    up, dn, rt = scaled_paths(pool, c, float(a.sigma[i]), z, raw=(est == "base"))
                    res, code = first_hit_outcome(up, dn, rt, tgt_log, stop_log, z)
                    res_list.append(np.expm1(res))
                    codes_list.append(code)
                w = [1.0 / len(comps)] * len(comps)
                p_alvo = sum(wi * float(np.mean(cd == 1)) for wi, cd in zip(w, codes_list))
                p_stop = sum(wi * float(np.mean(cd == -1)) for wi, cd in zip(w, codes_list))
                ev = sum(wi * float(np.mean(r)) for wi, r in zip(w, res_list)) - COST
                p_any = touch_probs(pool, q, stp, z)["down"][est]  # stop touched at all within z, no target
                plan.append({
                    "ticker": short, "z": z, "mult": int(k) if float(k).is_integer() else k, "default": bool(k == PLAN_DEFAULT),
                    "p_stop_any": _pct(p_any),
                    "stop": _pct(stp, 1), "alvo": _pct(tgt, 1),
                    "stop_price": _num(close_now * (1 - stp), 4), "alvo_price": _num(close_now * (1 + tgt), 4),
                    "p_alvo": _pct(p_alvo), "p_stop": _pct(p_stop), "p_prazo": _pct(1 - p_alvo - p_stop),
                    "ev": _pct(ev, 2), "breakeven": _pct((stp + COST) / (tgt + stp)),
                    "pos_1pct": _num(min(100.0, 1.0 / stp), 1),
                })

        # ---- chance of touching each level, same estimator as the headline numbers
        for z in ZS:
            for lv in LADDER_LEVELS:
                tp = touch_probs(pool, q, lv / 100.0, z)
                ladder.append({"ticker": short, "z": z, "level": lv,
                               "p_up": _pct(tp["up"][est]), "p_down": _pct(tp["down"][est])})

        # ---- one year of prices with the 50 and 200 session averages
        cl = a.px["Close"]
        ma50 = cl.rolling(50).mean()
        ma200 = cl.rolling(200).mean()
        for d, cv, m5, m2 in zip(cl.index[-PRICE_SESSIONS:], cl.to_numpy()[-PRICE_SESSIONS:],
                                 ma50.to_numpy()[-PRICE_SESSIONS:], ma200.to_numpy()[-PRICE_SESSIONS:]):
            prices.append({"ticker": short, "date": str(d.date()), "close": _sig(cv),
                           "ma50": _sig(m5), "ma200": _sig(m2)})

        # ---- factor attribution on the ticker's own resolved history
        buckets = factor_buckets(a.feats, mkt_name)
        lo_, hi_ = pool.offsets[t]
        for fid, flabel in FACTORS:
            b_idx, b_labels = buckets[fid]
            if not np.isfinite(a.feats[FACTOR_COLUMN[fid]].iloc[i]):
                continue
            cur = int(b_idx[i])
            for z in ZS:
                vt = q.tk_valid[z]
                rows_in_asset = pool.row[vt]
                sel = rows_in_asset[b_idx[rows_in_asset] == cur]
                if len(sel) < 30:
                    continue
                rec = {"ticker": short, "z": z, "factor": fid, "factor_label": flabel,
                       "bucket": b_labels[cur], "n": int(len(sel)), "ne": n_episodes(sel.astype(np.int64), None, z)}
                for y in YS:
                    yk = int(round(y * 100))
                    rec[f"up_{yk}"] = _pct(float(np.mean(a.up[sel, z - 1] >= np.log1p(y))))
                    rec[f"down_{yk}"] = _pct(float(np.mean(a.down[sel, z - 1] <= np.log1p(-y))))
                fac.append(rec)

        # ---- ticker card
        px = a.px
        val = (px["Close"] * px["Volume"]).iloc[-20:].mean()
        sk = tk_skill.get(t, {})
        bss = sk.get("bss", np.nan)
        rel = ("sem teste" if not np.isfinite(bss) else
               "acima da taxa-base" if bss >= 0.02 else
               "igual à taxa-base" if bss > -0.02 else "abaixo da taxa-base")
        stage_label = STAGE_LABELS[int(f["stage"])]
        tick.append({
            "ticker": short, "yahoo": t, "cls": CLASS_LABEL[a.cls], "date": str(px.index[i].date()),
            "close": _num(f["close"], 4), "stage": stage_label, "stage_action": STAGE_ACTION.get(stage_label),
            "rsi": _num(f["rsi14"], 1), "ret20": _pct(np.expm1(np.log(px["Close"].iloc[-1] / px["Close"].iloc[-21])) if a.n > 21 else np.nan),
            "ret60": _pct(px["Close"].iloc[-1] / px["Close"].iloc[-61] - 1 if a.n > 61 else np.nan),
            "vol_ann": _pct(f["vol_ann"]), "vol_hist": _pct(float(np.nanmedian(a.feats["vol_ann"].to_numpy()))),
            "dd52": _pct(f["dd52"]), "dist_ma200": _pct(f["dist_ma200"]),
            "mkt_dist_ma200": _pct(f["mkt_dist_ma200"]), "mkt": mkt_name,
            "adv_mm": _num(val / 1e6, 2), "n_hist": int(len(q.tk_valid[5])),
            "since": str(px.index[0].date()), "method": est,
            "oos_bss": _pct(bss, 1), "oos_months": int(sk.get("n_months", 0)), "reliability": rel,
            "notes": "; ".join(n for n in a.notes if "quebra" in n),
        })

    # ---------------------------------------------------------- validation
    summ = wf.summarize(wmeta, P, Y)
    val_rows = []
    for cls in sorted(wmeta.cls.unique()):
        m = (wmeta.cls == cls).values
        s = wf.summarize(wmeta[m], P[m], Y[m])
        for _, r in s.iterrows():
            val_rows.append({"cls": CLASS_LABEL[cls], "target": r.target, "dir": r.dir, "y": int(round(r.y * 100)),
                             "z": int(r.z), "estimator": r.estimator, "brier": _num(r.brier, 5),
                             "bss": _pct(r.bss_vs_base, 2), "base_rate": _pct(r.base_rate), "n": int(r.n),
                             "chosen": bool(r.estimator == chosen[cls])})
    rel_rows = []
    for cls in sorted(wmeta.cls.unique()):
        m = (wmeta.cls == cls).values
        ei = est_idx[chosen[cls]]
        for tkey in ("up_5_20", "down_5_20", "up_10_60", "down_10_60"):
            ti = [wf.target_key(tt) for tt in wf.TARGETS].index(tkey)
            for k, b in enumerate(wf.reliability(P[m, ti, ei], Y[m, ti], bins=10)):
                rel_rows.append({"cls": CLASS_LABEL[cls], "target": tkey, "bin": k,
                                 "p_mean": _pct(b["p_mean"]), "freq": _pct(b["freq"]), "n": b["n"]})
    ic_tk = wf.ranking_ic(wmeta, "pred_ret20_tk")
    ic_pool = wf.ranking_ic(wmeta, "pred_ret20_pool")
    ovr = []
    for cls in sorted(wmeta.cls.unique()):
        m = (wmeta.cls == cls).values
        s = wf.summarize(wmeta[m], P[m], Y[m])
        for d in ("up", "down", "close"):
            for e in ESTIMATORS:
                v = s[(s.dir == d) & (s.estimator == e)].bss_vs_base.mean()
                ovr.append({"cls": CLASS_LABEL[cls], "dir": d, "estimator": e, "bss": _pct(v, 2),
                            "n_forecasts": int(m.sum()), "chosen": bool(e == chosen[cls])})
    summary_rows = [
        {"metric": "forecasts", "value": int(len(wmeta))},
        {"metric": "months", "value": int(wmeta.date.nunique())},
        {"metric": "first_month", "value": str(wmeta.date.min().date())},
        {"metric": "last_month", "value": str(wmeta.date.max().date())},
        {"metric": "tickers", "value": int(wmeta.ticker.nunique())},
        {"metric": "ic_ticker_mean", "value": _num(ic_tk["mean_ic"], 3)},
        {"metric": "ic_ticker_t", "value": _num(ic_tk["t_stat"], 2)},
        {"metric": "ic_pool_mean", "value": _num(ic_pool["mean_ic"], 3)},
        {"metric": "ic_pool_t", "value": _num(ic_pool["t_stat"], 2)},
    ]

    # ---------------------------------------------------------- stages (the GA's rule: B3 only)
    stage_rows, split_rows, rule_rows, rule_summary = [], [], [], []
    for cls in (("equity", "fii") if b3 else ()):
        sf = stage_test.stage_frame(assets, cls, market["b3"])
        tb = stage_test.stage_table(sf)
        for _, r in tb.iterrows():
            stage_rows.append({"cls": CLASS_LABEL[cls], "stage": r.stage, "action": STAGE_ACTION.get(r.stage),
                               "n_obs": int(r.n_obs), "share": _pct(r.share),
                               "exc20": _pct(r.exc20, 2), "exc20_diff": _pct(r.exc20_diff, 2),
                               "exc20_t": _num(r.exc20_diff_t, 2), "exc60": _pct(r.exc60, 2),
                               "exc60_diff": _pct(r.exc60_diff, 2), "exc60_t": _num(r.exc60_diff_t, 2),
                               "race5": _pct(r.race5), "race5_diff": _pct(r.race5_diff, 2),
                               "race5_t": _num(r.race5_diff_t, 2)})

    # ---------------------------------------------------------- inverted rule, out of sample
    sf_eq = stage_test.stage_frame(assets, "equity", market["b3"]) if b3 else pd.DataFrame()
    for lab, s, e in (stage_rule_test.PERIODS if b3 else ()):
        m = pd.Series(True, index=sf_eq.index)
        if s:
            m &= sf_eq.date >= s
        if e:
            m &= sf_eq.date < e
        for _, r in stage_test.stage_table(sf_eq[m]).iterrows():
            split_rows.append({"period": lab, "stage": r.stage, "action": STAGE_ACTION.get(r.stage),
                               "n_obs": int(r.n_obs),
                               "exc20_diff": _pct(r.exc20_diff, 2), "exc20_t": _num(r.exc20_diff_t, 2),
                               "exc60_diff": _pct(r.exc60_diff, 2), "exc60_t": _num(r.exc60_diff_t, 2)})
    grid, picks = stage_rule_test.offset_study(assets, market["b3"]) if b3 else (pd.DataFrame(), pd.DataFrame())
    for _, r in (stage_rule_test.offset_table(grid).iterrows() if b3 else ()):
        rule_rows.append({"period": r.period, "strategy": r.strategy, "label": r.label,
                          "vs_med": _pct(r.vs_med, 1), "vs_min": _pct(r.vs_min, 1), "vs_max": _pct(r.vs_max, 1),
                          "pos_share": _pct(r.pos_share, 0), "t_med": _num(r.t_med, 2),
                          "n_med": _num(r.n_med, 1), "empty_share": _pct(r.empty_share, 0),
                          "turnover": _pct(r.turnover, 0), "grids": int(r.grids)})
    if b3:
        pk = picks.dropna()
        rule_summary = [
            {"metric": "adaptive_periods", "value": int(len(pk))},
            {"metric": "adaptive_atrasado", "value": int((pk.stage == "Stage 2 Alta - atrasado").sum())},
            {"metric": "hold_sessions", "value": stage_rule_test.HOLD},
            {"metric": "cost_round_trip_pct", "value": _pct(2 * stage_rule_test.COST_ONE_WAY, 2)},
        ]

    # ---------------------------------------------------------- 3-12 month momentum
    mgrid, mextra = momentum_test.study(assets, market["b3"])
    mom_rows = []
    for _, r in momentum_test.table(mgrid[mgrid.period != momentum_test.FULL[0]]).iterrows():
        mom_rows.append({"period": r.period, "strategy": r.strategy, "label": r.label,
                         "vs_med": _pct(r.vs_med, 1), "vs_min": _pct(r.vs_min, 1), "vs_max": _pct(r.vs_max, 1),
                         "pos_share": _pct(r.pos_share, 0), "t_med": _num(r.t_med, 2),
                         "n_med": _num(r.n_med, 1), "empty_share": _pct(r.empty_share, 0),
                         "turnover": _pct(r.turnover, 0), "beta": _num(r.beta, 2),
                         "max_dd": _pct(r.max_dd, 1), "grids": int(r.grids)})
    # the same thirds among FIIs, to say whether FIIs get a recommendation
    counts = ("years_positive", "years_total", "worst_year", "years_bottom_negative")
    mom_summary = []
    legs = (("", (mgrid, mextra)),)
    if b3:
        legs += (("fii_", momentum_test.study(assets, market["b3"], "fii")),)
    for prefix, (g, e) in legs:
        for r in momentum_test.summary(g, e):
            if prefix and r["metric"] not in ("top_12m_full", "bot_12m_full", "mid_12m_full", "spread_12m_full"):
                continue
            mom_summary.append({"metric": prefix + r["metric"],
                                "value": int(r["value"]) if r["metric"] in counts else _pct(r["value"], 1),
                                "t": None if r["t"] is None else _num(r["t"], 2)})
    mom_years = [{"year": int(r.year), "superior": _pct(r.superior, 1), "meio": _pct(r.meio, 1),
                  "inferior": _pct(r.inferior, 1)} for _, r in momentum_test.years_table(mextra).iterrows()]

    # ---------------------------------------------------------- volatility stops on the momentum portfolio, this market
    stop_rows, stop_pos = [], []
    for mk, a_, idx in ((home, assets, market["b3"]),):
        sgrid, spos = stop_test.study(a_, idx)
        for _, r in stop_test.table(sgrid).iterrows():
            stop_rows.append({"market": mk, "period": r.period, "strategy": r.strategy, "label": r.label,
                              "vs_med": _pct(r.vs_med, 1), "vs_min": _pct(r.vs_min, 1), "vs_max": _pct(r.vs_max, 1),
                              "t_med": _num(r.t_med, 2), "vs_top_med": _pct(r.vs_top_med, 1),
                              "vs_top_min": _pct(r.vs_top_min, 1), "vs_top_max": _pct(r.vs_top_max, 1),
                              "top_pos_share": _pct(r.top_pos_share, 0), "t_top_med": _num(r.t_top_med, 2),
                              "cagr": _pct(r.cagr, 1), "vol": _pct(r.vol, 1), "max_dd": _pct(r.max_dd, 1),
                              "worst": _pct(r.worst, 1), "left": _pct(r.left, 1), "turnover": _pct(r.turnover, 0),
                              "grids": int(r.grids)})
        for _, r in stop_test.position_table(spos).iterrows():
            stop_pos.append({"market": mk, "strategy": r.strategy, "label": stop_test.LABELS.get(r.strategy, r.strategy),
                             "positions": int(r.positions), "stopped": _pct(r.stopped, 1), "target": _pct(r.target, 1),
                             "stopped_ret": _pct(r.stopped_ret, 1), "stopped_would_be": _pct(r.stopped_would_be, 1),
                             "recovered": _pct(r.recovered, 0), "p05": _pct(r.p05, 1), "p05_plain": _pct(r.p05_plain, 1),
                             "worst_pos": _pct(r.worst_pos, 1), "worst_pos_plain": _pct(r.worst_pos_plain, 1),
                             "mean_pos": _pct(r.mean_pos, 2), "mean_pos_plain": _pct(r.mean_pos_plain, 2)})

    # ---------------------------------------------------------- the GA's signals and filter (B3 only)
    ga_groups, ga_trades, gf_rows, gf_pair, gf_real = [], [], [], [], []
    if b3:
        # ---------------------------------------------------------- GA audit
        if signals_path and signals_path.exists():
            sig = pd.read_pickle(signals_path)
        else:
            from analysis.prob_engine.signal_history import collect
            sig = collect()
        sig = sig[sig.Date >= "2026-03-20"]
        aud = signal_audit.audit(sig, assets, market["b3"])
        summ_a = signal_audit.summarize(aud)
        for g in ("buy", "hold", "sell"):
            if g in summ_a:
                s = summ_a[g]
                ga_groups.append({"signal": g.upper(), "n": s["n"], "n_tickers": s["n_tickers"],
                                  "ret20": _pct(s["mean_ret20"], 2), "exc20": _pct(s["mean_exc20"], 2),
                                  "ret60": _pct(s["mean_ret60"], 2), "exc60": _pct(s["mean_exc60"], 2),
                                  "up20": _pct(s["pct_up20"]), "up60": _pct(s["pct_up60"])})
        bt = summ_a.get("buy_trades", {})
        if bt:
            lo, hi = wilson(bt["uniq_realized_wr"], bt["uniq_n"])
            ga_trades.append({
                "n_signals": bt["n_signals"], "fill_rate": _pct(bt["fill_rate"]), "n_complete": bt["n_complete"],
                "claimed_wr": _pct(bt["claimed_wr"]), "realized_wr": _pct(bt["realized_wr"]),
                "hit_alvo": _pct(bt["hit_alvo"]), "hit_stop": _pct(bt["hit_stop"]),
                "mean_trade_ret": _pct(bt["mean_trade_ret"], 2), "uniq_n": bt["uniq_n"],
                "uniq_claimed_wr": _pct(bt["uniq_claimed_wr"]), "uniq_realized_wr": _pct(bt["uniq_realized_wr"]),
                "uniq_wr_lo": _pct(lo), "uniq_wr_hi": _pct(hi), "uniq_mean_ret": _pct(bt["uniq_mean_ret"], 2),
                "first_date": str(pd.Timestamp(sig.Date.min()).date()), "last_date": str(pd.Timestamp(sig.Date.max()).date()),
            })

        # ---------------------------------------------------------- GA buys filtered by 12-month momentum
        fgrid, fpair = ga_filter_test.study(assets, market["b3"])
        for _, r in ga_filter_test.table(fgrid).iterrows():
            gf_rows.append({"period": r.period, "strategy": r.strategy, "label": r.label,
                            "vs_med": _pct(r.vs_med, 1), "vs_min": _pct(r.vs_min, 1), "vs_max": _pct(r.vs_max, 1),
                            "pos_share": _pct(r.pos_share, 0), "t_med": _num(r.t_med, 2),
                            "n_med": _num(r.n_med, 1), "empty_share": _pct(r.empty_share, 0),
                            "turnover": _pct(r.turnover, 0), "beta": _num(r.beta, 2),
                            "max_dd": _pct(r.max_dd, 1), "grids": int(r.grids)})
        for _, r in ga_filter_test.pair_table(fpair).iterrows():
            gf_pair.append({"period": r.period, "diff_med": _pct(r.diff_med, 1), "diff_min": _pct(r.diff_min, 1),
                            "diff_max": _pct(r.diff_max, 1), "pos_share": _pct(r.pos_share, 0),
                            "t_med": _num(r.t_med, 2), "removed": _pct(r.removed, 1)})
        for _, r in ga_filter_test.real_table(ga_filter_test.real_signals(sig, assets, market["b3"])).iterrows():
            gf_real.append({"group": r.group, "n_signals": int(r.n_signals), "n_tickers": int(r.n_tickers),
                            "n_trades": int(r.n_trades), "win_rate": _pct(r.win_rate, 1),
                            "trade_ret": _pct(r.trade_ret, 2), "trade_ret_se": _pct(r.trade_ret_se, 2),
                            "exc20": _pct(r.exc20, 2), "exc20_se": _pct(r.exc20_se, 2),
                            "exc60": _pct(r.exc60, 2), "exc60_se": _pct(r.exc60_se, 2)})

    mom_now = momentum_now(assets) if b3 else momentum_now(assets, class_of=lambda t: "" if t.startswith("^") else "equity")

    skipped_rows = [{"ticker": _short(k), "reason": v} for k, v in sorted(skipped.items())]

    # ---------------------------------------------------------- write
    engine_code = (Path(__file__).parent / "engine.py").read_text()
    rule_code = (Path(__file__).parent / "stage_rule_test.py").read_text()
    mom_code = (Path(__file__).parent / "momentum_test.py").read_text()
    gf_code = (Path(__file__).parent / "ga_filter_test.py").read_text()
    stop_code = (Path(__file__).parent / "stop_test.py").read_text()
    se_code = (Path(__file__).parent / "sweden.py").read_text()
    mf_code = Path(momentum_filter.__file__).read_text()
    common = _common_meta()
    files = {
        "snapshot": (snap, [{"label": "engine.py", "value": engine_code, "type": "code", "lang": "python"}]),
        "tickers": (tick, []),
        "factors": (fac, []),
        "dist": (dist, []),
        "setups": (setups, []),
        "validation": (val_rows, []),
        "validation_overview": (ovr, []),
        "validation_summary": (summary_rows, []),
        "reliability": (rel_rows, []),
        "stages": (stage_rows, []),
        "rule_test": (rule_rows, [{"label": "stage_rule_test.py", "value": rule_code, "type": "code", "lang": "python"}]),
        "rule_split": (split_rows, []),
        "rule_summary": (rule_summary, []),
        "mom_test": (mom_rows, [{"label": "momentum_test.py", "value": mom_code, "type": "code", "lang": "python"}]),
        "mom_summary": (mom_summary, []),
        "mom_years": (mom_years, []),
        "plan": (plan, []),
        "ladder": (ladder, []),
        "prices": (prices, []),
        "ga_filter": (gf_rows, [{"label": "ga_filter_test.py", "value": gf_code, "type": "code", "lang": "python"}]),
        "ga_filter_pair": (gf_pair, []),
        "ga_filter_real": (gf_real, []),
        "mom_now": (mom_now, [{"label": "momentum_filter.py", "value": mf_code, "type": "code", "lang": "python"}]),
        "ga_groups": (ga_groups, []),
        "ga_trades": (ga_trades, []),
        "skipped": (skipped_rows, []),
        "stop_test": (stop_rows, [{"label": "stop_test.py", "value": stop_code, "type": "code", "lang": "python"}]),
        "stop_pos": (stop_pos, []),
    }
    if b3:
        files.update(search2_files())
    else:
        files["mom_test"][1].append({"label": "sweden.py", "value": se_code, "type": "code", "lang": "python"})
        files.update(search10_files())
        files["search2_verdict"] = search2_files()["search2_verdict"]
    write_files(out_dir, files, common)
    write_files(out_dir, search3_files(home), common)
    write_files(out_dir, {**search_files(home), **track_files(home)}, common)
    print("chosen estimators:", chosen)
    print({k: len(v[0]) for k, v in files.items()})
    return chosen


def _common_meta() -> list[dict]:
    return [
        {"label": "report.py", "value": Path(__file__).read_text(), "type": "code", "lang": "python"},
        {"label": "Preços", "value": "Yahoo Finance, barras diárias ajustadas (auto_adjust=True), desde 2010"},
        {"label": "Gerado em", "value": datetime.now(timezone.utc).isoformat(timespec="seconds")},
        {"label": "Repositório", "value": "gcallj/test, analysis/prob_engine/"},
    ]


def write_files(out_dir: Path, files: dict, common: list[dict]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, (rows, extra_meta) in files.items():
        payload = {"rows": rows, "meta": extra_meta + common}
        (out_dir / f"{name}.json").write_text(json.dumps(payload, ensure_ascii=False, allow_nan=False))


def search2_files() -> dict:
    """Test 12, the second pre-registered batch (strategy_search2.py): every
    rule in every market and period, and the verdict of the four candidates."""
    from analysis.prob_engine import rates, strategy_search2 as T
    from analysis.prob_engine.data import REPO_ROOT

    out = REPO_ROOT / "output" / "strategy_search2"
    tabs = ({k: pd.read_csv(out / f"{k}.csv") for k in ("table", "verdict")} if (out / "verdict.csv").exists()
            else T.run(out))  # a finished test: its tables, not a new run
    rows = [{"market": r.market, "period": r.period, "strategy": r.strategy, "label": T.LABELS.get(r.strategy, r.strategy),
             "alpha_med": _pct(r.alpha_med, 1), "alpha_min": _pct(r.alpha_min, 1), "alpha_max": _pct(r.alpha_max, 1),
             "alpha_t": _num(r.alpha_t_med, 2), "alpha_pos_share": _pct(r.alpha_pos_share, 0),
             "alpha_raw": _pct(r.alpha_raw_med, 1), "alpha_raw_t": _num(r.alpha_raw_t_med, 2),
             "vs_med": _pct(r.vs_med, 1), "beta": _num(r.beta, 2), "cagr": _pct(r.cagr, 1), "vol": _pct(r.vol, 1),
             "sharpe": _num(r.sharpe, 2), "max_dd": _pct(r.max_dd, 1), "cash": _pct(r.cash, 1),
             "turnover": _pct(r.turnover, 0), "invested": _pct(r.invested, 0), "n_med": _num(r.n_med, 1),
             "vs_ref": _pct(r.vs_ref_med, 1), "vs_ref_t": _num(r.vs_ref_t_med, 2), "grids": int(r.grids)}
            for _, r in tabs["table"].iterrows()]
    verdict = [{"candidate": r.candidate, "label": r.label, "rule": r.rule, "detail": r.detail, "market": r.market,
                "period": r.period, "alpha": _pct(r.alpha, 1), "t": _num(r.t, 2), "p": _num(r.p, 5),
                "holm_threshold": _num(r.holm_threshold, 5), "t_needed": _num(r.t_needed, 2),
                "alpha_raw": _pct(r.alpha_raw, 1), "replication": r.replication, "alpha_rep": _pct(r.alpha_rep, 1),
                "t_rep": _num(r.t_rep, 2), "pass_holm": bool(r.pass_holm), "pass_periods": bool(r.pass_periods),
                "pass_rep": bool(r.pass_rep), "passed": bool(r.passed)}
               for _, r in tabs["verdict"].iterrows()]
    here = Path(__file__).parent
    code = [{"label": f, "value": (here / f).read_text(), "type": "code", "lang": "python"}
            for f in ("strategy_search2.py", "rates.py", "markets.py")]
    sources = [{"label": "Juros do caixa", "value": "; ".join(rates.SOURCES.values())},
               {"label": "Preços dos EUA e da Europa", "value": "Yahoo Finance: lista do S&P 100 com o ^GSPC; listas do DAX 40 e do CAC 40 com o ^GDAXI e o ^FCHI"}]
    return {"search2": (rows, code + sources), "search2_verdict": (verdict, [])}


SEARCH3_OUT = {"B3": "output/prob_engine_report", "Suécia": "output/prob_engine_report_se"}


def search3_files(home: str, tabs: dict | None = None) -> dict:
    """Test 13 (strategy_search3.py) for one home market's dashboard: every
    rule in the home market and in its confirmation pool, the verdict, the
    growth of 1 for the approved rules, and the stocks each rule holds today."""
    from analysis.prob_engine import dividends, rates, strategy_search3 as T
    from analysis.prob_engine.data import REPO_ROOT

    if tabs is None:
        out = REPO_ROOT / "output" / "strategy_search3"
        tabs = {k: pd.read_csv(out / f"{k}.csv") for k in ("table", "verdict", "curves", "years")} \
            if (out / "verdict.csv").exists() else T.run(out)
    pool = T.MARKETS[home]["pool"]
    mkts = (home, pool)
    tab = tabs["table"][tabs["table"].market.isin(mkts)]
    rows = [{"market": r.market, "period": r.period, "strategy": r.strategy, "label": T.LABELS.get(r.strategy, r.strategy),
             "family": T.FAMILY.get(r.strategy, ""), "alpha_med": _pct(r.alpha_med, 1), "alpha_min": _pct(r.alpha_min, 1),
             "alpha_max": _pct(r.alpha_max, 1), "alpha_t": _num(r.alpha_t_med, 2), "alpha_pos_share": _pct(r.alpha_pos_share, 0),
             "alpha_raw": _pct(r.alpha_raw_med, 1), "vs_med": _pct(r.vs_med, 1), "beta": _num(r.beta, 2),
             "cagr": _pct(r.cagr, 1), "vol": _pct(r.vol, 1), "sharpe": _num(r.sharpe, 2), "max_dd": _pct(r.max_dd, 1),
             "cash": _pct(r.cash, 1), "turnover": _pct(r.turnover, 0), "invested": _pct(r.invested, 0),
             "n_med": _num(r.n_med, 1), "grids": int(r.grids)}
            for _, r in tab.iterrows()]
    v = tabs["verdict"][tabs["verdict"].market == home]
    verdict = [{"candidate": r.candidate, "rule": r.rule, "label": r.label, "family": r.family, "detail": r.detail,
                "market": r.market, "period": r.period, "alpha": _pct(r.alpha, 1), "t": _num(r.t, 2), "sub": r["sub"],
                "pass_screen": bool(r.pass_screen), "survivors": int(r.survivors), "pool": r.pool,
                "pool_period": r.pool_period, "alpha_pool": _pct(r.alpha_pool, 1), "t_pool": _num(r.t_pool, 2),
                "holm_threshold": _num(r.holm_threshold, 5), "t_needed": _num(r.t_needed, 2), "pool_sub": r.pool_sub,
                "pass_holm": bool(r.pass_holm), "pass_pool_periods": bool(r.pass_pool_periods), "passed": bool(r.passed)}
               for _, r in v.iterrows()]
    approved = [r["rule"] for r in verdict if r["passed"]]
    show = ["universo"] + approved
    cv = tabs["curves"]
    cv = cv[cv.market.isin(mkts) & cv.strategy.isin(show)]
    curves = [{"market": r.market, "strategy": r.strategy, "label": T.LABELS.get(r.strategy, r.strategy),
               "date": str(pd.Timestamp(r.date).date()), "value": _num(r.value, 4)} for _, r in cv.iterrows()]
    yr = tabs["years"]
    yr = yr[yr.market.isin(mkts) & yr.strategy.isin(approved)]
    years = [{"market": r.market, "strategy": r.strategy, "label": T.LABELS.get(r.strategy, r.strategy),
              "year": int(r.year), "excess": _pct(r.excess, 1)} for _, r in yr.iterrows()]
    now, state = T.today(home)
    keep = sorted(set(approved) | {"mom", "lowbeta", "rot_mom"})
    now = now.sort_values("rank_mom")
    picks = [{"ticker": r.ticker, "rank_mom": int(r.rank_mom), "mom_12_1": _pct(r.mom, 1), "beta": _num(r.beta, 2),
              "vol_year": _pct(r.vol * math.sqrt(252), 1), "dividend_yield": _pct(r.divyield, 1),
              **{k: bool(r["in_" + k]) for k in keep}} for _, r in now.iterrows()]
    state.update({"approved": ",".join(approved), "home": home, "pool": pool,
                  "index_vs_ma200": _pct(state["index_vs_ma200"], 1)})
    here = Path(__file__).parent
    code = [{"label": f, "value": (here / f).read_text(), "type": "code", "lang": "python"}
            for f in ("strategy_search3.py", "markets.py", "rates.py", "dividends.py")]
    sources = [{"label": "Juros do caixa", "value": "; ".join(rates.SOURCES.values())},
               {"label": "Preços e dividendos", "value": "Yahoo Finance (preços ajustados; coluna de dividendos)"}]
    return {"search3": (rows, code + sources), "search3_verdict": (verdict, []), "search3_curves": (curves, []),
            "search3_years": (years, []), "search3_now": (picks, []), "search3_state": ([state], [])}


BASIS_DEFAULT = {"B3": "mom", "Suécia": "lowbeta"}  # the dashboard's method when test 14 approves none
_MARKETS: dict = {}


def _market(home: str):
    """The Market of `home`, loaded once per run: Sweden's is test 15's
    (strategy_search5, whose signals hold test 14's), the B3's test 14's."""
    from analysis.prob_engine import strategy_search4 as T, strategy_search5 as T5
    if home not in _MARKETS:
        _MARKETS[home] = T5.Market(home) if home == T5.HOME else T.Market(home)
    return _MARKETS[home]


def _search4_tabs() -> dict:
    from analysis.prob_engine import strategy_search4 as T
    from analysis.prob_engine.data import REPO_ROOT
    out = REPO_ROOT / "output" / "strategy_search4"
    if not (out / "verdict.csv").exists():
        return T.run(out)
    return {k: pd.read_csv(out / f"{k}.csv") for k in ("table", "verdict", "curves", "years", "pbo", "follow")}


def _search5_tabs() -> dict:
    from analysis.prob_engine import strategy_search5 as T
    from analysis.prob_engine.data import REPO_ROOT
    out = REPO_ROOT / "output" / "strategy_search5"
    if not (out / "verdict.csv").exists():
        return T.run(out)
    return {k: pd.read_csv(out / f"{k}.csv") for k in ("table", "verdict", "checks", "curves", "years", "pbo", "follow")}


def _test(home: str):
    """(module, verdict rows) of the test that rules `home`'s dashboard:
    test 15 in Sweden, test 14 on the B3."""
    from analysis.prob_engine import strategy_search4 as T4, strategy_search5 as T5
    if home == T5.HOME:
        return T5, _search5_tabs()["verdict"]
    v = _search4_tabs()["verdict"]
    return T4, v[v.market == home]


def _plans(home: str) -> tuple[list, list, list, str]:
    """(approved by t, promising by t, tracked, the dashboard's method)."""
    _, v = _test(home)
    v = v.sort_values("t", ascending=False)
    approved = v[v.status == "aprovado"].rule.tolist()
    promising = v[v.status == "promissor"].rule.tolist()
    if "basis" in v and v.basis.astype(bool).any():  # test 15 names it
        basis = v[v.basis.astype(bool)].rule.iloc[0]
    else:
        basis = approved[0] if approved else BASIS_DEFAULT[home]
    return approved, promising, list(dict.fromkeys([basis] + approved + promising)), basis


def search4_files(home: str) -> dict:
    """Test 14 (strategy_search4.py) for one market's dashboard: every rule
    and period, the verdict, the growth of 1 and the year-by-year excess of
    every rule, and what each rule would hold if formed at the last close."""
    from analysis.prob_engine import strategy_search4 as T, track

    tabs = _search4_tabs()
    approved, promising, tracked, basis = _plans(home)
    tab = tabs["table"][tabs["table"].market == home]
    rows = [{"market": r.market, "period": r.period, "strategy": r.strategy, "label": T.LABELS.get(r.strategy, r.strategy),
             "family": T.FAMILY.get(r.strategy, ""), "alpha_med": _pct(r.alpha_med, 1), "alpha_min": _pct(r.alpha_min, 1),
             "alpha_max": _pct(r.alpha_max, 1), "alpha_t": _num(r.alpha_t_med, 2), "alpha_pos_share": _pct(r.alpha_pos_share, 0),
             "beta": _num(r.beta, 2), "cagr": _pct(r.cagr, 1), "vol": _pct(r.vol, 1), "sharpe": _num(r.sharpe, 2),
             "max_dd": _pct(r.max_dd, 1), "cash": _pct(r.cash, 1), "turnover": _pct(r.turnover, 0),
             "invested": _pct(r.invested, 0), "weight": _pct(r.weight, 0), "n_med": _num(r.n_med, 1),
             "alpha_2x": _pct(r.alpha_2x_med, 1), "grids": int(r.grids)} for _, r in tab.iterrows()]
    v = tabs["verdict"][tabs["verdict"].market == home].sort_values("t", ascending=False)
    verdict = [{"candidate": r.candidate, "rule": r.rule, "label": r.label, "family": r.family, "detail": r.detail,
                "market": r.market, "period": r.period, "order": i + 1, "alpha": _pct(r.alpha, 1),
                "alpha_min": _pct(r.alpha_min, 1), "alpha_max": _pct(r.alpha_max, 1), "t": _num(r.t, 3),
                "p_boot": _num(r.p_boot, 4), "p_rw": _num(r.p_rw, 4), "t_needed": _num(r.t_needed, 3),
                "q_bh": _num(r.q_bh, 4), "alpha_p1": _pct(r.alpha_p1, 1), "alpha_p2": _pct(r.alpha_p2, 1),
                "alpha_p3": _pct(r.alpha_p3, 1), "sub": r["sub"], "alpha_2x": _pct(r.alpha_2x, 1),
                "p_rw_block3": _num(r.p_rw_block3, 4), "p_rw_block12": _num(r.p_rw_block12, 4),
                "beta": _num(r.beta, 2), "max_dd": _pct(r.max_dd, 1), "turnover": _pct(r.turnover, 0),
                "n_med": _num(r.n_med, 1), "status": r.status, "reason": r.reason if isinstance(r.reason, str) else "",
                "t_other": _num(r.t_other, 2), "t_both": _num(r.t_both, 2), "in_test13": bool(r.in_test13),
                "test13": r.test13 if isinstance(r.test13, str) else "", "basis": bool(r.rule == basis),
                "tracked": bool(r.rule in tracked)}
               for i, (_, r) in enumerate(v.iterrows())]
    cv = tabs["curves"][tabs["curves"].market == home]
    curves = [{"strategy": r.strategy, "date": str(pd.Timestamp(r.date).date()), "value": _sig(r.value, 4)}
              for _, r in cv.iterrows()]
    yr = tabs["years"][tabs["years"].market == home]
    years = [{"strategy": r.strategy, "year": int(r.year), "excess": _pct(r.excess, 1)} for _, r in yr.iterrows()]
    m = _market(home)
    log = track.load_log(home)
    prev = {}
    if not log.empty:
        k = int(log.k.max())
        prev = {r: track._held(log, r, k) for r in log.rule.unique()}
    now, weights, state = T.picks_at(m, m.calendar[-1], prev=prev, k=int(log.k.max()) + 1 if not log.empty else 0)
    hold = [{"rule": r, "ticker": _short(t), "weight": _pct(w, 1)} for r, ws in weights.items() for t, w in sorted(ws.items())
            if w > 0]
    scores = [{"ticker": _short(r.ticker), "rank_mom": int(r.rank_mom), "mom_12_1": _pct(r.mom, 1), "mom_12": _pct(r.mom12, 1),
               "beta": _num(r.beta, 2), "corr": _num(r["corr"], 2), "vol_year": _pct(r.vol * math.sqrt(252), 1),
               "dividend_yield": _pct(r.divyield, 1), "high52": _pct(r.high52 - 1.0, 1),
               "value_traded": _num(r.adv20 / 1e6, 2)} for _, r in now.sort_values("rank_mom").iterrows()]
    pb = tabs["pbo"][tabs["pbo"].market == home].iloc[0]
    fol = tabs["follow"][tabs["follow"].market == home]
    state = {"market": home, "date": state["date"], "n": state["n"], "index_vs_ma200": _pct(state["index_vs_ma200"], 1),
             "ma200": bool(state["ma200"]), "best_past_follows": state["best_past_follows"],
             "approved": ",".join(approved), "promising": ",".join(promising), "basis": basis,
             "n_rules": len(T.RULES), "n_approved": len(approved), "n_promising": len(promising),
             "pbo": _pct(pb.pbo, 1), "pbo_best_in": _pct(pb.best_in_alpha, 1), "pbo_best_out": _pct(pb.best_out_alpha, 1),
             "pbo_median_out": _pct(pb.median_out_alpha, 1), "periods": int(pb.periods), "draws": int(pb.draws),
             "block": int(pb.block), "best_past_top": fol.rule.iloc[0] if len(fol) else ""}
    here = Path(__file__).parent
    code = [{"label": f, "value": (here / f).read_text(), "type": "code", "lang": "python"}
            for f in ("strategy_search4.py", "rates.py", "dividends.py")]
    return {"search4": (rows, code), "search4_verdict": (verdict, []), "search4_curves": (curves, []),
            "search4_years": (years, []), "search4_now": (hold, []), "search4_scores": (scores, []),
            "search4_state": ([state], [])}


def search5_files() -> dict:
    """Test 15 (strategy_search5.py) for the Swedish dashboard: every rule
    and neighbour by period, the verdict of the 102, the neighbours beside
    their rules, the growth of 1 and the year-by-year excess, and what each
    rule would hold if formed at the last close."""
    from analysis.prob_engine import strategy_search5 as T, track

    home = T.HOME
    tabs = _search5_tabs()
    approved, promising, tracked, basis = _plans(home)
    rows = [{"market": r.market, "period": r.period, "strategy": r.strategy, "label": T.LABELS.get(r.strategy, r.strategy),
             "family": T.FAMILY.get(r.strategy, ""), "alpha_med": _pct(r.alpha_med, 1), "alpha_min": _pct(r.alpha_min, 1),
             "alpha_max": _pct(r.alpha_max, 1), "alpha_t": _num(r.alpha_t_med, 2), "alpha_pos_share": _pct(r.alpha_pos_share, 0),
             "beta": _num(r.beta, 2), "cagr": _pct(r.cagr, 1), "vol": _pct(r.vol, 1), "sharpe": _num(r.sharpe, 2),
             "max_dd": _pct(r.max_dd, 1), "cash": _pct(r.cash, 1), "turnover": _pct(r.turnover, 0),
             "invested": _pct(r.invested, 0), "weight": _pct(r.weight, 0), "n_med": _num(r.n_med, 1),
             "alpha_2x": _pct(r.alpha_2x_med, 1), "vs_lowcorr": _pct(r.vs_lowcorr_med, 1),
             "t_vs_lowcorr": _num(r.t_vs_lowcorr_med, 2), "liq": _pct(r.liq, 0), "grids": int(r.grids)}
            for _, r in tabs["table"].iterrows()]
    v = tabs["verdict"].sort_values("t", ascending=False)
    text = lambda x: x if isinstance(x, str) else ""
    verdict = [{"candidate": r.candidate, "rule": r.rule, "label": r.label, "family": r.family, "detail": r.detail,
                "market": r.market, "period": r.period, "order": i + 1, "alpha": _pct(r.alpha, 1),
                "alpha_min": _pct(r.alpha_min, 1), "alpha_max": _pct(r.alpha_max, 1), "t": _num(r.t, 3),
                "p_boot": _num(r.p_boot, 4), "p_rw": _num(r.p_rw, 4), "t_needed": _num(r.t_needed, 3),
                "q_bh": _num(r.q_bh, 4), "alpha_p1": _pct(r.alpha_p1, 1), "alpha_p2": _pct(r.alpha_p2, 1),
                "alpha_p3": _pct(r.alpha_p3, 1), "sub": r["sub"], "alpha_2x": _pct(r.alpha_2x, 1),
                "p_rw_block3": _num(r.p_rw_block3, 4), "p_rw_block12": _num(r.p_rw_block12, 4),
                "vs_lowcorr": _pct(r.vs_lowcorr, 1), "t_vs_lowcorr": _num(r.t_vs_lowcorr, 2), "liq": _pct(r.liq, 0),
                "beta": _num(r.beta, 2), "max_dd": _pct(r.max_dd, 1), "sharpe": _num(r.sharpe, 2), "cagr": _pct(r.cagr, 1),
                "turnover": _pct(r.turnover, 0), "n_med": _num(r.n_med, 1), "status": r.status, "reason": text(r.reason),
                "new": bool(r.new), "seen": text(r.seen), "test14": text(r.test14), "t14": _num(r.t14, 2),
                "basis": bool(r.rule == basis), "tracked": bool(r.rule in tracked)}
               for i, (_, r) in enumerate(v.iterrows())]
    checks = [{"of": r["of"], "strategy": r.strategy, "label": r.label, "alpha": _pct(r.alpha, 1), "t": _num(r.t, 2),
               "alpha_2x": _pct(r.alpha_2x, 1), "turnover": _pct(r.turnover, 0), "n_med": _num(r.n_med, 1),
               "liq": _pct(r.liq, 0), "is_check": bool(r.is_check)} for _, r in tabs["checks"].iterrows()]
    curves = [{"strategy": r.strategy, "date": str(pd.Timestamp(r.date).date()), "value": _sig(r.value, 4)}
              for _, r in tabs["curves"].iterrows()]
    years = [{"strategy": r.strategy, "year": int(r.year), "excess": _pct(r.excess, 1)} for _, r in tabs["years"].iterrows()]
    m = _market(home)
    log = track.load_log(home)
    prev = {}
    if not log.empty:
        k = int(log.k.max())
        prev = {r: track._held(log, r, k) for r in log.rule.unique()}
    now, weights, state = T.picks_at(m, m.calendar[-1], prev=prev, k=int(log.k.max()) + 1 if not log.empty else 0)
    hold = [{"rule": r, "ticker": _short(t), "weight": _pct(w, 1)} for r, ws in weights.items() for t, w in sorted(ws.items())
            if w > 0 and r in T.RULES + T.CHECKS]
    pb = tabs["pbo"].iloc[0]
    fol = tabs["follow"]
    top = lambda rule: fol[fol.rule == rule].followed.iloc[0] if (fol.rule == rule).any() else ""
    ok = v[v.status == "aprovado"]
    state = {"market": home, "test": 15, "date": state["date"], "n": state["n"],
             "index_vs_ma200": _pct(state["index_vs_ma200"], 1), "ma200": bool(state["ma200"]),
             "best_past_follows": state["best_past_follows"], "best5_past_follows": state["best5_past_follows"],
             "approved": ",".join(approved), "promising": ",".join(promising), "basis": basis,
             "basis_before": T.BASIS_NOW, "n_rules": len(T.RULES), "n_new": len(T.NEW), "n_old": len(T.RULES) - len(T.NEW),
             "n_approved": len(approved), "n_approved_new": int(ok.new.astype(bool).sum()),
             "n_promising": len(promising), "bar": _num(float(v.t_needed.iloc[0]), 3),
             "pbo": _pct(pb.pbo, 1), "pbo_best_in": _pct(pb.best_in_alpha, 1), "pbo_best_out": _pct(pb.best_out_alpha, 1),
             "pbo_median_out": _pct(pb.median_out_alpha, 1), "periods": int(pb.periods), "draws": int(pb.draws),
             "block": int(pb.block), "best_past_top": top("best_past"), "best5_past_top": top("best5_past")}
    here = Path(__file__).parent
    code = [{"label": f, "value": (here / f).read_text(), "type": "code", "lang": "python"}
            for f in ("strategy_search5.py", "strategy_search4.py", "rates.py", "dividends.py")]
    return {"search5": (rows, code), "search5_verdict": (verdict, []), "search5_checks": (checks, []),
            "search5_curves": (curves, []), "search5_years": (years, []), "search5_now": (hold, []),
            "search5_state": ([state], [])}


def search_files(home: str) -> dict:
    """The datasets of the test that rules `home`'s dashboard."""
    return search5_files() if home == "Suécia" else search4_files(home)


def track_files(home: str) -> dict:
    """The month's portfolio of every tracked method (comprar / manter /
    vender against the formation before), its record since the first
    formation (track.py), and each stock's recommendation by the market's
    method."""
    from analysis.prob_engine import track

    approved, promising, tracked, basis = _plans(home)
    m = _market(home)
    log = track.update(m, tracked)
    perf = track.performance(m, log)
    T, v = _test(home)
    v = v.set_index("rule")
    sig = m.sig
    carteira, info = [], []
    for r in tracked:
        pf, k = track.portfolio_of(log, r)
        if k is None:
            continue
        at = pd.Timestamp(log[log.k == k].date.iloc[0])
        sc = sig[sig.date == at].set_index("ticker")
        for x in pf.itertuples():
            q = sc.loc[x.ticker] if x.ticker in sc.index else None
            carteira.append({"rule": r, "ticker": _short(x.ticker), "action": x.action, "weight": _pct(x.weight, 1),
                             "beta": _num(q.beta, 2) if q is not None else None,
                             "corr": _num(q["corr"], 2) if q is not None else None,
                             "mom_12_1": _pct(q.mom, 1) if q is not None else None,
                             "vol_year": _pct(q.vol * math.sqrt(252), 1) if q is not None else None,
                             "dividend_yield": _pct(q.divyield, 1) if q is not None else None})
        g = log[(log.rule == r) & (log.k == k)]
        cash_w = float(g[g.ticker == track.CASH].weight.sum())
        pos = int(m.calendar.get_indexer([at])[0])
        info.append({"rule": r, "label": T.LABELS[r], "detail": T.DETAIL[r], "family": T.FAMILY[r],
                     "status": v.loc[r, "status"], "alpha": _pct(v.loc[r, "alpha"], 1), "t": _num(v.loc[r, "t"], 2),
                     "t_needed": _num(v.loc[r, "t_needed"], 2), "p_rw": _num(v.loc[r, "p_rw"], 4),
                     "basis": bool(r == basis), "k": int(k), "date": str(at.date()),
                     "entry": str(m.calendar[pos + 1].date()) if pos + 1 < len(m.calendar) else None,
                     "next": str(track.next_date(m.calendar, at).date()),
                     "n": int((pf.action != "vender").sum()), "cash_weight": _pct(cash_w, 1),
                     "n_buy": int((pf.action == "comprar").sum()), "n_sell": int((pf.action == "vender").sum())})
    record = [{"rule": x.rule, "label": T.LABELS.get(x.rule, x.rule), "k": int(x.k), "n_portfolios": int(x.k) + 1,
               "date": str(x.date.date()),
               "entry": None if pd.isna(x.entry) else str(x.entry.date()),
               "exit": None if pd.isna(x.exit) else str(x.exit.date()), "status": x.status,
               "ret": _pct(x.ret, 2), "yardstick": _pct(x.yardstick, 2), "excess": _pct(x.excess, 2),
               "total": _pct(x.total, 2), "total_yardstick": _pct(x.total_yardstick, 2),
               "excess_total": _pct(x.total - x.total_yardstick, 2), "cost": _pct(x.cost, 2),
               "cash": _pct(x.cash, 2), "n": int(x.n), "cash_weight": _pct(x.cash_weight, 1)}
              for x in perf.itertuples()]
    reco = _reco_rows(home, m, log, basis)
    tcode = (Path(__file__).parent / "track.py").read_text()
    return {"carteira": (carteira, []), "carteira_info": (info, []),
            "acompanhamento": (record, [{"label": "track.py", "value": tcode, "type": "code", "lang": "python"}]),
            "reco_now": (reco, [])}


def _reco_rows(home: str, m, log: pd.DataFrame, basis: str) -> list[dict]:
    """Each stock's recommendation. B3: the 12-1 momentum third of the GA's
    ranking (momentum_filter.py), as before. Sweden: COMPRAR when the
    market's method holds it in the month's portfolio, else NEUTRO."""
    from analysis.prob_engine import strategy_search4 as T, track

    if home == "B3":
        out = []
        for r in momentum_now(m.assets):
            reco = {"superior": "COMPRAR", "inferior": "EVITAR"}.get(r["third"], "NEUTRO")
            out.append({"ticker": r["ticker"], "reco": reco, "group": r["third"], "score": r["mom_12m"],
                        "pct": r["pct"], "rank": r["rank"], "method": "mom"})
        return out
    pf, k = track.portfolio_of(log, basis)
    held = set(pf[pf.action != "vender"].ticker) if k is not None else set()
    at = pd.Timestamp(log[log.k == k].date.iloc[0]) if k is not None else m.calendar[-1]
    q = m.sig[(m.sig.date == at) & (m.sig.age >= T.HIST) & np.isfinite(m.sig.beta) & np.isfinite(m.sig.mom)].copy()
    col, low = score_col(basis)
    q["pct"] = q[col].rank(pct=True, ascending=not low)  # 100 = the best by the method
    q["rank"] = q[col].rank(method="first", ascending=low).astype(int)
    return [{"ticker": _short(x.ticker), "reco": "COMPRAR" if x.ticker in held else "NEUTRO",
             "group": "carteira" if x.ticker in held else "fora", "score": _num(x[col], 3),
             "pct": int(np.floor(x.pct * 100 + 0.5)), "rank": int(x["rank"]), "method": basis}
            for _, x in q.sort_values(col, ascending=low).iterrows()]


SCORE_COL = {"lowcorr": "corr", "lowbeta": "beta", "lowbeta_fp": "beta_fp", "lowbeta_top10": "beta", "lowbeta_hold60": "beta",
             "lowbeta_ma200": "beta", "lowvol": "vol", "lowdbeta": "dbeta", "lowcorr_3d": "corr3d",
             "lowbeta_dimson": "beta_dimson", "lowdcorr": "dcorr", "lowsemivol": "semivol", "lowes": "es",
             "lowvol_cn": "vol", "invvol": "vol"}


def score_col(rule: str) -> tuple[str, bool]:
    """The score that ranks stocks for a Swedish method's map and list, and
    whether lower is better. Rules built on the low-correlation third, the
    covariance portfolios and the blends use the correlation."""
    col = SCORE_COL.get(rule, "corr" if rule.startswith(("lowcorr", "minvar", "maxdiv", "erc", "hrp", "blend", "def"))
                        else "beta")
    return col, col != "es"


SE_EARLIER = ("se_test", "se_search_verdict", "search2_verdict")  # earlier Swedish tests the Swedish page sums up

# ---------------------------------------------------------------- the single dashboard (B3 and Sweden)

ALL_OUT = "output/prob_engine_report_all"
# what the page reads for each market; every row of the merged datasets gets its market in "mk"
B3_SETS = ("acompanhamento", "carteira", "carteira_info", "dist", "factors", "ga_filter", "ga_filter_pair",
           "ga_filter_real", "ga_groups", "ga_trades", "ladder", "mom_summary", "mom_test", "mom_years", "plan", "prices",
           "reco_now", "reliability", "rule_split", "rule_summary", "rule_test", "search2", "search2_verdict", "search3",
           "search3_state", "search3_verdict", "search4", "search4_curves", "search4_now", "search4_state",
           "search4_verdict", "search4_years", "setups", "skipped", "snapshot", "stages", "stop_pos", "stop_test",
           "tickers", "validation_overview", "validation_summary")
SE_SETS = ("acompanhamento", "carteira", "carteira_info", "dist", "factors", "ladder", "mom_summary", "mom_test",
           "mom_years", "plan", "prices", "reco_now", "reliability", "se_search_verdict", "search2_verdict", "search3",
           "search3_state", "search3_verdict", "search5", "search5_checks", "search5_curves", "search5_now",
           "search5_state", "search5_verdict", "search5_years", "setups", "skipped", "snapshot", "stop_pos", "stop_test",
           "tickers", "validation_overview", "validation_summary")
MK_CODE = {"B3": "B3", "Suécia": "SE"}


def search6_files(nows: dict | None = None) -> dict:
    """Test 16 (strategy_search6.py) and today's ranking for a few stocks,
    both markets, every row with its market in "mk". With `nows` (each
    market's ranking rows, from search7_files) it reuses them and leaves the
    ranking itself to test 17."""
    from analysis.prob_engine import strategy_search6 as T
    from analysis.prob_engine.data import REPO_ROOT

    out = REPO_ROOT / "output" / "strategy_search6"
    tabs = {k: pd.read_csv(out / f"{k}.csv") for k in ("verdict", "table", "calibration", "ic", "pbo")}
    verdict, state, picks, calib = [], [], [], []
    for name in T.HOME:
        mk = MK_CODE[name]
        v = tabs["verdict"][tabs["verdict"].market == name].sort_values("t", ascending=False)
        for i, (_, r) in enumerate(v.iterrows()):
            parts = r.rule.split("_")
            verdict.append({"mk": mk, "market": name, "rule": r.rule, "label": r.label, "order": i + 1,
                            "score": parts[0] if len(parts) == 3 else "", "filter": parts[1] if len(parts) == 3 else parts[1],
                            "n": int(parts[2]) if len(parts) == 3 else None, "alpha": _pct(r.alpha, 1), "t": _num(r.t, 2),
                            "t_needed": _num(r.t_needed, 2), "p_rw": _num(r.p_rw, 4), "q_bh": _num(r.q_bh, 4),
                            "alpha_h1": _pct(r.alpha_h1, 1), "alpha_h2": _pct(r.alpha_h2, 1),
                            "alpha_2x": _pct(r.alpha_2x, 1), "mean": _pct(r["mean"], 2), "yard_mean": _pct(r.yard_mean, 2),
                            "hit": _pct(r.hit, 1), "stop": _pct(r.stop, 1), "status": r.status,
                            "reason": r.reason if isinstance(r.reason, str) else "", "basis": bool(r.basis)})
        ok = v[v.basis.astype(bool)]
        basis = ok.rule.iloc[0] if len(ok) else ""
        parts = basis.split("_")
        if len(parts) == 3:
            d_sort, d_filter = parts[0], parts[1]
        elif basis == "so_estagio":
            d_sort, d_filter = "metodo", "estagio"
        else:  # none approved, or every stock above the average: the market's score, above the average
            d_sort, d_filter = "metodo", "mm200"
        ic = tabs["ic"][tabs["ic"].market == name].iloc[0]
        pb = tabs["pbo"][tabs["pbo"].market == name].iloc[0]
        yard = tabs["table"][(tabs["table"].market == name) & (tabs["table"].period == T.FULL[0])
                             & (tabs["table"].rule == "universo")].iloc[0]
        if nows is None:
            stocks, pool, scale, index, _ = T.load(name)
            now = T.today(name, stocks, pool, scale)
            now["score_pct"] = now.score.rank(pct=True)
        else:
            now = nows[name]
        date = str(pd.Timestamp(now.date.max()).date()) if len(now) else ""
        state.append({"mk": mk, "market": name, "date": date, "n_rules": len(T.RULES),
                      "n_approved": int((v.status == "aprovado").sum()), "n_promising": int((v.status == "promissor").sum()),
                      "basis_rule": basis, "default_sort": d_sort, "default_mm200": d_filter in ("mm200", "estagio"),
                      "default_stage": d_filter == "estagio", "bar": _num(float(v.t_needed.iloc[0]), 2),
                      "best_rule": v.rule.iloc[0], "best_t": _num(float(v.t.iloc[0]), 2),
                      "hit_yard": _pct(float(v.hit_yard.iloc[0]), 1), "stop_yard": _pct(float(v.stop_yard.iloc[0]), 1),
                      "yard_mean": _pct(float(yard["mean"]), 2), "plan_vs_hold": _pct(float(yard.plan_vs_hold), 2),
                      "ic": _num(float(ic.mean_ic), 3), "ic_t": _num(float(ic.t), 2), "pbo": _pct(float(pb.pbo), 1),
                      "estimator": T.ESTIMATOR[name], "n_stocks": int(len(now))})
        for _, r in (now.iterrows() if nows is None else []):
            picks.append({"mk": mk, "ticker": _short(r.ticker), "date": str(pd.Timestamp(r.date).date()),
                          "close": _sig(r.close), "p_alvo": _pct(r.p_alvo, 1), "p_stop": _pct(r.p_stop, 1),
                          "p_prazo": _pct(r.p_prazo, 1), "ev": _pct(r.ev, 2), "alvo": _pct(r.alvo, 1), "stop": _pct(r.stop, 1),
                          "alvo_price": _sig(r.alvo_price, 5), "stop_price": _sig(r.stop_price, 5), "score": _sig(r.score, 4),
                          "score_pct": int(np.floor(r.score_pct * 100 + 0.5)), "stage": int(r.stage),
                          "stage_label": r.stage_label, "above": bool(r.above), "dist200": _pct(r.dist200, 1),
                          "buy_stage": bool(r.buy_stage)})
        for _, r in tabs["calibration"][tabs["calibration"].market == name].iterrows():
            calib.append({"mk": mk, "bin": int(r["bin"]), "p_mean": _pct(r.p_mean, 1), "freq": _pct(r.freq, 1), "n": int(r.n)})
    here = Path(__file__).parent
    code = [{"label": "strategy_search6.py", "value": (here / "strategy_search6.py").read_text(), "type": "code",
             "lang": "python"}]
    files = {"search6_verdict": (verdict, []), "search6_state": (state, []), "search6_calibration": (calib, [])}
    if nows is None:
        files["picks"] = (picks, code)
    return files


LONG_START = {"B3": "2011-01-01", "Suécia": "2003-01-01"}  # the monthly portfolios' tests (14 and 15)


def _cagr(cash: pd.Series, start: str) -> float:
    """The compounded annual return of a cash index from `start` to its end."""
    c = cash.dropna()
    a = c.loc[c.index >= pd.Timestamp(start)]
    if len(a) < 2:
        return float("nan")
    years = (a.index[-1] - a.index[0]).days / 365.25
    return float((a.iloc[-1] / a.iloc[0]) ** (1.0 / years) - 1.0)


def _rule_parts(rule: str) -> tuple:
    """(score, filter, n, index condition) of a rule of tests 16 and 17."""
    parts = rule.split("_")
    if parts[0] == "so":
        return "", parts[1], None, False
    return parts[0], parts[1], int(parts[2]), parts[-1] == "ind"


def search7_files() -> tuple[dict, dict]:
    """Test 17 (strategy_search7.py): the rules for a few stocks judged with
    test 16's, the plans of target and stop with the engine's chances of
    each, and today's ranking with every score the dashboard orders by, for
    the plan the test fixed; every row with its market in "mk". Also each
    market's ranking rows, for test 16's state."""
    from analysis.prob_engine import strategy_returns as SR
    from analysis.prob_engine import strategy_search6 as S6
    from analysis.prob_engine import strategy_search7 as T
    from analysis.prob_engine.data import REPO_ROOT

    out = REPO_ROOT / "output" / "strategy_search7"
    tabs = {k: pd.read_csv(out / f"{k}.csv") for k in ("verdict", "plans", "chances", "pbo", "table", "returns")}
    panel = pd.read_pickle(REPO_ROOT / "output" / "strategy_search6" / "panel.pkl")
    ret = tabs["returns"].set_index(["market", "rule"])  # strategy_returns.py

    def money(name, rule):
        """Annual return, volatility, Sharpe and worst fall of a rule, in %."""
        if (name, rule) not in ret.index:
            return {}
        r = ret.loc[(name, rule)]
        return {"cagr": _pct(r.cagr, 1), "vol": _pct(r.vol, 1), "sharpe": _num(r.sharpe, 2), "maxdd": _pct(r.maxdd, 1),
                "cagr_h1": _pct(r.cagr_h1, 1), "cagr_h2": _pct(r.cagr_h2, 1)}
    verdict, plans, state, picks, nows = [], [], [], [], {}
    for name in T.HOME:
        mk = MK_CODE[name]
        v = tabs["verdict"][tabs["verdict"].market == name].sort_values("t", ascending=False)
        for i, (_, r) in enumerate(v.iterrows()):
            score, filt, n, ind = _rule_parts(r.rule)
            verdict.append({"mk": mk, "rule": r.rule, "label": r.label, "test": int(r.test), "order": i + 1,
                            "score": score, "filter": filt, "n": n, "ind": ind, "alpha": _pct(r.alpha, 1),
                            "t": _num(r.t, 2), "t_needed": _num(r.t_needed, 2), "p_rw": _num(r.p_rw, 4),
                            "q_bh": _num(r.q_bh, 4), "alpha_h1": _pct(r.alpha_h1, 1), "alpha_h2": _pct(r.alpha_h2, 1),
                            "alpha_2x": _pct(r.alpha_2x, 1), "vs_ref": _pct(r.vs_ref, 1), "vs_ref_t": _num(r.vs_ref_t, 2),
                            "mean": _pct(r["mean"], 2), "hit": _pct(r.hit, 1), "stop": _pct(r.stop, 1), "status": r.status,
                            "reason": r.reason if isinstance(r.reason, str) else "", "basis": bool(r.basis),
                            "better": bool(r.better), **money(name, r.rule)})
        ok = v[v.basis.astype(bool)]
        basis = ok.rule.iloc[0] if len(ok) else ""
        d_sort, d_filter, d_n, d_ind = _rule_parts(basis) if basis else ("nota", "mm200", 3, False)
        d_sort, d_n = d_sort or "nota", d_n or 3  # every stock passing a filter won: the buying score, with it
        p = tabs["plans"][tabs["plans"].market == name]
        ch = tabs["chances"][tabs["chances"].market == name].set_index("plan")
        for _, r in p.iterrows():
            c = ch.loc[r.plan] if r.plan in ch.index else None
            plans.append({"mk": mk, "plan": r.plan, "label": r.label, "alpha": _pct(r.alpha, 1), "t": _num(r.t, 2),
                          "t_needed": _num(r.t_needed, 2), "beta": _num(r.beta, 2), "alpha_h1": _pct(r.alpha_h1, 1),
                          "alpha_h2": _pct(r.alpha_h2, 1), "hit": _pct(r.hit_all, 1), "stop": _pct(r.stop_all, 1),
                          "time": _pct(r.time_all, 1), "rw_hit": _pct(r.rw_hit, 1), "rw_stop": _pct(r.rw_stop, 1),
                          "trade": _pct(r.trade_all, 2), "vs_hold": _pct(r.trade_vs_hold, 2),
                          "p_alvo": _pct(c.p_alvo_mean, 1) if c is not None else None,
                          "p_stop": _pct(c.p_stop_mean, 1) if c is not None else None,
                          "seen_hit": _pct(c.hit, 1) if c is not None else None,
                          "seen_stop": _pct(c.stop, 1) if c is not None else None,
                          "ic": _num(c.ic_p_alvo, 3) if c is not None else None,
                          "ic_t": _num(c.ic_p_alvo_t, 2) if c is not None else None,
                          "status": r.status, "basis": bool(r.basis), "current": r.plan == T.BASE})
        pb = p[p.basis.astype(bool)].plan
        plan = pb.iloc[0] if len(pb) else T.BASE
        stocks, pool, scale, index, cash = S6.load(name)
        now = T.today(name, stocks, pool, scale, plan)
        now["score_pct"] = now.score.rank(pct=True)
        nows[name] = now
        ma = index.rolling(200, min_periods=200).mean()
        date = str(pd.Timestamp(now.date.max()).date()) if len(now) else ""
        pbo = tabs["pbo"][tabs["pbo"].market == name].iloc[0]
        yard = tabs["table"][(tabs["table"].market == name) & (tabs["table"].period == T.FULL[0])
                             & (tabs["table"].rule == "universo")].iloc[0]
        rule = f"{d_sort}_{d_filter}_{d_n}" + ("_ind" if d_ind else "")
        by = panel[panel.market == name].groupby("code").ret.mean() if plan == T.BASE else pd.Series(dtype=float)
        avg = {k: _pct(float(by[c]), 1) if c in by.index else None for k, c in (("avg_hit", 1), ("avg_stop", -1), ("avg_time", 0))}
        state.append({"mk": mk, "date": date, "n_rules": len(T.RULES), "n_new": len(T.NEW_RULES),
                      "default_rule": rule, "yard_mean": _pct(float(yard["mean"]), 2), **avg,
                      **{f"{k}_{m}": v for k in ("universo", "caixa", "indice") for m, v in money(name, k).items()},
                      "index_label": SR.INDEX_LABEL[name], "span": f"{ret.loc[(name, 'universo')].start[:4]}–{ret.loc[(name, 'universo')].end[:4]}",
                      "cash_long_cagr": _pct(_cagr(cash, LONG_START[name]), 1), "cash_long_span": f"{LONG_START[name][:4]}–{str(cash.index[-1].year)}",
                      "n_approved": int((v.status == "aprovado").sum()), "n_promising": int((v.status == "promissor").sum()),
                      "bar": _num(float(v.t_needed.iloc[0]), 2), "best_rule": v.rule.iloc[0], "best_label": v.label.iloc[0],
                      "best_t": _num(float(v.t.iloc[0]), 2), "best_alpha": _pct(float(v.alpha.iloc[0]), 1),
                      "basis_rule": basis, "default_sort": d_sort, "default_mm200": d_filter in ("mm200", "estagio"),
                      "default_stage": d_filter == "estagio", "default_ind": bool(d_ind), "default_n": int(d_n),
                      "ref_rule": T.REF[name], "plan": plan, "plan_label": T.plan_label(plan), "n_plans": len(T.ALT),
                      "n_plans_approved": int((p.status == "aprovado").sum()),
                      "n_plans_promising": int((p.status == "promissor").sum()),
                      "plan_bar": _num(float(p.t_needed.dropna().iloc[0]), 2), "index_up": bool(T.index_up(index).iloc[-1]),
                      "index_dist200": _pct(float(index.iloc[-1] / ma.iloc[-1] - 1), 1), "pbo": _pct(float(pbo.pbo), 1)})
        for _, r in now.iterrows():
            picks.append({"mk": mk, "ticker": _short(r.ticker), "date": str(pd.Timestamp(r.date).date()),
                          "close": _sig(r.close), "p_alvo": _pct(r.p_alvo, 1), "p_stop": _pct(r.p_stop, 1),
                          "p_prazo": _pct(r.p_prazo, 1), "ev": _pct(r.ev, 2), "alvo": _pct(r.alvo, 1), "stop": _pct(r.stop, 1),
                          "alvo_price": _sig(r.alvo_price, 5), "stop_price": _sig(r.stop_price, 5), "score": _sig(r.score, 4),
                          "score_pct": int(np.floor(r.score_pct * 100 + 0.5)), "sigma": _pct(r.sigma, 3),
                          "mom12": _pct(r.mom12, 1), "beta": _num(-r.beta, 3), "outro": _sig(r.outro, 4),
                          "stage": int(r.stage), "stage_label": r.stage_label, "above": bool(r.above),
                          "dist200": _pct(r.dist200, 1), "buy_stage": bool(r.buy_stage)})
    here = Path(__file__).parent
    code = [{"label": "strategy_search7.py", "value": (here / "strategy_search7.py").read_text(), "type": "code",
             "lang": "python"}]
    return ({"picks": (picks, code), "search7_verdict": (verdict, []), "search7_plans": (plans, []),
             "search7_state": (state, [])}, nows)


def _rule8(rule: str) -> tuple:
    """(order, filter, n, construction) of a rule of tests 16 to 18; the
    construction is "", "ind", "inv" or "vt"."""
    parts = rule.split("_")
    if parts[0] == "so":
        return "", parts[1], None, ""
    return parts[0], parts[1], int(parts[2]), parts[3] if len(parts) > 3 else ""


def search8_files(s7_state: list) -> dict:
    """Test 18 (strategy_search8.py): the 81 rules for a few stocks of each
    market, judged together, with each one's annual return and risk; and the
    state the strategy card reads (test 17's, with test 18's verdict and the
    rule the user chose: the approved one with the highest Sharpe ratio, else
    test 17's)."""
    from analysis.prob_engine import strategy_search8 as T
    from analysis.prob_engine.data import REPO_ROOT

    out = REPO_ROOT / "output" / "strategy_search8"
    tabs = {k: pd.read_csv(out / f"{k}.csv") for k in ("verdict", "returns", "pbo")}
    verdict, state, hist = [], [], []
    for name in T.HOME:
        mk = MK_CODE[name]
        v = tabs["verdict"][tabs["verdict"].market == name].sort_values("t", ascending=False)
        for i, (_, r) in enumerate(v.iterrows()):
            order, filt, n, mod = _rule8(r.rule)
            verdict.append({"mk": mk, "rule": r.rule, "label": r.label, "test": int(r.test), "order": i + 1,
                            "score": order, "filter": filt, "n": n, "mod": mod, "alpha": _pct(r.alpha, 1),
                            "t": _num(r.t, 2), "t_needed": _num(r.t_needed, 2), "p_rw": _num(r.p_rw, 4),
                            "q_bh": _num(r.q_bh, 4), "alpha_h1": _pct(r.alpha_h1, 1), "alpha_h2": _pct(r.alpha_h2, 1),
                            "alpha_2x": _pct(r.alpha_2x, 1), "vs_ref": _pct(r.vs_ref, 1), "vs_ref_t": _num(r.vs_ref_t, 2),
                            "mean": _pct(r["mean"], 2), "cagr": _pct(r.cagr, 1), "vol": _pct(r.vol, 1),
                            "sharpe": _num(r.sharpe, 2), "maxdd": _pct(r.maxdd, 1), "cagr_h1": _pct(r.cagr_h1, 1),
                            "cagr_h2": _pct(r.cagr_h2, 1), "hit": _pct(r.hit, 1), "stop": _pct(r.stop, 1),
                            "status": r.status, "reason": r.reason if isinstance(r.reason, str) else "",
                            "basis": bool(r.basis), "better": bool(r.better)})
        s7 = next(x for x in s7_state if x["mk"] == mk)
        ok = v[v.basis.astype(bool)]
        rule = ok.rule.iloc[0] if len(ok) else s7["default_rule"]
        order, filt, n, mod = _rule8(rule)
        best_sharpe = v.sort_values("sharpe", ascending=False).iloc[0]
        pb = tabs["pbo"][tabs["pbo"].market == name].iloc[0]
        st = {**s7, "n_rules": len(T.RULES), "n_new": len(T.NEW_RULES), "n_approved": int((v.status == "aprovado").sum()),
              "n_promising": int((v.status == "promissor").sum()), "bar": _num(float(v.t_needed.iloc[0]), 2),
              "best_rule": v.rule.iloc[0], "best_label": v.label.iloc[0], "best_t": _num(float(v.t.iloc[0]), 2),
              "best_alpha": _pct(float(v.alpha.iloc[0]), 1), "basis_rule": rule if len(ok) else "",
              "default_rule": rule, "default_sort": order or "nota", "default_mm200": filt in ("mm200", "estagio"),
              "default_stage": filt == "estagio", "default_ind": mod == "ind" or rule.endswith("_ind"),
              "default_n": int(n or 3), "default_mod": mod, "test": 18,
              "best_sharpe_rule": best_sharpe.rule, "best_sharpe_label": best_sharpe.label,
              "best_sharpe": _num(float(best_sharpe.sharpe), 2), "pbo": _pct(float(pb.pbo), 1)}
        if mod == "vt":  # today's share invested: the rule's last 12 periods, from the longest grid
            st["vt_exposure"] = _pct(_vt_today(name, rule), 1)
        st["next_date"] = _next_session(st.get("date", ""), 20)
        state.append(st)
        if name == "Suécia" and len(ok):  # how the card's rule did with each stock
            hist += [{"mk": mk, "rule": rule, "ticker": _short(r.ticker), "share": _pct(r.share, 1), "trades": int(r.n),
                      "mean": _pct(r["mean"], 2), "win": _pct(r.win, 0), "hit": _pct(r.hit, 0), "stop": _pct(r.stop, 0)}
                     for _, r in _history8(name, rule).iterrows()]
    return {"search8_verdict": (verdict, []), "search8_state": (state, []), "search8_history": (hist, [])}


def _next_session(date: str, n: int) -> str:
    """About n sessions after a date (business days; holidays not counted)."""
    if not date:
        return ""
    return str(pd.bdate_range(pd.Timestamp(date) + pd.Timedelta(days=1), periods=n)[-1].date())


def _history8(name: str, rule: str) -> pd.DataFrame:
    """strategy_search8.history for the market's panel."""
    from analysis.prob_engine import strategy_search6 as S6
    from analysis.prob_engine import strategy_search7 as S7
    from analysis.prob_engine import strategy_search8 as T
    from analysis.prob_engine.data import REPO_ROOT
    stocks, pool, scale, index, _ = S6.load(name)
    df = S7.checked_panel(name, stocks, index, 8, False, REPO_ROOT / "output" / "strategy_search6" / "panel.pkl")  # today's prices
    return T.history(df, rule)


def _vt_today(name: str, rule: str) -> float:
    """The share a _vt rule invests now: min(1, 15% / the annualized standard
    deviation of its 10-best rule's last 12 period returns, the periods of
    20 sessions that end at the last signal of the data)."""
    from analysis.prob_engine import rates
    from analysis.prob_engine import strategy_search6 as S6
    from analysis.prob_engine import strategy_search7 as S7
    from analysis.prob_engine import strategy_search8 as T
    from analysis.prob_engine.data import REPO_ROOT
    stocks, pool, scale, index, cash = S6.load(name)
    df = S7.checked_panel(name, stocks, index, 8, False, REPO_ROOT / "output" / "strategy_search6" / "panel.pkl")
    by_date = {d: g for d, g in df.groupby("date")}
    cal = index.index
    j = cal.get_loc(max(by_date))
    dates = pd.DatetimeIndex([cal[j - S6.Z * k] for k in reversed(range(T.VT_LOOKBACK))])
    c = rates.period_cash(cash, cal, dates, S6.Z)
    r = []
    for d, cc in zip(dates, c):
        h, n, w = T.picks(by_date[d], rule[:-3])
        r.append(float((w * h.ret.to_numpy(float)).sum()) + (1.0 - float(w.sum())) * float(cc))
    return float(T.exposure(np.r_[np.array(r), 0.0])[-1])


def search9_files() -> dict:
    """Test 19 (strategy_search9.py, B3 only): the 15 allocation and momentum
    rules and the 4 references with their annual returns and verdicts, the
    weights each rule holds at the last close, and the state the B3 strategy
    card reads (the approved rule with the highest Sharpe ratio, as the user
    chose), with the survivor check made outside the test."""
    from analysis.prob_engine import strategy_search9 as T
    from analysis.prob_engine.data import REPO_ROOT

    from analysis.prob_engine import strategy_search12 as T12
    out = REPO_ROOT / "output" / "strategy_search9"
    src, test = (REPO_ROOT / "output" / "strategy_search12", 22) if (REPO_ROOT / "output" / "strategy_search12" / "verdict.csv").exists() else (out, 19)
    if test == 22:  # test 22's family of 20 holds test 19's 15 rules (the same t) and its 5
        T12.install()
    v = pd.read_csv(src / "verdict.csv")
    v["label"] = [f"{lab} (teste 22)" if r in T12.NEW_RULES else lab for r, lab in zip(v.rule, v.label)]
    # today's weights from the current prices (the test's today.csv is the day it ran)
    now = T.today(*T.load_assets())
    chk = pd.read_csv(out / "check.csv").set_index("rule")
    pb = pd.read_csv(src / "pbo.csv").iloc[0]
    ret = pd.read_csv(src / "returns.csv")
    rows = []
    for i, (_, r) in enumerate(v.sort_values("t", ascending=False, na_position="last").iterrows()):
        rows.append({"mk": "B3", "rule": r.rule, "label": r.label, "order": i + 1, "ref": r.rule in T.REFS,
                     "alpha": _pct(r.alpha, 1), "t": _num(r.t, 2), "t_needed": _num(r.t_needed, 2), "p_rw": _num(r.p_rw, 4),
                     "alpha_h1": _pct(r.alpha_h1, 1), "alpha_h2": _pct(r.alpha_h2, 1), "alpha_2x": _pct(r.alpha_2x, 1),
                     "cagr": _pct(r.cagr, 1), "cagr_h1": _pct(r.cagr_h1, 1), "cagr_h2": _pct(r.cagr_h2, 1),
                     "vol": _pct(r.vol, 1), "sharpe": _num(r.sharpe, 2), "maxdd": _pct(r.maxdd, 1),
                     "cash_share": _pct(r.cash_share, 0), "turnover_year": _num(r.turnover_year, 1),
                     "status": r.status, "basis": bool(r.basis)})
    basis = v[v.basis.astype(bool)]
    rule = basis.rule.iloc[0] if len(basis) else ""
    held = now[now.rule == rule] if rule else now.iloc[:0]
    kinds = set(held.kind)
    decision = "acoes" if "acao" in kinds else "eua" if kinds == {"eua"} else "cdi" if kinds == {"cdi"} else "misto"
    m = now.iloc[0] if len(now) else None
    n_stocks = {"mom3": 3, "mom5": 5, "mom10": 10}.get(rule.split("_")[0], 10) if rule else 10
    state = [{"mk": "B3", "test": test, "n_stocks": n_stocks, "n_rules": int((~v.rule.isin(T.REFS)).sum()), "n_approved": int((v.status == "aprovado").sum()),
              "n_promising": int((v.status == "promissor").sum()), "bar": _num(float(v.t_needed.dropna().max()), 2),
              "basis_rule": rule, "basis_label": basis.label.iloc[0] if len(basis) else "",
              "date": str(m.date) if m is not None else "", "decision": decision,
              "span": f"{ret.start.iloc[0][:4]}–{ret.end.iloc[0][:4]}",
              **({f"mom_{k}": _pct(float(m[f"mom_{k}"]), 1) for k in ("brasil", "eua", "ouro", "cdi")} if m is not None else {}),
              **{f"{k}_{x}": (_pct(float(chk.loc[k, x]), 1) if x != "sharpe" else _num(float(chk.loc[k, x]), 2))
                 for k in chk.index for x in ("cagr", "cagr_h1", "cagr_h2", "sharpe", "maxdd")},
              "pbo": _pct(float(pb.pbo), 1), "next_date": _next_session(str(m.date) if m is not None else "", 20)}]
    hb = T.history(*T.load_assets(), rule=rule) if rule else pd.DataFrame(columns=["ticker", "n", "mean", "win", "share"])
    history = [{"mk": "B3", "rule": rule, "ticker": _short(r.ticker), "share": _pct(r.share, 1), "trades": int(r.n),
                "mean": _pct(r["mean"], 2), "win": _pct(r.win, 0)} for _, r in hb.iterrows()]
    today = [{"mk": "B3", "rule": r.rule, "asset": r.asset.replace(".SA", ""), "kind": r.kind, "weight": _pct(r.weight, 1)}
             for _, r in now.iterrows()]
    here = Path(__file__).parent
    code = [{"label": "strategy_search9.py", "value": (here / "strategy_search9.py").read_text(), "type": "code",
             "lang": "python"}]
    return {"search9_verdict": (rows, code), "search9_state": (state, []), "search9_today": (today, []),
            "search9_history": (history, [])}



def search10_files(picks: list | None = None, s8_state: list | None = None, s8_hist: list | None = None) -> dict:
    """Test 20 (strategy_search10.py): the card's rule under 5 buying
    conditions and 6 exit plans, 29 rules a market judged with tests 16 to
    18's 81; the state has the family's verdict on the card's rule, the
    approved rule with the highest Sharpe ratio of the 110 and each plan's
    median distances of the stop and the target. With today's ranking
    (picks) and test 18's card state and history: each stock gets what the
    test's rules need today, and in Sweden, as fixed before the run, the card
    takes the approved rule with the highest Sharpe ratio of the 110 when it
    is one of this test's, with its record per stock."""
    from analysis.prob_engine import strategy_search10 as T
    from analysis.prob_engine.data import REPO_ROOT

    out = REPO_ROOT / "output" / "strategy_search10"
    tabs = {k: pd.read_csv(out / f"{k}.csv") for k in ("verdict", "returns", "pbo")}
    verdict, state = [], []
    for name in T.HOME:
        mk = MK_CODE[name]
        v = tabs["verdict"][tabs["verdict"].market == name]
        for _, r in v[(v.test == 20) | (v.rule == T.CARD)].iterrows():
            c, p = T.parts(r.rule)
            verdict.append({"mk": mk, "rule": r.rule, "label": r.label, "test": int(r.test), "cond": c, "plan": p,
                            "alpha": _pct(r.alpha, 1), "t": _num(r.t, 2), "t_needed": _num(r.t_needed, 2),
                            "alpha_h1": _pct(r.alpha_h1, 1), "alpha_h2": _pct(r.alpha_h2, 1), "vs_card": _pct(r.vs_card, 1),
                            "vs_card_t": _num(r.vs_card_t, 2), "cagr": _pct(r.cagr, 1), "vol": _pct(r.vol, 1),
                            "sharpe": _num(r.sharpe, 2), "maxdd": _pct(r.maxdd, 1), "cagr_h1": _pct(r.cagr_h1, 1),
                            "cagr_h2": _pct(r.cagr_h2, 1), "hit": _pct(r.hit, 1), "stop": _pct(r.stop, 1),
                            "dist_stop": _pct(r.dist_stop, 1), "dist_alvo": _pct(r.dist_alvo, 1),
                            "invested": _pct(r.invested, 0), "status": r.status, "basis": bool(r.basis)})
        new = v[v.test == 20].sort_values("t", ascending=False)
        best, card = new.iloc[0], v[v.rule == T.CARD].iloc[0]
        ok = v[v.basis.astype(bool)]
        ret = tabs["returns"][tabs["returns"].market == name].set_index("rule")
        pb = tabs["pbo"][tabs["pbo"].market == name].iloc[0]
        dist = {}
        for p in T.PLANS:  # over the new rules with the plan
            x = new[new.plan == p]
            dist[f"stop_{p}"] = _pct(float(x.dist_stop.median()), 1) if x.dist_stop.notna().any() else None
            dist[f"alvo_{p}"] = _pct(float(x.dist_alvo.median()), 1) if x.dist_alvo.notna().any() else None
        state.append({"mk": mk, "n_rules": len(T.RULES), "n_new": len(T.NEW_RULES),
                      "n_approved": int((v.status == "aprovado").sum()),
                      "n_approved_new": int((new.status == "aprovado").sum()),
                      "n_promising_new": int((new.status == "promissor").sum()), "bar": _num(float(v.t_needed.max()), 2),
                      "best_rule": best.rule, "best_label": best.label, "best_t": _num(float(best.t), 2),
                      "best_cagr": _pct(float(best.cagr), 1), "best_sharpe": _num(float(best.sharpe), 2),
                      "best_status": best.status, "card_rule": T.CARD, "card_label": card.label,
                      "card_status": card.status, "card_t": _num(float(card.t), 2), "card_cagr": _pct(float(card.cagr), 1),
                      "card_sharpe": _num(float(card.sharpe), 2),
                      "basis_rule": ok.rule.iloc[0] if len(ok) else "", "basis_label": ok.label.iloc[0] if len(ok) else "",
                      "basis_test": int(ok.test.iloc[0]) if len(ok) else None,
                      "universo_cagr": _pct(float(ret.loc["universo", "cagr"]), 1),
                      "caixa_cagr": _pct(float(ret.loc["caixa", "cagr"]), 1),
                      "indice_cagr": _pct(float(ret.loc["indice", "cagr"]), 1), "pbo": _pct(float(pb.pbo), 1), **dist})
    files = {"search10_verdict": (verdict, []), "search10_state": (state, [])}
    if picks is None:
        return files
    files["picks"] = (_picks10(picks), [])
    if s8_state is not None:
        card, hist = _card10(tabs["verdict"], s8_state, s8_hist or [])
        files["search8_state"], files["search8_history"] = (card, []), (hist, [])
    return files


def _picks10(picks: list) -> list:
    """Today's ranking rows with test 20's fields: the analogs' stop and
    target (as falls and rises from the close, with prices), the support
    stop, the fall over 5 sessions, cash's 12-month return, whether the stock
    rose more than cash, the index's flag and, on the B3, whether the stock
    is in test 19's list (stocks only)."""
    from analysis.prob_engine import strategy_search6 as S6
    from analysis.prob_engine import strategy_search10 as T
    from analysis.prob_engine.data import default_universe
    from ticker_metadata import get_ticker_meta
    b3_list = {_short(t) for t in default_universe() if get_ticker_meta(t).get("asset_class", "") == "equity"}
    extra = {}
    for name in T.HOME:
        stocks, pool, scale, index, cash = S6.load(name)
        for _, r in T.today(name, stocks, pool, scale, index, cash).iterrows():
            extra[(MK_CODE[name], _short(r.ticker))] = r
        del stocks, pool
    out = []
    for p in picks:
        r = extra.get((p["mk"], p["ticker"]))
        q = dict(p)
        if r is not None:
            close = float(p["close"])
            q.update({"an_stop": _pct(-math.expm1(-r.an_stop), 1), "an_stop_price": _sig(close * math.exp(-r.an_stop), 5),
                      "an_alvo": _pct(math.expm1(r.an_alvo), 1), "an_alvo_price": _sig(close * math.exp(r.an_alvo), 5),
                      "sup_stop": _pct(-math.expm1(-r.sup_stop), 1), "dip": bool(r.dip), "cash12": _pct(r.cash12, 1),
                      "mkt_up": bool(r.mkt_up)})
            q["acima_caixa"] = p.get("mom12") is not None and q["cash12"] is not None and float(p["mom12"]) > float(q["cash12"])
        q["lista"] = p["ticker"] in b3_list if p["mk"] == "B3" else True
        if p.get("sigma") is not None and p.get("close") is not None:  # test 21's limits: 0.5 and 1 daily sigma under the close
            for k, f in ((0.5, "lim05_price"), (1.0, "lim10_price")):
                q[f] = _sig(float(p["close"]) * math.exp(-k * float(p["sigma"]) / 100.0), 5)
        out.append(q)
    return out


def _card10(verdict: pd.DataFrame, s8_state: list, s8_hist: list) -> tuple[list, list]:
    """Test 18's card state, with Sweden's card moved to test 20's approved
    rule with the highest Sharpe ratio of the 110 when it is one of this
    test's rules (the B3's card stays test 19's); and the card's record per
    stock for that rule."""
    from analysis.prob_engine import strategy_search10 as T
    state, hist = [dict(x) for x in s8_state], list(s8_hist)
    for st in state:
        name = next(n for n, c in MK_CODE.items() if c == st["mk"])
        v = verdict[(verdict.market == name) & verdict.basis.astype(bool)]
        if name != "Suécia" or not len(v) or int(v.test.iloc[0]) != 20:
            continue
        r = v.iloc[0]
        cond, plan = T.parts(r.rule)
        st.update({"default_rule": r.rule, "basis_rule": r.rule, "test": 20, "default_sort": "combo", "default_cond": cond,
                   "default_plan": plan, "default_mod": "inv", "default_n": T.N, "default_mm200": False,
                   "default_stage": False, "default_ind": False})
        hist = [h for h in hist if h["mk"] != st["mk"]]
        hist += [{"mk": st["mk"], "rule": r.rule, "ticker": _short(h.ticker), "share": _pct(h.share, 1), "trades": int(h.n),
                  "mean": _pct(h["mean"], 2), "win": _pct(h.win, 0), "hit": _pct(h.hit, 0), "stop": _pct(h.stop, 0)}
                 for _, h in T.history(T.panel10(name), r.rule).iterrows()]
    return state, hist


def search11_files(s8_state: list | None = None, s8_hist: list | None = None) -> dict:
    """Test 21 (strategy_search11.py): the 118 rules for a few stocks of each
    market (tests 16 to 21), for the map of the rules; the six ways to send
    the buy order of the card's rule; and the state with the references
    (index, any stock, cash), the approved rule with the highest Sharpe ratio
    of the 118 and the approved entry with the highest Sharpe ratio."""
    from analysis.prob_engine import strategy_returns as SR
    from analysis.prob_engine import strategy_search11 as T
    from analysis.prob_engine.data import REPO_ROOT

    out = REPO_ROOT / "output" / "strategy_search11"
    tabs = {k: pd.read_csv(out / f"{k}.csv") for k in ("verdict", "entries", "returns", "pbo")}
    verdict, entries, state = [], [], []
    for name in T.HOME:
        mk = MK_CODE[name]
        v = tabs["verdict"][tabs["verdict"].market == name]
        for _, r in v.iterrows():
            verdict.append({"mk": mk, "rule": r.rule, "test": int(r.test), "label": r.label, "plan": r.plan,
                            "alpha": _pct(r.alpha, 1), "t": _num(r.t, 2), "t_needed": _num(r.t_needed, 2),
                            "alpha_h1": _pct(r.alpha_h1, 1), "alpha_h2": _pct(r.alpha_h2, 1), "cagr": _pct(r.cagr, 1),
                            "vol": _pct(r.vol, 1), "sharpe": _num(r.sharpe, 2), "maxdd": _pct(r.maxdd, 1),
                            "cagr_h1": _pct(r.cagr_h1, 1), "cagr_h2": _pct(r.cagr_h2, 1), "hit": _pct(r.hit, 1),
                            "stop": _pct(r.stop, 1), "vs_card": _pct(r.vs_card, 1), "vs_card_t": _num(r.vs_card_t, 2),
                            "status": r.status, "basis": bool(r.basis)})
        e = tabs["entries"][tabs["entries"].market == name]
        for _, r in e.iterrows():
            entries.append({"mk": mk, "entry": r.entry, "label": r.label, "alpha": _pct(r.alpha, 2), "t": _num(r.t, 2),
                            "t_needed": _num(r.t_needed, 2), "alpha_h1": _pct(r.alpha_h1, 2), "alpha_h2": _pct(r.alpha_h2, 2),
                            "cagr": _pct(r.cagr, 1), "sharpe": _num(r.sharpe, 2), "maxdd": _pct(r.maxdd, 1),
                            "filled": _pct(r.filled, 0), "gain_filled": _pct(r.gain_filled, 2), "missed_trade": _pct(r.missed_trade, 2),
                            "status": r.status, "basis": bool(r.basis)})
        ret = tabs["returns"][tabs["returns"].market == name].set_index("rule")
        new = v[v.test == 21].sort_values("t", ascending=False)
        ok = v[v.basis.astype(bool)]
        eb = e[e.basis.astype(bool)]
        pb = tabs["pbo"][tabs["pbo"].market == name].iloc[0]
        ref = lambda k, f: _pct(float(ret.loc[k, f]), 1) if k in ret.index else None
        state.append({"mk": mk, "n_rules": len(T.RULES), "n_new": len(T.NEW_RULES), "n_approved": int((v.status == "aprovado").sum()),
                      "n_approved_new": int((new.status == "aprovado").sum()), "n_promising_new": int((new.status == "promissor").sum()),
                      "bar": _num(float(v.t_needed.max()), 2), "best_rule": new.rule.iloc[0], "best_label": new.label.iloc[0],
                      "best_t": _num(float(new.t.iloc[0]), 2), "basis_rule": ok.rule.iloc[0] if len(ok) else "",
                      "basis_test": int(ok.test.iloc[0]) if len(ok) else None, "index_label": SR.INDEX_LABEL[name],
                      **{f"{k}_{f}": ref(k, f) for k in ("indice", "universo", "caixa") for f in ("cagr", "maxdd")},
                      "entry_rule": eb.entry.iloc[0] if len(eb) else "", "entry_label": eb.label.iloc[0] if len(eb) else "",
                      "entry_k": float(T.ENTRY_K[eb.entry.iloc[0].rsplit("_", 1)[0]]) if len(eb) else None,
                      "entry_fallback": bool(eb.entry.iloc[0].endswith("_rep")) if len(eb) else None,
                      "pbo": _pct(float(pb.pbo), 1)})
    files = {"search11_verdict": (verdict, []), "search11_entries": (entries, []), "search11_state": (state, [])}
    if s8_state is not None:  # as fixed before the run: Sweden's card takes the approved rule with the highest Sharpe of the 118
        card, hist = _card11(tabs["verdict"], s8_state, s8_hist or [])
        files["search8_state"], files["search8_history"] = (card, []), (hist, [])
    return files


def search14_files() -> dict:
    """Test 24 (strategy_search14.py): the 126 rules for a few stocks of each
    market (tests 16 to 24), for the map of the rules and the tests tab, and
    the state with the references and the approved rule with the highest
    Sharpe ratio of the 126."""
    from analysis.prob_engine import strategy_returns as SR
    from analysis.prob_engine import strategy_search14 as T
    from analysis.prob_engine.data import REPO_ROOT

    out = REPO_ROOT / "output" / "strategy_search14"
    tabs = {k: pd.read_csv(out / f"{k}.csv") for k in ("verdict", "returns", "pbo")}
    verdict, state = [], []
    for name in T.HOME:
        mk = MK_CODE[name]
        v = tabs["verdict"][tabs["verdict"].market == name]
        for _, r in v.iterrows():
            verdict.append({"mk": mk, "rule": r.rule, "test": int(r.test), "label": r.label, "plan": r.plan,
                            "alpha": _pct(r.alpha, 1), "t": _num(r.t, 2), "t_needed": _num(r.t_needed, 2),
                            "alpha_h1": _pct(r.alpha_h1, 1), "alpha_h2": _pct(r.alpha_h2, 1), "cagr": _pct(r.cagr, 1),
                            "vol": _pct(r.vol, 1), "sharpe": _num(r.sharpe, 2), "maxdd": _pct(r.maxdd, 1),
                            "cagr_h1": _pct(r.cagr_h1, 1), "cagr_h2": _pct(r.cagr_h2, 1), "hit": _pct(r.hit, 1),
                            "stop": _pct(r.stop, 1), "vs_base": _pct(r.vs_base, 1), "vs_base_t": _num(r.vs_base_t, 2),
                            "status": r.status, "basis": bool(r.basis)})
        ret = tabs["returns"][tabs["returns"].market == name].set_index("rule")
        new = v[v.test == 24].sort_values("t", ascending=False)
        ok = v[v.basis.astype(bool)]
        pb = tabs["pbo"][tabs["pbo"].market == name].iloc[0]
        ref = lambda k, f: _pct(float(ret.loc[k, f]), 1) if k in ret.index else None
        base = v[v.rule == T.BASE]
        state.append({"mk": mk, "test": 24, "n_rules": int(len(v)), "n_new": len(T.NEW_RULES),
                      "n_approved": int((v.status == "aprovado").sum()),
                      "n_approved_new": int((new.status == "aprovado").sum()), "n_promising_new": int((new.status == "promissor").sum()),
                      "bar": _num(float(v.t_needed.max()), 2), "best_rule": new.rule.iloc[0], "best_label": new.label.iloc[0],
                      "best_t": _num(float(new.t.iloc[0]), 2), "basis_rule": ok.rule.iloc[0] if len(ok) else "",
                      "basis_test": int(ok.test.iloc[0]) if len(ok) else None, "index_label": SR.INDEX_LABEL[name],
                      "base_cagr": _pct(float(base.cagr.iloc[0]), 1) if len(base) else None,
                      "base_sharpe": _num(float(base.sharpe.iloc[0]), 2) if len(base) else None,
                      "base_status": base.status.iloc[0] if len(base) else None,
                      **{f"{k}_{f}": ref(k, f) for k in ("indice", "universo", "caixa") for f in ("cagr", "maxdd")},
                      "pbo": _pct(float(pb.pbo), 1)})
    return {"search14_verdict": (verdict, []), "search14_state": (state, [])}


def search13_files() -> dict:
    """Test 23 (strategy_search13.py): the 21 ways to send the buy order of
    the Swedish card's rule in each market, and per market the approved order
    with the highest Sharpe ratio, which the cards show (fixed before the run)."""
    from analysis.prob_engine import strategy_search13 as T
    from analysis.prob_engine.data import REPO_ROOT

    out = REPO_ROOT / "output" / "strategy_search13"
    e = pd.read_csv(out / "entries.csv")
    ret = pd.read_csv(out / "returns.csv")
    entries, state = [], []
    for name in T.HOME:
        mk = MK_CODE[name]
        v = e[e.market == name]
        for _, r in v.iterrows():
            entries.append({"mk": mk, "entry": r.entry, "label": r.label, "anchor": r.anchor,
                            "k": _num(r.k, 2) if pd.notna(r.k) else None, "days": int(r.days), "fallback": bool(r.fallback),
                            "alpha": _pct(r.alpha, 2), "t": _num(r.t, 2), "t_needed": _num(r.t_needed, 2),
                            "alpha_h1": _pct(r.alpha_h1, 2), "alpha_h2": _pct(r.alpha_h2, 2), "cagr": _pct(r.cagr, 1),
                            "sharpe": _num(r.sharpe, 3), "maxdd": _pct(r.maxdd, 1), "filled": _pct(r.filled, 1),
                            "gain_filled": _pct(r.gain_filled, 2), "gain_trade": _pct(r.gain_trade, 3),
                            "missed_trade": _pct(r.missed_trade, 2), "status": r.status, "basis": bool(r.basis)})
        b = v[v.basis.astype(bool)]
        rb = ret[(ret.market == name) & (ret.rule == "base")]
        state.append({"mk": mk, "test": 23, "n_entries": int(len(v)), "n_approved": int((v.status == "aprovado").sum()),
                      "n_promising": int((v.status == "promissor").sum()), "bar": _num(float(v.t_needed.max()), 2),
                      "base_cagr": _pct(float(rb.cagr.iloc[0]), 1) if len(rb) else None,
                      "base_sharpe": _num(float(rb.sharpe.iloc[0]), 3) if len(rb) else None,
                      "entry_rule": b.entry.iloc[0] if len(b) else "", "entry_label": b.label.iloc[0] if len(b) else "",
                      "entry_anchor": b.anchor.iloc[0] if len(b) else None,
                      "entry_k": _num(float(b.k.iloc[0]), 2) if len(b) and pd.notna(b.k.iloc[0]) else None,
                      "entry_days": int(b.days.iloc[0]) if len(b) else None,
                      "entry_fallback": bool(b.fallback.iloc[0]) if len(b) else None})
    return {"search13_entries": (entries, []), "search13_state": (state, [])}


def _card11(verdict: pd.DataFrame, s8_state: list, s8_hist: list) -> tuple[list, list]:
    """The card state with Sweden's card moved to test 21's approved rule with
    the highest Sharpe ratio of the 118 when it is one of test 21's rules,
    and its record per stock."""
    from analysis.prob_engine import strategy_search6 as S6
    from analysis.prob_engine import strategy_search10 as S10
    from analysis.prob_engine import strategy_search11 as T
    state, hist = [dict(x) for x in s8_state], list(s8_hist)
    for st in state:
        name = next(n for n, c in MK_CODE.items() if c == st["mk"])
        v = verdict[(verdict.market == name) & verdict.basis.astype(bool)]
        if name != "Suécia" or not len(v) or int(v.test.iloc[0]) != 21:
            continue
        rule = v.rule.iloc[0]
        cond = {"t21_confirma": "confirma", "t21_pausa": "pausa", "t21_calmas": "calmas", "t21_estagio": "estagio",
                "t21_topo": "topo"}.get(rule, "acao")
        st.update({"default_rule": rule, "basis_rule": rule, "test": 21, "default_sort": "rs" if rule == "t21_rs" else "combo",
                   "default_cond": "acao", "default_cond2": cond if cond != "acao" else "", "default_plan": T.plan_of(rule),
                   "default_mod": "inv", "default_n": T.N, "default_mm200": False, "default_stage": False, "default_ind": False})
        stocks = S6.load(name)[0]
        df = T.add_plans(S10.panel10(name), stocks)
        hist = [h for h in hist if h["mk"] != st["mk"]]
        hist += [{"mk": st["mk"], "rule": rule, "ticker": _short(h.ticker), "share": _pct(h.share, 1), "trades": int(h.n),
                  "mean": _pct(h["mean"], 2), "win": _pct(h.win, 0), "hit": _pct(h.hit, 0), "stop": _pct(h.stop, 0)}
                 for _, h in T.history(df, rule).iterrows()]
        del stocks
    return state, hist

def write_all(out_dir: str = ALL_OUT) -> dict:
    """The single dashboard's datasets: each market's (its report folder),
    merged by name with the market in every row, and tests 16 and 17's."""
    from analysis.prob_engine.data import REPO_ROOT

    src = {"B3": (REPO_ROOT / SEARCH3_OUT["B3"], B3_SETS), "SE": (REPO_ROOT / SEARCH3_OUT["Suécia"], SE_SETS)}
    names = sorted(set(B3_SETS) | set(SE_SETS))
    out = Path(REPO_ROOT / out_dir)
    out.mkdir(parents=True, exist_ok=True)
    sizes = {}
    for name in names:
        rows, meta, seen = [], [], set()
        for mk, (folder, sets) in src.items():
            f = folder / f"{name}.json"
            if name not in sets or not f.exists():
                continue
            d = json.loads(f.read_text())
            rows += [{"mk": mk, **r} for r in d["rows"]]
            for m in d["meta"]:
                if m.get("label") not in seen:
                    seen.add(m.get("label"))
                    meta.append(m)
        (out / f"{name}.json").write_text(json.dumps({"rows": rows, "meta": meta}, ensure_ascii=False, allow_nan=False))
        sizes[name] = len(rows)
    s7, nows = search7_files()
    files = {**search6_files(nows), **s7}
    from analysis.prob_engine.data import REPO_ROOT as _root
    if (_root / "output" / "strategy_search8" / "verdict.csv").exists():
        files.update(search8_files(s7["search7_state"][0]))
    if (_root / "output" / "strategy_search9" / "check.csv").exists():
        files.update(search9_files())
    if (_root / "output" / "strategy_search10" / "verdict.csv").exists():
        f10 = search10_files(files["picks"][0], (files.get("search8_state") or ([], []))[0],
                             (files.get("search8_history") or ([], []))[0])
        f10["picks"] = (f10["picks"][0], files["picks"][1])  # keep the code listing
        files.update(f10)
    if (_root / "output" / "strategy_search11" / "verdict.csv").exists():
        files.update(search11_files((files.get("search8_state") or ([], []))[0], (files.get("search8_history") or ([], []))[0]))
    if (_root / "output" / "strategy_search13" / "entries.csv").exists():
        files.update(search13_files())
    if (_root / "output" / "strategy_search14" / "verdict.csv").exists():
        files.update(search14_files())
    write_files(out, files, _common_meta())
    return sizes


def write_search3(tabs: dict | None = None) -> None:
    """Test 13 into both dashboards' folders; the Swedish one also gets the
    earlier tests it sums up, copied from the main report."""
    for home, out in SEARCH3_OUT.items():
        write_files(Path(out), search3_files(home, tabs), _common_meta())
    main_dir, se_dir = Path(SEARCH3_OUT["B3"]), Path(SEARCH3_OUT["Suécia"])
    for k in SE_EARLIER:
        if (main_dir / f"{k}.json").exists():
            shutil.copy(main_dir / f"{k}.json", se_dir / f"{k}.json")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="output/prob_engine_report")
    ap.add_argument("--walkforward", default=None, help="pickle from a previous walk-forward run")
    ap.add_argument("--signals", default=None, help="pickle of signal_history.collect()")
    ap.add_argument("--refresh-prices", action="store_true",
                    help="download all prices again (closed sessions only) before building")
    ap.add_argument("--only-search2", action="store_true",
                    help="write only test 12 (search2*.json), from the cached prices")
    ap.add_argument("--only-search3", action="store_true",
                    help="write only test 13 (search3*.json) for both dashboards, from the last run's tables")
    ap.add_argument("--only-search4", action="store_true",
                    help="write only the ruling test (14 on the B3, 15 in Sweden), the month's portfolios and the "
                         "tracking, for both dashboards")
    ap.add_argument("--only-search5", action="store_true",
                    help="the same for the Swedish dashboard only")
    ap.add_argument("--merge", action="store_true",
                    help="write the single dashboard's datasets (both markets, tests 16 and 17) from the two report folders")
    ap.add_argument("--market", default="b3", choices=("b3", "se"), help="b3 (default) or se (Sweden)")
    args = ap.parse_args()
    home = "B3" if args.market == "b3" else "Suécia"
    if args.merge:
        print(write_all())
        return
    if args.only_search4 or args.only_search5:
        for h, out in SEARCH3_OUT.items():
            if args.only_search4 or h == "Suécia":
                write_files(Path(out), {**search_files(h), **track_files(h)}, _common_meta())
        return
    if args.only_search2:
        write_files(Path(args.out), search2_files(), _common_meta())
        return
    if args.only_search3:
        write_search3()
        return
    if args.refresh_prices:
        from analysis.prob_engine.data import MARKET_TICKER, default_universe, refresh_prices
        from analysis.prob_engine.universe import CRYPTO_MARKET
        status = refresh_prices(default_universe() + [MARKET_TICKER, CRYPTO_MARKET])
        dates = pd.Series({t: v for t, v in status.items() if v[:2] == "20"})
        newest = dates.max() if len(dates) else None
        print(f"precos atualizados: {len(dates)} de {len(status)}; sessao mais recente {newest}")
        for t, v in sorted(status.items()):
            if v[:2] != "20" or (not t.endswith("-USD") and v < newest):
                print(f"  {t}: {v}")
        from analysis.prob_engine.sweden import SE_CACHE, SE_INDEX, SE_TICKERS
        se_status = refresh_prices(list(SE_TICKERS) + [SE_INDEX], SE_CACHE)
        se_dates = pd.Series({t: v for t, v in se_status.items() if v[:2] == "20"})
        print(f"precos da Suecia atualizados: {len(se_dates)} de {len(se_status)}; "
              f"sessao mais recente {se_dates.max() if len(se_dates) else None}")
        from analysis.prob_engine import markets, rates
        for name, tick, idx, cache in (("EUA", markets.US_TICKERS, [markets.US_INDEX], markets.US_CACHE),
                                       ("Europa", markets.EU_TICKERS, list(markets.EU_INDEXES), markets.EU_CACHE)):
            st = refresh_prices(list(tick) + idx, cache)
            ok = [v for v in st.values() if v[:2] == "20"]
            print(f"precos de {name} atualizados: {len(ok)} de {len(st)}; sessao mais recente {max(ok) if ok else None}")
        for r in rates.SOURCES:
            try:
                print(f"juro {r}: ultimo dado {rates.load_rate(r, refresh=True).index.max().date()}")
            except RuntimeError as exc:  # a source down: keep its cache, go on
                print(f"juro {r}: falhou ({exc}); cache mantido")
    out = args.out if home == "B3" or args.out != "output/prob_engine_report" else SEARCH3_OUT[home]
    build(Path(out), Path(args.walkforward) if args.walkforward else None,
          Path(args.signals) if args.signals else None, home)


if __name__ == "__main__":
    main()
