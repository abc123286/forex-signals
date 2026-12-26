#!/usr/bin/env python3
"""Batch 22: two-candle money zone (see PREREGISTRATION_batch22.md). Usage: python3 research/batch22_zone.py [--fake]"""
import sys, os, json
import numpy as np
from numba import njit
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "research"))
import batch16_search as B
FAKE = "--fake" in sys.argv

@njit
def zone(o, h, l, c, a, tp_r, cost, wait, hold):
    n = len(c); ent = np.empty(n, np.int64); R = np.empty(n); k = 0; i = 1
    while i < n - 2:
        bA = c[i - 1] - o[i - 1]; bB = c[i] - o[i]
        if np.isnan(a[i]) or bA * bB >= 0 or abs(bB) < 2 * abs(bA) or abs(bB) < a[i]:
            i += 1; continue
        d = 1 if bB > 0 else -1
        zh, zl = h[i - 1], l[i - 1]
        edge = zh if d == 1 else zl
        sl = (zl - 0.1 * a[i]) if d == 1 else (zh + 0.1 * a[i])
        m = -1; e = 0.0
        for j in range(i + 1, min(i + 1 + wait, n)):
            if d == 1 and l[j] <= edge: m = j; e = min(o[j], edge); break
            if d == -1 and h[j] >= edge: m = j; e = max(o[j], edge); break
        if m < 0:
            i += 1; continue
        risk = (e - sl) * d
        if risk <= 0:
            i = m + 1; continue
        tp = e + d * tp_r * risk
        x = 0.0; q = m
        if (d == 1 and l[m] <= sl) or (d == -1 and h[m] >= sl):
            x = sl
        else:
            q = m + 1
            while True:
                if q >= n: q = n - 1; x = c[q]; break
                if (d == 1 and l[q] <= sl) or (d == -1 and h[q] >= sl): x = min(o[q], sl) if d == 1 else max(o[q], sl); break
                if (d == 1 and h[q] >= tp) or (d == -1 and l[q] <= tp): x = max(o[q], tp) if d == 1 else min(o[q], tp); break
                if q - m >= hold: x = c[q]; break
                q += 1
        ent[k] = m; R[k] = (d * (x - e) - cost) / risk; k += 1
        i = q + 1
    return ent[:k], R[:k]

res = {}
for mi, p in enumerate(B.MARKETS):
    t, o, h, l, c = B.load(p)
    if FAKE: t, o, h, l, c = B.fake(t, c, 950 + mi)
    cost = B.SPREAD[p] * B.pip(p)
    for tf, sec, mb in (("1H", 3600, 1), ("4H", 14400, 2), ("Daily", 86400, 4)):
        T, O, H, L, C = (t, o, h, l, c) if tf == "1H" else B.resample(t, o, h, l, c, sec, mb)
        A = B.atr(H, L, C)
        for tr in (1.0, 2.0):
            e, R = zone(O, H, L, C, A, tr, cost, 50, 30)
            res.setdefault(f"{tf} zone target {int(tr)}R", {})[p] = (T[e], R)
rows = B.evaluate(res)
for r in rows:
    mk = res[r["variant"]]; allt = np.concatenate([v[0] for v in mk.values()]); allR = np.concatenate([v[1] for v in mk.values()])
    f = (allt >= B.FIND[0]) & (allt < B.FIND[1]); cf = (allt >= B.CONF[0]) & (allt < B.CONF[1]); l3 = allt >= B.Y(2024)
    n2, tot2, avg2, t2 = B.stats(allt, allR, *B.CONF)
    r.update(win_pct_find=round(100 * float((allR[f] > 0).mean()), 1), win_pct_conf=round(100 * float((allR[cf] > 0).mean()), 1),
             conf_R=round(tot2, 1), conf_t=round(t2, 2), last3_R=round(float(allR[l3].sum()), 1), last3_win=round(100 * float((allR[l3] > 0).mean()), 1))
    print(json.dumps(r))
json.dump(rows, open(os.path.join(ROOT, f"research/results/batch22_{'FAKE' if FAKE else 'REAL'}_2026-12-27.json"), "w"), indent=1)
