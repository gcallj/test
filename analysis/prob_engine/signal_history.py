"""Collect every historical signal snapshot committed to git (any branch).

The daily pipeline overwrote summary_latest.xlsx / apply_last_5d__H5.csv in
place, so git history is the only record of what the system recommended on
each date. Returns one row per (Date, ticker) using the most recently
committed version of that date's signal.
"""

from __future__ import annotations

import io
import subprocess
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
FILES = ("summary_latest.xlsx", "summary_latest_v2.xlsx", "apply_last_5d__H5.csv")
KEEP = ["Date", "ticker", "signal", "signal_ga", "estagio", "close", "entrada", "stop", "alvo",
        "win_rate", "wr_alvo", "n_trades", "confidence", "rank", "universe", "regime"]


def _git(*args: str) -> bytes:
    return subprocess.run(["git", "-C", str(REPO_ROOT), *args], check=True, capture_output=True).stdout


def _read_blob(sha: str, path: str) -> pd.DataFrame | None:
    try:
        blob = _git("show", f"{sha}:{path}")
    except subprocess.CalledProcessError:
        return None
    try:
        if path.endswith(".csv"):
            df = pd.read_csv(io.BytesIO(blob))
        else:
            df = pd.read_excel(io.BytesIO(blob), sheet_name="Apply")
    except Exception:
        return None
    if not {"Date", "ticker", "signal"}.issubset(df.columns):
        return None
    cols = [c for c in KEEP if c in df.columns]
    return df[cols].copy()


def collect() -> pd.DataFrame:
    log = _git("log", "--all", "--format=%H %cI", "--", *FILES).decode().split("\n")
    frames = []
    seen_blobs = set()
    for line in log:
        if not line.strip():
            continue
        sha, when = line.split()
        for path in FILES:
            try:
                blob_id = _git("rev-parse", f"{sha}:{path}").decode().strip()
            except subprocess.CalledProcessError:
                continue
            if blob_id in seen_blobs:
                continue
            seen_blobs.add(blob_id)
            df = _read_blob(sha, path)
            if df is None or df.empty:
                continue
            df["commit_time"] = pd.Timestamp(when)
            df["source"] = path
            frames.append(df)
    allv = pd.concat(frames, ignore_index=True)
    allv["Date"] = pd.to_datetime(allv["Date"]).dt.normalize()
    allv["signal"] = allv["signal"].astype(str).str.lower().str.strip()
    allv = allv.sort_values("commit_time").drop_duplicates(["Date", "ticker"], keep="last")
    return allv.reset_index(drop=True)
