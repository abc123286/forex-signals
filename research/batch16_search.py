#!/usr/bin/env python3
"""Batch 16: big find-then-confirm search over ~90 common techniques (see PREREGISTRATION_batch16.md).
Usage: python3 research/batch16_search.py [--fake]   (fake = random-walk prices, engine check)"""
import sys, os, csv, gzip, json, math
from datetime import datetime, timezone
import numpy as np
from numba import njit

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MARKETS = ['EUR/USD', 'GBP/USD', 'USD/JPY', 'XAU/USD', 'AUD/USD', 'NZD/USD', 'USD/CAD', 'USD/CHF', 'EUR/GBP', 'EUR/JPY']
SPREAD = {'EUR/USD': .7, 'GBP/USD': .8, 'USD/JPY': .8, 'XAU/USD': 1.8, 'AUD/USD': .6, 'NZD/USD': 1.0,
          'USD/CAD': 1.0, 'USD/CHF': 1.0, 'EUR/GBP': 1.0, 'EUR/JPY': 1.2}
def pip(p): return 0.01 if 'JPY' in p else 0.1 if 'XAU' in p else 0.0001
Y = lambda y: datetime(y, 1, 1, tzinfo=timezone.utc).timestamp()
FIND = (Y(2004), Y(2016)); CONF = (Y(2016), Y(2027))
SUBS = [(Y(2004), Y(2008)), (Y(2008), Y(2012)), (Y(2012), Y(2016))]
CONF_SUBS = [(Y(2016), Y(2020)), (Y(2020), Y(2027))]

# ---------------- data
def load(p):
    with gzip.open(os.path.join(ROOT, 'research/data/combined', p.replace('/', '') + '_1h.csv.gz'), 'rt') as f:
        r = list(csv.reader(f))[1:]
    t = np.array([datetime.fromisoformat(x[0].replace('Z', '+00:00')).timestamp() for x in r])
    a = np.array([[float(v) for v in x[1:5]] for x in r])
    return t, a[:, 0], a[:, 1], a[:, 2], a[:, 3]

def fake(t, c, seed):
    """random walk with the market's own hourly volatility; high/low from 20 sub-steps"""
    rng = np.random.default_rng(seed)
    lr = np.diff(np.log(c)); sd = np.std(lr[np.abs(lr) < 10 * np.std(lr)])
    n = len(t); steps = rng.normal(0, sd / math.sqrt(20), (n, 20))
    path = np.log(c[0]) + np.cumsum(steps.ravel()).reshape(n, 20)
    o = np.exp(np.concatenate([[np.log(c[0])], path[:-1, -1]]))
    hi = np.maximum(o, np.exp(path.max(1))); lo = np.minimum(o, np.exp(path.min(1))); cl = np.exp(path[:, -1])
    return t, o, hi, lo, cl

def resample(t, o, h, l, c, sec, min_bars):
    key = np.floor((t + 3 * 3600) / sec).astype(np.int64)
    idx = np.flatnonzero(np.diff(key)) + 1
    starts = np.concatenate([[0], idx]); ends = np.concatenate([idx, [len(t)]])
    keep = (ends - starts) >= min_bars
    s, e = starts[keep], ends[keep]
    return (t[s], o[s], np.maximum.reduceat(h, starts)[keep], np.minimum.reduceat(l, starts)[keep], c[e - 1])

# ---------------- indicators
def ema(x, n):
    out = np.empty_like(x); k = 2 / (n + 1); out[0] = x[0]
    for i in range(1, len(x)): out[i] = x[i] * k + out[i - 1] * (1 - k)
    return out
ema = njit(ema)

def sma(x, n):
    cs = np.cumsum(np.insert(x, 0, 0.0)); out = np.full(len(x), np.nan)
    out[n - 1:] = (cs[n:] - cs[:-n]) / n
    return out

def rolling_std(x, n):
    m = sma(x, n); m2 = sma(x * x, n)
    return np.sqrt(np.maximum(m2 - m * m, 0))

@njit
def wilder(x, n):
    out = np.full(len(x), np.nan)
    if len(x) < n: return out
    a = np.mean(x[:n]); out[n - 1] = a
    for i in range(n, len(x)):
        a = (a * (n - 1) + x[i]) / n; out[i] = a
    return out

