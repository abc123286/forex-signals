#!/usr/bin/env python3
"""Batch 45: three checks on the Heikin-Ashi strategy. See PREREGISTRATION_batch45.md"""
import sys, os, json, math
import numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "research"))
import batch16_search as B
from batch35_spm_agents import daily, P
CUT = pd.Timestamp("2015-01-01", tz="UTC")


def ha_trades(O, H, L, C, A, cost, mirror=False):
    hc = (O + H + L + C) / 4; ho = np.zeros(len(C)); ho[0] = (O[0] + C[0]) / 2
    for i in range(1, len(C)): ho[i] = (ho[i - 1] + hc[i - 1]) / 2
    hh = np.maximum.reduce([H, ho, hc]); hl = np.minimum.reduce([L, ho, hc]); out = []; e = None
    for n in range(1, len(C)):
        bear_strong = ho[n] > hc[n] and ho[n] >= hh[n] and abs(ho[n] - hc[n]) > abs(ho[n - 1] - hc[n - 1]) and ho[n - 1] > hc[n - 1]
        bull_strong = ho[n] < hc[n] and ho[n] <= hl[n] and abs(ho[n] - hc[n]) > abs(ho[n - 1] - hc[n - 1]) and ho[n - 1] < hc[n - 1]
        bull_exit = ho[n] < hc[n] and ho[n] <= hl[n] and ho[n - 1] < hc[n - 1]
        bear_exit = ho[n] > hc[n] and ho[n] >= hh[n] and ho[n - 1] > hc[n - 1]
        if not mirror:
            if e is None and bear_strong: e = n
            elif e is not None and bull_exit: out.append((e, n, (C[n] - C[e] - cost) / A[e])); e = None
        else:
            if e is None and bull_strong: e = n
            elif e is not None and bear_exit: out.append((e, n, (C[e] - C[n] - cost) / A[e])); e = None
    return out


def summ(r):
    r = np.array(r)
    if len(r) < 3: return dict(n=int(len(r)))
    return dict(n=int(len(r)), R=round(float(r.sum()), 1), avgR=round(float(r.mean()), 3), t=round(float(r.mean() / r.std(ddof=1) * math.sqrt(len(r))), 2))


res = {}; D = {p: daily(p) for p in P}; rng = np.random.default_rng(45)
# ---- check 1: random-buy comparison ----
real_total = 0.0; sims = np.zeros(1000); per = {}
for p in P:
    b = D[p]; O, H, L, C, A = (b[c].values for c in ["open", "high", "low", "close", "atr"]); cost = B.SPREAD[p] * B.pip(p)
    tr = ha_trades(O, H, L, C, A, cost); real = sum(x[2] for x in tr); real_total += real
    holds = np.array([x[1] - x[0] for x in tr]); ok = np.where(~np.isnan(A))[0]
    for k in range(1000):
        s = 0.0
        for h in holds:
            e = rng.integers(ok[0], len(C) - h - 1); s += (C[e + h] - C[e] - cost) / A[e]
        sims[k] += s
    per[p] = round(real, 1)
res["check1_random_buy"] = {"strategy_total_R": round(real_total, 1), "random_median_R": round(float(np.median(sims)), 1),
                            "random_95th_pct_R": round(float(np.percentile(sims, 95)), 1),
                            "beats_pct_of_random": round(float((sims < real_total).mean() * 100), 1), "per_market_R": per}
res["check1_random_buy"]["passes"] = bool(res["check1_random_buy"]["beats_pct_of_random"] >= 95)
print("check1", json.dumps(res["check1_random_buy"]), flush=True)
# ---- check 2: mirror ----
old, new = [], []
for p in P:
    b = D[p]; O, H, L, C, A = (b[c].values for c in ["open", "high", "low", "close", "atr"])
    for e, x, r in ha_trades(O, H, L, C, A, B.SPREAD[p] * B.pip(p), mirror=True):
        (old if b.index[e] < CUT else new).append(r)
res["check2_mirror"] = {"2004-2014": summ(old), "2015-2026": summ(new)}
res["check2_mirror"]["passes"] = bool(sum(old) > 0 and sum(new) > 0)
print("check2", json.dumps(res["check2_mirror"]), flush=True)
# ---- check 3: new markets ----
L_ = pd.read_csv(os.path.join(ROOT, "research/data/long_daily.csv.gz"))
COST = {"SPY": .0002, "QQQ": .0002, "DIA": .0002, "USO": .0005, "SLV": .0002, "BTC/USD": .0010}
allr = []; pm = {}
for s, cf in COST.items():
    d = L_[L_.symbol == s].sort_values("date"); O, H, Lo, C = (d[c].values.astype(float) for c in ["open", "high", "low", "close"])
    tr = np.maximum(H, np.r_[C[0], C[:-1]]) - np.minimum(Lo, np.r_[C[0], C[:-1]]); A = pd.Series(tr).ewm(alpha=1 / 14, adjust=False).mean().values
    r = [x[2] for x in ha_trades(O, H, Lo, C, A, 0)]
    r = [x[2] - cf * C[x[0]] / A[x[0]] for x in ha_trades(O, H, Lo, C, A, 0)]
    allr += r; pm[s] = summ(r)
pos = sum(1 for v in pm.values() if v.get("R", 0) > 0)
res["check3_new_markets"] = {"per_market": pm, "pooled": summ(allr), "markets_positive": pos}
res["check3_new_markets"]["passes"] = bool(np.mean(allr) > 0 and pos >= 4)
print("check3", json.dumps(res["check3_new_markets"]), flush=True)
res["PASSES_ALL"] = bool(all(res[k]["passes"] for k in ["check1_random_buy", "check2_mirror", "check3_new_markets"]))
print("ALL", res["PASSES_ALL"])
json.dump(res, open(os.path.join(ROOT, "research/results/batch45_ha_checks_2026-12-29.json"), "w"), indent=1)
