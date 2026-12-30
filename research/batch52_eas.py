#!/usr/bin/env python3
"""Batch 52: EA31337 strategies (core rules), geraked/metatrader5 EAs, FvgGold. See PREREGISTRATION_batch52.md.
Usage: python3 batch52_eas.py ea31337|geraked|grid|fvg|all"""
import sys, os, json, math
import numpy as np, pandas as pd, talib
from numba import njit
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "research"))
import batch16_search as B
P = ["XAU/USD", "EUR/USD", "GBP/USD", "USD/JPY", "AUD/USD", "NZD/USD", "USD/CAD", "USD/CHF", "EUR/GBP", "EUR/JPY"]
CUT_H = pd.Timestamp("2015-01-01", tz="UTC"); CUT_M = pd.Timestamp("2020-01-01", tz="UTC")
_c = {}


def bars(p, tf):
    if (p, tf) in _c: return _c[(p, tf)]
    if tf in ("m5", "m15"):
        d = pd.read_csv(os.path.join(ROOT, f"research/data/mt5_m5v/{p.replace('/', '')}_5m.csv.gz"))
    else:
        d = pd.read_csv(os.path.join(ROOT, f"research/data/combined/{p.replace('/', '')}_1h.csv.gz"))
    d.index = pd.to_datetime(d.time, utc=True); d = d[["open", "high", "low", "close"]]
    rule = {"m15": "15min", "h3": "3h", "h4": None}.get(tf)
    if tf == "h4":
        ny = d.index.tz_convert("America/New_York") + pd.Timedelta(hours=7)
        key = ny.floor("4h").tz_localize(None)
        d = d.groupby(key).agg({"open": "first", "high": "max", "low": "min", "close": "last"})
        d.index = pd.DatetimeIndex(d.index).tz_localize("UTC")
    elif rule:
        d = d.resample(rule).agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    d = d.copy(); d["atr"] = talib.ATR(d.high.values, d.low.values, d.close.values, 14)
    _c[(p, tf)] = d
    return d


# ---------------------------------------------------------------- generic simulator
@njit(cache=True)
def sim(O, H, L, C, sig, slp, tpp, exL, exS, den, cost, trail, maxbars, close_on_profit):
    n = len(C); ei = np.empty(n, np.int64); rr = np.empty(n); k = 0
    pos = 0; e = 0.0; sl = 0.0; tp = np.nan; pd0 = 0.0; dd = 0.0; ib = 0
    for i in range(n):
        if pos != 0:
            px = np.nan
            if pos > 0:
                if L[i] <= sl: px = min(sl, O[i])
                elif not np.isnan(tp) and H[i] >= tp: px = max(tp, O[i])
            else:
                if H[i] >= sl: px = max(sl, O[i])
                elif not np.isnan(tp) and L[i] <= tp: px = min(tp, O[i])
            if np.isnan(px):
                ex = exL[i] if pos > 0 else exS[i]
                if ex and (not close_on_profit or pos * (C[i] - e) - cost > 0): px = C[i]
            if np.isnan(px) and maxbars > 0 and i - ib >= maxbars: px = C[i]
            if not np.isnan(px):
                ei[k] = ib; rr[k] = (pos * (px - e) - cost) / dd; k += 1; pos = 0
                continue
            if trail > 0:
                if pos > 0:
                    ns = e + (H[i] - e) - trail * pd0
                    if ns >= e and ns > sl: sl = ns
                else:
                    ns = e - (e - L[i]) + trail * pd0
                    if ns <= e and ns < sl: sl = ns
        if pos == 0 and sig[i] != 0 and not np.isnan(slp[i]):
            s = sig[i]; e = C[i]; sl = slp[i]; tp = tpp[i]; pd0 = abs(e - sl)
            if pd0 <= 0 or (s > 0 and sl >= e) or (s < 0 and sl <= e): continue
            dd = den[i] if not np.isnan(den[i]) else pd0
            if not dd > 0: continue
            pos = s; ib = i
    return ei[:k], rr[:k]


def summ(r):
    r = np.array(r)
    if len(r) < 3: return dict(n=int(len(r)), R=round(float(r.sum()), 1) if len(r) else 0)
    return dict(n=int(len(r)), R=round(float(r.sum()), 1), avgR=round(float(r.mean()), 3),
                t=round(float(r.mean() / r.std(ddof=1) * math.sqrt(len(r))), 2), win_pct=round(float((r > 0).mean() * 100), 1))


