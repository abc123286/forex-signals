#!/usr/bin/env python3
"""Batch 40: Signal 3 (exact live rules) on new markets + gold/silver ratio. See PREREGISTRATION_batch40.md"""
import sys, os, json, math
import numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "research"))
CUT = "2015-01-01"
COST = {"SPY": .0002, "QQQ": .0002, "DIA": .0002, "USO": .0005, "SLV": .0002, "BTC/USD": .0010}
NEW = ["SPY", "QQQ", "DIA", "USO", "SLV", "BTC/USD"]

L = pd.read_csv(os.path.join(ROOT, "research/data/long_daily.csv.gz"))
print(L.groupby("symbol").date.agg(["min", "max", "count"]).to_string(), flush=True)


def bars(sym):
    d = L[L.symbol == sym].sort_values("date").reset_index(drop=True)
    return d.date.values, d.high.values.astype(float), d.low.values.astype(float), d.close.values.astype(float)


def atr14(h, l, c):
    tr = np.maximum(h, np.r_[c[0], c[:-1]]) - np.minimum(l, np.r_[c[0], c[:-1]])
    out = np.full(len(c), np.nan)
    if len(c) < 14: return out
    a = tr[:14].mean(); out[13] = a
    for i in range(14, len(c)): a = (a * 13 + tr[i]) / 14; out[i] = a
    return out


def stoch_smooth(h, l, c):
    k = np.full(len(c), 50.0)
    for i in range(13, len(c)):
        hh, ll = h[i - 13:i + 1].max(), l[i - 13:i + 1].min()
        k[i] = 100 * (c[i] - ll) / (hh - ll) if hh > ll else 50.0
    ks = np.full(len(c), 50.0)
    for i in range(2, len(c)): ks[i] = k[i - 2:i + 1].mean()
    return ks


def signal3(dates, h, l, c, cost_frac):
    """exact live logic: entry at signal-day close, SL 1.5 ATR, TP 3 ATR, 20-day exit, SL checked first, one trade at a time"""
    a = atr14(h, l, c); ks = stoch_smooth(h, l, c); out = []; i = 1
    while i < len(c) - 1:
        sig = 1 if (ks[i] > 20 and ks[i - 1] <= 20) else (-1 if (ks[i] < 80 and ks[i - 1] >= 80) else 0)
        if not sig or np.isnan(a[i]): i += 1; continue
        e = c[i]; sl = e - sig * 1.5 * a[i]; tp = e + sig * 3.0 * a[i]; px = None
        for n, j in enumerate(range(i + 1, len(c)), 1):
            if (l[j] <= sl) if sig > 0 else (h[j] >= sl): px = sl
            elif (h[j] >= tp) if sig > 0 else (l[j] <= tp): px = tp
            elif n >= 20: px = c[j]
            if px is not None: break
        if px is None: break                                   # still open at the end of the data
        R = (sig * (px - e) - cost_frac * e) / (1.5 * a[i])
        out.append((str(dates[i])[:10], float(R))); i = j      # next signal can come on the exit day
    return out


def summ(r):
    r = np.array(r)
    if len(r) < 3: return dict(n=int(len(r)))
    return dict(n=int(len(r)), avgR=round(float(r.mean()), 3), R=round(float(r.sum()), 1),
                t=round(float(r.mean() / r.std(ddof=1) * math.sqrt(len(r))), 2), win_pct=round(float((r > 0).mean() * 100), 1))


res = {"signal3_new_markets": {}}
allold, allnew, allr = [], [], []
for s in NEW:
    if s not in set(L.symbol): res["signal3_new_markets"][s] = "no data"; continue
    t = signal3(*bars(s), COST[s])
    o = [r for d, r in t if d < CUT]; n = [r for d, r in t if d >= CUT]
    allold += o; allnew += n; allr += o + n
    res["signal3_new_markets"][s] = {"first": t[0][0] if t else None, "2004-2014": summ(o), "2015-2026": summ(n), "all": summ(o + n)}
    print("signal3", s, json.dumps(res["signal3_new_markets"][s]), flush=True)
pos = sum(1 for s in NEW if isinstance(res["signal3_new_markets"].get(s), dict) and res["signal3_new_markets"][s]["all"].get("R", 0) > 0)
res["signal3_new_markets"]["POOLED"] = {"2004-2014": summ(allold), "2015-2026": summ(allnew), "all": summ(allr), "markets_positive": pos}
print("signal3 POOLED", json.dumps(res["signal3_new_markets"]["POOLED"]), flush=True)

# ---------------- B) gold / silver ratio ----------------
g = L[L.symbol == "GLD"].set_index("date").close.astype(float); sv = L[L.symbol == "SLV"].set_index("date").close.astype(float)
df = pd.concat([g, sv], axis=1, keys=["g", "s"]).dropna()
x = np.log(df.g) - np.log(df.s)
m = x.rolling(60).mean(); sd = x.rolling(60).std(); z = ((x - m) / sd).values
unit = x.diff().abs().rolling(14).mean().values; X = x.values; D = df.index.values
trades = []; i = 61
while i < len(X) - 1:
    d = -1 if z[i] > 2 else (1 if z[i] < -2 else 0)          # z>2: ratio high -> expect it to fall: short the ratio (buy silver, sell gold)
    if not d or np.isnan(unit[i]) or unit[i] == 0: i += 1; continue
    for n, j in enumerate(range(i + 1, len(X)), 1):
        if (z[j] <= 0 if d < 0 else z[j] >= 0) or n >= 20: break
    R = (d * (X[j] - X[i]) - 0.0004) / unit[i]
    trades.append((str(D[i])[:10], float(R))); i = j + 1
o = [r for d, r in trades if d < CUT]; n = [r for d, r in trades if d >= CUT]
res["gold_silver_ratio"] = {"first": trades[0][0] if trades else None, "2004-2014": summ(o), "2015-2026": summ(n), "all": summ(o + n)}
print("gold/silver", json.dumps(res["gold_silver_ratio"]), flush=True)
json.dump(res, open(os.path.join(ROOT, "research/results/batch40_newmarkets_2026-12-29.json"), "w"), indent=1)
