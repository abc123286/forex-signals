#!/usr/bin/env python3
"""Batch 51: UT Bot, Range Filter, Jesse examples (KDJ, MACD_EMA, MAGen, IFR2, TV RSI), Hurst switch, Kalman trend,
NY open range breakout. See PREREGISTRATION_batch51.md.  Usage: python3 batch51_six.py <test name>|all"""
import sys, os, json, math
import numpy as np, pandas as pd, talib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "research"))
import batch16_search as B
P = ["XAU/USD", "EUR/USD", "GBP/USD", "USD/JPY", "AUD/USD", "NZD/USD", "USD/CAD", "USD/CHF", "EUR/GBP", "EUR/JPY"]
CUT = pd.Timestamp("2015-01-01", tz="UTC")
_cache = {}


def bars(p, tf):
    k = (p, tf)
    if k in _cache: return _cache[k]
    d = pd.read_csv(os.path.join(ROOT, f"research/data/combined/{p.replace('/', '')}_1h.csv.gz"))
    d.index = pd.to_datetime(d.time, utc=True); d = d[["open", "high", "low", "close"]]
    if tf != "h1":
        ny = d.index.tz_convert("America/New_York") + pd.Timedelta(hours=7)          # 17:00 NY = start of day
        if tf == "d1":
            key = ny.normalize().tz_localize(None)
        else:
            key = ny.floor("4h").tz_localize(None)
        g = d.groupby(key).agg({"open": "first", "high": "max", "low": "min", "close": "last"})
        g.index = pd.DatetimeIndex(g.index).tz_localize("UTC")
        if tf == "d1": g = g[g.index.dayofweek < 5]
        d = g
    d = d.copy(); d["atr"] = talib.ATR(d.high.values, d.low.values, d.close.values, 14)
    _cache[k] = d
    return d


def trades_from_side(d, side, cost):
    """stop-and-reverse / flat: side[i] = wanted position after bar i close. Returns list of (entry_time, R)."""
    C, A = d.close.values, d.atr.values; out = []; pos = 0; e = ea = 0.0; et = None
    for i in range(len(C)):
        s = side[i]
        if s != pos:
            if pos != 0:
                out.append((et, (pos * (C[i] - e) - cost) / ea))
            pos = s
            if s != 0:
                if np.isnan(A[i]) or A[i] <= 0: pos = 0; continue
                e, ea, et = C[i], A[i], d.index[i]
    return out


def ut_bot(d, key=1.0, period=10):
    C = d.close.values; A = talib.ATR(d.high.values, d.low.values, C, period); n = len(C)
    st = np.full(n, np.nan); side = np.zeros(n, int); pos = 0
    for i in range(1, n):
        if np.isnan(A[i]): continue
        prev = st[i - 1] if not np.isnan(st[i - 1]) else C[i]
        nl = key * A[i]
        if C[i] > prev and C[i - 1] > prev: st[i] = max(prev, C[i] - nl)
        elif C[i] < prev and C[i - 1] < prev: st[i] = min(prev, C[i] + nl)
        elif C[i] > prev: st[i] = C[i] - nl
        else: st[i] = C[i] + nl
        if C[i] > st[i] and C[i - 1] <= prev: pos = 1
        elif C[i] < st[i] and C[i - 1] >= prev: pos = -1
        side[i] = pos
    return side


def range_filter(d, per=100, mult=3.0):
    C = d.close.values; n = len(C)
    absd = np.abs(np.diff(C, prepend=C[0]))
    r = talib.EMA(talib.EMA(absd, per), per * 2 - 1) * mult
    f = np.full(n, np.nan); up = dn = 0; side = np.zeros(n, int); pos = 0; prevcond = 0
    for i in range(1, n):
        if np.isnan(r[i]): f[i] = C[i]; continue
        pf = f[i - 1] if not np.isnan(f[i - 1]) else C[i]
        f[i] = max(pf, C[i] - r[i]) if C[i] > pf else min(pf, C[i] + r[i])
        if f[i] > pf: up, dn = up + 1, 0
        elif f[i] < pf: up, dn = 0, dn + 1
        cond = 1 if (C[i] > f[i] and up > 0) else -1 if (C[i] < f[i] and dn > 0) else prevcond
        if cond != prevcond and cond != 0: pos = cond
        prevcond = cond; side[i] = pos
    return side