def atr(h, l, c, n=14):
    pc = np.concatenate([[c[0]], c[:-1]])
    tr = np.maximum(h, pc) - np.minimum(l, pc)
    return wilder(tr, n)

def rsi(c, n):
    d = np.diff(c, prepend=c[0])
    g = wilder(np.maximum(d, 0), n); lo = wilder(np.maximum(-d, 0), n)
    return np.where(lo == 0, 100.0, 100 - 100 / (1 + g / np.where(lo == 0, 1, lo)))

def roll_max(x, n):   # max of the previous n values (excluding current)
    out = np.full(len(x), np.nan)
    from numpy.lib.stride_tricks import sliding_window_view as sw
    if len(x) > n: out[n:] = sw(x[:-1], n).max(1)[:len(x) - n]
    return out
def roll_min(x, n):
    out = np.full(len(x), np.nan)
    from numpy.lib.stride_tricks import sliding_window_view as sw
    if len(x) > n: out[n:] = sw(x[:-1], n).min(1)[:len(x) - n]
    return out

def cross_up(a, b):
    out = np.zeros(len(a), bool); out[1:] = (a[1:] > b[1:]) & (a[:-1] <= b[:-1]); return out
def cross_dn(a, b):
    out = np.zeros(len(a), bool); out[1:] = (a[1:] < b[1:]) & (a[:-1] >= b[:-1]); return out

def adx_di(h, l, c, n=14):
    up = np.diff(h, prepend=h[0]); dn = -np.diff(l, prepend=l[0])
    pdm = np.where((up > dn) & (up > 0), up, 0.0); ndm = np.where((dn > up) & (dn > 0), dn, 0.0)
    a = atr(h, l, c, n)
    pdi = 100 * wilder(pdm, n) / a; ndi = 100 * wilder(ndm, n) / a
    dx = 100 * np.abs(pdi - ndi) / np.where(pdi + ndi == 0, 1, pdi + ndi)
    return wilder(np.nan_to_num(dx), n), pdi, ndi

@njit
def supertrend_dir(h, l, c, a, m):
    n = len(c); d = np.zeros(n); ub = np.zeros(n); lb = np.zeros(n); cur = 1
    for i in range(n):
        if np.isnan(a[i]): continue
        mid = (h[i] + l[i]) / 2; bu = mid + m * a[i]; bl = mid - m * a[i]
        ub[i] = bu if (i == 0 or bu < ub[i - 1] or c[i - 1] > ub[i - 1]) else ub[i - 1]
        lb[i] = bl if (i == 0 or bl > lb[i - 1] or c[i - 1] < lb[i - 1]) else lb[i - 1]
        if cur == 1 and c[i] < lb[i]: cur = -1
        elif cur == -1 and c[i] > ub[i]: cur = 1
        d[i] = cur
    return d

# ---------------- engine
@njit
def sim(o, h, l, c, a, sig, hold, slk, tpk, cost):
    n = len(c); ent = np.empty(n, np.int64); R = np.empty(n); k = 0; i = 0
    while i < n - 1:
        d = sig[i]
        if d == 0 or np.isnan(a[i]) or a[i] <= 0:
            i += 1; continue
        e = o[i + 1]; risk = slk * a[i]; sl = e - d * risk
        tp = e + d * tpk * a[i] if tpk > 0 else 0.0
        x = 0.0; j = i + 1; mh = hold[i]
        while True:
            if d == 1:
                if l[j] <= sl: x = min(o[j], sl) if j > i + 1 else sl; break
                if tpk > 0 and h[j] >= tp: x = max(o[j], tp) if j > i + 1 else tp; break
            else:
                if h[j] >= sl: x = max(o[j], sl) if j > i + 1 else sl; break
                if tpk > 0 and l[j] <= tp: x = min(o[j], tp) if j > i + 1 else tp; break
            if j - i >= mh or j == n - 1: x = c[j]; break
            j += 1
        ent[k] = i + 1; R[k] = (d * (x - e) - cost) / risk; k += 1
        i = j
    return ent[:k], R[:k]

