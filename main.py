#!/usr/bin/env python3
"""Undervisited Radar v1: hand-shaped score."""
import json, math, os, sys
from pathlib import Path

def feats(g):
    dv = [float(x) for x in g.get("daily_visits") or [0]]
    n = len(dv)
    h = n // 2
    first = sum(dv[:h]); last = sum(dv[h:])
    last3 = sum(dv[-3:]) / 3.0
    mean = sum(dv) / n
    med = sorted(dv)[n // 2]
    growth = math.log((last + 5) / (first + 5))
    fav = g.get("favorites", 0) / max(1, g.get("visits", 0))
    spike = math.log(max(dv) / max(1.0, med) + 1.0)
    req = (100000 - g.get("visits", 0)) / 30.0
    return {
        "log_last3": math.log(last3 + 5),
        "growth": max(-1.5, min(2.0, growth)),
        "fav": fav,
        "sess": g.get("avg_session_min", 0),
        "log_days": math.log(g.get("days_since_release", 0) + 1),
        "spike": spike,
        "req_ratio": last3 / max(1.0, req),
    }

def score(f):
    return (1.0 * f["log_last3"] + 0.6 * f["growth"] + 8.0 * f["fav"]
            + 0.05 * f["sess"] - 0.15 * f["spike"] + 0.3 * f["req_ratio"])

def drift_est(games):
    ds = []
    for g in games:
        if g.get("visits", 0) >= 25000:
            dv = [float(x) for x in g.get("daily_visits") or [0]]
            h = len(dv) // 2
            ds.append(math.log((sum(dv[h:]) + 5) / (sum(dv[:h]) + 5)))
    return sum(ds) / len(ds) if ds else 0.0

def rank_snapshot(snap):
    games = snap.get("games", [])
    d = drift_est(games)
    if d < 0.0:
        return []
    if d < 0.08: k = 3
    elif d < 0.15: k = 5
    elif d < 0.25: k = 7
    else: k = 10
    elig = [g for g in games if g.get("visits", 0) < 25000]
    elig.sort(key=lambda g: (-score(feats(g)), str(g.get("id"))))
    return [str(g["id"]) for g in elig[:k]]

def main():
    inp = Path(os.environ.get("MAKEFUN_INPUT_DIR", "/input"))
    out = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
    out.mkdir(parents=True, exist_ok=True)
    files = sorted(inp.glob("*.in")) if inp.is_dir() else []
    if not files:
        # stdin fallback: single snapshot
        try:
            snap = json.loads(sys.stdin.read() or "{}")
        except Exception:
            snap = {}
        if snap.get("games"):
            (out / "out.out").write_text(json.dumps({"ranked": rank_snapshot(snap)}))
        return
    for p in files:
        try:
            snap = json.loads(p.read_text())
        except Exception:
            snap = {}
        ranked = rank_snapshot(snap) if snap.get("games") else []
        (out / (p.stem + ".out")).write_text(json.dumps({"ranked": ranked}))

if __name__ == "__main__":
    main()
