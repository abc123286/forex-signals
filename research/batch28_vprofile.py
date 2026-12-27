#!/usr/bin/env python3
"""Batch 28: previous-day volume profile POC/VAH/VAL touch-reversal (see PREREGISTRATION_batch28.md). [--fake]"""
import sys, os, json, math
import numpy as np, pandas as pd
from numba import njit
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "research"))
import batch16_search as B
FAKE = "--fake" in sys.argv

def profile(h, l, v, binw):
    lo, hi = l.min(), h.max()
    nb = max(int((hi - lo) / binw) + 1, 1)
    vol = np.zeros(nb)
    for a, b, w in zip(l, h, v):
        i0, i1 = int((a - lo) / binw), int((b - lo) / binw)
        vol[i0:i1 + 1] += w / (i1 - i0 + 1)
    p = int(vol.argmax()); tot = vol.sum(); lo_i = hi_i = p; acc = vol[p]
    while acc < 0.7 * tot and (lo_i > 0 or hi_i < nb - 1):
        up = vol[hi_i + 1] if hi_i < nb - 1 else -1; dn = vol[lo_i - 1] if lo_i > 0 else -1
        if up >= dn: hi_i += 1; acc += up
        else: lo_i -= 1; acc += dn
    c = lambda i: lo + (i + 0.5) * binw
    return c(p), c(hi_i) + binw / 2, c(lo_i) - binw / 2

@njit
def day_sim(o, h, l, c, levels, prev_close_rel, stopd, tpr, cost, bias):
    # returns list of R for this day's trades (levels: array of 3 prices)
    out = np.empty(10); k = 0
    used = np.zeros(3, np.bool_)
    side = np.zeros(3)                                  # +1 = price above level at day start, -1 below
    for q in range(3): side[q] = 1.0 if o[0] > levels[q] else -1.0
    pos = 0; e = 0.0; sl = 0.0; tp = 0.0
    n = len(c)
    for i in range(n):
        if pos != 0:
            if (pos == 1 and l[i] <= sl) or (pos == -1 and h[i] >= sl):
                x = min(o[i], sl) if pos == 1 else max(o[i], sl); out[k] = (pos * (x - e) - cost) / stopd; k += 1; pos = 0
            elif (pos == 1 and h[i] >= tp) or (pos == -1 and l[i] <= tp):
                x = max(o[i], tp) if pos == 1 else min(o[i], tp); out[k] = (pos * (x - e) - cost) / stopd; k += 1; pos = 0
            if k >= 9: break
            if pos != 0: continue
        for q in range(3):
            if used[q]: continue
            L = levels[q]
            if side[q] < 0 and h[i] >= L:               # came from below -> sell
                used[q] = True; d = -1
            elif side[q] > 0 and l[i] <= L:             # came from above -> buy
                used[q] = True; d = 1
            else:
                continue
            if bias and d != prev_close_rel: continue
            ent = max(o[i], L) if d == -1 else min(o[i], L)
            pos = d; e = ent; sl = L - d * stopd; tp = e + d * tpr * stopd
            if (d == 1 and l[i] <= sl) or (d == -1 and h[i] >= sl):   # stopped inside the entry bar
                out[k] = (-1.0 * abs(e - sl) - cost) / stopd; k += 1; pos = 0
            break
    if pos != 0:
        out[k] = (pos * (c[n - 1] - e) - cost) / stopd; k += 1
    return out[:k]