def evaluate(name, fn, cut, markets=P, quiet=False):
    per = {}; old, new = [], []
    for p in markets:
        tr = fn(p)
        o_ = [r for t, r in tr if t < cut]; n_ = [r for t, r in tr if t >= cut]
        per[p] = {"early": summ(o_), "late": summ(n_)}; old += o_; new += n_
    pos = sum(1 for p in markets if per[p]["late"].get("R", 0) > 0)
    PO = {"early": summ(old), "late": summ(new), "markets_positive_late": pos}
    PO["passes"] = bool(PO["late"].get("t", 0) >= 2 and pos >= min(6, len(markets)) and PO["early"].get("R", 0) > 0)
    per["POOLED"] = PO
    if not quiet:
        print(f"{name:26s} early {PO['early'].get('R')!s:>9}R (n {PO['early'].get('n')}) | late {PO['late'].get('R')!s:>9}R "
              f"t {PO['late'].get('t')!s:>6} win {PO['late'].get('win_pct')}% pos {pos}/{len(markets)} {'PASS' if PO['passes'] else ''}", flush=True)
    return per


def run_sig(d, buy, sell, slp, tpp, exL, exS, den, cost, trail=0.0, maxbars=0, cop=False):
    sig = np.where(buy, 1, np.where(sell, -1, 0)).astype(np.int64)
    sig[:2] = 0
    f = lambda x: np.nan_to_num(np.asarray(x, float), nan=np.nan)
    ei, rr = sim(d.open.values, d.high.values, d.low.values, d.close.values, sig, f(slp), f(tpp),
                 np.asarray(exL, bool), np.asarray(exS, bool), f(den), cost, trail, maxbars, cop)
    idx = d.index
    return [(idx[i], r) for i, r in zip(ei, rr)]


# ---------------------------------------------------------------- helpers in EA31337 style
def bk(x, k):
    x = np.asarray(x, float); o = np.full_like(x, np.nan)
    if k == 0: return x.copy()
    o[k:] = x[:-k]; return o


def inc(x, rows, s=0):
    r = np.ones(len(x), bool)
    for j in range(rows): r &= bk(x, s + j) > bk(x, s + j + 1)
    return r


def dec(x, rows, s=0):
    r = np.ones(len(x), bool)
    for j in range(rows): r &= bk(x, s + j) < bk(x, s + j + 1)
    return r


def chpct(x, s, cnt):
    v0, v1 = bk(x, s), bk(x, s + cnt)
    with np.errstate(all="ignore"):
        ch = np.where((v0 == 0) | (v1 == 0), np.where((v0 == 0) & (v1 == 0), 0.0, 1.0), v0 / v1 - 1)
    return ch * 100


def incpct(x, p, s=0, cnt=1): return chpct(x, s, cnt) > p
def decpct(x, p, s=0, cnt=1): return chpct(x, s, cnt) < p


def lwma(x, n): return talib.WMA(np.asarray(x, float), n)


