#!/usr/bin/env python3
"""Batch 38: QuantConnect Lean alpha modules on daily forex/gold. See PREREGISTRATION_batch38.md"""
import sys, os, json, math
import numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "research"))
import batch16_search as B
from batch35_spm_agents import daily, P, CUT


def ema(x, n): return pd.Series(x).ewm(span=n, adjust=False).mean().values


def rsi(c, n=14):
    d = np.diff(c, prepend=c[0]); up = pd.Series(np.maximum(d, 0)).ewm(alpha=1 / n, adjust=False).mean()
    dn = pd.Series(np.maximum(-d, 0)).ewm(alpha=1 / n, adjust=False).mean()
    return (100 - 100 / (1 + up / dn.replace(0, np.nan))).fillna(50).values


def signals(name, c):
    """returns list of (day index, direction or 0 for flat, hold days)"""
    out = []
    if name == "EmaCross":
        f, s = ema(c, 12), ema(c, 26); over = False
        for i in range(26, len(c)):
            if over and s[i] > f[i]: out.append((i, -1, 12))
            elif (not over) and f[i] > s[i]: out.append((i, 1, 12))
            over = f[i] > s[i]
    elif name == "Macd":
        m = ema(c, 12) - ema(c, 26); sig = ema(m, 9); prev = 0
        for i in range(35, len(c)):
            ns = sig[i] / c[i]; d = 1 if ns > 0.01 else (-1 if ns < -0.01 else 0)
            if d != prev: out.append((i, d, 12)); prev = d
    elif name == "Rsi":
        r = rsi(c); st = 0
        for i in range(15, len(c)):
            v = r[i]; new = st
            if v > 70: new = 2
            elif v < 30: new = 1
            elif st == 1 and v > 35: new = 0
            elif st == 2 and v < 65: new = 0
            if new != st:
                if new == 1: out.append((i, 1, 14))
                if new == 2: out.append((i, -1, 14))
            st = new
    elif name == "HistoricalReturns":
        for i in range(1, len(c)):
            d = np.sign(c[i] - c[i - 1])
            if d != 0: out.append((i, int(d), 1))
    return out


def trades(b, sigs, cost):
    C, A, ix = b.close.values, b.atr.values, b.index; rows = []; pos = None   # pos = (entry_i, dir, expiry_i)
    k = 0; sig_at = {i: (d, h) for i, d, h in sigs}
    for i in range(len(C)):
        if pos and (i >= pos[2] or (i in sig_at and sig_at[i][0] != pos[1])):
            e, d, _ = pos; rows.append((ix[e], (d * (C[i] - C[e]) - cost) / A[e])); pos = None
        if i in sig_at and sig_at[i][0] != 0 and pos is None:
            d, h = sig_at[i]; pos = (i, d, min(i + h, len(C) - 1))
        elif pos and i in sig_at and sig_at[i][0] == pos[1]:
            pos = (pos[0], pos[1], min(i + sig_at[i][1], len(C) - 1))            # same-direction insight extends it
    return rows


def summ(r):
    r = np.array(r)
    if len(r) < 3: return dict(n=int(len(r)))
    return dict(n=int(len(r)), R=round(float(r.sum()), 1), t=round(float(r.mean() / r.std(ddof=1) * math.sqrt(len(r))), 2), win_pct=round(float((r > 0).mean() * 100), 1))


res = {}
D = {p: daily(p) for p in P}
for name in ["EmaCross", "Macd", "Rsi", "HistoricalReturns"]:
    res[name] = {}; old, new = [], []
    for p in P:
        b = D[p]; rows = trades(b, signals(name, b.close.values), B.SPREAD[p] * B.pip(p))
        o = [r for t, r in rows if t < CUT]; n = [r for t, r in rows if t >= CUT]; old += o; new += n
        res[name][p] = {"2004-2014": summ(o), "2015-2026": summ(n)}
    res[name]["POOLED"] = {"2004-2014": summ(old), "2015-2026": summ(new),
                           "markets_positive_2015_2026": int(sum(1 for p in P if res[name][p]["2015-2026"].get("R", 0) > 0))}
    print(name, json.dumps(res[name]["POOLED"]), flush=True)
json.dump(res, open(os.path.join(ROOT, "research/results/batch38_qc_alphas_2026-12-29.json"), "w"), indent=1)
