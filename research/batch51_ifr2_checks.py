#!/usr/bin/env python3
"""Batch 51 follow-up: checks for the one pass (Jesse IFR2 both sides, 1h). Pre-agreed control + robustness."""
import sys, os, json, math
import numpy as np, pandas as pd, talib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import batch51_six as S
B = S.B; P = S.P; rng = np.random.default_rng(11)
out = {}

def ifr2_trades(p, spread_mult=1.0, skip_rollover=False):
    d = S.bars(p, "h1"); cost = B.SPREAD[p] * B.pip(p) * spread_mult
    tr = S.jesse("ifr2", d, cost, True)
    if skip_rollover:      # drop trades entered in the 2 hours around the 17:00 New York rollover
        tr = [(t, r) for t, r in tr if not ((t.tz_convert("America/New_York").hour in (16, 17)))]
    return tr

# 1) year by year + per-market + side split
allt = []
for p in P:
    d = S.bars(p, "h1"); C = d.close.values
    for t, r in ifr2_trades(p): allt.append((p, t, r))
df = pd.DataFrame(allt, columns=["pair", "t", "R"]); df["year"] = df.t.dt.year
out["by_year"] = df.groupby("year").R.agg(["count", "sum"]).round(1).to_dict()
out["by_pair_total"] = df.groupby("pair").R.sum().round(1).to_dict()
print("by year:", {y: round(v, 1) for y, v in df.groupby("year").R.sum().items()})
print("by pair:", out["by_pair_total"])
# 2) double spread, and skip rollover hours
for lab, kw in (("double_spread", dict(spread_mult=2.0)), ("skip_rollover_hours", dict(skip_rollover=True))):
    res = out[lab] = S.evaluate(lab, lambda p, kw=kw: ifr2_trades(p, **kw))["POOLED"]
# 3) random-timing control: same count of long and short trades per market, random entry bars, same exit rule
def next_exit(H, L, C):
    n = len(C); nl = np.full(n, n - 1); ns = np.full(n, n - 1); jl = js = n - 1
    for j in range(n - 1, 1, -1):
        nl[j] = jl; ns[j] = js
        if C[j] > H[j - 1] and C[j] > H[j - 2]: jl = j
        if C[j] < L[j - 1] and C[j] < L[j - 2]: js = j
    return nl, ns
pre = {}
for p in P:
    d = S.bars(p, "h1"); H, L, C, A = d.high.values, d.low.values, d.close.values, d.atr.values
    nl, ns = next_exit(H, L, C)
    tr = S.jesse("ifr2", d, 0.0, True)
    times = pd.DatetimeIndex([t for t, _ in tr]); ent = d.index.get_indexer(times)
    sides = np.where(np.array([r for _, r in tr]) * 0 == 0, 0, 0)  # placeholder, recomputed below
    # recover sides: re-run entries to know direction
    rsi = talib.RSI(C, 2)
    sides = np.where(rsi[ent] < 50, 1, -1)
    pre[p] = (H, L, C, A, nl, ns, len(ent), int((sides > 0).sum()), B.SPREAD[p] * B.pip(p))
real_total = sum(r for _, _, r in allt)
sims = []
for s in range(200):
    tot = 0.0
    for p in P:
        H, L, C, A, nl, ns, n, nlong, cost = pre[p]
        valid = np.flatnonzero(~np.isnan(A[:-2]) & (A[:-2] > 0)); valid = valid[valid > 200]
        ent = rng.choice(valid, n, replace=False); sd = np.r_[np.ones(nlong), -np.ones(n - nlong)]
        ex = np.where(sd > 0, nl[ent], ns[ent])
        tot += float(np.sum((sd * (C[ex] - C[ent]) - cost) / A[ent]))
    sims.append(tot)
sims = np.array(sims)
out["random_timing_control"] = {"real_total_R_2004_2026": round(real_total, 1), "random_median": round(float(np.median(sims)), 1),
                                "random_95th": round(float(np.percentile(sims, 95)), 1),
                                "pct_random_below_real": round(float((sims < real_total).mean() * 100), 1)}
print("CONTROL", out["random_timing_control"])
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "results/batch51_ifr2_checks_2026-12-30.json"), "w"), indent=1, default=str)
