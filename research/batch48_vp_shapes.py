#!/usr/bin/env python3
"""Batch 48 part C: volume-profile shapes (P / b / D) from the 'traderpanpan' reel. See PREREGISTRATION_batch48.md"""
import sys, os, json, math
import numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "research"))
import batch16_search as B
TPO = "--tpo" in sys.argv   # time-at-price profile (every 5-min bar counts 1) - live data has no forex volume
HOLD = []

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

P = ["XAU/USD", "EUR/USD", "GBP/USD", "USD/JPY", "AUD/USD", "NZD/USD", "USD/CAD", "USD/CHF", "EUR/GBP", "EUR/JPY"]
CUT = pd.Timestamp("2020-01-01").date()   # 5-min data starts 2014: find 2014-2019, confirm 2020-2026


def trade(o, h, l, c, side, entry, stop, tgt, cost):
    """limit order at entry: fill on first touch, then stop before target on each bar; exit at day close"""
    filled = False; f = 0
    for j in range(len(c)):
        if not filled:
            if (l[j] <= entry) if side > 0 else (h[j] >= entry): filled = True; f = j
            else: continue
        if (l[j] <= stop) if side > 0 else (h[j] >= stop): trade.held = j - f; return (-abs(entry - stop) - cost) / abs(entry - stop)
        if (h[j] >= tgt) if side > 0 else (l[j] <= tgt): trade.held = j - f; return (abs(tgt - entry) - cost) / abs(entry - stop)
    if not filled: return None
    trade.held = len(c) - 1 - f
    return (side * (c[-1] - entry) - cost) / abs(entry - stop)


def summ(r):
    r = np.array(r)
    if len(r) < 3: return dict(n=int(len(r)))
    return dict(n=int(len(r)), R=round(float(r.sum()), 1), avgR=round(float(r.mean()), 3),
                t=round(float(r.mean() / r.std(ddof=1) * math.sqrt(len(r))), 2), win_pct=round(float((r > 0).mean() * 100), 1))


YR = {}
res = {}; pooled = {s: {"old": [], "new": []} for s in ["P_buy_poc", "b_sell_poc", "D_fade_edges"]}
for p in P:
    df = pd.read_csv(os.path.join(ROOT, f"research/data/mt5_m5v/{p.replace('/', '')}_5m.csv.gz"))
    t = pd.to_datetime(df.time, utc=True); o, h, l, c, v = (df[x].values for x in ["open", "high", "low", "close", "tick_volume"])
    if TPO: v = np.ones(len(c))
    day = (t.dt.tz_convert("America/New_York") + pd.Timedelta(hours=7)).dt.date.values
    idx = np.flatnonzero(np.r_[True, day[1:] != day[:-1]]); idx = np.r_[idx, len(c)]
    D = [(day[idx[k]], idx[k], idx[k + 1]) for k in range(len(idx) - 1) if idx[k + 1] - idx[k] >= 100]
    cost = B.SPREAD[p] * B.pip(p); binw = 2 * B.pip(p) if p != "XAU/USD" else 0.5
    mine = {s: {"old": [], "new": []} for s in pooled}
    for k in range(1, len(D)):
        d0, a0, b0 = D[k - 1]; d1, a, b = D[k]
        H0, L0 = h[a0:b0].max(), l[a0:b0].min(); rng = H0 - L0
        if rng <= 0: continue
        poc, vah, val = profile(h[a0:b0], l[a0:b0], v[a0:b0], binw)
        pos = (poc - L0) / rng; per = "old" if d1 < CUT else "new"
        # wait until the new day has opened away from the level (first bar must not already be past it)
        oo, hh, ll, cc = o[a:b], h[a:b], l[a:b], c[a:b]
        if pos >= 0.7:   # P shape: buyers in control -> buy pullback to POC
            if oo[0] > poc and val < poc:
                r = trade(oo, hh, ll, cc, 1, poc, val, H0, cost)
                if r is not None: mine["P_buy_poc"][per].append(r)
        elif pos <= 0.3:  # b shape: sellers in control -> sell rally to POC
            if oo[0] < poc and vah > poc:
                r = trade(oo, hh, ll, cc, -1, poc, vah, L0, cost)
                if r is not None: mine["b_sell_poc"][per].append(r)
        else:             # D shape: balanced -> fade value-area edges, first touch only
            if val < oo[0] < vah:
                rs = trade(oo, hh, ll, cc, -1, vah, vah + 0.5 * rng, poc, cost); hs = getattr(trade, "held", 0)
                rb = trade(oo, hh, ll, cc, 1, val, val - 0.5 * rng, poc, cost); hb = getattr(trade, "held", 0)
                # one trade per day: take whichever level is touched first
                tv = np.argmax(hh >= vah) if (hh >= vah).any() else 10**9
                tl = np.argmax(ll <= val) if (ll <= val).any() else 10**9
                r = rs if tv < tl else rb if tl < tv else None
                if r is not None: HOLD.append(((hs if tv < tl else hb) * 5, r > 0))
                if r is not None: mine["D_fade_edges"][per].append(r); YR.setdefault(d1.year, []).append(r)
    res[p] = {s: {"2014-2019": summ(mine[s]["old"]), "2020-2026": summ(mine[s]["new"])} for s in mine}
    for s in mine:
        pooled[s]["old"] += mine[s]["old"]; pooled[s]["new"] += mine[s]["new"]
    print(p, json.dumps({s: res[p][s]["2020-2026"].get("R") for s in mine}), flush=True)
for s in pooled:
    pos = sum(1 for p in P if res[p][s]["2020-2026"].get("R", 0) > 0)
    PO = {"2014-2019": summ(pooled[s]["old"]), "2020-2026": summ(pooled[s]["new"]), "markets_positive": pos}
    PO["passes"] = bool(PO["2020-2026"].get("t", 0) >= 2 and pos >= 6 and PO["2014-2019"].get("R", 0) > 0)
    res["POOLED_" + s] = PO; print(s, json.dumps(PO))
res["D_fade_by_year"] = {y: summ(YR[y]) for y in sorted(YR)}; print("D by year", {y: res["D_fade_by_year"][y].get("R") for y in sorted(YR)})
hm = np.array([x for x, _ in HOLD]); res["D_hold_minutes"] = {"median": float(np.median(hm)), "p25": float(np.percentile(hm, 25)), "p75": float(np.percentile(hm, 75)),
    "median_win": float(np.median([x for x, w in HOLD if w])), "median_loss": float(np.median([x for x, w in HOLD if not w]))}
print("hold", res["D_hold_minutes"])
json.dump(res, open(os.path.join(ROOT, f"research/results/batch48_vp_shapes{'_tpo' if TPO else ''}_2026-12-29.json"), "w"), indent=1)