def ea31337(name, d, pipsz):
    O, H, L, C = d.open.values, d.high.values, d.low.values, d.close.values
    typ = (H + L + C) / 3; med = (H + L) / 2; wtd = (H + L + 2 * C) / 4
    if name == "RSI":
        r = talib.RSI(wtd, 16); lv = 24
        return (r < 50 - lv) & inc(r, 1) & incpct(r, lv / 10, 0, 2), (r > 50 + lv) & dec(r, 1) & decpct(r, lv / 10, 0, 2)
    if name == "CCI":
        c = talib.CCI(H, L, C, 20); return (c < -90) & inc(c, 2), (c > 90) & dec(c, 2)
    if name == "Stochastic":
        k, s = talib.STOCH(H, L, C, fastk_period=8, slowk_period=3, slowk_matype=1, slowd_period=12, slowd_matype=1); lv = 24
        mn = np.fmin.reduce([bk(k, j) for j in range(4)]); mx = np.fmax.reduce([bk(k, j) for j in range(4)])
        b = (mn < 50 - lv) & (s < k) & inc(k, 1) & inc(s, 1) & incpct(s, lv / 10, 0, 3)
        se = (mx > 50 + lv) & (s > k) & dec(k, 1) & dec(s, 1) & decpct(s, lv / 10, 0, 3)
        return b, se
    if name == "WPR":
        w = talib.WILLR(H, L, C, 18); lv = 40
        mn = np.fmin.reduce([bk(w, j) for j in range(4)]); mx = np.fmax.reduce([bk(w, j) for j in range(4)])
        return ((w > -50 - lv) & (mn < -50 - lv) & inc(w, 1) & incpct(w, lv / 10, 0, 3),
                (w < -50 + lv) & (mx > -50 + lv) & dec(w, 1) & decpct(w, lv / 10, 0, 3))
    if name == "DeMarker":
        dmx = np.maximum(H - bk(H, 1), 0); dmn = np.maximum(bk(L, 1) - L, 0)
        a, b2 = talib.SMA(np.nan_to_num(dmx), 23), talib.SMA(np.nan_to_num(dmn), 23)
        with np.errstate(all="ignore"): dm = a / (a + b2)
        return (dm < 0.3) & inc(dm, 2), (dm > 0.7) & dec(dm, 2)
    if name == "Bands":
        up, mid, lo = talib.BBANDS(O, 24, 1.0, 1.0)
        ch = chpct(mid, 0, 1)
        lowest = np.fmin.reduce([bk(L, j) for j in range(3)]); highest = np.fmin.reduce([bk(H, j) for j in range(3)])
        b = (lowest < np.fmax.reduce([bk(lo, j) for j in range(3)])) & (ch > 0) & (mid > bk(mid, 2))
        s = (highest > np.fmin.reduce([bk(up, j) for j in range(3)])) & (ch < 0) & (mid < bk(mid, 2))
        return b, s
    if name == "Envelopes":
        m = talib.EMA(O, 20); up, lo = m * 1.001, m * 0.999
        lowest = np.fmin.reduce([bk(L, j) for j in range(3)]); highest = np.fmin.reduce([bk(H, j) for j in range(3)])
        return ((lowest < np.fmax.reduce([bk(lo, j) for j in range(3)])) & incpct(up, 0.001, 0, 3),
                (highest > np.fmin.reduce([bk(up, j) for j in range(3)])) & decpct(up, -0.001, 0, 3))
    if name == "MACD":
        m = talib.EMA(O, 6) - talib.EMA(O, 34); s = talib.SMA(np.nan_to_num(m), 10)   # MT5 iMACD: SMA signal line
        return (s > m) & inc(s, 2) & incpct(m, 2, 0, 3), (s < m) & dec(s, 2) & decpct(m, -2, 0, 3)
    if name == "ADX":
        a = talib.ADX(H, L, C, 16); pdi = talib.PLUS_DI(H, L, C, 16); mdi = talib.MINUS_DI(H, L, C, 16)
        return (mdi < pdi) & incpct(a, 2, 0, 3), (mdi > pdi) & decpct(a, -2, 0, 3)
    if name == "SAR":
        s = talib.SAR(H, L, 0.011, 0.1)
        return (bk(s, 2) > s) & inc(s, 1) & decpct(s, -0.11, 0, 2), (bk(s, 2) < s) & dec(s, 1) & incpct(s, 0.11, 0, 2)
    if name == "Alligator":
        jaw, teeth, lips = bk(lwma(typ, 30), 6), bk(lwma(typ, 6), 4), bk(lwma(typ, 4), 2)
        J, T, Li = bk(jaw, 2), bk(teeth, 2), bk(lips, 2); lp = 4 * pipsz
        b = (Li > T + lp) & (T > J + lp)
        b &= (bk(Li, 1) > bk(Li, 2)) & (bk(T, 1) > bk(T, 2)) & (bk(J, 1) > bk(J, 2)) & (Li > bk(Li, 2)) & (bk(Li, 2) <= bk(T, 2))
        s = (Li < T - lp) & (T < J - lp)
        s &= (bk(Li, 1) < bk(Li, 2)) & (bk(T, 1) < bk(T, 2)) & (bk(J, 1) < bk(J, 2)) & (Li < bk(Li, 2)) & (bk(Li, 2) >= bk(T, 2))
        return b, s
    if name == "Ichimoku":
        hh = lambda n: talib.MAX(H, n); ll = lambda n: talib.MIN(L, n)
        tk = (hh(30) + ll(30)) / 2; kj = (hh(10) + ll(10)) / 2; sa = bk((tk + kj) / 2, 10); sb = bk((hh(30) + ll(30)) / 2, 10)
        t1, k1, a1, b1 = bk(tk, 1), bk(kj, 1), bk(sa, 1), bk(sb, 1)
        return ((t1 > k1) & (bk(tk, 3) < bk(kj, 3)) & (a1 > b1) & incpct(tk, 0.001, 0, 3),
                (t1 < k1) & (bk(tk, 3) > bk(kj, 3)) & (a1 < b1) & decpct(tk, -0.001, 0, 3))
    if name == "Momentum":
        m = talib.ROCR100(C, 12); return inc(m, 2) & incpct(m, 0, 0, 2), dec(m, 2) & decpct(m, 0, 0, 2)
    if name == "Awesome":
        ao = talib.SMA(med, 5) - talib.SMA(med, 34)
        return (ao < 0) & inc(ao, 2) & incpct(ao, 0, 0, 3), (ao > 0) & dec(ao, 2) & decpct(ao, 0, 0, 3)
    if name == "OsMA":
        mm = talib.EMA(O, 14) - talib.EMA(O, 30); h = mm - talib.SMA(np.nan_to_num(mm), 12)   # MT5 iOsMA
        return (bk(h, 2) < 0) & inc(h, 2) & incpct(h, 100, 0, 2), (bk(h, 2) > 0) & dec(h, 2) & decpct(h, -100, 0, 2)
    if name == "RVI":
        co, hl = C - O, H - L
        num = (co + 2 * bk(co, 1) + 2 * bk(co, 2) + bk(co, 3)) / 6; den = (hl + 2 * bk(hl, 1) + 2 * bk(hl, 2) + bk(hl, 3)) / 6
        with np.errstate(all="ignore"): m = talib.SMA(np.nan_to_num(num), 22) / talib.SMA(np.nan_to_num(den), 22)
        sg = (m + 2 * bk(m, 1) + 2 * bk(m, 2) + bk(m, 3)) / 6; lv = 0.05
        return ((sg > m) & (m < -lv) & (sg < -lv) & incpct(sg, lv * 10, 0, 2),
                (sg < m) & (m > lv) & (sg > lv) & decpct(sg, -lv * 10, 0, 2))
    if name == "MA":
        m = lwma(C, 26); lp = 0.2 * pipsz
        mx4 = np.fmax.reduce([bk(m, j) for j in range(4)]); mn4 = np.fmin.reduce([bk(m, j) for j in range(4)])
        b = (m >= O + lp) & ((bk(m, 1) < bk(O, 1)) | (bk(m, 2) < bk(O, 2))) & inc(m, 1) & (m == mx4)
        s = (m <= O - lp) & ((bk(m, 1) > bk(O, 1)) | (bk(m, 2) > bk(O, 2))) & dec(m, 1) & (m == mn4)
        return b, s
    if name == "DEMA":
        m = talib.DEMA(C, 25); return inc(m, 1) & incpct(m, 0.07, 0, 3), dec(m, 1) & decpct(m, -0.07, 0, 3)
    if name == "Fractals":   # confirmed fractal 2 bars ago (the EA's shift-0 fractal is never final)
        lo = (bk(L, 2) < bk(L, 3)) & (bk(L, 2) < bk(L, 4)) & (bk(L, 2) < bk(L, 1)) & (bk(L, 2) < L)
        hi = (bk(H, 2) > bk(H, 3)) & (bk(H, 2) > bk(H, 4)) & (bk(H, 2) > bk(H, 1)) & (bk(H, 2) > H)
        return lo, hi
    if name in ("BearsPower", "BullsPower"):
        e = talib.EMA(C, 30); x = (L - e) if name == "BearsPower" else (H - e)
        return (x > 0) & inc(x, 2) & incpct(x, 300, 0, 3), (x < 0) & dec(x, 2) & decpct(x, -300, 0, 3)
    raise KeyError(name)