# ---------------- signal families
def sgn(buy, sell):
    s = np.zeros(len(buy)); s[buy] = 1; s[sell] = -1; return s

def families(T, o, h, l, c, tf):
    a = atr(h, l, c); out = {}
    for f, s in ((10, 50), (20, 100), (50, 200)):
        ef, es = ema(c, f), ema(c, s); out[f'EMA{f}/{s}'] = ('T', sgn(cross_up(ef, es), cross_dn(ef, es)))
    for nn in (20, 55):
        out[f'Donchian{nn}'] = ('T', sgn(c > roll_max(h, nn), c < roll_min(l, nn)))
    if tf == 'D1':
        for nn in (20, 60, 120):
            r = np.full(len(c), np.nan); r[nn:] = c[nn:] / c[:-nn] - 1
            z = np.zeros(len(c)); out[f'TSMOM{nn}'] = ('T', sgn(cross_up(np.nan_to_num(r), z), cross_dn(np.nan_to_num(r), z)))
    m = ema(c, 12) - ema(c, 26); sl_ = ema(m, 9); e200 = ema(c, 200)
    out['MACD+EMA200'] = ('T', sgn(cross_up(m, sl_) & (c > e200), cross_dn(m, sl_) & (c < e200)))
    mid = sma(c, 20); sd = rolling_std(c, 20); up, lo = mid + 2 * sd, mid - 2 * sd
    out['BollBreak'] = ('T', sgn(cross_up(c, np.nan_to_num(up, nan=1e18)), cross_dn(c, np.nan_to_num(lo, nan=-1e18))))
    e20 = ema(c, 20); ku, kl = e20 + 2 * np.nan_to_num(a), e20 - 2 * np.nan_to_num(a)
    out['Keltner'] = ('T', sgn(cross_up(c, ku), cross_dn(c, kl)))
    ad, pdi, ndi = adx_di(h, l, c)
    pdi, ndi, ad = np.nan_to_num(pdi), np.nan_to_num(ndi), np.nan_to_num(ad)
    out['ADX25+DI'] = ('T', sgn(cross_up(pdi, ndi) & (ad > 25), cross_dn(pdi, ndi) & (ad > 25)))
    st = supertrend_dir(h, l, c, atr(h, l, c, 10), 3.0)
    out['Supertrend'] = ('T', sgn(cross_up(st, np.zeros(len(st))), cross_dn(st, np.zeros(len(st)))))
    e50 = ema(c, 50); ib = np.zeros(len(c), bool); ib[2:] = (h[1:-1] < h[:-2]) & (l[1:-1] > l[:-2])
    ph = np.concatenate([[np.inf], h[:-1]]); pl = np.concatenate([[-np.inf], l[:-1]])
    out['InsideBar'] = ('T', sgn(ib & (c > ph) & (c > e50), ib & (c < pl) & (c < e50)))
    rng = h - l; nr7 = np.zeros(len(c), bool)
    from numpy.lib.stride_tricks import sliding_window_view as sw
    mn = np.full(len(c), np.inf); mn[6:] = sw(rng, 7).min(1); nr7[1:] = rng[:-1] <= mn[:-1]
    out['NR7'] = ('T', sgn(nr7 & (c > ph), nr7 & (c < pl)))
    # reversion
    s200 = np.nan_to_num(sma(c, 200)); r2 = rsi(c, 2)
    out['RSI2+SMA200'] = ('M', sgn((r2 < 5) & (c > s200) & (s200 > 0), (r2 > 95) & (c < s200)))
    r14 = rsi(c, 14)
    out['RSI14'] = ('M', sgn(cross_dn(r14, np.full(len(c), 30.0)), cross_up(r14, np.full(len(c), 70.0))))
    lo0, up0 = np.nan_to_num(lo, nan=-1e18), np.nan_to_num(up, nan=1e18)
    out['BollReentry'] = ('M', sgn(cross_up(c, lo0), cross_dn(c, up0)))
    z = np.nan_to_num((c - mid) / np.where(sd == 0, np.nan, sd))
    out['Zscore2'] = ('M', sgn(cross_dn(z, np.full(len(c), -2.0)), cross_up(z, np.full(len(c), 2.0))))
    if tf == 'D1':
        dn = np.zeros(len(c), bool); dn[1:] = c[1:] < c[:-1]; upc = np.zeros(len(c), bool); upc[1:] = c[1:] > c[:-1]
        for nn in (3, 4):
            alld = sw(dn, nn).all(1); allu = sw(upc, nn).all(1)
            b = np.zeros(len(c), bool); s = np.zeros(len(c), bool); b[nn - 1:] = alld; s[nn - 1:] = allu
            out[f'{nn}inRow'] = ('M', sgn(b, s))
        ibs = (c - l) / np.where(rng == 0, np.nan, rng)
        out['IBS'] = ('M', sgn(np.nan_to_num(ibs, nan=.5) < .2, np.nan_to_num(ibs, nan=.5) > .8))
    hh = np.full(len(c), np.nan); ll = np.full(len(c), np.nan)
    hh[13:] = sw(h, 14).max(1); ll[13:] = sw(l, 14).min(1)
    k = 100 * (c - ll) / np.where(hh - ll == 0, np.nan, hh - ll); ks = np.nan_to_num(sma(np.nan_to_num(k, nan=50), 3), nan=50)
    out['Stoch'] = ('M', sgn(cross_up(ks, np.full(len(c), 20.0)), cross_dn(ks, np.full(len(c), 80.0))))
    pa = np.concatenate([[np.nan], a[:-1]])
    big = np.nan_to_num(rng > 2 * pa)
    out['FadeBigBar'] = ('M', sgn(big.astype(bool) & (c < o), big.astype(bool) & (c > o)))
    return a, out

