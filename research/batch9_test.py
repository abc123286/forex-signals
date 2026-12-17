#!/usr/bin/env python3
"""Batch 9: six popular retail strategies. Rules: PREREGISTRATION_batch9.md.   [--fake]"""
import json, os, sys
from datetime import datetime, timedelta, timezone, date
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "research")]
import batch6_test as T, smc_batch_test as B, save_history as SH, signals as S, improvement_test as I, orderblock as OB
U = timezone.utc

def ema(x, n):
    out, k, e = [], 2 / (n + 1), None
    for v in x:
        e = v if e is None else e + k * (v - e); out.append(e)
    return out

def daily_path(c, i0, i1, d, sl, tp):
    for k in range(i0, i1 + 1):
        x = c[k]
        if k > i0 and ((d == 1 and x["open"] <= sl) or (d == -1 and x["open"] >= sl)): return x["open"]
        if (d == 1 and x["low"] <= sl) or (d == -1 and x["high"] >= sl): return sl
        if tp is not None and ((d == 1 and x["high"] >= tp) or (d == -1 and x["low"] <= tp)): return tp
    return c[i1]["close"]

def hour_path(h, k0, k1, d, sl, tp):
    for k in range(k0, k1):
        x = h[k]
        if (d == 1 and x["open"] <= sl) or (d == -1 and x["open"] >= sl): return x["open"]
        if (d == 1 and x["low"] <= sl) or (d == -1 and x["high"] >= sl): return sl
        if tp is not None and ((d == 1 and x["high"] >= tp) or (d == -1 and x["low"] <= tp)): return tp
    return h[k1]["open"] if k1 < len(h) else h[-1]["close"]

def both(fn, e, d, risk, cost, tp_r):
    """real and mirrored trade with their own SL/TP; fn(d, sl, tp) -> exit price."""
    out = []
    for dd in (d, -d):
        sl = e - dd * risk; tp = e + dd * tp_r * risk if tp_r else None
        out.append((dd * (fn(dd, sl, tp) - e) - cost) / risk)
    return out

# ---------------- G. Monday gap fill
def gap_fill(h1s):
    out = []
    for p in B.PAIRS:
        h = h1s[p]; cost = T.SPREAD[p] * S.pip_size(p); dly = T.daily(h); atr = T.atr20(dly)
        didx = {x["time"].date(): i for i, x in enumerate(dly)}
        for k in range(1, len(h) - 2):
            if h[k]["time"] - h[k - 1]["time"] < timedelta(hours=24) or h[k]["time"] < T.START: continue   # weekend reopen
            fc, mo = h[k - 1]["close"], h[k]["open"]
            dd = h[k - 1]["time"].date(); di = didx.get(dd)
            a = atr[di] if di is not None else None
            if not a or abs(mo - fc) < 0.25 * a: continue
            d = -1 if mo > fc else 1
            e = h[k + 1]["open"]
            if d * (fc - e) <= 0: continue
            risk = abs(fc - e)
            mon_noon = (h[k]["time"] + timedelta(days=1)).replace(hour=12) if h[k]["time"].weekday() == 6 else h[k]["time"].replace(hour=12)
            k1 = next((j for j in range(k + 1, min(len(h), k + 40)) if h[j]["time"] >= mon_noon), None)
            if k1 is None: continue
            r = both(lambda dd, sl, tp: hour_path(h, k + 1, k1, dd, sl, tp), e, d, risk, cost, 1.0)
            out.append((h[k]["time"], p, r[0], r[1]))
    return out

# ---------------- P1. pin bar
def pin_bar(h1s):
    out = []
    for p in B.PAIRS:
        c = T.daily(h1s[p]); atr = T.atr20(c); cost = T.SPREAD[p] * S.pip_size(p)
        for i in range(21, len(c) - 6):
            x = c[i]; rg = x["high"] - x["low"]
            if not atr[i] or rg < 0.8 * atr[i] or x["time"] < T.START or x["time"].weekday() >= 5: continue
            top, bot = x["high"] - rg / 3, x["low"] + rg / 3
            lw, uw = min(x["open"], x["close"]) - x["low"], x["high"] - max(x["open"], x["close"])
            d = 1 if (lw >= 2 * rg / 3 and min(x["open"], x["close"]) >= top) else -1 if (uw >= 2 * rg / 3 and max(x["open"], x["close"]) <= bot) else 0
            if not d: continue
            e = c[i + 1]["open"]; tip = x["low"] if d == 1 else x["high"]; risk = abs(e - tip)
            if risk <= 0.1 * atr[i]: continue
            r = both(lambda dd, sl, tp: daily_path(c, i + 1, i + 5, dd, sl, tp), e, d, risk, cost, 2.0)
            out.append((x["time"], p, r[0], r[1]))
    return out