EA_NAMES = ["RSI", "CCI", "Stochastic", "WPR", "DeMarker", "Bands", "Envelopes", "MACD", "ADX", "SAR", "Alligator",
            "Ichimoku", "Momentum", "Awesome", "OsMA", "RVI", "MA", "DEMA", "Fractals", "BearsPower", "BullsPower"]


def ea_trades(name, p, tf, cost_mult=1.0, shuffle=None):
    d = bars(p, tf); b, s = ea31337(name, d, B.pip(p))
    b = np.nan_to_num(b).astype(bool); s = np.nan_to_num(s).astype(bool) & ~b
    if shuffle is not None:   # random-timing control: same number of entries, random bars
        rng = np.random.default_rng(shuffle); m = b | s; k = m.sum(); n = len(m)
        pick = rng.choice(n, k, replace=False); b2 = np.zeros(n, bool); s2 = np.zeros(n, bool)
        dirs = rng.random(k) < (b.sum() / max(k, 1)); b2[pick[dirs]] = True; s2[pick[~dirs]] = True; b, s = b2, s2
    A = d.atr.values; C = d.close.values
    slp = np.where(b, C - 2 * A, np.where(s, C + 2 * A, np.nan))
    return run_sig(d, b, s, slp, np.full(len(C), np.nan), s, b, A, B.SPREAD[p] * B.pip(p) * cost_mult, maxbars=30)


# ---------------------------------------------------------------- geraked EAs
def ha(d):
    O, H, L, C = d.open.values, d.high.values, d.low.values, d.close.values
    hc = (O + H + L + C) / 4; ho = np.empty_like(hc); ho[0] = (O[0] + C[0]) / 2
    for i in range(1, len(hc)): ho[i] = (ho[i - 1] + hc[i - 1]) / 2
    return ho, hc