def sessions(t, o, h, l, c):
    a = atr(h, l, c); hr = ((t // 3600) % 24).astype(int); day = np.floor((t + 3 * 3600) / 86400).astype(np.int64)
    n = len(c); out = {}
    def blank(): return np.zeros(n), np.full(n, 1, np.int64)
    # Asian range breakout
    s, hd = blank(); ah = {}; al = {}
    for i in range(n):
        if hr[i] < 7 and hr[i] >= 0 and ((t[i] // 86400) == (t[i] // 86400)):
            dk = t[i] // 86400; ah[dk] = max(ah.get(dk, -1e18), h[i]); al[dk] = min(al.get(dk, 1e18), l[i])
    done = set()
    for i in range(n):
        dk = t[i] // 86400
        if 7 <= hr[i] <= 10 and dk in ah and dk not in done:
            if c[i] > ah[dk]: s[i] = 1; done.add(dk)
            elif c[i] < al[dk]: s[i] = -1; done.add(dk)
            hd[i] = 15 - hr[i]
    out['S:AsianBreakout'] = (s, hd)
    s, hd = blank(); op7 = {}
    for i in range(n):
        if hr[i] == 7:
            s[i] = 1 if c[i] > o[i] else -1 if c[i] < o[i] else 0; hd[i] = 8; op7[t[i] // 86400] = o[i]
    out['S:London7'] = (s, hd)
    s, hd = blank()
    for i in range(n):
        if hr[i] == 12 and (t[i] // 86400) in op7:
            mv = c[i] - op7[t[i] // 86400]; s[i] = -1 if mv > 0 else 1 if mv < 0 else 0; hd[i] = 7
    out['S:NYfade'] = (s, hd)
    # previous day high/low
    dh = {}; dl = {}
    for i in range(n):
        dh[day[i]] = max(dh.get(day[i], -1e18), h[i]); dl[day[i]] = min(dl.get(day[i], 1e18), l[i])
    days = sorted(dh); prevd = {d: days[k - 1] for k, d in enumerate(days) if k}
    sb, hb = blank(); sf, hf = blank(); done = set()
    for i in range(n):
        pd = prevd.get(day[i])
        if pd is None or day[i] in done: continue
        if c[i] > dh[pd]: sb[i] = 1; sf[i] = -1; done.add(day[i])
        elif c[i] < dl[pd]: sb[i] = -1; sf[i] = 1; done.add(day[i])
        hb[i] = 8; hf[i] = 8
    out['S:PrevDayBreak'] = (sb, hb); out['S:PrevDayFade'] = (sf, hf)
    s, hd = blank()
    for i in range(1, n):
        if t[i] - t[i - 1] > 40 * 3600:
            g = o[i] - c[i - 1]
            if not np.isnan(a[i - 1]) and abs(g) > 0.5 * a[i - 1]:
                s[i] = -1 if g > 0 else 1; hd[i] = 10
    out['S:MondayGapFade'] = (s, hd)
    return a, out

def stats(ent_t, R, lo, hi):
    m = (ent_t >= lo) & (ent_t < hi); x = R[m]
    if len(x) < 2: return 0, 0.0, 0.0, 0.0
    sd = x.std(ddof=1)
    return len(x), float(x.sum()), float(x.mean()), float(x.mean() / (sd / math.sqrt(len(x)))) if sd > 0 else 0.0

def run(use_fake=False):
    res = {}   # variant -> market -> (ent_times, R)
    for mi, p in enumerate(MARKETS):
        t, o, h, l, c = load(p)
        if use_fake: t, o, h, l, c = fake(t, c, 100 + mi)
        cost = SPREAD[p] * pip(p)
        for tf, sec, mb in (('D1', 86400, 4), ('H4', 14400, 2)):
            T, O, H, L, C = resample(t, o, h, l, c, sec, mb)
            A, fams = families(T, O, H, L, C, tf)
            for name, (kind, sig) in fams.items():
                for ex, (slk, tpk, hold) in (('T', (1.5, 3.0, 20)), ('M', (1.5, 1.5, 10))):
                    key = f'{tf} {name} exit{ex}' + ('' if ex == kind else '*')
                    e, R = sim(O, H, L, C, A, sig.astype(np.float64), np.full(len(C), hold, np.int64), slk, tpk, cost)
                    res.setdefault(key, {})[p] = (T[e], R)
        A, ss = sessions(t, o, h, l, c)
        for name, (sig, hold) in ss.items():
            e, R = sim(o, h, l, c, A, sig, hold, 2.0, 0.0, cost)
            res.setdefault(name, {})[p] = (t[e], R)
        print('done', p, flush=True)
    return res

def evaluate(res):
    rows = []
    for k, mk in res.items():
        allt = np.concatenate([v[0] for v in mk.values()]); allR = np.concatenate([v[1] for v in mk.values()])
        n, tot, avg, tt = stats(allt, allR, *FIND)
        pos_m = sum(stats(v[0], v[1], *FIND)[1] > 0 for v in mk.values())
        subs = sum(stats(allt, allR, *s)[1] > 0 for s in SUBS)
        surv = avg > 0 and tt >= 3.0 and pos_m >= 6 and subs >= 2
        row = dict(variant=k, find_trades=n, find_R=round(tot, 1), find_avgR=round(avg, 4), find_t=round(tt, 2),
                   find_markets_pos=int(pos_m), find_subperiods_pos=int(subs), survives_find=bool(surv))
        if surv:
            n2, tot2, avg2, tt2 = stats(allt, allR, *CONF)
            pos2 = sum(stats(v[0], v[1], *CONF)[1] > 0 for v in mk.values())
            s2 = [round(stats(allt, allR, *s)[1], 1) for s in CONF_SUBS]
            row.update(conf_trades=n2, conf_R=round(tot2, 1), conf_avgR=round(avg2, 4), conf_t=round(tt2, 2),
                       conf_markets_pos=int(pos2), conf_2016_19_R=s2[0], conf_2020_26_R=s2[1],
                       PASS=bool(avg2 > 0 and tt2 >= 2.0 and s2[0] > 0 and s2[1] > 0 and pos2 >= 6))
        rows.append(row)
    rows.sort(key=lambda r: -r['find_t'])
    return rows

if __name__ == '__main__':
    fk = '--fake' in sys.argv
    rows = evaluate(run(fk))
    tag = 'FAKE' if fk else 'REAL'
    print(tag, 'variants', len(rows), 'survive find', sum(r['survives_find'] for r in rows),
          'PASS confirm', sum(r.get('PASS', False) for r in rows))
    for r in rows[:15]: print(json.dumps(r))
    json.dump(rows, open(os.path.join(ROOT, f'research/results/batch16_{tag}_2026-12-24.json'), 'w'), indent=1)