# ---------------- P2. inside bar breakout
def inside_bar(h1s):
    out = []
    for p in B.PAIRS:
        h = h1s[p]; c = T.daily(h); cost = T.SPREAD[p] * S.pip_size(p)
        hidx = {x["time"]: k for k, x in enumerate(h)}
        busy = None
        for i in range(2, len(c) - 4):
            m, x = c[i - 1], c[i]
            if x["time"] < T.START or not (x["high"] < m["high"] and x["low"] > m["low"]): continue
            if busy and x["time"] < busy: continue
            hi, lo = m["high"], m["low"]; rg = hi - lo
            start = x["time"] + timedelta(days=1); end = start + timedelta(days=3)
            ks = [k for k in range(hidx.get(start, 10**9), len(h)) if h[k]["time"] < end] if start in hidx else \
                 [k for k, y in enumerate(h) if start <= y["time"] < end]
            trade = None
            for k in ks:
                up, dn = h[k]["close"] > hi, h[k]["close"] < lo
                if up and dn: break
                if (up or dn) and k + 1 < len(h):
                    d = 1 if up else -1; e = h[k + 1]["open"]
                    if d * (e - (hi if d == 1 else lo)) > rg / 2: break
                    trade = (k + 1, d, e); break
            if not trade: continue
            k0, d, e = trade
            k1 = next((k for k in range(k0, len(h)) if h[k]["time"] >= end), None)
            if k1 is None: continue
            risk = abs(e - (lo if d == 1 else hi))
            if risk <= 0: continue
            r = both(lambda dd, sl, tp: hour_path(h, k0, k1, dd, sl, tp), e, d, risk, cost, 2.0)
            out.append((x["time"], p, r[0], r[1])); busy = end
    return out

# ---------------- I. Ichimoku
def ichimoku(h1s):
    out = []
    for p in B.PAIRS:
        c = T.daily(h1s[p]); c = [x for x in c if x["time"].weekday() < 5]; atr = T.atr20(c); cost = T.SPREAD[p] * S.pip_size(p)
        hh = lambda n, i: max(x["high"] for x in c[i - n + 1:i + 1]); ll = lambda n, i: min(x["low"] for x in c[i - n + 1:i + 1])
        ten = [None] * len(c); kij = [None] * len(c); sa = [None] * len(c); sb = [None] * len(c)
        for i in range(51, len(c)):
            ten[i] = (hh(9, i) + ll(9, i)) / 2; kij[i] = (hh(26, i) + ll(26, i)) / 2
            sa[i] = (ten[i] + kij[i]) / 2; sb[i] = (hh(52, i) + ll(52, i)) / 2
        cloud = lambda i: (max(sa[i - 26], sb[i - 26]), min(sa[i - 26], sb[i - 26])) if i >= 26 and sa[i - 26] else None
        i = 80
        while i < len(c) - 1:
            cu = cloud(i)
            if c[i]["time"] < T.START or cu is None or atr[i] is None or ten[i - 1] is None: i += 1; continue
            up = ten[i - 1] <= kij[i - 1] and ten[i] > kij[i] and c[i]["close"] > cu[0]
            dn = ten[i - 1] >= kij[i - 1] and ten[i] < kij[i] and c[i]["close"] < cu[1]
            d = 1 if up else -1 if dn else 0
            if not d: i += 1; continue
            e = c[i + 1]["open"]; risk = 2.5 * atr[i]; sl = e - d * risk; x_px = None; j = i + 1
            while j < len(c) - 1:
                y = c[j]
                if j > i + 1 and ((d == 1 and y["open"] <= sl) or (d == -1 and y["open"] >= sl)): x_px = y["open"]; break
                if (d == 1 and y["low"] <= sl) or (d == -1 and y["high"] >= sl): x_px = sl; break
                cj = cloud(j)
                opp = (d == 1 and ten[j] < kij[j]) or (d == -1 and ten[j] > kij[j])
                inside = cj and ((d == 1 and y["close"] < cj[0]) or (d == -1 and y["close"] > cj[1]))
                if opp or inside: x_px = c[j + 1]["open"]; j += 1; break
                j += 1
            if x_px is None: break
            mv = x_px - e; out.append((c[i]["time"], p, (d * mv - cost) / risk, (-d * mv - cost) / risk)); i = j
    return out

# ---------------- M. MACD + EMA200 (4H)  /  S. Supertrend (4H)
def macd(ctx):
    out = []
    for p in B.PAIRS:
        c, atr = ctx[p]["c"], ctx[p]["atr"]; cl = [x["close"] for x in c]; cost = T.SPREAD[p] * S.pip_size(p)
        m = [a - b for a, b in zip(ema(cl, 12), ema(cl, 26))]; sg = ema(m, 9); e200 = ema(cl, 200)
        i = 210
        while i < len(c) - 1:
            if c[i]["time"] < T.START or atr[i] is None: i += 1; continue
            up = m[i - 1] <= sg[i - 1] and m[i] > sg[i] and cl[i] > e200[i]
            dn = m[i - 1] >= sg[i - 1] and m[i] < sg[i] and cl[i] < e200[i]
            d = 1 if up else -1 if dn else 0
            if not d: i += 1; continue
            e = c[i + 1]["open"]; risk = 2 * atr[i]; sl = e - d * risk; x_px = None; j = i + 1
            while j < len(c) - 1 and j <= i + 30:
                y = c[j]
                if j > i + 1 and ((d == 1 and y["open"] <= sl) or (d == -1 and y["open"] >= sl)): x_px = y["open"]; break
                if (d == 1 and y["low"] <= sl) or (d == -1 and y["high"] >= sl): x_px = sl; break
                if (d == 1 and m[j] < sg[j]) or (d == -1 and m[j] > sg[j]) or j == i + 30: x_px = c[j + 1]["open"]; j += 1; break
                j += 1
            if x_px is None: break
            mv = x_px - e; out.append((c[i]["time"], p, (d * mv - cost) / risk, (-d * mv - cost) / risk)); i = j
    return out