def utbot(C, A, coef):
    n = len(C); c1 = np.zeros(n); bull = np.zeros(n, bool)
    for i in range(1, n):
        if np.isnan(A[i]): c1[i] = C[i]; continue
        loss = A[i] * coef
        t1 = C[i] - loss if C[i] > c1[i - 1] else C[i] + loss
        t2 = min(c1[i - 1], C[i] + loss) if (C[i] < c1[i - 1] and C[i - 1] < c1[i - 1]) else t1
        c1[i] = max(c1[i - 1], C[i] - loss) if (C[i] > c1[i - 1] and C[i - 1] > c1[i - 1]) else t2
        bull[i] = C[i] > c1[i] and C[i - 1] <= c1[i - 1]
    bear = np.zeros(n, bool)
    bear[1:] = (C[1:] < c1[1:]) & (C[:-1] >= c1[:-1])
    return bull, bear


def geraked(name, p, tf, cost_mult=1.0, parts=False):
    d = bars(p, tf); O, H, L, C = d.open.values, d.high.values, d.low.values, d.close.values; n = len(C)
    pt = B.pip(p) / 10; nanr = np.full(n, np.nan); F = np.zeros(n, bool)
    cost = B.SPREAD[p] * B.pip(p) * cost_mult
    trail = 0.5; exL = exS = F; cop = False; tpc = 1.0
    if name == "BBRSI":
        bu, bm, bl = talib.BBANDS(C, 500, 2, 2); r = talib.RSI(C, 7)
        b = (bk(r, 1) < 30) & (bk(C, 1) < bk(bl, 1)) & (r > 30) & (C > bl) & (r < 50) & (C < bm)
        s = (bk(r, 1) > 70) & (bk(C, 1) > bk(bu, 1)) & (r < 70) & (C < bu) & (r > 50) & (C > bm)
        sl = np.where(b, bl - 0.9 * (bm - bl), np.where(s, bu + 0.9 * (bu - bm), np.nan)); tpc = 1.0
    elif name == "3MAF":
        m1, m2, m3 = talib.EMA(C, 60), talib.EMA(C, 350), talib.EMA(C, 600)
        lf = (bk(L, 1) < bk(L, 2)) & (bk(L, 1) < bk(L, 3)) & (bk(L, 1) < L)
        uf = (bk(H, 1) > bk(H, 2)) & (bk(H, 1) > bk(H, 3)) & (bk(H, 1) > H)
        b = (m1 > m2) & (m2 > m3) & (L > m3) & (L < m1) & lf
        s = (m3 > m2) & (m2 > m1) & (H < m3) & (H > m1) & uf
        sl = np.where(b, np.where(L > m2, m2, m3), np.where(s, np.where(H < m2, m2, m3), np.nan))
        ok = np.abs(C - sl) >= 100 * pt; b &= ok; s &= ok; tpc = 1.5
    elif name == "2MACDSTO":
        M1 = talib.EMA(C, 13) - talib.EMA(C, 21); M2 = talib.EMA(C, 34) - talib.EMA(C, 144)
        k, dd = talib.STOCH(H, L, C, fastk_period=7, slowk_period=3, slowk_matype=0, slowd_period=3, slowd_matype=0)
        b = (bk(M2, 1) > 0) & (bk(M1, 1) < 0) & (bk(k, 1) < 20) & (bk(k, 1) <= bk(dd, 1)) & (k > dd)
        s = (bk(M2, 1) < 0) & (bk(M1, 1) > 0) & (bk(k, 1) > 80) & (bk(k, 1) >= bk(dd, 1)) & (k < dd)
        sl = np.where(b, talib.MIN(L, 7) - 60 * pt, np.where(s, talib.MAX(H, 7) + 60 * pt, np.nan)); tpc = 1.0
    elif name == "CEZLSMA":
        ho, hc = ha(d); tr = talib.TRANGE(H, L, C) * 0.75
        n_ = len(C); dirv = np.ones(n_, int); ls = np.full(n_, np.nan); ss = np.full(n_, np.nan)
        for i in range(2, n_):
            l2 = hc[i - 1] - tr[i - 1]; s2 = hc[i - 1] + tr[i - 1]
            ls[i] = max(hc[i] - tr[i], l2) if hc[i - 1] > l2 else hc[i] - tr[i]
            ss[i] = min(hc[i] + tr[i], s2) if hc[i - 1] < s2 else hc[i] + tr[i]
            dirv[i] = 1 if hc[i] > s2 else -1 if hc[i] < l2 else dirv[i - 1]
        cb = (dirv == 1) & (bk(dirv, 1) == -1); cs = (dirv == -1) & (bk(dirv, 1) == 1)
        b2 = talib.LINEARREG(hc, 50); zl = 2 * b2 - talib.LINEARREG(np.nan_to_num(b2, nan=hc[0]), 50)
        b = cb & (hc > zl); s = cs & (hc < zl)
        sl = np.where(b, ls - 650 * pt, np.where(s, ss + 650 * pt, np.nan)); tpc = 0
        exL = (bk(hc, 1) >= bk(zl, 1)) & (hc < zl); exS = (bk(hc, 1) <= bk(zl, 1)) & (hc > zl); cop = True
    elif name == "LRCUTB":
        lo_, lc = talib.LINEARREG(O, 11), talib.LINEARREG(C, 11); ls_ = talib.SMA(np.nan_to_num(lc), 7)
        bull, bear = utbot(C, talib.TRANGE(H, L, C), 2.0)
        ub = bull | bk(bull, 1).astype(bool) | bk(bull, 2).astype(bool)
        ue = bear | bk(bear, 1).astype(bool) | bk(bear, 2).astype(bool)
        b = (lc > lo_) & (lc > ls_) & ub; s = (lc < lo_) & (lc < ls_) & ue
        sl = np.where(b, talib.MIN(L, 10) - 100 * pt, np.where(s, talib.MAX(H, 10) + 100 * pt, np.nan)); tpc = 1.0
    else:
        raise KeyError(name)
    b = np.nan_to_num(b).astype(bool); s = np.nan_to_num(s).astype(bool) & ~b
    tp = np.where(np.isnan(sl), np.nan, C + tpc * (C - sl)) if tpc > 0 else nanr
    if parts: return d, b, s, sl
    return run_sig(d, b, s, sl, tp, exL, exS, nanr, cost, trail=trail, cop=cop)


