#!/usr/bin/env python3
"""Batch 29: trend + impulse-leg POC pullback (see PREREGISTRATION_batch29.md). [--fake]"""
import sys, os, json, math
import numpy as np, pandas as pd
from numba import njit
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "research"))
import batch16_search as B
FAKE = "--fake" in sys.argv
K = 5

@njit
def poc_of(h, l, v, a, b, binw):
    lo = l[a:b + 1].min(); hi = h[a:b + 1].max()
    nb = int((hi - lo) / binw) + 1
    vol = np.zeros(nb)
    for i in range(a, b + 1):
        i0 = int((l[i] - lo) / binw); i1 = int((h[i] - lo) / binw)
        w = v[i] / (i1 - i0 + 1)
        for q in range(i0, i1 + 1): vol[q] += w
    return lo + (np.argmax(vol) + 0.5) * binw

@njit
def run(o, h, l, c, v, atr, cost, tmode):
    n = len(c)
    ph_i = np.full(2, -1); pl_i = np.full(2, -1)          # last two pivot highs / lows (indices)
    ent = np.empty(n, np.int64); R = np.empty(n); k = 0
    pos = 0; e = sl = tp = risk = 0.0
    pend = 0; lim = 0.0; psl = 0.0; ptp = 0.0; cancel_lvl = 0.0; exp = 0
    for i in range(2 * K, n):
        # manage open trade
        if pos != 0:
            if (pos == 1 and l[i] <= sl) or (pos == -1 and h[i] >= sl):
                x = min(o[i], sl) if pos == 1 else max(o[i], sl); R[k] = (pos * (x - e) - cost) / risk; k += 1; pos = 0
            elif (pos == 1 and h[i] >= tp) or (pos == -1 and l[i] <= tp):
                x = max(o[i], tp) if pos == 1 else min(o[i], tp); R[k] = (pos * (x - e) - cost) / risk; k += 1; pos = 0
        # pending limit
        if pend != 0 and pos == 0:
            if i > exp or (pend == 1 and l[i] <= cancel_lvl and lim > cancel_lvl and o[i] < lim and l[i] < psl) or \
               (pend == -1 and h[i] >= cancel_lvl and o[i] > lim and h[i] > psl):
                pend = 0
            elif (pend == 1 and l[i] <= lim) or (pend == -1 and h[i] >= lim):
                d = pend; pend = 0
                e = min(o[i], lim) if d == 1 else max(o[i], lim); sl = psl; risk = (e - sl) * d
                if risk > 0:
                    tp = ptp if tmode == 0 else e + d * 2.0 * risk
                    if (tp - e) * d > 0:
                        pos = d; ent[k] = i
                        if (d == 1 and l[i] <= sl) or (d == -1 and h[i] >= sl):
                            R[k] = (-risk - cost) / risk; k += 1; pos = 0
        # pivot confirmed at bar j = i-K
        j = i - K
        isH = True; isL = True
        for q in range(j - K, j + K + 1):
            if q == j: continue
            if h[q] >= h[j]: isH = False
            if l[q] <= l[j]: isL = False
        if isL:
            pl_i[0] = pl_i[1]; pl_i[1] = j
        if isH:
            ph_i[0] = ph_i[1]; ph_i[1] = j
        if pos == 0 and pend == 0 and (isH or isL) and ph_i[0] >= 0 and pl_i[0] >= 0 and atr[i] > 0:
            bull = h[ph_i[1]] > h[ph_i[0]] and l[pl_i[1]] > l[pl_i[0]]
            bear = h[ph_i[1]] < h[ph_i[0]] and l[pl_i[1]] < l[pl_i[0]]
            if isH and bull and pl_i[1] < ph_i[1]:
                a = pl_i[1]; b = ph_i[1]
                lim = poc_of(h, l, v, a, b, 0.1 * atr[i]); psl = l[a] - 0.1 * atr[i]; ptp = h[b]
                if lim < c[i] and lim > psl: pend = 1; cancel_lvl = psl; exp = i + 60
            elif isL and bear and ph_i[1] < pl_i[1]:
                a = ph_i[1]; b = pl_i[1]
                lim = poc_of(h, l, v, a, b, 0.1 * atr[i]); psl = h[a] + 0.1 * atr[i]; ptp = l[b]
                if lim > c[i] and lim < psl: pend = -1; cancel_lvl = psl; exp = i + 60
    return ent[:k], R[:k]

