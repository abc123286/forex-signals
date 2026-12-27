#!/usr/bin/env python3
"""Batch 24: 15-minute opening-range breakout on close (see PREREGISTRATION_batch24.md). [--nocost]"""
import sys, os, json, math
import numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NOCOST = "--nocost" in sys.argv

def run(d, cost, target):
    out = []
    for day, g in d.groupby("nyday", sort=False):
        m = g.nymin.values; o, h, l, c = g.o.values, g.h.values, g.l.values, g.c.values
        r = (m >= 570) & (m < 585)
        if r.sum() < 3: continue
        hi, lo = h[r].max(), l[r].min()
        if hi <= lo: continue
        ent = None
        for k in range(585, 720, 15):                       # 15-minute candles 9:45, 10:00, ... 11:45
            sel = np.flatnonzero((m >= k) & (m < k + 15))
            if len(sel) == 0: continue
            cl = c[sel[-1]]
            if cl > hi or cl < lo:
                ent = (sel[-1], 1 if cl > hi else -1, cl); break
        if ent is None: continue
        i, dr, e = ent
        sl = lo if dr == 1 else hi
        risk = (e - sl) * dr
        if risk <= 0: continue
        tp = e + dr * (0.002 * e if target == "10pt" else float(target) * risk)
        x = None
        for j in range(i + 1, len(c)):
            if (dr == 1 and l[j] <= sl) or (dr == -1 and h[j] >= sl): x = min(o[j], sl) if dr == 1 else max(o[j], sl); break
            if (dr == 1 and h[j] >= tp) or (dr == -1 and l[j] <= tp): x = max(o[j], tp) if dr == 1 else min(o[j], tp); break
            if m[j] >= 955: x = c[j]; break
        if x is None: x = c[-1]
        out.append((day, (dr * (x - e) - cost) / risk, dr * (x - e) - cost))
    return out

rows = []
for sym in ("SPY", "QQQ"):
    df = pd.read_csv(os.path.join(ROOT, f"research/data/mt5_idx/{sym}_5m_server.csv"))
    ny = pd.to_datetime(df.time, format="%Y.%m.%d %H:%M") - pd.Timedelta(hours=7)
    d = pd.DataFrame({"o": df.open, "h": df.high, "l": df.low, "c": df.close, "nyday": ny.dt.date,
                      "nymin": ny.dt.hour * 60 + ny.dt.minute})
    d = d[(d.nymin >= 570) & (d.nymin < 960)]
    for tg in ("10pt", "1", "2"):
        t = run(d, 0.0 if NOCOST else 0.03, tg)
        R = np.array([x[1] for x in t]); yrs = np.array([x[0].year for x in t])
        ts = R.mean() / R.std(ddof=1) * math.sqrt(len(R))
        y25, y26 = R[yrs == 2025].sum(), R[yrs == 2026].sum()
        rows.append(dict(symbol=sym, target={"10pt": "10 points (0.2%)", "1": "1R", "2": "2R"}[tg], trades=len(R),
                         win=round(100 * (R > 0).mean(), 1), total_R=round(R.sum(), 1), y2025=round(y25, 1),
                         y2026=round(y26, 1), t=round(ts, 2), dollars_per_share=round(sum(x[2] for x in t), 2),
                         passes=bool(ts >= 2 and y25 > 0 and y26 > 0)))
        print(json.dumps(rows[-1]))
json.dump(rows, open(os.path.join(ROOT, f"research/results/batch24_SPY_QQQ{'_NOCOST' if NOCOST else ''}_2026-12-27.json"), "w"), indent=1)