GER = {"BBRSI": ("m5", "XAU/USD"), "3MAF": ("m15", "USD/CAD"), "2MACDSTO": ("h3", "NZD/USD"),
       "CEZLSMA": ("m15", "AUD/USD"), "LRCUTB": ("m15", "AUD/USD")}   # LRCUTB author used AUDCAD (we don't have it)


# ---------------------------------------------------------------- grid mode (as shipped)
@njit(cache=True)
def grid_sim(L, H, C, sig, pdist, cost, mult, maxlvl, trail):
    """first lot = 1. add 1.1x lots every pdist against, basket TP = +1 x pdist (profit of first lot) after costs.
    single position: trailing stop as checkForTrail. Returns entry idx, R per basket, worst floating R per basket, levels."""
    n = len(C); ei = np.empty(n, np.int64); rr = np.empty(n); fl = np.empty(n); lv = np.empty(n, np.int64); k = 0
    pos = 0; nl = 0; prices = np.zeros(64); vols = np.zeros(64); pd0 = 0.0; sl = np.nan; worst = 0.0; ib = 0
    for i in range(n):
        if pos != 0:
            adv = L[i] if pos > 0 else H[i]; fav = H[i] if pos > 0 else L[i]
            # single position trailing stop
            if nl == 1 and not np.isnan(sl) and ((pos > 0 and adv <= sl) or (pos < 0 and adv >= sl)):
                r = (pos * (sl - prices[0]) - cost) / pd0
                ei[k] = ib; rr[k] = r; fl[k] = worst; lv[k] = nl; k += 1; pos = 0; continue
            # grid adds
            while nl < maxlvl and ((pos > 0 and adv <= prices[nl - 1] - pd0) or (pos < 0 and adv >= prices[nl - 1] + pd0)):
                prices[nl] = prices[nl - 1] - pos * pd0; vols[nl] = vols[nl - 1] * mult; nl += 1; sl = np.nan
            V = 0.0; S = 0.0
            for j in range(nl): V += vols[j]; S += vols[j] * prices[j]
            avg = S / V
            f = (pos * (adv - avg) * V - cost * V) / pd0
            if f < worst: worst = f
            if nl > 1:
                tpx = avg + pos * (pd0 + cost * V) / V
                if (pos > 0 and fav >= tpx) or (pos < 0 and fav <= tpx):
                    ei[k] = ib; rr[k] = 1.0; fl[k] = worst; lv[k] = nl; k += 1; pos = 0; continue
            else:
                ns = prices[0] + pos * (abs(fav - prices[0]) - trail * pd0) if pos * (fav - prices[0]) > 0 else np.nan
                if not np.isnan(ns) and pos * (ns - prices[0]) >= 0 and (np.isnan(sl) or pos * (ns - sl) > 0): sl = ns
        if pos == 0 and sig[i] != 0 and pdist[i] > 0:
            pos = sig[i]; nl = 1; prices[0] = C[i]; vols[0] = 1.0; pd0 = pdist[i]; sl = np.nan; worst = 0.0; ib = i
    if pos != 0:   # still open at the end: mark to market
        V = 0.0; S = 0.0
        for j in range(nl): V += vols[j]; S += vols[j] * prices[j]
        ei[k] = ib; rr[k] = (pos * (C[n - 1] - S / V) * V - cost * V) / pd0; fl[k] = worst; lv[k] = nl; k += 1
    return ei[:k], rr[:k], fl[:k], lv[:k]