def hurst(x):
    lags = np.arange(2, 21)
    tau = [np.std(x[l:] - x[:-l]) for l in lags]
    if min(tau) <= 0: return np.nan
    return np.polyfit(np.log(lags), np.log(tau), 1)[0]


def hurst_switch(d, cost):
    C = d.close.values; lc = np.log(C); A = d.atr.values; out = []; i = 120
    while i < len(C) - 5:
        h = hurst(lc[i - 99:i + 1])
        s = 0
        if h > 0.55: s = int(np.sign(C[i] - C[i - 20]))
        elif h < 0.45: s = -int(np.sign(C[i] - C[i - 5]))
        if s != 0 and not np.isnan(A[i]) and A[i] > 0:
            out.append((d.index[i], (s * (C[i + 5] - C[i]) - cost) / A[i])); i += 5
        else:
            i += 1
    return out


def kalman(d):
    y = np.log(d.close.values); n = len(y)
    R = np.var(np.diff(y[:500])); Q = np.diag([R * 1e-2, R * 1e-4])
    F = np.array([[1, 1], [0, 1]]); Hm = np.array([[1.0, 0.0]])
    x = np.array([y[0], 0.0]); Pm = np.eye(2) * R; side = np.zeros(n, int)
    for i in range(1, n):
        x = F @ x; Pm = F @ Pm @ F.T + Q
        S = Hm @ Pm @ Hm.T + R; K = (Pm @ Hm.T) / S
        x = x + (K * (y[i] - x[0])).ravel(); Pm = (np.eye(2) - K @ Hm) @ Pm
        side[i] = 1 if x[1] > 0 else -1 if x[1] < 0 else side[i - 1]
    side[:500] = 0
    return side


def event_sim(d, long_entry, short_entry, exit_long, exit_short, cost, sl_atr=None, tp_atr=None, atr_sl=None, trail=False):
    """generic bar sim: entries at close, optional ATR SL/TP (checked intrabar, SL first), indicator exits at close"""
    O, H, L, C = d.open.values, d.high.values, d.low.values, d.close.values
    A = d.atr.values; AS = atr_sl if atr_sl is not None else A
    out = []; pos = 0; e = ea = st = tg = 0.0; et = None
    for i in range(1, len(C)):
        if pos != 0:
            px = None
            if sl_atr is not None:
                if (L[i] <= st) if pos > 0 else (H[i] >= st): px = st
            if px is None and tp_atr is not None:
                if (H[i] >= tg) if pos > 0 else (L[i] <= tg): px = tg
            if px is None and ((pos > 0 and exit_long(i, e)) or (pos < 0 and exit_short(i, e))): px = C[i]
            if px is not None:
                out.append((et, (pos * (px - e) - cost) / ea)); pos = 0
                continue
            if trail and sl_atr is not None and not np.isnan(AS[i]):
                st = max(st, C[i] - sl_atr * AS[i]) if pos > 0 else min(st, C[i] + sl_atr * AS[i])
        if pos == 0 and not np.isnan(A[i]) and A[i] > 0:
            s = 1 if (long_entry is not None and long_entry(i)) else -1 if (short_entry is not None and short_entry(i)) else 0
            if s:
                pos = s; e = C[i]; ea = A[i]; et = d.index[i]
                if sl_atr is not None: st = e - s * sl_atr * AS[i]
                if tp_atr is not None: tg = e + s * tp_atr * AS[i]
    return out


