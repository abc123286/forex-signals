#!/usr/bin/env python3
"""Batch 48: candlestick + chart patterns (14-pattern image, triple-top reel) and volume-profile shapes. See PREREGISTRATION_batch48.md"""
import sys, os, json, math
import numpy as np, pandas as pd, talib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "research"))
import batch16_search as B
P = ["XAU/USD", "EUR/USD", "GBP/USD", "USD/JPY", "AUD/USD", "NZD/USD", "USD/CAD", "USD/CHF", "EUR/GBP", "EUR/JPY"]
CUT = pd.Timestamp("2015-01-01", tz="UTC")


def bars(p, tf):
    d = pd.read_csv(os.path.join(ROOT, f"research/data/combined/{p.replace('/', '')}_1h.csv.gz"))
    d.index = pd.to_datetime(d.time, utc=True); d = d[["open", "high", "low", "close"]]
    if tf == "d1":
        k = (d.index.tz_convert("America/New_York") + pd.Timedelta(hours=7)).normalize().tz_localize(None).tz_localize("UTC")
        d = d.groupby(k).agg({"open": "first", "high": "max", "low": "min", "close": "last"})
        d = d[d.index.dayofweek < 5]
    d = d.copy(); d["atr"] = talib.ATR(d.high.values, d.low.values, d.close.values, 14)
    return d


def simulate(d, entries, cost):
    """entries: list of (i, side, stop, target, max_bars). One trade at a time; stop checked before target."""
    O, H, L, C = d.open.values, d.high.values, d.low.values, d.close.values; out = []; busy = -1
    for i, s, st, tg, mb in sorted(entries):
        if i <= busy or i >= len(C) - 1: continue
        e = C[i]; risk = abs(e - st)
        if risk <= 0 or (s > 0 and not (st < e < tg)) or (s < 0 and not (tg < e < st)): continue
        px = None; j = i
        for j in range(i + 1, min(len(C), i + 1 + mb)):
            if (L[j] <= st) if s > 0 else (H[j] >= st): px = st; break
            if (H[j] >= tg) if s > 0 else (L[j] <= tg): px = tg; break
        if px is None: px = C[j]
        out.append((d.index[i], (s * (px - e) - cost) / risk)); busy = j
    return out


CANDLES = {"hammer": (talib.CDLHAMMER, 1, 1), "bull_engulf": (talib.CDLENGULFING, 2, 1), "morning_star": (talib.CDLMORNINGSTAR, 3, 1),
           "shooting_star": (talib.CDLSHOOTINGSTAR, 1, -1), "bear_engulf": (talib.CDLENGULFING, 2, -1), "evening_star": (talib.CDLEVENINGSTAR, 3, -1)}


def candle_entries(d, name):
    fn, nb, side = CANDLES[name]; O, H, L, C, A = (d[x].values for x in ["open", "high", "low", "close", "atr"])
    sig = fn(O, H, L, C); sma = talib.SMA(C, 10); out = []
    for i in np.where(sig * side > 0)[0]:
        b = i - nb
        if b < 10 or np.isnan(A[i]): continue
        if side > 0 and not C[b] < sma[b]: continue
        if side < 0 and not C[b] > sma[b]: continue
        if side > 0: st = min(L[i - nb + 1:i + 1].min(), C[i] - 0.2 * A[i])
        else: st = max(H[i - nb + 1:i + 1].max(), C[i] + 0.2 * A[i])
        out.append((i, side, st, C[i] + side * 2 * abs(C[i] - st), 20))
    return out


def swings(d, w=5):
    H, L = d.high.values, d.low.values; n = len(H); sh, sl = [], []
    for k in range(w, n - w):
        if H[k] == H[k - w:k + w + 1].max(): sh.append(k)
        if L[k] == L[k - w:k + w + 1].min(): sl.append(k)
    return sh, sl


def breakout(d, start, end, level, side, invalid):
    """first bar in [start,end] closing beyond level; abort if price breaks the invalidation level first"""
    H, L, C = d.high.values, d.low.values, d.close.values
    for j in range(start, min(end + 1, len(C))):
        if side > 0 and L[j] < invalid: return None
        if side < 0 and H[j] > invalid: return None
        if (C[j] > level) if side > 0 else (C[j] < level): return j
    return None


