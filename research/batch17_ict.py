#!/usr/bin/env python3
"""Batch 17: ICT setups as fixed rules (see PREREGISTRATION_batch17.md).
Part A (1H, 2004-2026): python3 research/batch17_ict.py A [--fake]
Part B (M5 Silver Bullet, 2014-2026): python3 research/batch17_ict.py B [--fake]"""
import sys, os, csv, gzip, json, math
from datetime import datetime, timezone, timedelta
import numpy as np
from numba import njit
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "research"))
import batch16_search as B

def nth_sun(y, mo, n):
    d = datetime(y, mo, 1); d += timedelta(days=(6 - d.weekday()) % 7); return d + timedelta(weeks=n - 1)
def last_sun(y, mo):
    d = datetime(y, mo + 1, 1) - timedelta(days=1); return d - timedelta(days=(d.weekday() + 1) % 7)
_dst = {}
def ny_offset(ts):
    """hours to add to UTC to get New York local time"""
    t = datetime.fromtimestamp(ts, timezone.utc).replace(tzinfo=None); y = t.year
    if y not in _dst:
        a, b = (nth_sun(y, 3, 2), nth_sun(y, 11, 1)) if y >= 2007 else (nth_sun(y, 4, 1), last_sun(y, 10))
        _dst[y] = (a + timedelta(hours=7), b + timedelta(hours=6))   # 2am local in UTC
    a, b = _dst[y]
    return -4 if a <= t < b else -5

