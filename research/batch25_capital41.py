#!/usr/bin/env python3
"""Batch 25 A: Capital41 Core Strategy v3 and Fusion Core Strategy v4 (Pine) on 30m bars. See PREREGISTRATION_batch25."""
import sys, os, json, math
import numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "research"))
import batch16_search as B

def rma(x, n):
    return pd.Series(x).ewm(alpha=1 / n, adjust=False).mean().values

def indicators(df):
    c, h, l, v = df.c.values, df.h.values, df.l.values, df.v.values
    ema = pd.Series(c).ewm(span=50, adjust=False).mean().values
    d = np.diff(c, prepend=c[0]); up = rma(np.maximum(d, 0), 14); dn = rma(np.maximum(-d, 0), 14)
    rsi = 100 - 100 / (1 + up / np.where(dn == 0, 1e-12, dn))
    hh = pd.Series(h).rolling(14).max().values; ll = pd.Series(l).rolling(14).min().values
    rng = hh - ll; wr = np.where(rng == 0, -50.0, (hh - c) / np.where(rng == 0, 1, rng) * -100)
    pc = np.roll(c, 1); pc[0] = c[0]
    tr = np.maximum(h, pc) - np.minimum(l, pc); atr = rma(tr, 14)
    atrAvg = pd.Series(atr).rolling(20).mean().values
    volSma = pd.Series(v).rolling(50).mean().values
    tl, ts = c > ema, c < ema
    rL = (np.roll(rsi, 1) < 35) & (rsi > np.roll(rsi, 1)); rS = (np.roll(rsi, 1) > 65) & (rsi < np.roll(rsi, 1))
    wL = (np.roll(wr, 1) < -80) & (wr > np.roll(wr, 1)); wS = (np.roll(wr, 1) > -20) & (wr < np.roll(wr, 1))
    exp = (atrAvg > 0) & (atr > atrAvg * 1.1) & (volSma > 0) & (v > volSma)
    sL = tl.astype(int) + rL + wL + (exp & (rL | wL)); sS = ts.astype(int) + rS + wS + (exp & (rS | wS))
    fusion = pd.Series((sL - sS + 4) * 12.5).rolling(3).mean().values
    return dict(ema=ema, atr=atr, tl=tl, ts=ts, rL=rL, rS=rS, wL=wL, wS=wS, exp=exp, fusion=fusion)

def sim(df, I, mode, cost):
    o, h, l, c = df.o.values, df.h.values, df.l.values, df.c.values
    if mode == "core":
        LS = I["tl"] & I["rL"] & I["wL"]; SS = I["ts"] & I["rS"] & I["wS"]; stopm = 2.0
    else:
        LS = I["tl"] & I["rL"] & I["wL"] & I["exp"]; SS = I["ts"] & I["rS"] & I["wS"] & I["exp"]; stopm = 1.8
    LE = LS & ~np.roll(LS, 1); SE = SS & ~np.roll(SS, 1)
    pos = 0; e = sl = tp = risk = 0.0; t0 = 0; out = []
    n = len(c)
    def close_at(px, j):
        out.append((df.t.values[t0], (pos * (px - e) - cost) / risk))
    for i in range(60, n - 1):
        # intrabar TP/SL on bar i for an open position
        if pos != 0:
            hit = None
            if (pos == 1 and l[i] <= sl) or (pos == -1 and h[i] >= sl): hit = min(o[i], sl) if pos == 1 else max(o[i], sl)
            elif (pos == 1 and h[i] >= tp) or (pos == -1 and l[i] <= tp): hit = max(o[i], tp) if pos == 1 else min(o[i], tp)
            if hit is not None: close_at(hit, i); pos = 0
        # decisions at close of bar i -> act at open i+1
        want = 1 if LE[i] else (-1 if SE[i] else 0)
        ex = False
        if pos == 1:
            ex = (I["ts"][i] or SS[i]) if mode == "core" else (I["fusion"][i] < 50 or c[i] < I["ema"][i])
        elif pos == -1:
            ex = (I["tl"][i] or LS[i]) if mode == "core" else (I["fusion"][i] > 50 or c[i] > I["ema"][i])
        if pos != 0 and (ex or (want != 0 and want != pos)):
            close_at(o[i + 1], i + 1); pos = 0
        if want != 0 and pos == 0 and I["atr"][i] > 0:
            pos = want; e = o[i + 1]; risk = stopm * I["atr"][i]; sl = e - pos * risk; tp = e + pos * 1.5 * risk; t0 = i + 1
    return out