def chart_entries(d, name, SH, SL):
    H, L, C, A = d.high.values, d.low.values, d.close.values, d.atr.values; out = []
    if name in ("double_bottom", "triple_bottom", "double_top", "triple_top"):
        n = 2 if name.startswith("double") else 3; bottom = name.endswith("bottom"); S = SL if bottom else SH
        for q in range(n - 1, len(S)):
            ks = S[q - n + 1:q + 1]; vals = (L if bottom else H)[ks]; a = A[ks[-1]]
            if np.isnan(a) or vals.max() - vals.min() > 0.5 * a: continue
            if bottom:
                neck = H[ks[0]:ks[-1] + 1].max(); ext = vals.min()
                j = breakout(d, ks[-1] + 5, ks[-1] + 30, neck, 1, ext)
                if j is not None: out.append((j, 1, ext, neck + (neck - ext), 60))
            else:
                neck = L[ks[0]:ks[-1] + 1].min(); ext = vals.max()
                j = breakout(d, ks[-1] + 5, ks[-1] + 30, neck, -1, ext)
                if j is not None: out.append((j, -1, ext, neck - (ext - neck), 60))
    elif name in ("head_shoulders", "inv_head_shoulders"):
        top = name == "head_shoulders"; S = SH if top else SL
        for q in range(2, len(S)):
            k1, k2, k3 = S[q - 2:q + 1]; a = A[k3]
            if np.isnan(a): continue
            if top:
                s1, hd, s2 = H[k1], H[k2], H[k3]
                if not (hd >= max(s1, s2) + 0.5 * a and abs(s1 - s2) <= 0.5 * a): continue
                neck = min(L[k1:k2 + 1].min(), L[k2:k3 + 1].min())
                j = breakout(d, k3 + 5, k3 + 30, neck, -1, hd)
                if j is not None: out.append((j, -1, hd, neck - (hd - neck), 60))
            else:
                s1, hd, s2 = L[k1], L[k2], L[k3]
                if not (hd <= min(s1, s2) - 0.5 * a and abs(s1 - s2) <= 0.5 * a): continue
                neck = max(H[k1:k2 + 1].max(), H[k2:k3 + 1].max())
                j = breakout(d, k3 + 5, k3 + 30, neck, 1, hd)
                if j is not None: out.append((j, 1, hd, neck + (neck - hd), 60))
    elif name == "desc_triangle":
        SHa = np.array(SH)
        for q in range(2, len(SL)):
            k1, k2, k3 = SL[q - 2:q + 1]; a = A[k3]
            if np.isnan(a): continue
            lows = L[[k1, k2, k3]]
            if lows.max() - lows.min() > 0.5 * a: continue
            hs = SHa[(SHa > k1) & (SHa < k3)]
            if len(hs) < 2 or not np.all(np.diff(H[hs]) < 0): continue
            base = lows.min(); j = breakout(d, k3 + 5, k3 + 30, base, -1, H[hs[-1]])
            if j is not None: out.append((j, -1, H[hs[-1]], base - (H[hs[0]] - base), 60))
    elif name in ("bull_flag", "bear_flag"):
        s = 1 if name == "bull_flag" else -1; b = 10
        while b < len(C) - 20:
            a = A[b]; win = C[b - 10:b + 1]
            pole = (C[b] - win.min()) if s > 0 else (win.max() - C[b])
            top_ok = (C[b] == win.max()) if s > 0 else (C[b] == win.min())
            if np.isnan(a) or pole < 4 * a or not top_ok: b += 1; continue
            done = False
            for j in range(b + 6, b + 17):
                hi, lo = H[b + 1:j].max(), L[b + 1:j].min()
                if hi - lo > 0.5 * pole: break
                if (C[j] > hi) if s > 0 else (C[j] < lo):
                    st = lo if s > 0 else hi; out.append((j, s, st, C[j] + s * pole, 60)); b = j; done = True; break
            b += 1
    return out


def summ(r):
    r = np.array(r)
    if len(r) < 3: return dict(n=int(len(r)))
    return dict(n=int(len(r)), R=round(float(r.sum()), 1), avgR=round(float(r.mean()), 3),
                t=round(float(r.mean() / r.std(ddof=1) * math.sqrt(len(r))), 2), win_pct=round(float((r > 0).mean() * 100), 1))


res = {}
NAMES = list(CANDLES) + ["double_bottom", "double_top", "triple_top", "triple_bottom", "head_shoulders", "inv_head_shoulders",
                         "desc_triangle", "bull_flag", "bear_flag"]
for tf in ["d1", "h1"]:
    D = {p: bars(p, tf) for p in P}; SW = {p: swings(D[p]) for p in P}
    for name in NAMES:
        key = f"{name}_{tf}"; res[key] = {}; old, new = [], []
        for p in P:
            d = D[p]; cost = B.SPREAD[p] * B.pip(p)
            ent = candle_entries(d, name) if name in CANDLES else chart_entries(d, name, *SW[p])
            t = simulate(d, ent, cost); o = [r for x, r in t if x < CUT]; n = [r for x, r in t if x >= CUT]
            old += o; new += n; res[key][p] = {"2004-2014": summ(o), "2015-2026": summ(n)}
        pos = sum(1 for p in P if res[key][p]["2015-2026"].get("R", 0) > 0)
        PO = {"2004-2014": summ(old), "2015-2026": summ(new), "markets_positive_2015_2026": pos}
        PO["passes"] = bool(PO["2015-2026"].get("t", 0) >= 2 and pos >= 6 and PO["2004-2014"].get("R", 0) > 0)
        res[key]["POOLED"] = PO; print(key, json.dumps(PO), flush=True)
json.dump(res, open(os.path.join(ROOT, "research/results/batch48_patterns_2026-12-29.json"), "w"), indent=1)
