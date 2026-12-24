#!/usr/bin/env python3
"""Batch 12: variants of the Claude desk checklist (see PREREGISTRATION_batch12.md). Uses saved data only."""
import sys, os, json, random, bisect, gzip, csv
from datetime import timedelta
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "research"), ROOT]
import save_history as SH, signals as S, news_calendar as NC, batch6_test as T6, cot_demo as CD
NOW = S.from_iso('2026-12-19T00:00:00Z')
SPREAD = {'EUR/USD': 0.7, 'GBP/USD': 0.8, 'USD/JPY': 0.8, 'XAU/USD': 1.8}
NEWS = [(t, c) for t, c, _ in NC.load() if t < S.from_iso('2025-01-01T00:00:00Z')] + \
       [(S.from_iso(r['time_utc']), r['currency']) for r in
        csv.DictReader(gzip.open(os.path.join(ROOT, 'research/data/ff_calendar_high_2025_2026.csv.gz'), 'rt'))]

def ema(v, n):
    k = 2 / (n + 1); o = [v[0]]
    for x in v[1:]: o.append(x * k + o[-1] * (1 - k))
    return o

def adx_series(c, n=14):
    out = [None] * len(c); atr = [None] * len(c); T = None; dx = []; a = None; tr = []; pdm = []; ndm = []
    for i in range(1, len(c)):
        h, l, pc = c[i]['high'], c[i]['low'], c[i - 1]['close']; up = h - c[i - 1]['high']; dn = c[i - 1]['low'] - l
        tr.append(max(h - l, abs(h - pc), abs(l - pc))); pdm.append(up if up > dn and up > 0 else 0); ndm.append(dn if dn > up and dn > 0 else 0)
        j = len(tr) - 1
        if j < n - 1: continue
        if T is None: T, P, N = sum(tr[:n]), sum(pdm[:n]), sum(ndm[:n])
        else: T, P, N = T - T / n + tr[j], P - P / n + pdm[j], N - N / n + ndm[j]
        pi, mi = 100 * P / T, 100 * N / T; dx.append(100 * abs(pi - mi) / (pi + mi) if pi + mi else 0)
        atr[i] = T / n
        if len(dx) == n: a = sum(dx) / n
        elif len(dx) > n: a = (a * (n - 1) + dx[-1]) / n
        out[i] = a
    return out, atr

def cot_weeks():
    """pair -> list of (start, end, direction) for signal 2 weeks."""
    cot = T6.load_cot(); out = {}
    for ccy, (p, sgn) in T6.COT_PAIRS.items():
        if p not in SPREAD: continue
        w = cot[ccy]
        for j in range(len(w)):
            sig = T6.cot_signal("C3", w, j)
            if sig:
                t0 = CD.trade_monday(w[j]["date"])
                out.setdefault(p, []).append((t0, t0 + timedelta(days=5), sig * sgn))
    return out

H = {p: [c for c in SH.load(p) if c['time'] < NOW] for p in S.PAIRS}

def events(adx4_min=15, hours=None, cot=None):
    ev = []
    for p in S.PAIRS:
        if cot is not None and p not in cot: continue
        h = H[p]; pip = S.pip_size(p)
        cl = [c['close'] for c in h]; e20 = ema(cl, 20); e50 = ema(cl, 50); ad1, atr1 = adx_series(h)
        c4 = S.build_candles(h, 4, NOW); ad4, _ = adx_series(c4)
        e4a = ema([c['close'] for c in c4], 20); e4b = ema([c['close'] for c in c4], 50)
        t4 = [c['time'] + timedelta(hours=4) for c in c4]
        dl = S.build_candles(h, 24, NOW); dcl = [c['close'] for c in dl]; td = [c['time'] + timedelta(hours=24) for c in dl]
        nt = sorted(t for t, cc in NEWS if cc in (p[:3], p[4:]))
        for i in range(300, len(h) - 1):
            dec = h[i]['time'] + timedelta(hours=1)
            if dec.weekday() >= 5 or (dec.weekday() == 4 and dec.hour * 60 >= 17 * 60 + 30) or (dec.weekday() == 0 and dec.hour < 1): continue
            if hours and not hours[0] <= dec.hour <= hours[1]: continue
            k4 = bisect.bisect_right(t4, dec) - 1; kd = bisect.bisect_right(td, dec) - 1
            if k4 < 60 or kd < 25: continue
            tr4 = 1 if e4a[k4] > e4b[k4] else -1
            trd = 1 if dcl[kd] > sum(dcl[kd - 19:kd + 1]) / 20 else -1
            if tr4 != trd: continue
            dirn = tr4
            if (ad1[i] or 0) < 15 or (ad4[k4] or 0) < adx4_min: continue
            A = atr1[i]; c = h[i]; prev = h[i - 1]
            if not any((h[j]['low'] <= e20[j]) if dirn == 1 else (h[j]['high'] >= e20[j]) for j in range(i - 5, i + 1)): continue
            dd = dirn * (c['close'] - e20[i])
            if dd < 0 or dd > 1.5 * A or dirn * (e20[i] - e50[i]) < 0: continue
            body = dirn * (c['close'] - c['open']); rng = c['high'] - c['low']
            if rng <= 0 or body < 0.3 * rng or not (c['close'] > prev['high'] if dirn == 1 else c['close'] < prev['low']): continue
            k = bisect.bisect_left(nt, dec - timedelta(minutes=30))
            if k < len(nt) and nt[k] <= dec + timedelta(hours=3): continue
            if cot is not None and not any(a <= dec < b and d == dirn for a, b, d in cot[p]): continue
            swing = min(x['low'] for x in h[i - 5:i + 1]) if dirn == 1 else max(x['high'] for x in h[i - 5:i + 1])
            sl = min(max(abs(c['close'] - swing) + 0.2 * A, 1.0 * A), 2.5 * A)
            ev.append((dec, p, dirn, sl / pip, i))
    ev.sort()
    return ev