def ny_fields(t):
    off = np.array([ny_offset(x) for x in t]) * 3600
    loc = t + off
    hour = ((loc // 3600) % 24).astype(np.int64)
    minute = ((loc // 60) % 60).astype(np.int64)
    day = (loc // 86400).astype(np.int64)
    return hour, minute, day

def day_refs(h, l, hour, day, asian_from):
    """per bar: Asian range of the previous evening (NY hours >= asian_from on day-1) and previous day high/low"""
    n = len(h); ahi = np.full(n, np.nan); alo = np.full(n, np.nan); phi = np.full(n, np.nan); plo = np.full(n, np.nan)
    dhi, dlo, ehi, elo = {}, {}, {}, {}
    for i in range(n):
        d = day[i]
        dhi[d] = max(dhi.get(d, -1e18), h[i]); dlo[d] = min(dlo.get(d, 1e18), l[i])
        if hour[i] >= asian_from:
            ehi[d] = max(ehi.get(d, -1e18), h[i]); elo[d] = min(elo.get(d, 1e18), l[i])
    days = sorted(dhi); prev = {d: days[k - 1] for k, d in enumerate(days) if k}
    for i in range(n):
        p = prev.get(day[i])
        if p is None: continue
        phi[i], plo[i] = dhi[p], dlo[p]
        if p in ehi: ahi[i], alo[i] = ehi[p], elo[p]
    return ahi, alo, phi, plo

@njit
def ict(o, h, l, c, a, hour, day, rhi, rlo, kz0, kz1, entry_mode, target_mode, cost,
        mss_win, swing_n, fill_win, last_entry_hour, exit_hour):
    """entry_mode 0 = FVG middle, 1 = OTE 70.5%; target_mode 0 = 2R, 1 = opposite side of reference range"""
    n = len(c); out_i = np.empty(n, np.int64); out_r = np.empty(n); k = 0
    done_day = -1; i = swing_n
    while i < n - 2:
        if day[i] == done_day or hour[i] < kz0 or hour[i] >= kz1 or np.isnan(rhi[i]) or np.isnan(a[i]):
            i += 1; continue
        d = 0
        if h[i] > rhi[i]: d = -1
        elif l[i] < rlo[i]: d = 1
        if d == 0:
            i += 1; continue
        swing = 1e18
        if d == -1:
            swing = l[i - swing_n]
            for q in range(i - swing_n, i): swing = min(swing, l[q])
            ext = h[i]
        else:
            swing = h[i - swing_n]
            for q in range(i - swing_n, i): swing = max(swing, h[q])
            ext = l[i]
        j = -1
        for q in range(i + 1, min(i + 1 + mss_win, n)):
            if day[q] != day[i]: break
            if d == -1:
                ext = max(ext, h[q])
                if c[q] < swing: j = q; break
            else:
                ext = min(ext, l[q])
                if c[q] > swing: j = q; break
        if j < 0:
            i += 1; continue
        done_day = day[i]
        # entry
        entry = np.nan
        if entry_mode == 0:
            for kk in range(j, i, -1):
                if kk - 2 < i - 1: break
                if d == -1 and h[kk] < l[kk - 2]: entry = (l[kk - 2] + h[kk]) / 2; break
                if d == 1 and l[kk] > h[kk - 2]: entry = (h[kk - 2] + l[kk]) / 2; break
        else:
            if d == -1:
                lo = l[i]
                for q in range(i, j + 1): lo = min(lo, l[q])
                entry = lo + 0.705 * (ext - lo)
            else:
                hi = h[i]
                for q in range(i, j + 1): hi = max(hi, h[q])
                entry = hi - 0.705 * (hi - ext)
        if np.isnan(entry):
            i = j + 1; continue
        sl = ext - d * 0.1 * a[j]
        risk = (sl - entry) * (-d)
        if risk < 3 * cost or risk <= 0:
            i = j + 1; continue
        if target_mode == 0:
            tp = entry + d * 2 * risk
        else:
            tp = rlo[i] if d == -1 else rhi[i]
            if (tp - entry) * d < risk:
                i = j + 1; continue
        # fill
        m = -1
        for q in range(j + 1, min(j + 1 + fill_win, n)):
            if day[q] != day[i] or hour[q] > last_entry_hour: break
            if (d == -1 and h[q] >= entry) or (d == 1 and l[q] <= entry): m = q; break
        if m < 0:
            i = j + 1; continue
        x = np.nan; q = m
        if (d == -1 and h[m] >= sl) or (d == 1 and l[m] <= sl):
            x = sl
        else:
            q = m + 1
            while q < n:
                if day[q] != day[m] or hour[q] > exit_hour:
                    x = c[q - 1]; break
                if (d == -1 and h[q] >= sl) or (d == 1 and l[q] <= sl): x = sl; break
                if (d == -1 and l[q] <= tp) or (d == 1 and h[q] >= tp): x = tp; break
                if hour[q] == exit_hour and (q + 1 >= n or day[q + 1] != day[q] or hour[q + 1] > exit_hour):
                    x = c[q]; break
                q += 1
            if np.isnan(x): x = c[n - 1]
        out_i[k] = m; out_r[k] = (d * (x - entry) - cost) / risk; k += 1
        i = q + 1
    return out_i[:k], out_r[:k]

def evaluate(res, FIND, SUBS, CONF, CONF_SUBS):
    rows = []
    for key, mk in res.items():
        allt = np.concatenate([v[0] for v in mk.values()]); allR = np.concatenate([v[1] for v in mk.values()])
        n, tot, avg, tt = B.stats(allt, allR, *FIND)
        pos_m = sum(B.stats(v[0], v[1], *FIND)[1] > 0 for v in mk.values())
        subs = sum(B.stats(allt, allR, *s)[1] > 0 for s in SUBS)
        surv = avg > 0 and tt >= 3.0 and pos_m >= 6 and subs >= 2
        row = dict(variant=key, find_trades=n, find_R=round(tot, 1), find_avgR=round(avg, 4), find_t=round(tt, 2),
                   find_win_pct=round(100 * float((allR[(allt >= FIND[0]) & (allt < FIND[1])] > 0).mean()), 1) if n else 0,
                   find_markets_pos=int(pos_m), find_subperiods_pos=int(subs), survives_find=bool(surv))
        n2, tot2, avg2, tt2 = B.stats(allt, allR, *CONF)
        s2 = [round(B.stats(allt, allR, *s)[1], 1) for s in CONF_SUBS]
        pos2 = sum(B.stats(v[0], v[1], *CONF)[1] > 0 for v in mk.values())
        row.update(conf_trades=n2, conf_R=round(tot2, 1), conf_t=round(tt2, 2), conf_sub_R=s2, conf_markets_pos=int(pos2))
        row["PASS"] = bool(surv and avg2 > 0 and tt2 >= 2.0 and all(x > 0 for x in s2) and pos2 >= 6)
        rows.append(row)
    rows.sort(key=lambda r: -r["find_t"])
    return rows

def part_a(fake):
    res = {}
    for mi, p in enumerate(B.MARKETS):
        t, o, h, l, c = B.load(p)
        if fake: t, o, h, l, c = B.fake(t, c, 300 + mi)
        hour, minute, day = ny_fields(t)
        a = B.atr(h, l, c)
        ahi, alo, phi, plo = day_refs(h, l, hour, day, 20)
        cost = B.SPREAD[p] * B.pip(p)
        for kzn, (k0, k1) in (("London", (2, 5)), ("NY", (7, 10))):
            for rn, (rh, rl) in (("Asian", (ahi, alo)), ("PDH/PDL", (phi, plo))):
                for en, em in (("FVG", 0), ("OTE", 1)):
                    for tn, tm in (("2R", 0), ("Liq", 1)):
                        e, R = ict(o, h, l, c, a, hour, day, rh, rl, k0, k1, em, tm, cost, 4, 5, 6, 14, 15)
                        res.setdefault(f"A {kzn} KZ | {rn} | {en} | {tn}", {})[p] = (t[e], R)
        print("done", p, flush=True)
    Y = B.Y
    return evaluate(res, (Y(2004), Y(2016)), [(Y(2004), Y(2008)), (Y(2008), Y(2012)), (Y(2012), Y(2016))],
                    (Y(2016), Y(2027)), [(Y(2016), Y(2020)), (Y(2020), Y(2027))])

def load_m5(p):
    with gzip.open(os.path.join(ROOT, "research/data/mt5_m5", p.replace("/", "") + "_5m.csv.gz"), "rt") as f:
        r = list(csv.reader(f))[1:]
    t = np.array([datetime.fromisoformat(x[0].replace("Z", "+00:00")).timestamp() for x in r])
    a = np.array([[float(v) for v in x[1:5]] for x in r])
    return t, a[:, 0], a[:, 1], a[:, 2], a[:, 3]

def range_before(h, l, t, hour, minute, day, w0):
    """per bar: high/low of the 2 hours before window start w0 (NY) on the same NY day"""
    n = len(h); rh = np.full(n, np.nan); rl = np.full(n, np.nan); hi, lo = {}, {}
    for i in range(n):
        if w0 - 2 <= hour[i] < w0:
            d = day[i]; hi[d] = max(hi.get(d, -1e18), h[i]); lo[d] = min(lo.get(d, 1e18), l[i])
    for i in range(n):
        if day[i] in hi: rh[i], rl[i] = hi[day[i]], lo[day[i]]
    return rh, rl

def part_b(fake):
    res = {}
    for mi, p in enumerate(B.MARKETS):
        t, o, h, l, c = load_m5(p)
        if fake:
            rng = np.random.default_rng(500 + mi)
            lr = np.diff(np.log(c)); sd = np.std(lr[np.abs(lr) < 10 * np.std(lr)])
            steps = rng.normal(0, sd / math.sqrt(10), (len(t), 10)); path = np.log(c[0]) + np.cumsum(steps.ravel()).reshape(len(t), 10)
            o = np.exp(np.concatenate([[np.log(c[0])], path[:-1, -1]])); h = np.maximum(o, np.exp(path.max(1)))
            l = np.minimum(o, np.exp(path.min(1))); c = np.exp(path[:, -1])
        hour, minute, day = ny_fields(t)
        a = B.atr(h, l, c)
        cost = B.SPREAD[p] * B.pip(p)
        for wn, w0 in (("London 3-4", 3), ("AM 10-11", 10), ("PM 2-3", 14)):
            rh, rl = range_before(h, l, t, hour, minute, day, w0)
            for tn, tm in (("2R", 0), ("Liq", 1)):
                # kill zone = the window hour; shift within 6 candles; fill within the window (12 candles max, hour must stay w0)
                e, R = ict(o, h, l, c, a, hour, day, rh, rl, w0, w0 + 1, 0, tm, cost, 6, 6, 12, w0, 15)
                res.setdefault(f"B Silver Bullet {wn} | {tn}", {})[p] = (t[e], R)
        print("done", p, flush=True)
    Y = B.Y
    return evaluate(res, (Y(2014), Y(2020)), [(Y(2014), Y(2016)), (Y(2016), Y(2018)), (Y(2018), Y(2020))],
                    (Y(2020), Y(2027)), [(Y(2020), Y(2023)), (Y(2023), Y(2027))])

if __name__ == "__main__":
    part, fake = sys.argv[1], "--fake" in sys.argv
    rows = part_a(fake) if part == "A" else part_b(fake)
    tag = f"{part}_{'FAKE' if fake else 'REAL'}"
    print(tag, "variants", len(rows), "survive find", sum(r["survives_find"] for r in rows), "PASS", sum(r["PASS"] for r in rows))
    for r in rows: print(json.dumps(r))
    json.dump(rows, open(os.path.join(ROOT, f"research/results/batch17_{tag}_2026-12-25.json"), "w"), indent=1)