res = {}
for mi, p in enumerate(B.MARKETS):
    df = pd.read_csv(os.path.join(ROOT, f"research/data/mt5_m5v/{p.replace('/', '')}_5m.csv.gz"))
    t = pd.to_datetime(df.time, utc=True)
    o, h, l, c, v = (df[k].values.astype(float) for k in ("open", "high", "low", "close", "tick_volume"))
    if FAKE: _, o, h, l, c = B.fake(t.values, c, 2900 + mi); v = np.ones(len(c))
    s = pd.DataFrame({"o": o, "h": h, "l": l, "c": c, "v": v}, index=t)
    cost = B.SPREAD[p] * B.pip(p)
    for tf in ("15min", "1h"):
        r = s.resample(tf).agg({"o": "first", "h": "max", "l": "min", "c": "last", "v": "sum"}).dropna()
        T = ((r.index - pd.Timestamp("1970-01-01", tz="UTC")).total_seconds()).values.astype(np.int64)
        pc = np.r_[r.c.values[0], r.c.values[:-1]]
        tr = np.maximum(r.h.values, pc) - np.minimum(r.l.values, pc)
        atr = pd.Series(tr).ewm(alpha=1 / 14, adjust=False).mean().values
        for tm, nm in ((0, "target swing high/low"), (1, "target 2R")):
            e, R = run(r.o.values, r.h.values, r.l.values, r.c.values, r.v.values, atr, cost, tm)
            res.setdefault(f"{tf}, {nm}", {})[p] = (np.asarray(T)[e], R)
    print(p, {k: round(float(res[k][p][1].sum()), 1) for k in res}, flush=True)

def st(R):
    R = np.asarray(R); n = len(R)
    return n, float(R.sum()), float(R.mean() / R.std(ddof=1) * math.sqrt(n)) if n > 2 else 0.0
Y = lambda y: pd.Timestamp(f"{y}-01-01", tz="UTC").timestamp()
rows = []
for key, mk in res.items():
    sel = lambda p, a, b: mk[p][1][(mk[p][0] >= Y(a)) & (mk[p][0] < Y(b + 1))]
    F = np.concatenate([sel(p, 2014, 2019) for p in mk]); C = np.concatenate([sel(p, 2020, 2026) for p in mk])
    L3 = np.concatenate([sel(p, 2024, 2026) for p in mk])
    nf, Rf, tf = st(F); nc, Rc, tc = st(C)
    mf = sum(sel(p, 2014, 2019).sum() > 0 for p in mk); mc = sum(sel(p, 2020, 2026).sum() > 0 for p in mk)
    c1 = sum(sel(p, 2020, 2022).sum() for p in mk); c2 = sum(sel(p, 2023, 2026).sum() for p in mk)
    g = mk["XAU/USD"][1]
    rows.append(dict(variant=key, find_n=nf, find_R=round(Rf, 1), find_t=round(tf, 2), find_mk=int(mf),
                     conf_n=nc, conf_R=round(Rc, 1), conf_t=round(tc, 2), conf_mk=int(mc), conf_win=round(100 * float((C > 0).mean()), 1),
                     last3_R=round(float(L3.sum()), 1), gold_R=round(float(g.sum()), 1), gold_win=round(100 * float((g > 0).mean()), 1),
                     PASS=bool(tf >= 3 and mf >= 6 and tc >= 2 and mc >= 6 and c1 > 0 and c2 > 0)))
    print(json.dumps(rows[-1]))
json.dump(rows, open(os.path.join(ROOT, f"research/results/batch29_{'FAKE' if FAKE else 'REAL'}_2026-12-27.json"), "w"), indent=1)