res = {}
for mi, p in enumerate(B.MARKETS):
    df = pd.read_csv(os.path.join(ROOT, f"research/data/mt5_m5v/{p.replace('/', '')}_5m.csv.gz"))
    t = pd.to_datetime(df.time, utc=True)
    o, h, l, c, v = (df[k].values.astype(float) for k in ("open", "high", "low", "close", "tick_volume"))
    if FAKE: _, o, h, l, c = B.fake(t.values, c, 2800 + mi)
    day = (t.dt.tz_convert("America/New_York") + pd.Timedelta(hours=7)).dt.date.values
    cost = B.SPREAD[p] * B.pip(p)
    idx = np.flatnonzero(np.r_[True, day[1:] != day[:-1]]); idx = np.r_[idx, len(c)]
    D = [(day[idx[k]], idx[k], idx[k + 1]) for k in range(len(idx) - 1) if idx[k + 1] - idx[k] >= 100]
    dh = np.array([h[a:b].max() for _, a, b in D]); dl = np.array([l[a:b].min() for _, a, b in D]); dc = np.array([c[b - 1] for _, a, b in D])
    tr = np.maximum(dh[1:], dc[:-1]) - np.minimum(dl[1:], dc[:-1]); atr = pd.Series(np.r_[dh[0] - dl[0], tr]).ewm(alpha=1 / 14, adjust=False).mean().values
    for bias in (False, True):
        for tpr in (1.0, 2.0):
            key = f"{'bias' if bias else 'no bias'}, target {int(tpr)}R"; tt = []; RR = []
            for k in range(15, len(D)):
                _, a0, b0 = D[k - 1]; _, a, b = D[k]
                poc, vah, val = profile(h[a0:b0], l[a0:b0], v[a0:b0] if not FAKE else np.ones(b0 - a0), 0.05 * atr[k - 1])
                rel = 1 if c[b0 - 1] > poc else -1
                r = day_sim(o[a:b], h[a:b], l[a:b], c[a:b], np.array([poc, vah, val]), rel, 0.25 * atr[k - 1], tpr, cost, bias)
                for x in r: tt.append(pd.Timestamp(D[k][0]).timestamp()); RR.append(x)
            res.setdefault(key, {})[p] = (np.array(tt), np.array(RR))
    print(p, {k: round(float(res[k][p][1].sum()), 1) for k in res}, flush=True)

def st(R):
    R = np.asarray(R); n = len(R)
    return n, float(R.sum()), float(R.mean() / R.std(ddof=1) * math.sqrt(n)) if n > 2 else 0.0
Y = lambda y: pd.Timestamp(f"{y}-01-01").timestamp()
rows = []
for key, mk in res.items():
    sel = lambda p, a, b: mk[p][1][(mk[p][0] >= Y(a)) & (mk[p][0] < Y(b + 1))]
    F = np.concatenate([sel(p, 2014, 2019) for p in mk]); C = np.concatenate([sel(p, 2020, 2026) for p in mk])
    nf, Rf, tf = st(F); nc, Rc, tc = st(C)
    g1, g2 = st(sel("XAU/USD", 2014, 2019)), st(sel("XAU/USD", 2020, 2026)); g3 = st(sel("XAU/USD", 2024, 2026))
    mf = sum(sel(p, 2014, 2019).sum() > 0 for p in mk); mc = sum(sel(p, 2020, 2026).sum() > 0 for p in mk)
    c1 = sum(sel(p, 2020, 2022).sum() for p in mk); c2 = sum(sel(p, 2023, 2026).sum() for p in mk)
    allg = mk["XAU/USD"][1]
    rows.append(dict(variant=key, gold_trades=len(allg), gold_win=round(100 * float((allg > 0).mean()), 1),
                     gold_2014_19_R=round(g1[1], 1), gold_2014_19_t=round(g1[2], 2), gold_2020_26_R=round(g2[1], 1), gold_2020_26_t=round(g2[2], 2),
                     gold_2024_26_R=round(g3[1], 1), all_find_R=round(Rf, 1), all_find_t=round(tf, 2), find_mk=int(mf),
                     all_conf_R=round(Rc, 1), all_conf_t=round(tc, 2), conf_mk=int(mc), conf_win=round(100 * float((C > 0).mean()), 1),
                     PASS_gold=bool(g1[1] > 0 and g2[1] > 0 and g1[2] >= 2 and g2[2] >= 2),
                     PASS_all=bool(tf >= 3 and mf >= 6 and tc >= 2 and mc >= 6 and c1 > 0 and c2 > 0)))
    print(json.dumps(rows[-1]))
json.dump(rows, open(os.path.join(ROOT, f"research/results/batch28_{'FAKE' if FAKE else 'REAL'}_2026-12-27.json"), "w"), indent=1)
