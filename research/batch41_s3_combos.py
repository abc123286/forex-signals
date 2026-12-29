#!/usr/bin/env python3
"""Batch 41: Signal 3 + filters (trend, no currency overlap, break-even, calm/volatile). See PREREGISTRATION_batch41.md"""
import sys, os, json, math
import numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "research"))
import batch16_search as B
P = ["XAU/USD", "EUR/USD", "GBP/USD", "USD/JPY", "AUD/USD", "NZD/USD", "USD/CAD", "USD/CHF", "EUR/GBP", "EUR/JPY"]
CUT = pd.Timestamp("2015-01-01")


def daily(p):
    d = pd.read_csv(os.path.join(ROOT, f"research/data/combined/{p.replace('/', '')}_1h.csv.gz"))
    t = pd.to_datetime(d.time, utc=True); secs = (t - pd.Timestamp("1970-01-01", tz="UTC")).dt.total_seconds()
    k = ((secs + 3 * 3600) // 86400).astype(int)
    g = d.assign(k=k.values).groupby("k").agg(high=("high", "max"), low=("low", "min"), close=("close", "last"), n=("close", "size"))
    g = g[g.n >= 4].copy(); g["day"] = pd.to_datetime(g.index * 86400, unit="s")
    h, l, c = g.high.values, g.low.values, g.close.values
    tr = np.maximum(h, np.r_[c[0], c[:-1]]) - np.minimum(l, np.r_[c[0], c[:-1]])
    def wilder(n):
        out = np.full(len(c), np.nan); a = tr[:n].mean(); out[n - 1] = a
        for i in range(n, len(c)): a = (a * (n - 1) + tr[i]) / n; out[i] = a
        return out
    g["atr"] = wilder(14); g["atr100"] = wilder(100); g["sma200"] = pd.Series(c).rolling(200).mean().values
    k_ = np.full(len(c), 50.0)
    for i in range(13, len(c)):
        hh, ll = h[i - 13:i + 1].max(), l[i - 13:i + 1].min(); k_[i] = 100 * (c[i] - ll) / (hh - ll) if hh > ll else 50.0
    ks = np.full(len(c), 50.0)
    for i in range(2, len(c)): ks[i] = k_[i - 2:i + 1].mean()
    sig = np.zeros(len(c), int)
    for i in range(1, len(c)):
        if ks[i] > 20 and ks[i - 1] <= 20: sig[i] = 1
        elif ks[i] < 80 and ks[i - 1] >= 80: sig[i] = -1
    g["sig"] = sig
    return g.reset_index(drop=True)


D = {p: daily(p) for p in P}
CUR = {p: set(p.split("/")) for p in P}


def run(variant):
    # events: every (day, pair, row index); process in day order so V2 can see open trades
    days = sorted(set().union(*[set(D[p].day) for p in P]))
    idx = {p: {d: i for i, d in enumerate(D[p].day)} for p in P}
    open_tr = {}; trades = []
    for day in days:
        # 1) update open trades with this day's bar
        for p in list(open_tr):
            i = idx[p].get(day)
            if i is None: continue
            tr = open_tr[p]; g = D[p]; s = tr["side"]; h, l, c = g.high[i], g.low[i], g.close[i]
            tr["n"] += 1; px = None
            if (l <= tr["sl"]) if s > 0 else (h >= tr["sl"]): px = tr["sl"]
            elif (h >= tr["tp"]) if s > 0 else (l <= tr["tp"]): px = tr["tp"]
            elif tr["n"] >= 20: px = c
            if px is not None:
                R = (s * (px - tr["e"]) - tr["cost"]) / tr["risk"]
                trades.append((tr["day"], p, R)); del open_tr[p]; continue
            if variant == "V3" and not tr["be"] and ((h >= tr["e"] + tr["risk"]) if s > 0 else (l <= tr["e"] - tr["risk"])):
                tr["be"] = True; tr["sl"] = tr["e"]                       # active from the next day
        # 2) new signals at this day's close
        for p in P:
            i = idx[p].get(day)
            if i is None or p in open_tr: continue
            g = D[p]; s = g.sig[i]; a = g.atr[i]
            if not s or np.isnan(a): continue
            if variant == "V1" and (np.isnan(g.sma200[i]) or (s > 0 and g.close[i] <= g.sma200[i]) or (s < 0 and g.close[i] >= g.sma200[i])): continue
            if variant == "V2" and any(CUR[p] & CUR[q] for q in open_tr): continue
            if variant in ("V4a", "V4b"):
                if np.isnan(g.atr100[i]): continue
                calm = a / g.atr100[i] < 1.0
                if (variant == "V4a") != calm: continue
            e = g.close[i]
            open_tr[p] = dict(side=s, e=e, sl=e - s * 1.5 * a, tp=e + s * 3.0 * a, risk=1.5 * a, n=0, be=False,
                              day=day, cost=B.SPREAD[p] * B.pip(p))
    return trades


def stats(tr):
    if not tr: return dict(n=0)
    tr = sorted(tr); r = np.array([x[2] for x in tr]); cum = np.cumsum(r); dd = float((np.maximum.accumulate(cum) - cum).max())
    streak = best = 0
    for x in r:
        streak = streak + 1 if x < 0 else 0; best = max(best, streak)
    return dict(n=int(len(r)), avgR=round(float(r.mean()), 4), R=round(float(r.sum()), 1),
                t=round(float(r.mean() / r.std(ddof=1) * math.sqrt(len(r))), 2), max_drawdown_R=round(dd, 1),
                longest_losing_streak=int(best), win_pct=round(float((r > 0).mean() * 100), 1))


res = {}
for v in ["BASE", "V1", "V2", "V3", "V4a", "V4b"]:
    t = run(v); old = [x for x in t if x[0] < CUT]; new = [x for x in t if x[0] >= CUT]
    res[v] = {"2004-2014": stats(old), "2015-2026": stats(new), "all": stats(t)}
    print(v, json.dumps(res[v]["2004-2014"]), "|", json.dumps(res[v]["2015-2026"]), flush=True)
b_old, b_new = res["BASE"]["2004-2014"], res["BASE"]["2015-2026"]
for v in ["V1", "V2", "V3", "V4a", "V4b"]:
    o, n = res[v]["2004-2014"], res[v]["2015-2026"]
    s1 = o["avgR"] > b_old["avgR"] and o["max_drawdown_R"] <= 1.10 * b_old["max_drawdown_R"]
    s2 = s1 and n["avgR"] > b_new["avgR"] and n["max_drawdown_R"] <= b_new["max_drawdown_R"] and n["avgR"] > 0
    res[v]["stage1_pass"] = bool(s1); res[v]["stage2_pass"] = bool(s2)
    print(v, "stage1", s1, "stage2", s2)
json.dump(res, open(os.path.join(ROOT, "research/results/batch41_s3_combos_2026-12-29.json"), "w"), indent=1)
