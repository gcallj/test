"""Twelfth pre-registered batch (test 22): the B3's card rule with fewer
stocks, for a user who buys a few.

Written and committed before the first run, like strategy_search.py to
strategy_search11.py (tests 10 to 21). Every rule is reported, pass or fail.

Why. The user buys "a few stocks among the best ranked, never a whole
portfolio", and asked to keep looking for strategies useful in both
markets. On the B3 no rule for a few stocks passed in tests 16 to 21 (bar
about 2.6); the B3's card is test 19's allocation, mom10_gem: every 20
sessions, the 10 stocks of the list with the highest 12-month return when
the Ibovespa rose more than the S&P 500 in reais and than the CDI over 12
months, else IVVB11 when it did, else the CDI (+25.1% a year in 2006-2026,
Sharpe 0.65, t 3.22 against a bar of 2.53). Ten stocks is more than the user
buys.

What is known already (test 19, these years, these stocks). mom10 alone
passed (+19.5% a year, worst fall -47.6%); the switch cut the worst fall to
-28.3%. Most of the stock part's gain came from stocks that are listed
today (survivors): the plain average of the list made 18.4% a year with the
same switch rule's months. Momentum has been the B3's working signal since
test 8 (12-1) and test 14 (12-0, the strongest there).

Rules, 5, each test 19's mom10_gem with one change in its stock part (the
switch, the dates, the costs of 0.275% per real bought or sold, the assets
and the stock list as in test 19):
  mom5_gem        the 5 highest 12-month returns, a fifth of the money each
  mom3_gem        the 3 highest, a third each
  mom5_gem_inv    the 5 highest, weights in inverse proportion to each
                  stock's volatility over the last 63 sessions
  mom5_gem_121    the 5 highest 12-1 returns (from 252 to 21 sessions back,
                  the month before the signal left out)
  mom5_gem_caixa  the 5 highest among the stocks whose 12-month return beat
                  the CDI's; empty slots in the CDI

Measure and pass mark: test 19's. Jensen's alpha of (rule - CDI) on
(Ibovespa - CDI), annualized, the median of the 20 grids, with its t; one
family of 20 (test 19's 15 and these 5): Romano and Wolf's stepdown at 5%
(one side; test 19's stationary bootstrap, mean block 6, 20,000 draws,
seed 20261219) and alpha above zero in 2006-2015 and in 2016-2026. The 15
earlier rules must give test 19's t (checked in the run).

Reported, never a pass mark: each rule's annual return, volatility, Sharpe
ratio over the CDI, worst fall and halves; the share of time in the CDI;
the turnover; the probability of backtest overfitting of the 20.

The dashboard, fixed now (with the approval of this list, before the run):
the B3's card shows the approved rule with the highest Sharpe ratio of the
20 (as after test 19). When it buys stocks, the order of each is test 21's
approved entry on the B3 (a limit 1 daily sigma under the signal close,
bought at the close when unfilled).

Seen before. The stock list, the years and the switch are test 19's; fewer
stocks were chosen knowing that the 10 passed. A pass is in sample, among
companies listed today, and fewer stocks means more noise and more
dependence on the survivors.

Data: test 19's (output/prob_engine_assets cache). The code was run end to
end on test 19's made-up assets before this file was committed (plumbing
only).
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from analysis.prob_engine import strategy_search4 as S4
from analysis.prob_engine import strategy_search9 as S9

NEW_RULES = ("mom5_gem", "mom3_gem", "mom5_gem_inv", "mom5_gem_121", "mom5_gem_caixa")
RULES = S9.RULES + NEW_RULES
NEW_LABEL = {
    "mom5_gem": "5 ações de maior momento, ou EUA, ou CDI: o melhor em 12 meses",
    "mom3_gem": "3 ações de maior momento, ou EUA, ou CDI: o melhor em 12 meses",
    "mom5_gem_inv": "5 ações de maior momento pelo inverso do risco, ou EUA, ou CDI",
    "mom5_gem_121": "5 ações de maior momento sem o último mês, ou EUA, ou CDI",
    "mom5_gem_caixa": "5 ações de maior momento que renderam mais que o CDI, ou EUA, ou CDI",
}
VOL5 = 63
_signals, _weights = S9.signals, S9.weights


def signals(cal, idx, cdi, stocks, j: int) -> dict:
    """Test 19's signals plus the stock lists of the new rules."""
    sg = _signals(cal, idx, cdi, stocks, j)
    s = stocks.iloc[: j + 1]
    m12 = (s.iloc[-1] / s.iloc[-1 - S9.LOOK] - 1.0)
    m12 = m12[np.isfinite(m12)]
    order = list(m12.sort_values(ascending=False, kind="mergesort").index)  # ties: the list's order, as test 19
    m121 = (s.iloc[-1 - 21] / s.iloc[-1 - S9.LOOK] - 1.0)
    m121 = m121[np.isfinite(m121)]
    sg["top121"] = list(m121.sort_values(ascending=False, kind="mergesort").index[:5])
    sg["top_caixa"] = [t for t in order if m12[t] > sg["cmom"]][:5]
    r = s[order[:5]].iloc[-VOL5 - 1:].pct_change().dropna(how="all")
    sg["vol5"] = {t: float(r[t].std(ddof=1)) for t in order[:5]}
    return sg


