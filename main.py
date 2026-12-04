#!/usr/bin/env python3
"""Undervisited Radar v2.

Model fitted on the 12 practice snapshots (checker-score grid search,
coarse weights, leave-one-snapshot-out sanity checked):
  score = 0.8*log(last3_mean + 5)
        + 0.5*log-growth (second half vs first half of daily_visits, capped)
        + 10.0*favorites/visits
        - 0.5*log(recent spike: max(last3) / median(previous days))
        + 0.8 if the game launched inside the window (first nonzero day
          in the last 5 days)
Single-day spikes fade in the practice data, so the spike term demotes
them; genuine new launches keep a bonus via the launch flag, which the
spike term alone would otherwise bury.

Week kind: mean log-growth of established games (visits >= 25000),
second half vs first half. Negative drift snapshots in practice are
exactly the no-breakout ones, so drift < 0 -> empty list. Otherwise the
list length grows with drift: <0.08 -> 3, <0.15 -> 5, else 10.
"""
import json, math, os, sys
from pathlib import Path

W_LOG_LAST3 = 0.8
W_GROWTH = 0.5
W_FAV = 10.0
W_SPIKE = -0.5
W_LAUNCH = 0.8

def _median(xs):
    s = sorted(xs)
    n = len(s)
    return s[n // 2] if n % 2 else 0.5 * (s[n // 2 - 1] + s[n // 2])

def _growth(dv):
    h = len(dv) // 2
    if h == 0:
        return 0.0
    return math.log((sum(dv[h:]) + 5) / (sum(dv[:h]) + 5))

def score_game(g):
    dv = [float(x) for x in (g.get("daily_visits") or [0])]
    last3 = sum(dv[-3:]) / 3.0
    growth = max(-1.5, min(2.5, _growth(dv)))
    fav = g.get("favorites", 0) / max(1, g.get("visits", 0))
    prev = dv[:-3] if len(dv) > 3 else dv
    spike = math.log(max(dv[-3:]) / max(10.0, _median(prev))) if dv else 0.0
    first_nz = next((i for i, x in enumerate(dv) if x > 0), len(dv))
    launch = 1.0 if first_nz >= len(dv) - 5 else 0.0
    return (W_LOG_LAST3 * math.log(last3 + 5) + W_GROWTH * growth
            + W_FAV * fav + W_SPIKE * spike + W_LAUNCH * launch)

def drift_est(games):
    ds = []
    for g in games:
        if g.get("visits", 0) >= 25000:
            dv = [float(x) for x in (g.get("daily_visits") or [0])]
            if len(dv) >= 2:
                ds.append(_growth(dv))
    return sum(ds) / len(ds) if ds else None

def rank_snapshot(snap):
    games = snap.get("games", [])
    elig = [g for g in games if g.get("visits", 0) < 25000]
    if not elig:
        return []
    d = drift_est(games)
    if d is not None and d < 0.0:
        return []
    if d is None or d >= 0.15:
        k = 10
    elif d < 0.08:
        k = 3
    else:
        k = 5
    elig.sort(key=lambda g: (-score_game(g), str(g.get("id"))))
    return [str(g["id"]) for g in elig[:k]]

def main():
    inp = Path(os.environ.get("MAKEFUN_INPUT_DIR", "/input"))
    out = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
    out.mkdir(parents=True, exist_ok=True)
    files = sorted(inp.glob("*.in")) if inp.is_dir() else []
    if not files:
        try:
            snap = json.loads(sys.stdin.read() or "{}")
        except Exception:
            snap = {}
        if isinstance(snap, dict) and snap.get("games"):
            (out / "out.out").write_text(json.dumps({"ranked": rank_snapshot(snap)}))
        return
    for p in files:
        try:
            snap = json.loads(p.read_text())
        except Exception:
            snap = {}
        ranked = rank_snapshot(snap) if isinstance(snap, dict) and snap.get("games") else []
        (out / (p.stem + ".out")).write_text(json.dumps({"ranked": ranked}))

if __name__ == "__main__":
    main()