def bars30(t, o, h, l, c, v):
    s = pd.DataFrame({"o": o, "h": h, "l": l, "c": c, "v": v}, index=t)
    r = s.resample("30min").agg({"o": "first", "h": "max", "l": "min", "c": "last", "v": "sum"}).dropna()
    r = r.reset_index().rename(columns={"index": "t", r.index.name or "t": "t"})
    r.columns = ["t", "o", "h", "l", "c", "v"]
    return r

res = {"core": {}, "fusion": {}}
for p in B.MARKETS:
    df = pd.read_csv(os.path.join(ROOT, f"research/data/mt5_m5v/{p.replace('/', '')}_5m.csv.gz"))
    t = pd.to_datetime(df.time, utc=True)
    b = bars30(t, df.open.values, df.high.values, df.low.values, df.close.values, df.tick_volume.values)
    I = indicators(b); cost = B.SPREAD[p] * B.pip(p)
    for m in res: res[m][p] = sim(b, I, m, cost)
for sym in ("QQQ", "SPY"):
    df = pd.read_csv(os.path.join(ROOT, f"research/data/mt5_idx/{sym}_5m_server.csv"))
    t = pd.to_datetime(df.time, format="%Y.%m.%d %H:%M") - pd.Timedelta(hours=7)
    b = bars30(t, df.open.values, df.high.values, df.low.values, df.close.values, df.tick_volume.values)
    I = indicators(b)
    for m in res: res[m][sym] = sim(b, I, m, 0.03)

def st(R):
    R = np.array(R); n = len(R)
    return n, float(R.sum()) if n else 0.0, float(R.mean() / R.std(ddof=1) * math.sqrt(n)) if n > 2 else 0.0
rows = []
for m, mk in res.items():
    yr = lambda tr, a, b: [r for tt, r in tr if a <= pd.Timestamp(tt).year <= b]
    fx = [p for p in B.MARKETS]
    F = sum((yr(mk[p], 2014, 2019) for p in fx), []); C = sum((yr(mk[p], 2020, 2026) for p in fx), [])
    nf, Rf, tf = st(F); nc, Rc, tc = st(C)
    mf = sum(sum(yr(mk[p], 2014, 2019)) > 0 for p in fx); mc = sum(sum(yr(mk[p], 2020, 2026)) > 0 for p in fx)
    c1 = sum(sum(yr(mk[p], 2020, 2022)) for p in fx); c2 = sum(sum(yr(mk[p], 2023, 2026)) for p in fx)
    l3 = sum((yr(mk[p], 2024, 2026) for p in fx), [])
    idx = {s: dict(trades=len(mk[s]), R=round(sum(r for _, r in mk[s]), 1), win=round(100 * np.mean([r > 0 for _, r in mk[s]]), 1)) for s in ("QQQ", "SPY")}
    rows.append(dict(strategy=m, find_n=nf, find_R=round(Rf, 1), find_t=round(tf, 2), find_mk=int(mf), find_win=round(100 * np.mean(np.array(F) > 0), 1),
                     conf_n=nc, conf_R=round(Rc, 1), conf_t=round(tc, 2), conf_mk=int(mc), conf_win=round(100 * np.mean(np.array(C) > 0), 1),
                     last3_R=round(sum(l3), 1), PASS=bool(tf >= 3 and mf >= 6 and tc >= 2 and mc >= 6 and c1 > 0 and c2 > 0),
                     per_market_2014_2026={p: round(sum(r for _, r in mk[p]), 1) for p in fx}, stocks_2025_2026=idx))
    print(json.dumps(rows[-1]))
json.dump(rows, open(os.path.join(ROOT, "research/results/batch25_capital41_2026-12-27.json"), "w"), indent=1)