def sim(h, i, dirn, slp, pip, spread, dec, tp_r, hold):
    e = h[i + 1]['open']; sl = e - dirn * slp * pip; tp = e + dirn * tp_r * slp * pip
    for j in range(i + 1, len(h)):
        x = h[j]
        if x['time'] >= dec + hold: return dirn * (h[j - 1]['close'] - e) / pip - spread, h[j - 1]['time'] + timedelta(hours=1)
        if (x['low'] <= sl) if dirn == 1 else (x['high'] >= sl): return -slp - spread, x['time'] + timedelta(hours=1)
        if (x['high'] >= tp) if dirn == 1 else (x['low'] <= tp): return tp_r * slp - spread, x['time'] + timedelta(hours=1)
    return None

def run(ev, tp_r, hold, rng=None):
    trades = []; perday = {}
    for dec, p, dirn, slp, i in ev:
        act = [t for t in trades[-4:] if t[1] > dec]
        if any(t[2] == p for t in act) or len(act) >= 2 or perday.get(dec.date(), 0) >= 4: continue
        d = dirn if rng is None else rng.choice((1, -1))
        r = sim(H[p], i, d, slp, S.pip_size(p), SPREAD[p], dec, tp_r, hold)
        if not r: continue
        perday[dec.date()] = perday.get(dec.date(), 0) + 1
        trades.append((dec, r[1], p, r[0] / slp))
    return trades

def test(name, ev, tp_r=1.5, hold=timedelta(hours=24), npairs=4):
    tr = run(ev, tp_r, hold); R = [t[3] for t in tr]; half = len(tr) // 2
    rng = random.Random(12); rs = sorted(sum(t[3] for t in run(ev, tp_r, hold, rng)) for _ in range(400))
    beat = sum(x < sum(R) for x in rs) / len(rs)
    pp = {p: round(sum(t[3] for t in tr if t[2] == p), 1) for p in S.PAIRS if any(t[2] == p for t in tr)}
    h1, h2 = sum(R[:half]), sum(R[half:])
    need = 3 if npairs == 4 else 2
    ok = beat >= 0.995 and h1 > 0 and h2 > 0 and sum(v > 0 for v in pp.values()) >= need
    res = dict(trades=len(tr), win_pct=round(100 * sum(r > 0 for r in R) / max(len(R), 1), 1), total_R=round(sum(R), 1),
               halves=[round(h1, 1), round(h2, 1)], per_pair=pp, beats_random_pct=round(100 * beat, 1), PASS=ok)
    print(name, json.dumps(res)); return res

if __name__ == "__main__":
    out = {}
    base = events()
    out['BASE'] = test('BASE', base)
    out['V1'] = test('V1 TP=1R', base, tp_r=1.0)
    out['V2'] = test('V2 4H ADX>=25', events(adx4_min=25))
    out['V3'] = test('V3 07-16 UTC', events(hours=(7, 16)))
    out['V4'] = test('V4 no 24h limit', base, hold=timedelta(days=5))
    out['V5'] = test('V5 signal 2 filter', events(cot=cot_weeks()), npairs=3)
    os.makedirs(os.path.join(ROOT, 'research/results'), exist_ok=True)
    json.dump(out, open(os.path.join(ROOT, 'research/results/batch12_desk_2026-12-24.json'), 'w'), indent=1)
