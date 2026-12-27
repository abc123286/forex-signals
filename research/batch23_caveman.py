#!/usr/bin/env python3
"""Batch 23: Caveman 9:30 NY opening-range breakout + retest (see PREREGISTRATION_batch23.md). [--fake]"""
import sys, os, json, math
import numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "research"))
import batch16_search as B
FAKE = "--fake" in sys.argv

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

res = {}
for mi, p in enumerate(B.MARKETS):
    df = pd.read_csv(os.path.join(ROOT, f"research/data/mt5_m5/{p.replace('/', '')}_5m.csv.gz"))
    t = pd.to_datetime(df.time, utc=True)
    if FAKE:
        _, o, h, l, c = B.fake(t.values, df.close.values, 2300 + mi)
        df["open"], df["high"], df["low"], df["close"] = o, h, l, c
    ny = t.dt.tz_convert("America/New_York")
    d = pd.DataFrame({"o": df.open, "h": df.high, "l": df.low, "c": df.close,
                      "nyday": ny.dt.date, "nymin": ny.dt.hour * 60 + ny.dt.minute})
    d = d[(d.nymin >= 570) & (d.nymin <= 960)]
    cost = 0.0 if "--nocost" in sys.argv else B.SPREAD[p] * B.pip(p)
    for sm in ("far", "mid"):
        for tr in (2, 3):
            res.setdefault(f"stop {sm}, target {tr}R", {})[p] = trades(d, cost, sm, tr)

def st(R):
    R = np.array(R); n = len(R)
    return n, (R.sum() if n else 0.0), (R.mean() / R.std(ddof=1) * math.sqrt(n) if n > 2 and R.std() > 0 else 0.0)
rows = []
for v, mk in res.items():
    yr = lambda tr, a, b: [r for dday, r in tr if a <= dday.year <= b]
    allf = sum((yr(x, 2014, 2019) for x in mk.values()), []); allc = sum((yr(x, 2020, 2026) for x in mk.values()), [])
    nf, Rf, tf = st(allf); nc, Rc, tc = st(allc)
    mf = sum(sum(yr(x, 2014, 2019)) > 0 for x in mk.values()); mc = sum(sum(yr(x, 2020, 2026)) > 0 for x in mk.values())
    c1 = st(sum((yr(x, 2020, 2022) for x in mk.values()), []))[1]; c2 = st(sum((yr(x, 2023, 2026) for x in mk.values()), []))[1]
    l3 = sum((yr(x, 2024, 2026) for x in mk.values()), [])
    ok = tf >= 3 and mf >= 6 and tc >= 2 and mc >= 6 and c1 > 0 and c2 > 0
    per = {p: round(sum(r for _, r in x), 1) for p, x in mk.items()}
    rows.append(dict(variant=v, find_n=nf, find_R=round(Rf, 1), find_t=round(tf, 2), find_win=round(100 * np.mean(np.array(allf) > 0), 1), find_mk=mf,
                     conf_n=nc, conf_R=round(Rc, 1), conf_t=round(tc, 2), conf_win=round(100 * np.mean(np.array(allc) > 0), 1), conf_mk=mc,
                     last3_R=round(sum(l3), 1), last3_win=round(100 * np.mean(np.array(l3) > 0), 1), PASS=bool(ok), per_market_total=per))
    print(json.dumps(rows[-1], default=float))
os.makedirs(os.path.join(ROOT, "research/results"), exist_ok=True)
json.dump(rows, open(os.path.join(ROOT, f"research/results/batch23_{'FAKE' if FAKE else 'REAL'}{'_NOCOST' if '--nocost' in sys.argv else ''}_2026-12-27.json"), "w"), indent=1, default=float)
