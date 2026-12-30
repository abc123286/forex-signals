#!/usr/bin/env python3
"""Batch 53: TradingView indicators, harmonics, seasonality, month-end USD flows, Signal 3 vol sizing.
See PREREGISTRATION_batch53.md. Usage: python3 batch53_more.py A|B|C|D|E|all"""
import sys, os, json, math
import numpy as np, pandas as pd, talib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "research"))
import batch16_search as B
import batch52_eas as E
P = E.P; CUT = E.CUT_H
_c = {}


def bars(p, tf):
    if tf in ("h1", "h4"): return E.bars(p, tf)
    if (p, tf) in _c: return _c[(p, tf)]
    d = E.bars(p, "h1")
    ny = d.index.tz_convert("America/New_York") + pd.Timedelta(hours=7)
    key = ny.floor("1D").tz_localize(None)
    g = d.groupby(key).agg({"open": "first", "high": "max", "low": "min", "close": "last", "atr": "count"})
    g = g[(g.atr >= 4) & (pd.DatetimeIndex(g.index).day_of_week < 5)].drop(columns="atr")
    g.index = pd.DatetimeIndex(g.index).tz_localize("UTC")
    g["atr"] = talib.ATR(g.high.values, g.low.values, g.close.values, 14)
    _c[(p, tf)] = g
    return g


def bk(x, k): return E.bk(x, k)


# ---------------------------------------------------------------- A. indicators
def qqe(C, rsi_len=6, sf=5, qq=3.0):
    r = talib.RSI(C, rsi_len); rma = talib.EMA(np.nan_to_num(r, nan=50), sf)
    atr_r = np.abs(rma - bk(rma, 1)); wl = rsi_len * 2 - 1
    dar = talib.EMA(talib.EMA(np.nan_to_num(atr_r), wl), wl) * qq
    n = len(C); lb = np.zeros(n); sb = np.zeros(n); tr = np.zeros(n); tl = np.zeros(n)
    for i in range(1, n):
        nl, ns = rma[i] - dar[i], rma[i] + dar[i]
        lb[i] = max(lb[i - 1], nl) if (rma[i - 1] > lb[i - 1] and rma[i] > lb[i - 1]) else nl
        sb[i] = min(sb[i - 1], ns) if (rma[i - 1] < sb[i - 1] and rma[i] < sb[i - 1]) else ns
        cross_s = (rma[i] > sb[i - 1] and rma[i - 1] <= sb[i - 2 if i > 1 else 0]) or (rma[i] < sb[i - 1] and rma[i - 1] >= sb[i - 1])
        cross_l = (lb[i - 1] > rma[i] and lb[i - 2 if i > 1 else 0] <= rma[i - 1]) or (lb[i - 1] < rma[i] and lb[i - 1] >= rma[i - 1])
        tr[i] = 1 if cross_s else -1 if cross_l else tr[i - 1]
        tl[i] = lb[i] if tr[i] == 1 else sb[i]
    return rma, tl