def jesse(name, d, cost, both):
    O, H, L, C = d.open.values, d.high.values, d.low.values, d.close.values
    if name == "kdj":
        k, dd = talib.STOCH(H, L, C, 9, 3, 0, 3, 0); j = 3 * k - 2 * dd
        le = lambda i: j[i] > dd[i]; se = (lambda i: j[i] < dd[i]) if both else None
        xl = lambda i, e: (C[i] > e and j[i] < j[i - 1]) or j[i] < dd[i]
        xs = lambda i, e: (C[i] < e and j[i] > j[i - 1]) or j[i] > dd[i]
        return event_sim(d, le, se, xl, xs, cost, sl_atr=2.0, trail=True)
    if name == "macd_ema":
        m, s_, _ = talib.MACD(C, 12, 26, 9); ema = talib.EMA(C, 100)
        le = lambda i: C[i] > ema[i] and m[i] > s_[i]; se = (lambda i: C[i] < ema[i] and m[i] < s_[i]) if both else None
        return event_sim(d, le, se, lambda i, e: m[i] < s_[i] and C[i] < ema[i], lambda i, e: m[i] > s_[i] and C[i] > ema[i], cost)
    if name == "magen":
        f = talib.LINEARREG(C, 5); s_ = talib.LINEARREG(C, 20); adx = talib.ADX(H, L, C, 8); a32 = talib.ATR(H, L, C, 32)
        le = lambda i: f[i] > s_[i] and f[i - 1] <= s_[i - 1] and adx[i] > 13
        se = (lambda i: f[i] < s_[i] and f[i - 1] >= s_[i - 1] and adx[i] > 13) if both else None
        return event_sim(d, le, se, lambda i, e: f[i] < s_[i] and adx[i] < 15, lambda i, e: f[i] > s_[i] and adx[i] < 15,
                         cost, sl_atr=2.0, tp_atr=5.0, atr_sl=a32)
    if name == "ifr2":
        rsi = talib.RSI(C, 2); tm = talib.HT_TRENDMODE(C)
        conv = (pd.Series(H).rolling(20).max() + pd.Series(L).rolling(20).min()).values / 2
        base = (pd.Series(H).rolling(30).max() + pd.Series(L).rolling(30).min()).values / 2
        spa = np.r_[np.full(60, np.nan), ((conv + base) / 2)[:-60]]
        spb = np.r_[np.full(60, np.nan), ((pd.Series(H).rolling(120).max() + pd.Series(L).rolling(120).min()).values / 2)[:-60]]
        le = lambda i: rsi[i] < 10 and C[i] > spa[i] and C[i] > spb[i] and tm[i] == 1
        se = (lambda i: rsi[i] > 90 and C[i] < spa[i] and C[i] < spb[i] and tm[i] == 1) if both else None
        xl = lambda i, e: C[i] > H[i - 1] and C[i] > H[i - 2]
        xs = lambda i, e: C[i] < L[i - 1] and C[i] < L[i - 2]
        return event_sim(d, le, se, xl, xs, cost)
    if name == "tv_rsi":
        rsi = talib.RSI(C, 5)
        le = lambda i: rsi[i] > 35 and rsi[i - 1] <= 35; se = (lambda i: rsi[i] < 65 and rsi[i - 1] >= 65) if both else None
        xl = lambda i, e: (rsi[i] < 75 and rsi[i - 1] >= 75) or (rsi[i] < 10 and rsi[i - 1] >= 10)
        xs = lambda i, e: (rsi[i] > 25 and rsi[i - 1] <= 25) or (rsi[i] > 90 and rsi[i - 1] <= 90)
        return event_sim(d, le, se, xl, xs, cost, sl_atr=1.5, tp_atr=3.0)


def ny_orb(p, cost_pips):
    d = pd.read_csv(os.path.join(ROOT, f"research/data/mt5_m5v/{p.replace('/', '')}_5m.csv.gz"))
    t = pd.to_datetime(d.time, utc=True).dt.tz_convert("America/New_York")
    o, h, l, c = (d[x].values for x in ["open", "high", "low", "close"])
    date = t.dt.date.values; mins = (t.dt.hour * 60 + t.dt.minute).values
    cost = cost_pips * B.pip(p); out = []
    idx = np.flatnonzero(np.r_[True, date[1:] != date[:-1]]); idx = np.r_[idx, len(c)]
    for k in range(len(idx) - 1):
        a, b = idx[k], idx[k + 1]
        m = mins[a:b]
        rng_ = np.flatnonzero((m >= 570) & (m < 585))
        if len(rng_) < 3: continue
        hi, lo = h[a + rng_].max(), l[a + rng_].min()
        if hi <= lo: continue
        j0 = a + rng_[-1] + 1; s = 0
        for j in range(j0, b):
            if mins[j] >= 960: break
            if c[j] > hi: s = 1
            elif c[j] < lo: s = -1
            if s: break
        if not s: continue
        e = c[j]; st = lo if s > 0 else hi; risk = abs(e - st)
        if risk <= 0: continue
        tg = e + s * 2 * risk; px = None; x = j
        for x in range(j + 1, b):
            if (l[x] <= st) if s > 0 else (h[x] >= st): px = st; break
            if (h[x] >= tg) if s > 0 else (l[x] <= tg): px = tg; break
            if mins[x] >= 960: px = c[x]; break
        if px is None: px = c[b - 1]
        out.append((pd.Timestamp(date[a]).tz_localize("UTC"), (s * (px - e) - cost) / risk))
    return out


