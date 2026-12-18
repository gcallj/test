"""Out-of-sample audit of the GA pipeline's historical signals.

For every committed signal (Mar-Apr/2026) measure what the price actually did
afterwards, using data the system could not have seen. Levels (entrada, stop,
alvo) are converted to percentages of that day's close so dividend-adjusted
prices can be used safely.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from analysis.prob_engine.features import first_hit_outcome

COST = 0.0055  # README: ~0.55% round-trip (corretagem + B3 + slippage), before IR
FILL_DAYS = 5  # a limit order at `entrada` is kept for 5 sessions
HOLD_MAX = 60


def _row_outcome(a, d: pd.Timestamp, sig: pd.Series, ibov) -> dict | None:
    idx = a.px.index
    i = int(idx.searchsorted(d, side="right") - 1)
    if i < 0 or (d - idx[i]).days > 5:
        return None
    c0 = float(a.px["Close"].iloc[i])
    out = {"bars_after": int(a.n - 1 - i)}
    for z in (5, 20, 60):
        out[f"ret{z}"] = float(np.expm1(a.ret[i, z - 1])) if i + z < a.n else np.nan
        if ibov is not None and i + z < a.n:
            dj = idx[i + z]
            b0 = ibov.asof(idx[i])
            b1 = ibov.asof(dj)
            out[f"exc{z}"] = out[f"ret{z}"] - (b1 / b0 - 1.0)
        else:
            out[f"exc{z}"] = np.nan

    close_sig = float(sig.get("close", np.nan))
    e, s, t = (float(sig.get(k, np.nan)) for k in ("entrada", "stop", "alvo"))
    if not (np.isfinite(close_sig) and close_sig > 0 and np.isfinite(e) and np.isfinite(s) and np.isfinite(t)):
        return out
    if not (s < e < t):
        return out
    e_px = c0 * e / close_sig
    lo = a.px["Low"].to_numpy()
    fill = None
    for k in range(1, FILL_DAYS + 1):
        if i + k < a.n and lo[i + k] <= e_px:
            fill = i + k
            break
    out["filled"] = fill is not None
    if fill is None or fill + 1 >= a.n:
        return out
    j = fill
    out["claimed_wr"] = float(sig.get("win_rate", np.nan)) / 100.0
    out["alvo_pct"] = t / e - 1
    out["stop_pct"] = 1 - s / e
    # Conservative: if the fill bar also traded through the stop, assume the
    # stop happened after the fill on that same bar.
    if lo[j] <= c0 * s / close_sig:
        out["trade_code"] = -1
        out["trade_ret"] = float(s / e - 1.0) - COST
        out["trade_complete"] = True
        return out
    # Otherwise the path starts the bar after the fill.
    tgt = np.log(t / e)
    stp = -np.log(s / e)
    hz = min(HOLD_MAX, a.n - 1 - j)
    if hz < 1:
        return out
    # Paths relative to the entry price, not the fill bar's close.
    adj = np.log(a.px["Close"].iloc[j] / e_px)
    up = a.up[j : j + 1, :hz] + adj
    dn = a.down[j : j + 1, :hz] + adj
    rt = a.ret[j : j + 1, :hz] + adj
    res, code = first_hit_outcome(up, dn, rt, np.array([tgt]), np.array([stp]), hz)
    out["trade_code"] = int(code[0])  # 1 alvo, -1 stop, 0 still open / time exit
    out["trade_ret"] = float(np.expm1(res[0])) - COST
    out["trade_complete"] = bool(code[0] != 0 or hz == HOLD_MAX)
    return out


def audit(signals: pd.DataFrame, assets: dict, ibov_close: pd.Series | None) -> pd.DataFrame:
    rows = []
    for _, sig in signals.iterrows():
        a = assets.get(sig["ticker"])
        if a is None:
            continue
        o = _row_outcome(a, pd.Timestamp(sig["Date"]), sig, ibov_close)
        if o is None:
            continue
        o.update({"Date": sig["Date"], "ticker": sig["ticker"], "signal": sig["signal"],
                  "universe": sig.get("universe"), "estagio": sig.get("estagio"),
                  "confidence": sig.get("confidence")})
        rows.append(o)
    return pd.DataFrame(rows)


def dedupe_trades(df: pd.DataFrame, gap_days: int = 20) -> pd.DataFrame:
    """Keep the first BUY of each ticker per `gap_days` window (repeated daily
    BUYs of the same name are one decision, not many)."""
    keep = []
    for t, g in df.sort_values("Date").groupby("ticker"):
        last = None
        for idx, r in g.iterrows():
            if last is None or (r["Date"] - last).days >= gap_days:
                keep.append(idx)
                last = r["Date"]
    return df.loc[keep]


def summarize(aud: pd.DataFrame) -> dict:
    out = {}
    for sig, g in aud.groupby("signal"):
        out[sig] = {
            "n": int(len(g)),
            "n_tickers": int(g.ticker.nunique()),
            **{f"mean_ret{z}": float(g[f"ret{z}"].mean()) for z in (5, 20, 60)},
            **{f"mean_exc{z}": float(g[f"exc{z}"].mean()) for z in (5, 20, 60)},
            **{f"pct_up{z}": float((g[f"ret{z}"] > 0).mean()) for z in (5, 20, 60)},
        }
    buys = aud[(aud.signal == "buy")]
    if "filled" in buys:
        filled = buys[buys["filled"] == True]  # noqa: E712
        done = filled[filled.get("trade_complete", False) == True]  # noqa: E712
        uniq = dedupe_trades(done) if len(done) else done
        out["buy_trades"] = {
            "n_signals": int(len(buys)),
            "fill_rate": float(buys["filled"].mean()) if len(buys) else np.nan,
            "n_complete": int(len(done)),
            "hit_alvo": float((done.trade_code == 1).mean()) if len(done) else np.nan,
            "hit_stop": float((done.trade_code == -1).mean()) if len(done) else np.nan,
            "time_exit": float((done.trade_code == 0).mean()) if len(done) else np.nan,
            "mean_trade_ret": float(done.trade_ret.mean()) if len(done) else np.nan,
            "claimed_wr": float(done.claimed_wr.mean()) if len(done) else np.nan,
            "realized_wr": float((done.trade_ret > 0).mean()) if len(done) else np.nan,
            "uniq_n": int(len(uniq)),
            "uniq_hit_alvo": float((uniq.trade_code == 1).mean()) if len(uniq) else np.nan,
            "uniq_realized_wr": float((uniq.trade_ret > 0).mean()) if len(uniq) else np.nan,
            "uniq_mean_ret": float(uniq.trade_ret.mean()) if len(uniq) else np.nan,
            "uniq_claimed_wr": float(uniq.claimed_wr.mean()) if len(uniq) else np.nan,
        }
    return out
