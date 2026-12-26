#!/usr/bin/env python3
"""Batch 20: volume (VWAP reversion, volume spike), intraday AUD/NZD pairs, lead-lag, squeeze breakout
(see PREREGISTRATION_batch20.md). Usage: python3 research/batch20_test.py [--fake]"""
import sys, os, csv, gzip, json, math
from datetime import datetime, timezone
import numpy as np, pandas as pd
from numba import njit
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "research"))
import batch16_search as B

FAKE = "--fake" in sys.argv
Y = B.Y
FIND = (Y(2014), Y(2020)); SUBS = [(Y(2014), Y(2016)), (Y(2016), Y(2018)), (Y(2018), Y(2020))]
CONF = (Y(2020), Y(2027)); CSUBS = [(Y(2020), Y(2023)), (Y(2023), Y(2027))]

HAS_VOL = os.path.exists(os.path.join(ROOT, "research/data/mt5_m5v/EURUSD_5m.csv.gz"))
def load_m5v(p, seed):
    folder = "mt5_m5v" if HAS_VOL else "mt5_m5"
    with gzip.open(os.path.join(ROOT, "research/data", folder, p.replace("/", "") + "_5m.csv.gz"), "rt") as f:
        r = list(csv.reader(f))[1:]
    t = np.array([datetime.fromisoformat(x[0].replace("Z", "+00:00")).timestamp() for x in r])
    a = np.array([[float(v) for v in x[1:6 if HAS_VOL else 5]] for x in r])
    if HAS_VOL: o, h, l, c, v = a.T
    else: o, h, l, c = a.T; v = np.ones(len(t))
    if FAKE:
        rng = np.random.default_rng(seed)
        lr = np.diff(np.log(c)); sd = np.std(lr[np.abs(lr) < 10 * np.std(lr)])
        steps = rng.normal(0, sd / math.sqrt(10), (len(t), 10)); path = np.log(c[0]) + np.cumsum(steps.ravel()).reshape(len(t), 10)
        o = np.exp(np.concatenate([[np.log(c[0])], path[:-1, -1]])); h = np.maximum(o, np.exp(path.max(1)))
        l = np.minimum(o, np.exp(path.min(1))); c = np.exp(path[:, -1]); v = rng.lognormal(np.log(np.median(v) + 1), 0.6, len(t))
    return t, o, h, l, c, v

@njit
def sim(o, h, l, c, sig, sld, tpd, hold, cost):
    n = len(c); ent = np.empty(n, np.int64); R = np.empty(n); k = 0; i = 0
    while i < n - 1:
        d = sig[i]
        if d == 0 or not (sld[i] > 0):
            i += 1; continue
        e = o[i + 1]; sl = e - d * sld[i]; tp = e + d * tpd[i] if tpd[i] > 0 else 0.0
        j = i + 1; x = 0.0
        while True:
            if d == 1:
                if l[j] <= sl: x = min(o[j], sl) if j > i + 1 else sl; break
                if tpd[i] > 0 and h[j] >= tp: x = max(o[j], tp) if j > i + 1 else tp; break
            else:
                if h[j] >= sl: x = max(o[j], sl) if j > i + 1 else sl; break
                if tpd[i] > 0 and l[j] <= tp: x = min(o[j], tp) if j > i + 1 else tp; break
            if j - i >= hold or j == n - 1: x = c[j]; break
            j += 1
        ent[k] = i + 1; R[k] = (d * (x - e) - cost) / sld[i]; k += 1
        i = j
    return ent[:k], R[:k]

def tstat(x):
    x = np.asarray(x, float)
    return float(x.mean() / (x.std(ddof=1) / math.sqrt(len(x)))) if len(x) > 2 and x.std(ddof=1) > 0 else 0.0

def judge(mk, single=False):
    """mk: market -> (entry_times_seconds, results)"""
    allt = np.concatenate([v[0] for v in mk.values()]); allR = np.concatenate([v[1] for v in mk.values()])
    n, tot, avg, tt = B.stats(allt, allR, *FIND)
    subs = [round(B.stats(allt, allR, *s)[1], 1) for s in SUBS]
    pos = sum(B.stats(v[0], v[1], *FIND)[1] > 0 for v in mk.values())
    surv = avg > 0 and tt >= 3 and sum(s > 0 for s in subs) >= 2 and (single or pos >= 6)
    n2, tot2, avg2, tt2 = B.stats(allt, allR, *CONF)
    cs = [round(B.stats(allt, allR, *s)[1], 1) for s in CSUBS]
    pos2 = sum(B.stats(v[0], v[1], *CONF)[1] > 0 for v in mk.values())
    ok = surv and avg2 > 0 and tt2 >= 2 and all(s > 0 for s in cs) and (single or pos2 >= 6)
    return dict(find=dict(n=n, total=round(tot, 1), avg=round(avg, 4), t=round(tt, 2), subs=subs, markets_pos=int(pos)),
                survives_find=bool(surv),
                confirm=dict(n=n2, total=round(tot2, 1), avg=round(avg2, 4), t=round(tt2, 2), subs=cs, markets_pos=int(pos2)),
                PASS=bool(ok))