def ind_signals(name, d):
    O, H, L, C = d.open.values, d.high.values, d.low.values, d.close.values
    if name == "QQE_MOD":
        r1, t1 = qqe(C, 6, 5, 3.0); r2, _ = qqe(C, 6, 5, 1.61)
        x = r2 - 50; mid = talib.SMA(x, 50); sd = talib.STDDEV(x, 50, 1); up, lo = mid + 0.35 * sd, mid - 0.35 * sd
        blue = (r1 - 50 > 0) & (r1 > t1) & (x > 3) & (x > up)
        red = (r1 - 50 < 0) & (r1 < t1) & (x < -3) & (x < lo)
        return blue & ~bk(blue, 1).astype(bool), red & ~bk(red, 1).astype(bool)
    if name == "WaveTrend":
        ap = (H + L + C) / 3; esa = talib.EMA(ap, 10); dd = talib.EMA(np.abs(ap - esa), 10)
        with np.errstate(all="ignore"): ci = (ap - esa) / (0.015 * dd)
        w1 = talib.EMA(np.nan_to_num(ci), 21); w2 = talib.SMA(w1, 4)
        return (w1 > w2) & (bk(w1, 1) <= bk(w2, 1)) & (w1 < -53), (w1 < w2) & (bk(w1, 1) >= bk(w2, 1)) & (w1 > 53)
    if name == "SSL":
        sh, sl = talib.SMA(H, 10), talib.SMA(L, 10); hlv = np.zeros(len(C))
        for i in range(1, len(C)): hlv[i] = 1 if C[i] > sh[i] else -1 if C[i] < sl[i] else hlv[i - 1]
        return (hlv == 1) & (bk(hlv, 1) == -1), (hlv == -1) & (bk(hlv, 1) == 1)
    if name == "HullMA":
        n = 55; h = talib.WMA(2 * talib.WMA(C, n // 2) - talib.WMA(C, n), int(math.sqrt(n)))
        up = h > bk(h, 2)
        return up & ~bk(up, 1).astype(bool) & ~np.isnan(bk(h, 3)), ~up & bk(up, 1).astype(bool) & ~np.isnan(bk(h, 3))
    if name == "RSI_div":
        r = talib.RSI(C, 14); n = len(C); b = np.zeros(n, bool); s = np.zeros(n, bool); k = 5
        lastL = None; lastH = None
        for c in range(2 * k, n):
            p = c - k   # pivot candidate confirmed at bar c
            if np.isnan(r[p]): continue
            if L[p] == L[p - k:p + k + 1].min():
                if lastL is not None and L[p] < L[lastL] and r[p] > r[lastL] and r[p] < 40: b[c] = True
                lastL = p
            if H[p] == H[p - k:p + k + 1].max():
                if lastH is not None and H[p] > H[lastH] and r[p] < r[lastH] and r[p] > 60: s[c] = True
                lastH = p
        return b, s
    raise KeyError(name)


def ind_trades(name, p, tf, cost_mult=1.0, shuffle=None):
    d = bars(p, tf); b, s = ind_signals(name, d)
    b = np.nan_to_num(b).astype(bool); s = np.nan_to_num(s).astype(bool) & ~b
    if shuffle is not None:
        rng = np.random.default_rng(shuffle); m = b | s; k = int(m.sum()); n = len(m)
        pick = rng.choice(np.arange(30, n), k, replace=False); b2 = np.zeros(n, bool); s2 = np.zeros(n, bool)
        dr = rng.random(k) < 0.5; b2[pick[dr]] = True; s2[pick[~dr]] = True; b, s = b2, s2
    A = d.atr.values; C = d.close.values
    slp = np.where(b, C - 1.5 * A, np.where(s, C + 1.5 * A, np.nan)); tpp = np.where(b, C + 3 * A, np.where(s, C - 3 * A, np.nan))
    F = np.zeros(len(C), bool)
    return E.run_sig(d, b, s, slp, tpp, F, F, np.full(len(C), np.nan), B.SPREAD[p] * B.pip(p) * cost_mult, maxbars=20)


IND = ["QQE_MOD", "WaveTrend", "SSL", "HullMA", "RSI_div"]

# ---------------------------------------------------------------- B. harmonics
PAT = {"Gartley": ((0.57, 0.67), 0.786, (1.27, 1.618)), "Bat": ((0.382, 0.5), 0.886, (1.618, 2.618)),
       "Butterfly": ((0.75, 0.82), 1.27, (1.618, 2.24)), "Crab": ((0.382, 0.618), 1.618, (2.24, 3.618))}


def zigzag(H, L, A, k=2.5):
    """confirmed pivots: list of (index, price, type, confirm_index); type +1 high, -1 low"""
    piv = []; n = len(H); d = 0; ext_i = 0; ext = H[0]
    for i in range(1, n):
        a = A[i]
        if np.isnan(a): continue
        if d >= 0:   # looking for a high
            if H[i] >= ext or d == 0 and H[i] > ext: ext, ext_i = H[i], i
            if d == 0 and L[i] < ext - k * a: piv.append((ext_i, ext, 1, i)); d = -1; ext, ext_i = L[i], i; continue
            if d == 1 and L[i] < ext - k * a: piv.append((ext_i, ext, 1, i)); d = -1; ext, ext_i = L[i], i; continue
            if d == 0: d = 1
        else:
            if L[i] <= ext: ext, ext_i = L[i], i
            if H[i] > ext + k * a: piv.append((ext_i, ext, -1, i)); d = 1; ext, ext_i = H[i], i
    return piv


def harm_trades(p, tf, cost_mult=1.0):
    d = bars(p, tf); O, H, L, C, A = d.open.values, d.high.values, d.low.values, d.close.values, d.atr.values
    piv = zigzag(H, L, A); n = len(C); cost = B.SPREAD[p] * B.pip(p) * cost_mult; out = []; busy_until = -1
    for j in range(3, len(piv)):
        X, Aa, Bb, Cc = piv[j - 3], piv[j - 2], piv[j - 1], piv[j]
        if Cc[3] <= busy_until: continue
        xa = abs(Aa[1] - X[1]); ab = abs(Aa[1] - Bb[1]); bc = abs(Cc[1] - Bb[1])
        if xa == 0 or ab == 0: continue
        bull = Cc[2] == 1   # C is a high -> D will be a low -> buy
        if not (0.382 <= bc / ab <= 0.886): continue
        for nm, (abr, dr, cdr) in PAT.items():
            if not (abr[0] <= ab / xa <= abr[1]): continue
            D = Aa[1] - dr * xa if bull else Aa[1] + dr * xa
            cd = abs(Cc[1] - D) / bc
            if not (cdr[0] <= cd <= cdr[1]): continue
            if (bull and D >= Bb[1] and dr < 1) or (not bull and D <= Bb[1] and dr < 1): continue
            sl = D - 0.13 * xa if bull else D + 0.13 * xa; tp = D + 0.618 * abs(Aa[1] - D) * (1 if bull else -1)
            # wait for fill after C is confirmed
            i0 = Cc[3] + 1; fill = None
            for i in range(i0, min(n, i0 + 100)):
                if bull and H[i] > Cc[1]: break
                if not bull and L[i] < Cc[1]: break
                if (bull and L[i] <= D) or (not bull and H[i] >= D): fill = i; break
            if fill is None: continue
            rk = abs(D - sl); px = None; i = fill
            if (bull and L[i] <= sl) or (not bull and H[i] >= sl): px = sl
            while px is None and i < n - 1:
                i += 1
                if bull:
                    if L[i] <= sl: px = min(sl, O[i])
                    elif H[i] >= tp: px = max(tp, O[i])
                else:
                    if H[i] >= sl: px = max(sl, O[i])
                    elif L[i] <= tp: px = min(tp, O[i])
            if px is None: break
            out.append((d.index[fill], ((px - D) * (1 if bull else -1) - cost) / rk)); busy_until = i
            break
    return out


# ---------------------------------------------------------------- C. seasonality
def season_trades(p, tmin=0.0, cost_mult=1.0):
    d = bars(p, "d1"); m = d.close.resample("ME").last(); mo = m.pct_change().dropna()
    find = mo[mo.index < CUT]; st = {}
    for k in range(1, 13):
        x = find[find.index.month == k]
        st[k] = (np.sign(x.mean()), x.mean() / x.std(ddof=1) * math.sqrt(len(x)) if len(x) > 2 else 0)
    out = []; cost = B.SPREAD[p] * B.pip(p) * cost_mult
    dd = d[d.index >= CUT]
    for (y, mth), g in dd.groupby([dd.index.year, dd.index.month]):
        sgn, t = st[mth]
        if abs(t) < tmin or sgn == 0 or len(g) < 5: continue
        e = g.close.iloc[0]; a = g.atr.iloc[0]; sl = e - sgn * 3 * a; px = None
        for i in range(1, len(g)):
            if (sgn > 0 and g.low.iloc[i] <= sl) or (sgn < 0 and g.high.iloc[i] >= sl): px = sl; break
        if px is None: px = g.close.iloc[-1]
        out.append((g.index[0], (sgn * (px - e) - cost) / (3 * a)))
    return out


# ---------------------------------------------------------------- D. month-end USD flows
USDP = ["XAU/USD", "EUR/USD", "GBP/USD", "AUD/USD", "NZD/USD", "USD/CAD", "USD/CHF", "USD/JPY"]
SPY = None


def monthend_trades(p, mode):
    global SPY
    if SPY is None:
        L_ = pd.read_csv(os.path.join(ROOT, "research/data/long_daily.csv.gz"))
        s = L_[L_.symbol == "SPY"]; SPY = pd.Series(s.close.values.astype(float), index=pd.to_datetime(s.date))
    h = E.bars(p, "h1"); dly = bars(p, "d1"); usd_base = p.startswith("USD")
    lon = h.index.tz_convert("Europe/London")
    days = pd.DatetimeIndex(sorted(set(lon.normalize().tz_localize(None))))
    days = days[days.day_of_week < 5]
    out = []; cost = B.SPREAD[p] * B.pip(p)
    for (y, mth), g in pd.Series(days, index=days).groupby([days.year, days.month]):
        if len(g) < 10: continue
        if mode == "qtr" and mth not in (3, 6, 9, 12): continue
        d2, d1 = g.iloc[-2], g.iloc[-1]
        t_in = pd.Timestamp(d2).tz_localize("Europe/London") + pd.Timedelta(hours=8)
        t_out = pd.Timestamp(d1).tz_localize("Europe/London") + pd.Timedelta(hours=16)
        prev = h[h.index < pd.Timestamp(g.iloc[0]).tz_localize("Europe/London")]
        seg = h[(h.index >= t_in) & (h.index < t_out)]
        if len(prev) == 0 or len(seg) < 10: continue
        m0 = prev.close.iloc[-1]; e = seg.open.iloc[0]
        usd_mtd = (e / m0 - 1) * (1 if usd_base else -1)      # >0: USD stronger this month
        if mode in ("fade", "qtr"):
            usd_dir = -np.sign(usd_mtd)
        else:   # SPY up MTD -> sell USD
            sp = SPY[(SPY.index >= pd.Timestamp(g.iloc[0]) - pd.Timedelta(days=5))]
            sp0 = SPY[SPY.index < pd.Timestamp(g.iloc[0])]
            sp1 = SPY[SPY.index < pd.Timestamp(d2)]
            if len(sp0) == 0 or len(sp1) == 0: continue
            usd_dir = -np.sign(sp1.iloc[-1] / sp0.iloc[-1] - 1)
        if usd_dir == 0: continue
        sgn = usd_dir * (1 if usd_base else -1)
        a = dly.atr[dly.index < t_in]
        if len(a) == 0 or not a.iloc[-1] > 0: continue
        a = a.iloc[-1]; sl = e - sgn * a; px = None
        for _, r in seg.iterrows():
            if (sgn > 0 and r.low <= sl) or (sgn < 0 and r.high >= sl): px = sl; break
        if px is None: px = seg.close.iloc[-1]
        out.append((t_in, (sgn * (px - e) - cost) / a))
    return out


# ---------------------------------------------------------------- E. Signal 3 vol sizing
def s3_trades(p):
    d = bars(p, "d1"); H, L, C, A = d.high.values, d.low.values, d.close.values, d.atr.values
    k = np.full(len(C), 50.0)
    hh, ll = talib.MAX(H, 14), talib.MIN(L, 14)
    with np.errstate(all="ignore"): k = np.where(hh > ll, 100 * (C - ll) / (hh - ll), 50.0)
    ks = talib.SMA(np.nan_to_num(k, nan=50), 3)
    atrp = A / C; med = pd.Series(atrp).rolling(250, min_periods=100).median().values
    cost = B.SPREAD[p] * B.pip(p); out = []; i = 15
    while i < len(C) - 1:
        sig = 1 if (ks[i] > 20 and ks[i - 1] <= 20) else (-1 if (ks[i] < 80 and ks[i - 1] >= 80) else 0)
        if not sig or np.isnan(A[i]): i += 1; continue
        e = C[i]; sl = e - sig * 1.5 * A[i]; tp = e + sig * 3 * A[i]; px = None
        for n_, j in enumerate(range(i + 1, len(C)), 1):
            if (L[j] <= sl) if sig > 0 else (H[j] >= sl): px = sl
            elif (H[j] >= tp) if sig > 0 else (L[j] <= tp): px = tp
            elif n_ >= 20: px = C[j]
            if px is not None: break
        if px is None: break
        w = float(np.clip(med[i] / atrp[i], 0.5, 2.0)) if not np.isnan(med[i]) else 1.0
        out.append((d.index[i], (sig * (px - e) - cost) / (1.5 * A[i]), w)); i = j
    return out


def dd(r):
    c = np.cumsum(r); return float((c - np.maximum.accumulate(np.r_[0, c])[1:]).min())


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"; res = {}
    outp = os.path.join(ROOT, f"research/results/batch53_{which}_2026-12-31.json")
    save = lambda: json.dump(res, open(outp, "w"), indent=1, default=str)
    if which in ("A", "all"):
        for nm in IND:
            for tf in ("h1", "h4", "d1"):
                res[f"A_{nm}_{tf}"] = E.evaluate(f"A_{nm}_{tf}", lambda p: ind_trades(nm, p, tf), CUT); save()
    if which in ("B", "all"):
        for tf in ("h1", "h4", "d1"):
            res[f"B_harmonic_{tf}"] = E.evaluate(f"B_harmonic_{tf}", lambda p: harm_trades(p, tf), CUT); save()
    if which in ("C", "all"):
        res["C1_season_all"] = E.evaluate("C1_season_all", lambda p: season_trades(p, 0.0), CUT); save()
        res["C2_season_t1.5"] = E.evaluate("C2_season_t1.5", lambda p: season_trades(p, 1.5), CUT); save()
    if which in ("D", "all"):
        for mode in ("fade", "qtr", "spy"):
            r = E.evaluate(f"D_monthend_{mode}", lambda p: monthend_trades(p, mode), CUT, markets=USDP, quiet=True)
            po = r["POOLED"]; po["passes"] = bool(po["late"].get("t", 0) >= 2 and po["markets_positive_late"] >= 5 and po["early"].get("R", 0) > 0)
            print(f"D_monthend_{mode}: early {po['early']} | late {po['late']} pos {po['markets_positive_late']}/8 {'PASS' if po['passes'] else ''}", flush=True)
            res[f"D_monthend_{mode}"] = r; save()
    if which in ("E", "all"):
        allt = {p: s3_trades(p) for p in P}; E_ = {}
        for per, f in (("early", lambda t: t < CUT), ("late", lambda t: t >= CUT)):
            tr = sorted([x for p in P for x in allt[p] if f(x[0])], key=lambda x: x[0])
            r = np.array([x[1] for x in tr]); w = np.array([x[2] for x in tr]); rw = r * w
            st = lambda x: dict(n=len(x), R=round(float(x.sum()), 1), t=round(float(x.mean() / x.std(ddof=1) * math.sqrt(len(x))), 2), worst_dd=round(dd(x), 1))
            E_[per] = {"equal": st(r), "vol_sized": st(rw), "avg_weight": round(float(w.mean()), 2)}
            print("E", per, E_[per], flush=True)
        E_["better"] = bool(all(E_[k]["vol_sized"]["t"] > E_[k]["equal"]["t"] and E_[k]["vol_sized"]["worst_dd"] > E_[k]["equal"]["worst_dd"] for k in ("early", "late")))
        print("E better:", E_["better"]); res["E_signal3_volsize"] = E_; save()