def grid_run(name, p, tf):
    d, b, s, sl = geraked(name, p, tf, parts=True)
    sig = np.where(b, 1, np.where(s, -1, 0)).astype(np.int64)
    pdist = np.nan_to_num(np.abs(d.close.values - sl), nan=0.0)
    ei, rr, fl, lv = grid_sim(d.low.values, d.high.values, d.close.values, sig, pdist, B.SPREAD[p] * B.pip(p), 1.1, 20, 0.5)
    return d, ei, rr, fl, lv


# ---------------------------------------------------------------- FvgGold
def fvg_gold(spread_pips=1.8, ob=True, killzone=True, cancel=False):
    p = "XAU/USD"; d = bars(p, "m15"); O, H, L, C = d.open.values, d.high.values, d.low.values, d.close.values
    T = d.index; n = len(C); A = talib.ATR(H, L, C, 14); pt = 0.01; spr = spread_pips * B.pip(p)
    h1 = bars(p, "m5").close.resample("1h").last().dropna()
    ef, es = talib.EMA(h1.values, 50), talib.EMA(h1.values, 200)
    # H1 value known at a M15 bar close = last completed H1 bar
    pos_h1 = np.searchsorted(h1.index.values, (T + pd.Timedelta(minutes=15)).values, side="right") - 2
    hrs = (T + pd.Timedelta(minutes=15)).hour.values
    fvgs = []; obs = []; out = []
    pend = None; posn = None   # pend: (dir, entry, sl, tp, ftime)  posn: dir, entry, sl, tp, t0, risk
    for i in range(20, n - 1):
        # ---- fills / exits on bar i (orders and positions live during bar i)
        if posn is not None:
            dr, e, sl, tp, t0, rk = posn
            hit_sl = (L[i] <= sl) if dr > 0 else (H[i] + spr >= sl)
            hit_tp = (H[i] >= tp) if dr > 0 else (L[i] + spr <= tp)
            if hit_sl or hit_tp:
                px = sl if hit_sl else tp
                out.append((t0, (dr * (px - e) - (spr if dr > 0 else 0)) / rk)); posn = None
            else:
                a = A[i]
                if a > 0:
                    if dr > 0 and C[i] - e >= 0.5 * a and sl < e: sl = e + 2 * pt
                    if dr < 0 and e - (C[i] + spr) >= 0.5 * a and sl > e: sl = e - 2 * pt
                posn = (dr, e, sl, tp, t0, rk)
        if pend is not None and posn is None:
            dr, e, sl, tp, ft = pend
            filled = (L[i] + spr <= e) if dr > 0 else (H[i] >= e)
            if filled:
                rk = abs(e - sl); pend = None
                # same bar: SL first (cautious)
                if (dr > 0 and L[i] <= sl) or (dr < 0 and H[i] + spr >= sl):
                    out.append((T[i], -1.0 - (spr / rk if dr > 0 else 0)))
                elif (dr > 0 and H[i] >= tp) or (dr < 0 and L[i] + spr <= tp):
                    out.append((T[i], (abs(tp - e) - (spr if dr > 0 else 0)) / rk))
                else:
                    posn = (dr, e, sl, tp, T[i], rk)
        # ---- decisions at the close of bar i (shift 1 = bar i)
        bid = C[i]; ask = C[i] + spr; atr = A[i]
        if not atr > 0: continue
        j = pos_h1[i]; bias = 0
        if j >= 200: bias = 1 if ef[j] > es[j] else -1 if ef[j] < es[j] else 0
        hema = ef[j] if j >= 50 else np.nan
        # order blocks (impulse candle at shift s, before-candle s+1) ; shift s -> index i-s+1
        for s_ in range(2, 55):
            k2 = i - s_ + 1; k1 = k2 - 1
            if k1 < 0: break
            if abs(C[k2] - O[k2]) < atr * 1.5: continue
            if C[k2] > O[k2] and C[k1] < O[k1]: t_ = 1
            elif C[k2] < O[k2] and C[k1] > O[k1]: t_ = -1
            else: continue
            top, bot = max(O[k1], C[k1]), min(O[k1], C[k1])
            if (top - bot) / pt < 10: continue
            if any(o[3] == k1 for o in obs): continue
            obs.append([t_, top, bot, k1])
        obs = [o for o in obs if o[3] >= i + 1 - 50 and not ((o[0] == 1 and bid < o[2]) or (o[0] == -1 and ask > o[1]))]
        # FVGs: candle1 shift s (index i-s+1), middle s-1, candle3 s-2
        for s_ in range(3, 30):
            c1 = i - s_ + 1; mid = c1 + 1; c3 = c1 + 2
            if c1 < 0: break
            if L[c3] > H[c1]: t_, top, bot = 1, L[c3], H[c1]
            elif H[c3] < L[c1]: t_, top, bot = -1, L[c1], H[c3]
            else: continue
            if (top - bot) / pt < 25: continue
            age = i + 1 - mid
            if age < 2 or age > 20: continue
            if any(f[4] == mid for f in fvgs): continue
            sc = min((top - bot) / atr, 1.0) * 30
            rg = H[mid] - L[mid]; sc += (abs(C[mid] - O[mid]) / rg if rg > 0 else 0) * 30
            if t_ == bias: sc += 20
            sc += (1 - age / 20) * 10
            if not np.isnan(hema) and ((t_ == 1 and bid - hema < 0) or (t_ == -1 and bid - hema > 0)): sc += 10
            if ob:
                for o in obs:
                    if o[0] != t_: continue
                    if top >= o[2] and bot <= o[1]: sc += 20; break
                    dist = bot - o[1] if t_ == 1 else o[2] - top
                    if 0 <= dist <= 200 * pt: sc += 20; break
            if sc < 50: continue
            fvgs.append([t_, top, bot, (top + bot) / 2, mid, False, sc])
        fvgs = [f for f in fvgs if f[4] >= i + 1 - 20 and not ((f[0] == 1 and bid < f[3]) or (f[0] == -1 and ask > f[3]))]
        if cancel and pend is not None and not any(f[4] == pend[4] for f in fvgs): pend = None   # variant: cancel stale order
        if bias == 0: continue
        if killzone and not ((7 <= hrs[i] < 10) or (12 <= hrs[i] < 21)): continue
        for f in fvgs:
            if f[5] or f[0] != bias: continue
            if pend is not None or posn is not None: break
            if f[0] == 1:
                e = f[2] + 1.5; sl = f[2] - 3.0
                if ask - e < spr: continue
                pend = (1, e, sl, e + 1.5 * (e - sl), f[4]); f[5] = True
            else:
                e = f[1] - 1.5; sl = f[1] + 3.0
                if e - bid < spr: continue
                pend = (-1, e, sl, e - 1.5 * (sl - e), f[4]); f[5] = True
    return out


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    res = {}
    outp = os.path.join(ROOT, f"research/results/batch52_{which}_2026-12-30.json")
    if which in ("ea31337", "all", "macdfix"):
        for nm in (EA_NAMES if which != "macdfix" else ["MACD", "OsMA"]):
            for tf in ("h1", "h4"):
                res[f"ea_{nm}_{tf}"] = evaluate(f"ea_{nm}_{tf}", lambda p: ea_trades(nm, p, tf), CUT_H)
                json.dump(res, open(outp, "w"), indent=1, default=str)
    if which in ("geraked", "all"):
        for nm, (tf, own) in GER.items():
            cut = CUT_M if tf in ("m5", "m15") else CUT_H
            res[f"ger_{nm}_{tf}_all"] = evaluate(f"ger_{nm}_{tf} 10 mkts", lambda p: geraked(nm, p, tf), cut)
            res[f"ger_{nm}_{tf}_own"] = evaluate(f"ger_{nm}_{tf} {own}", lambda p: geraked(nm, p, tf), cut, markets=[own])
            json.dump(res, open(outp, "w"), indent=1, default=str)
    if which in ("grid", "all"):
        for nm, (tf, own) in GER.items():
            d, ei, rr, fl, lv = grid_run(nm, own, tf)
            r = dict(baskets=int(len(rr)), total_R=round(float(rr.sum()), 1), win_pct=round(float((rr > 0).mean() * 100), 1),
                     worst_floating_R=round(float(fl.min()), 1), times_below_minus100R=int((fl < -100).sum()),
                     times_hit_20_levels=int((lv >= 20).sum()), first=str(d.index[ei[0]]) if len(ei) else None)
            res[f"grid_{nm}_{own}"] = r; print(f"grid {nm} {own} {tf}: {r}", flush=True)
            json.dump(res, open(outp, "w"), indent=1, default=str)
    if which in ("fvg", "all"):
        for lab, kw in (("fvg_gold", {}), ("fvg_gold_3pip", {"spread_pips": 3.0}), ("fvg_gold_noOB", {"ob": False}),
                        ("fvg_gold_cancel", {"cancel": True}), ("fvg_gold_cancel_3pip", {"cancel": True, "spread_pips": 3.0})):
            tr = fvg_gold(**kw)
            res[lab] = evaluate(lab, lambda p: tr, CUT_M, markets=["XAU/USD"])
            json.dump(res, open(outp, "w"), indent=1, default=str)