M5 = {p: load_m5v(p, 700 + i) for i, p in enumerate(B.MARKETS)}
res = {}
# ---------------- 1. volume ideas
for p, (t, o, h, l, c, v) in (M5.items() if HAS_VOL else []):
    a = B.atr(h, l, c); hr = ((t // 3600) % 24).astype(int); inhrs = (hr >= 7) & (hr <= 16)
    day = np.floor((t + 3 * 3600) / 86400).astype(np.int64)
    tp_ = (h + l + c) / 3
    df = pd.DataFrame({"pv": tp_ * v, "v": v, "day": day})
    vwap = (df.groupby("day")["pv"].cumsum() / df.groupby("day")["v"].cumsum().replace(0, np.nan)).values
    dev = (c - vwap) / a
    cost = B.SPREAD[p] * B.pip(p)
    for k in (4, 6, 8):
        sig = np.where(inhrs & (dev > k), -1.0, np.where(inhrs & (dev < -k), 1.0, 0.0))
        dist = np.abs(c - vwap)
        e, R = sim(o, h, l, c, sig, dist, dist, 48, cost)
        res.setdefault(f"V VWAP reversion k={k}", {})[p] = (t[e], R)
    vm = pd.Series(v).shift(1).rolling(50).mean().values
    hh = pd.Series(h).rolling(48).max().values; ll = pd.Series(l).rolling(48).min().values
    mid = (h + l) / 2
    for m in (3, 4):
        spike = inhrs & (v > m * vm)
        sell = spike & (h >= hh) & (c < mid); buy = spike & (l <= ll) & (c > mid)
        sig = np.where(sell, -1.0, np.where(buy, 1.0, 0.0))
        sld = np.where(sell, h + 0.1 * a - c, np.where(buy, c - (l - 0.1 * a), 0.0))
        e, R = sim(o, h, l, c, sig, sld, 1.5 * sld, 24, cost)
        res.setdefault(f"V Volume spike reversal m={m}", {})[p] = (t[e], R)
    print("volume done", p, flush=True)

# ---------------- 4. squeeze breakout (5-min and 1-hour)
def squeeze(t, o, h, l, c, cost):
    a = B.atr(h, l, c); hr = ((t // 3600) % 24).astype(int); inhrs = (hr >= 7) & (hr <= 16)
    s = pd.Series(c); ma = s.rolling(20).mean(); sd = s.rolling(20).std()
    up, lo = (ma + 2 * sd).values, (ma - 2 * sd).values
    w = (4 * sd / ma)
    q = w.rolling(500).quantile(0.10)
    sq = (w <= q).astype(float)
    recent = sq.shift(1).rolling(10).max().fillna(0).values > 0
    prev_c = np.concatenate([[np.nan], c[:-1]]); prev_up = np.concatenate([[np.nan], up[:-1]]); prev_lo = np.concatenate([[np.nan], lo[:-1]])
    buy = inhrs & recent & (c > up) & ~(prev_c > prev_up); sell = inhrs & recent & (c < lo) & ~(prev_c < prev_lo)
    sig = np.where(buy, 1.0, np.where(sell, -1.0, 0.0))
    return sim(o, h, l, c, sig, 1.5 * np.nan_to_num(a), 3.0 * np.nan_to_num(a), 24, cost)
for p, (t, o, h, l, c, v) in M5.items():
    e, R = squeeze(t, o, h, l, c, B.SPREAD[p] * B.pip(p)); res.setdefault("S Squeeze breakout 5-min", {})[p] = (t[e], R)
for i, p in enumerate(B.MARKETS):
    t, o, h, l, c = B.load(p)
    if FAKE: t, o, h, l, c = B.fake(t, c, 800 + i)
    m = t >= Y(2013)
    e, R = squeeze(t[m], o[m], h[m], l[m], c[m], B.SPREAD[p] * B.pip(p)); res.setdefault("S Squeeze breakout 1-hour", {})[p] = (t[m][e], R)
print("squeeze done", flush=True)

out = {k: judge(v) for k, v in res.items()}

# ---------------- 2. intraday AUD/NZD pairs
def pairs(tA, oA, cA, tB, oB, cB, wb, wz, maxh, costpct):
    A = pd.DataFrame({"oa": oA, "ca": cA}, index=tA); Bd = pd.DataFrame({"ob": oB, "cb": cB}, index=tB)
    df = A.join(Bd, how="inner")
    la, lb = np.log(df["ca"]), np.log(df["cb"])
    beta = la.rolling(wb).cov(lb) / lb.rolling(wb).var()
    s = la - beta * lb; z = ((s - s.rolling(wz).mean()) / s.rolling(wz).std()).values
    oa, ob, idx = df["oa"].values, df["ob"].values, df.index.values; n = len(df)
    ts, rs = [], []; i = 0
    while i < n - 2:
        if np.isnan(z[i]) or abs(z[i]) <= 2.5: i += 1; continue
        d = -1 if z[i] > 0 else 1; e = i + 1; j = e
        while j < n - 1:
            if np.isnan(z[j]) or abs(z[j]) < 0.5 or abs(z[j]) > 4.5 or j - e >= maxh: break
            j += 1
        x = min(j + 1, n - 1)
        rs.append(100 * (d * ((oa[x] / oa[e] - 1) - (ob[x] / ob[e] - 1)) - costpct)); ts.append(idx[e]); i = x
    return np.array(ts, float), np.array(rs)
cpa = B.SPREAD["AUD/USD"] * B.pip("AUD/USD") / 0.7; cpb = B.SPREAD["NZD/USD"] * B.pip("NZD/USD") / 0.62
tA, oA, hA, lA, cA = B.load("AUD/USD"); tB, oB, hB, lB, cB = B.load("NZD/USD")
if FAKE: tA, oA, hA, lA, cA = B.fake(tA, cA, 811); tB, oB, hB, lB, cB = B.fake(tB, cB, 812)
mA, mB = tA >= Y(2013), tB >= Y(2013)
ts, rs = pairs(tA[mA], oA[mA], cA[mA], tB[mB], oB[mB], cB[mB], 720, 120, 48, cpa + cpb)
out["P AUD/NZD pairs 1-hour"] = judge({"AUD/NZD": (ts, rs)}, single=True)
(tA, oA, hA, lA, cA, vA), (tB, oB, hB, lB, cB, vB) = M5["AUD/USD"], M5["NZD/USD"]
ts, rs = pairs(tA, oA, cA, tB, oB, cB, 8640, 480, 576, cpa + cpb)
out["P AUD/NZD pairs 5-min"] = judge({"AUD/NZD": (ts, rs)}, single=True)
print("pairs done", flush=True)

# ---------------- 3. lead-lag
for lead, fol in (("EUR/USD", "GBP/USD"), ("GBP/USD", "EUR/USD"), ("XAU/USD", "AUD/USD"), ("AUD/USD", "NZD/USD")):
    tL, oL, hL, lL, cL, _ = M5[lead]; tF, oF, hF, lF, cF, _ = M5[fol]
    L = pd.DataFrame({"cl": cL}, index=tL); F = pd.DataFrame({"o": oF, "h": hF, "l": lF, "c": cF}, index=tF)
    df = F.join(L, how="inner"); t = df.index.values.astype(float)
    o, h, l, c = (df[k].values for k in ("o", "h", "l", "c"))
    mL = np.log(df["cl"] / df["cl"].shift(3)); mF = np.log(df["c"] / df["c"].shift(3))
    sL = mL.rolling(500).std(); sF = mF.rolling(500).std()
    hr = ((t // 3600) % 24).astype(int); inhrs = (hr >= 7) & (hr <= 16)
    strong = (mL.abs() > 2 * sL).values
    lag = ((mF * np.sign(mL) / sF) < 0.5 * (mL.abs() / sL)).values
    sig = np.where(inhrs & strong & lag, np.sign(mL.fillna(0).values), 0.0)
    a = B.atr(h, l, c)
    e, R = sim(o, h, l, c, sig, 1.5 * np.nan_to_num(a), np.zeros(len(c)), 6, B.SPREAD[fol] * B.pip(fol))
    out[f"L Lead-lag {lead} -> {fol}"] = judge({fol: (t[e], R)}, single=True)
print("lead-lag done", flush=True)

tag = ("FAKE" if FAKE else "REAL") + ("" if HAS_VOL else "_novolume")
print("RESULT", tag, "variants", len(out), "survive find", sum(v["survives_find"] for v in out.values()), "PASS", sum(v["PASS"] for v in out.values()))
for k, v in out.items(): print(json.dumps({"variant": k, **v}))
json.dump(out, open(os.path.join(ROOT, f"research/results/batch20_{tag}_2026-12-26.json"), "w"), indent=1)
