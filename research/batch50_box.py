#!/usr/bin/env python3
"""Batch 50: Box Theory (previous-day box, one red/green 5-min candle at the edge). See PREREGISTRATION_batch50.md"""
import sys, os, json, math
import numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "research"))
import batch16_search as B
P = ["XAU/USD", "EUR/USD", "GBP/USD", "USD/JPY", "AUD/USD", "NZD/USD", "USD/CAD", "USD/CHF", "EUR/GBP", "EUR/JPY"]
CUT = pd.Timestamp("2020-01-01").date()
rng = np.random.default_rng(7)


def days_of(p):
    d = pd.read_csv(os.path.join(ROOT, f"research/data/mt5_m5v/{p.replace('/', '')}_5m.csv.gz"))
    t = pd.to_datetime(d.time, utc=True)
    day = (t.dt.tz_convert("America/New_York") + pd.Timedelta(hours=7)).dt.date.values
    o, h, l, c = (d[x].values for x in ["open", "high", "low", "close"])
    idx = np.flatnonzero(np.r_[True, day[1:] != day[:-1]]); idx = np.r_[idx, len(c)]
    D = [(day[idx[k]], idx[k], idx[k + 1]) for k in range(len(idx) - 1) if idx[k + 1] - idx[k] >= 100]
    return D, o, h, l, c


def run(p, skip_bars, side_fn=None, entries_out=None):
    D, o, h, l, c = days_of(p); cost = B.SPREAD[p] * B.pip(p); res = []
    for k in range(1, len(D)):
        _, a0, b0 = D[k - 1]; day, a, b = D[k]
        H, L = h[a0:b0].max(), l[a0:b0].min(); R = H - L
        if R <= 0: continue
        j = a + max(skip_bars, 1); n = 0
        while j < b and n < 3:
            side = 0
            if c[j] < o[j] and h[j] >= H - 0.1 * R and c[j] <= H: side = -1
            elif c[j] > o[j] and l[j] <= L + 0.1 * R and c[j] >= L: side = 1
            if side == 0: j += 1; continue
            e = c[j]
            st = max(h[j], h[j - 1]) if side < 0 else min(l[j], l[j - 1])
            tg = L if side < 0 else H
            risk = abs(e - st); reward = abs(tg - e)
            if risk <= 0 or reward <= 0: j += 1; continue
            if side_fn is not None:                     # random-direction control: same distances, coin-flip side
                s2 = side_fn()
                if s2 != side: st, tg = e + (e - st), e + (e - tg); side = s2
            px = None; x = j
            for x in range(j + 1, b):
                if (l[x] <= st) if side > 0 else (h[x] >= st): px = st; break
                if (h[x] >= tg) if side > 0 else (l[x] <= tg): px = tg; break
            if px is None: px = c[b - 1]; x = b - 1
            res.append((day, (side * (px - e) - cost) / risk))
            n += 1; j = x + 1
    return res


def summ(r):
    r = np.array(r)
    if len(r) < 3: return dict(n=int(len(r)))
    return dict(n=int(len(r)), R=round(float(r.sum()), 1), avgR=round(float(r.mean()), 3),
                t=round(float(r.mean() / r.std(ddof=1) * math.sqrt(len(r))), 2), win_pct=round(float((r > 0).mean() * 100), 1))


out = {}
for label, skip in (("main (from 1h after the day starts)", 12), ("all hours (costs understated)", 0)):
    per = {}; old_all, new_all = [], []
    for p in P:
        r = run(p, skip)
        o_ = [x for d, x in r if d < CUT]; n_ = [x for d, x in r if d >= CUT]
        per[p] = {"2014-2019": summ(o_), "2020-2026": summ(n_)}; old_all += o_; new_all += n_
        print(label, p, per[p]["2020-2026"], flush=True)
    pos = sum(1 for p in P if per[p]["2020-2026"].get("R", 0) > 0)
    PO = {"2014-2019": summ(old_all), "2020-2026": summ(new_all), "markets_positive": pos}
    PO["passes_find_confirm"] = bool(PO["2020-2026"].get("t", 0) >= 2 and pos >= 6 and PO["2014-2019"].get("R", 0) > 0)
    per["POOLED"] = PO; out[label] = per; print(label, "POOLED", json.dumps(PO), flush=True)
# random-direction control for the main version (2014-2026 total R)
real = out["main (from 1h after the day starts)"]["POOLED"]
real_total = real["2014-2019"].get("R", 0) + real["2020-2026"].get("R", 0)
sims = []
for s in range(200):
    tot = 0.0
    for p in P:
        tot += sum(x for _, x in run(p, 12, side_fn=lambda: 1 if rng.random() < 0.5 else -1))
    sims.append(tot)
    if s % 20 == 0: print("control", s, round(tot, 1), flush=True)
sims = np.array(sims)
out["random_direction_control"] = {"real_total_R": real_total, "median_random_R": round(float(np.median(sims)), 1),
                                   "pct_random_below_real": round(float((sims < real_total).mean() * 100), 1)}
print("CONTROL", out["random_direction_control"])
json.dump(out, open(os.path.join(ROOT, "research/results/batch50_box_2026-12-30.json"), "w"), indent=1, default=str)