def stock_part(rule: str, sg: dict) -> dict[str, float]:
    """The stock part's weights of a new rule (the rest in the CDI)."""
    if rule == "mom3_gem":
        return {f"s:{t}": 1.0 / 3 for t in sg["top"][:3]}
    if rule == "mom5_gem_121":
        return {f"s:{t}": 0.2 for t in sg["top121"]}
    if rule == "mom5_gem_caixa":
        return {f"s:{t}": 0.2 for t in sg["top_caixa"]}
    top = sg["top"][:5]
    if rule == "mom5_gem_inv":
        inv = {t: 1.0 / sg["vol5"][t] for t in top if sg["vol5"].get(t, 0) > 0}
        tot = sum(inv.values())
        return {f"s:{t}": x / tot * len(inv) / 5 for t, x in inv.items()} if tot > 0 else {}
    return {f"s:{t}": 0.2 for t in top}


def weights(rule: str, sg: dict) -> dict[str, float]:
    """Test 19's weights, and the new rules: mom10_gem's switch with their
    stock part."""
    if rule not in NEW_RULES:
        return _weights(rule, sg)
    mom, cm = sg["mom"], sg["cmom"]
    if not (mom["brasil"] >= mom["eua"] and mom["brasil"] > cm):
        return {"eua": 1.0} if mom["eua"] > mom["brasil"] and mom["eua"] > cm else {"cdi": 1.0}
    w = stock_part(rule, sg)
    rest = 1.0 - sum(w.values())
    if rest > 1e-12:
        w["cdi"] = rest
    return w


def install():
    """Put the new rules into test 19's code (the same evaluate, verdict and
    today)."""
    S9.RULES = RULES
    S9.LABEL.update(NEW_LABEL)
    S9.signals = signals
    S9.weights = weights


def run(out: Path, fake: bool = False, draws: int = S4.BOOT, t19: Path | None = None) -> dict:
    install()
    cal, idx, cdi, stocks = S9.load_assets(fake)
    print(f"B3: {len(cal)} pregões, {stocks.shape[1]} ações", flush=True)
    grid, boot, grids, mix = S9.evaluate(cal, idx, cdi, stocks)
    inf = S4.inference(boot, draws=draws, seed=S9.SEED)
    if t19 is not None and t19.exists():  # the 15 earlier rules must give test 19's t
        old = pd.read_csv(t19).set_index("rule").t
        mine = pd.Series(inf["T"][:len(S9.RULES) - len(NEW_RULES)], index=list(RULES[:-len(NEW_RULES)]))
        if not np.allclose(mine.loc[[k for k in mine.index if k in old.index]], old.loc[[k for k in mine.index if k in old.index]], rtol=0, atol=1e-9):
            raise AssertionError("the earlier rules' t differ from test 19's")
    ret = S9.summary(grids, cal)
    tabs = {"verdict": S9.verdict(grid, inf, ret, mix), "returns": ret,
            "pbo": pd.DataFrame([{**S4.pbo(boot), "periods": inf["periods"]}]), "today": S9.today(cal, idx, cdi, stocks)}
    out.mkdir(parents=True, exist_ok=True)
    for k, v in tabs.items():
        v.to_csv(out / f"{k}.csv", index=False)
    return tabs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="output/strategy_search12")
    ap.add_argument("--fake", action="store_true", help="made-up assets (dry run of the code only)")
    ap.add_argument("--draws", type=int, default=S4.BOOT)
    args = ap.parse_args()
    t19 = None if args.fake else Path("output/strategy_search9/verdict.csv")
    tabs = run(Path(args.out), args.fake, args.draws, t19=t19)
    pd.set_option("display.width", 250)
    v = tabs["verdict"].sort_values("t", ascending=False)
    cols = [c for c in ("rule", "alpha", "t", "t_needed", "alpha_h1", "alpha_h2", "cagr", "vol", "sharpe", "maxdd", "cdi_share", "status", "basis") if c in v.columns]
    print(v[cols].round(3).to_string(index=False))
    print(tabs["pbo"].to_string())
    print(json.dumps({"out": args.out}))


if __name__ == "__main__":
    main()
