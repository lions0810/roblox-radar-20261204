#!/usr/bin/env python3
"""Undervisited Radar v3.

Ensemble fitted on the 12 practice snapshots:
  score = 3*z(ridge_breakout) + 1*z(ridge_loggain) + 1*z(v2 hand score)
where z() standardizes each component within the snapshot. Both ridge
models are linear over 24 features (17 base features + 7 interactions),
standardized with the training means/stds stored in weights.json
(fitted on every eligible game of the 12 practice snapshots; the
breakout model uses ridge lambda=3 on the breakout label, the loggain
model lambda=1 on log10 of the 30-day visit gain). The v2 component is
the earlier hand-shaped score (log last-3-day level, half-over-half
growth, favorites share, spike demotion, launch bonus).

Validation: leave-one-snapshot-out refits of this exact pipeline score
7.79/13 on the practice set (vs 6.88 for v2 alone); full fit 8.15/13.

Week kind: mean log-growth of established games (visits >= 25000),
second half vs first half. Negative drift snapshots in practice are
exactly the no-breakout ones, so drift < 0 -> empty list. Otherwise
the list length follows drift: <0.08 -> 3, <0.15 -> 2, else 10 (the
mid-drift weeks reward a short, high-precision list: the ensemble's
top-2 are its most reliable picks there).
"""
import json, math, os, sys
from pathlib import Path

def _median(xs):
    s = sorted(xs)
    n = len(s)
    return s[n // 2] if n % 2 else 0.5 * (s[n // 2 - 1] + s[n // 2])

def _growth(dv):
    h = len(dv) // 2
    if h == 0:
        return 0.0
    return math.log((sum(dv[h:]) + 5) / (sum(dv[:h]) + 5))

def _slope(a):
    if len(a) < 3:
        return 0.0
    ys = [math.log(x + 20) for x in a]
    xs = list(range(len(a)))
    mx = sum(xs) / len(xs)
    my = sum(ys) / len(ys)
    den = sum((x - mx) ** 2 for x in xs) or 1.0
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den

def features(g):
    dv = [float(x) for x in (g.get("daily_visits") or [0])]
    n = len(dv)
    visits = g.get("visits", 0)
    last3 = sum(dv[-3:]) / 3.0
    growth = max(-1.5, min(2.5, _growth(dv)))
    fav = g.get("favorites", 0) / max(1, visits)
    prev = dv[:-3] if n > 3 else dv
    spike = math.log(max(dv[-3:]) / max(10.0, _median(prev)))
    first_nz = next((i for i, x in enumerate(dv) if x > 0), n)
    launch = 1.0 if first_nz >= n - 5 else 0.0
    sess = g.get("avg_session_min", 0)
    days = g.get("days_since_release", 999)
    act = dv[first_nz:] if first_nz < n else dv
    s3 = sorted(dv[-3:])
    trim = (s3[0] + s3[1]) / 2.0
    req = (100000 - visits) / 30.0
    f = {
        'log_last3': math.log(last3 + 5),
        'growth': growth,
        'fav': fav,
        'spike': spike,
        'launch': launch,
        'slope_act': _slope(act),
        'slope7': _slope(dv[-7:]),
        'slope_all': _slope(dv),
        'log_trim': math.log(trim + 5),
        'log_med5': math.log(_median(dv[-5:]) + 5),
        'sess': sess,
        'log_visits': math.log(visits + 10),
        'log_ratio': math.log(req / max(1.0, last3)),
        'spike2': math.log((max(dv[-2:]) + 10) / (_median(prev) + 10)),
        'fav_sess': fav * sess,
        'accel': max(-1.5, min(3.0, math.log((sum(dv[-3:]) + 5) / (sum(dv[-6:-3]) + 5)))) if n >= 6 else 0.0,
        'young': 1.0 if days <= 45 else 0.0,
        'days': days,
    }
    return f

FEATS = ['log_last3', 'growth', 'fav', 'spike', 'launch', 'slope_act',
         'slope7', 'slope_all', 'log_trim', 'log_med5', 'sess',
         'log_visits', 'log_ratio', 'spike2', 'fav_sess', 'accel', 'young']

def vec(f):
    v = [f[k] for k in FEATS]
    v += [
        f['log_last3'] * min(1.0, max(0.0, f['spike']) / 3.0),
        f['launch'] * f['fav'] * 10.0,
        f['launch'] * f['sess'] / 10.0,
        f['growth'] * f['log_last3'] / 5.0,
        f['fav'] * f['sess'] / 5.0,
        (f['days'] if f['days'] < 200 else 200) / 100.0,
        f['slope7'] * f['log_last3'],
    ]
    return v

def v2_score(f):
    return (0.8 * f['log_last3'] + 0.5 * f['growth'] + 10.0 * f['fav']
            - 0.5 * f['spike'] + 0.8 * f['launch'])

def _load_weights():
    try:
        p = Path(__file__).resolve().parent / "weights.json"
        return json.loads(p.read_text())
    except Exception:
        return None

W = _load_weights()

def _z(vals):
    n = len(vals)
    if n == 0:
        return []
    m = sum(vals) / n
    var = sum((x - m) ** 2 for x in vals) / n
    sd = math.sqrt(var) + 1e-9
    return [(x - m) / sd for x in vals]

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
    fs = [features(g) for g in elig]
    v2s = [v2_score(f) for f in fs]
    if W is not None:
        mu, sd = W["mu"], W["sd"]
        def ridge(wkey, ymkey):
            w, ym = W[wkey], W[ymkey]
            out = []
            for f in fs:
                v = vec(f)
                out.append(ym + sum(wi * (vi - mi) / si for wi, vi, mi, si in zip(w, v, mu, sd)))
            return out
        zb = _z(ridge("w_breakout", "ym_breakout"))
        zg = _z(ridge("w_loggain", "ym_loggain"))
        zv = _z(v2s)
        scores = [3.0 * a + 1.0 * b + 1.0 * c for a, b, c in zip(zb, zg, zv)]
    else:
        scores = v2s
    order = sorted(range(len(elig)), key=lambda i: (-scores[i], str(elig[i].get("id"))))
    if d is None or d >= 0.15:
        k = 10
    elif d < 0.08:
        k = 3
    else:
        k = 2
    return [str(elig[i]["id"]) for i in order[:k]]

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