def supertrend(ctx):
    out = []
    for p in B.PAIRS:
        c = ctx[p]["c"]; cost = T.SPREAD[p] * S.pip_size(p); a = OB._atr(c, 10)
        n = len(c); fu, fl, st, tr = [None] * n, [None] * n, [None] * n, [0] * n
        for i in range(10, n):
            if a[i] is None: continue
            mid = (c[i]["high"] + c[i]["low"]) / 2; bu, bl = mid + 3 * a[i], mid - 3 * a[i]
            fu[i] = bu if fu[i - 1] is None or bu < fu[i - 1] or c[i - 1]["close"] > fu[i - 1] else fu[i - 1]
            fl[i] = bl if fl[i - 1] is None or bl > fl[i - 1] or c[i - 1]["close"] < fl[i - 1] else fl[i - 1]
            prev = tr[i - 1] or 1
            tr[i] = 1 if c[i]["close"] > (fu[i - 1] or bu) else -1 if c[i]["close"] < (fl[i - 1] or bl) else prev
            st[i] = fl[i] if tr[i] == 1 else fu[i]
        i = 30
        while i < n - 1:
            if c[i]["time"] < T.START or tr[i] == tr[i - 1] or st[i] is None: i += 1; continue
            d = tr[i]; e = c[i + 1]["open"]; sl = st[i]; risk = abs(e - sl)
            if risk < 0.5 * a[i] or d * (e - sl) <= 0: i += 1; continue
            x_px, j = None, i + 1
            while j < n - 1:
                y = c[j]
                if (d == 1 and y["low"] <= sl) or (d == -1 and y["high"] >= sl): x_px = min(sl, y["open"]) if d == 1 else max(sl, y["open"]); break
                if tr[j] != d: x_px = c[j + 1]["open"]; j += 1; break
                j += 1
            if x_px is None: break
            mv = x_px - e; out.append((c[i]["time"], p, (d * mv - cost) / risk, (-d * mv - cost) / risk))
            i = j if tr[j - 1] == d else j - 1
    return out

def year_end(h1s):
    res = {}
    for ccy, (p, sgn) in T.COT_PAIRS.items():
        if p == "XAU/USD": continue
        c = T.daily(h1s[p]); byd = {x["time"].date(): x for x in c}
        for y in range(2020, 2026):
            d0 = next((byd[date(y, 12, dd)] for dd in range(15, 20) if date(y, 12, dd) in byd), None)
            d1 = next((byd[date(y, 12, dd)] for dd in range(31, 25, -1) if date(y, 12, dd) in byd), None)
            if d0 and d1: res.setdefault(y, []).append(100 * sgn * (d1["close"] / d0["open"] - 1))   # + = USD weaker
    return {y: round(sum(v) / len(v), 2) for y, v in res.items()}

def main():
    fake = "--fake" in sys.argv; now = datetime.now(U)
    h1s = {p: SH.load(p) for p in SH.PAIRS}
    if fake: h1s = {p: I.fake_h1(h, 2400 + n) for n, (p, h) in enumerate(h1s.items())}
    ctx = B.prepare({p: h1s[p] for p in B.PAIRS}, now)
    R = {"generated": S.iso(now), "fake_prices": fake}
    for name, fn in [("G Monday gap fill", lambda: gap_fill(h1s)), ("P1 pin bar", lambda: pin_bar(h1s)),
                     ("P2 inside bar breakout", lambda: inside_bar(h1s)), ("I Ichimoku", lambda: ichimoku(h1s)),
                     ("M MACD + EMA200", lambda: macd(ctx)), ("S Supertrend", lambda: supertrend(ctx))]:
        R[name] = r = T.summarize(fn(), 10, 6); print(name, {k: v for k, v in r.items() if k != "per_market"}, flush=True)
    R["Y year-end USD (avg % USD weaker, info only)"] = y = year_end(h1s); print("Y", y)
    json.dump(R, open(os.path.join(ROOT, "research", "results", f"batch9_{now:%Y-%m-%d}{'_FAKE' if fake else ''}.json"), "w"), indent=1, default=str)

if __name__ == "__main__":
    main()