def summ(r):
    r = np.array(r)
    if len(r) < 3: return dict(n=int(len(r)))
    return dict(n=int(len(r)), R=round(float(r.sum()), 1), avgR=round(float(r.mean()), 3),
                t=round(float(r.mean() / r.std(ddof=1) * math.sqrt(len(r))), 2), win_pct=round(float((r > 0).mean() * 100), 1))


def evaluate(name, fn, cut=CUT):
    per = {}; old, new = [], []
    for p in P:
        tr = fn(p)
        o_ = [r for t, r in tr if t < cut]; n_ = [r for t, r in tr if t >= cut]
        per[p] = {"early": summ(o_), "late": summ(n_)}; old += o_; new += n_
    pos = sum(1 for p in P if per[p]["late"].get("R", 0) > 0)
    PO = {"early": summ(old), "late": summ(new), "markets_positive_late": pos}
    PO["passes"] = bool(PO["late"].get("t", 0) >= 2 and pos >= 6 and PO["early"].get("R", 0) > 0)
    per["POOLED"] = PO
    print(f"{name:28s} early {PO['early'].get('R')!s:>8}R (n {PO['early'].get('n')}) | late {PO['late'].get('R')!s:>8}R "
          f"t {PO['late'].get('t')!s:>6} win {PO['late'].get('win_pct')}% pos {pos}/10 {'PASS' if PO['passes'] else ''}", flush=True)
    return per


TESTS = {}
for tf in ("h1", "h4", "d1"):
    TESTS[f"ut_bot_{tf}"] = (lambda tf: lambda p: trades_from_side(bars(p, tf), ut_bot(bars(p, tf)), B.SPREAD[p] * B.pip(p)))(tf)
    TESTS[f"range_filter_{tf}"] = (lambda tf: lambda p: trades_from_side(bars(p, tf), range_filter(bars(p, tf)), B.SPREAD[p] * B.pip(p)))(tf)
for nm, tf in (("kdj", "d1"), ("macd_ema", "h1"), ("magen", "h4"), ("ifr2", "h1"), ("tv_rsi", "h1")):
    for both in (True, False):
        TESTS[f"jesse_{nm}_{tf}_{'both' if both else 'longonly'}"] = (lambda nm, tf, both: lambda p: jesse(nm, bars(p, tf), B.SPREAD[p] * B.pip(p), both))(nm, tf, both)
TESTS["hurst_switch_d1"] = lambda p: hurst_switch(bars(p, "d1"), B.SPREAD[p] * B.pip(p))
for tf in ("h4", "d1"):
    TESTS[f"kalman_{tf}"] = (lambda tf: lambda p: trades_from_side(bars(p, tf), kalman(bars(p, tf)), B.SPREAD[p] * B.pip(p)))(tf)

if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    res = {}
    names = list(TESTS) + ["ny_orb_5m"] if which == "all" else [which]
    for nm in names:
        if nm == "ny_orb_5m":
            res[nm] = evaluate(nm, lambda p: ny_orb(p, B.SPREAD[p]), cut=pd.Timestamp("2020-01-01", tz="UTC"))
        else:
            res[nm] = evaluate(nm, TESTS[nm])
        json.dump(res, open(os.path.join(ROOT, f"research/results/batch51_{which}_2026-12-30.json"), "w"), indent=1, default=str)
