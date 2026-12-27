#!/usr/bin/env python3
"""Batch 23 part B: caveman rules (same trade function as part A) on QQQ / SPY 5-minute bars from the MT5 demo,
2025-2026 (server time = New York + 7h). See PREREGISTRATION_batch23.md part B. Usage: [--nocost]"""
import sys, os, json, math
import numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NOCOST = "--nocost" in sys.argv

def trades(df, cost, stop_mode, tpr):
    out = []
    for day, g in df.groupby("nyday", sort=False):
        mins = g.nymin.values; o, h, l, c = g.o.values, g.h.values, g.l.values, g.c.values
        rng = (mins >= 570) & (mins < 585)
        if rng.sum() < 3: continue
        hi, lo = h[rng].max(), l[rng].min()
        if hi <= lo: continue
        idx = np.flatnonzero((mins >= 585) & (mins <= 690))
        b = next((i for i in idx if c[i] > hi or c[i] < lo), None)
        if b is None: continue
        d = 1 if c[b] > hi else -1
        edge = hi if d == 1 else lo
        sl = (lo if d == 1 else hi) if stop_mode == "far" else (hi + lo) / 2
        m = None
        for j in range(b + 1, len(c)):
            if mins[j] >= 720: break
            if (d == 1 and l[j] <= edge) or (d == -1 and h[j] >= edge):
                m = j; break
        if m is None: continue
        e = min(o[m], edge) if d == 1 else max(o[m], edge)
        risk = (e - sl) * d
        if risk <= 0: continue
        tp = e + d * tpr * risk; x = None
        for j in range(m, len(c)):
            if (d == 1 and l[j] <= sl) or (d == -1 and h[j] >= sl):
                x = sl if j == m else (min(o[j], sl) if d == 1 else max(o[j], sl)); break
            if j > m and ((d == 1 and h[j] >= tp) or (d == -1 and l[j] <= tp)):
                x = max(o[j], tp) if d == 1 else min(o[j], tp); break
            if mins[j] >= 960: x = c[j]; break
        if x is None: x = c[-1]
        out.append((day, (d * (x - e) - cost) / risk))
    return out


rows = []
for sym in ("QQQ", "SPY"):
    df = pd.read_csv(os.path.join(ROOT, f"research/data/mt5_idx/{sym}_5m_server.csv"))
    ny = pd.to_datetime(df.time, format="%Y.%m.%d %H:%M") - pd.Timedelta(hours=7)
    d = pd.DataFrame({"o": df.open, "h": df.high, "l": df.low, "c": df.close,
                      "nyday": ny.dt.date, "nymin": ny.dt.hour * 60 + ny.dt.minute})
    d = d[(d.nymin >= 570) & (d.nymin <= 960)]
    cost = 0.0 if NOCOST else 0.03
    for sm in ("far", "mid"):
        for tr in (2, 3):
            t = trades(d, cost, sm, tr)
            R = np.array([r for _, r in t]); yrs = np.array([dd.year for dd, _ in t])
            tstat = R.mean() / R.std(ddof=1) * math.sqrt(len(R)) if len(R) > 2 else 0
            y25, y26 = R[yrs == 2025].sum(), R[yrs == 2026].sum()
            rows.append(dict(symbol=sym, variant=f"stop {sm}, target {tr}R", trades=len(R), win=round(100 * (R > 0).mean(), 1),
                             total_R=round(R.sum(), 1), y2025=round(y25, 1), y2026=round(y26, 1), t=round(tstat, 2),
                             passes=bool(tstat >= 2 and y25 > 0 and y26 > 0)))
            print(json.dumps(rows[-1]))
json.dump(rows, open(os.path.join(ROOT, f"research/results/batch23b_QQQ_SPY{'_NOCOST' if NOCOST else ''}_2026-12-27.json"), "w"), indent=1)
