#!/usr/bin/env python3
"""Batch 13 (see PREREGISTRATION_batch13.md). Saved data only."""
import sys, os, json, random, calendar
from datetime import datetime, timedelta, timezone, date
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "research"), ROOT]
import save_history as SH, signals as S

def opens(pair):
    h = SH.load(pair); return {c['time']: c['open'] for c in h}, S.pip_size(pair)

def leg(o, pip, t_in, t_out, d, spread):
    if t_in in o and t_out in o: return d * (o[t_out] - o[t_in]) / pip - spread
    return None

def halves(xs):
    xs = sorted(xs); m = len(xs) // 2
    return round(sum(v for _, v in xs[:m]), 1), round(sum(v for _, v in xs[m:]), 1)

out = {}
# ---- J gotobi
o, pip = opens('USD/JPY'); sp = 1.2
def gotobi_days(y, m):
    last = calendar.monthrange(y, m)[1]; ds = []
    for d in (5, 10, 15, 20, 25, last):
        x = date(y, m, d)
        while x.weekday() >= 5: x -= timedelta(days=1)
        ds.append(x)
    return set(ds)
G = set(); 
for y in range(2020, 2027):
    for m in range(1, 13): G |= gotobi_days(y, m)
res = {}; 
d0 = date(2020, 2, 3)
while d0 <= date(2026, 12, 18):
    if d0.weekday() < 5:
        t = datetime(d0.year, d0.month, d0.day, tzinfo=timezone.utc)
        r = leg(o, pip, t - timedelta(hours=2), t + timedelta(hours=1), 1, sp)
        if r is not None: res[d0] = r
    d0 += timedelta(days=1)
got = [(d, v) for d, v in res.items() if d in G]; ordn = [v for d, v in res.items() if d not in G]
avg = sum(v for _, v in got) / len(got)
rng = random.Random(13); rs = [sum(rng.sample(ordn, len(got))) / len(got) for _ in range(2000)]
beat = sum(x < avg for x in rs) / 2000
h = halves(got)
out['J'] = dict(trades=len(got), total_pips=round(sum(v for _, v in got), 1), avg_pips=round(avg, 2),
                ordinary_day_avg=round(sum(ordn) / len(ordn), 2), win_pct=round(100 * sum(v > 0 for _, v in got) / len(got), 1),
                halves=h, beats_random_pct=round(100 * beat, 1), PASS=beat >= 0.995 and h[0] > 0 and h[1] > 0)

# ---- coin-flip helper
def coin(trades, n=400):
    """trades: list of (time, pips_if_rule_dir, raw_move_in_rule_dir, spread)."""
    real = sum(t[1] for t in trades); rng = random.Random(7); rs = []
    for _ in range(n):
        rs.append(sum((m if rng.random() < .5 else -m) - s for _, _, m, s in trades))
    return sum(x < real for x in rs) / n

# ---- I intraday
tr_all = []; per = {}
for p, sp in (('EUR/USD', 0.7), ('GBP/USD', 0.8)):
    o, pip = opens(p); tr = []
    for t in sorted(o):
        if t.weekday() >= 5 or t < datetime(2020, 2, 3, tzinfo=timezone.utc): continue
        if t.hour == 7:
            m = leg(o, pip, t, t + timedelta(hours=5), -1, 0)
            if m is not None: tr.append((t, m - sp, m, sp))
        if t.hour == 13:
            m = leg(o, pip, t, t + timedelta(hours=7), 1, 0)
            if m is not None: tr.append((t, m - sp, m, sp))
    per[p] = round(sum(x[1] for x in tr), 1); tr_all += tr
h = halves([(t[0], t[1]) for t in tr_all]); beat = coin(tr_all)
out['I'] = dict(trades=len(tr_all), total_pips=round(sum(t[1] for t in tr_all), 1), per_pair=per,
                gross_before_spread=round(sum(t[2] for t in tr_all), 1), halves=h, beats_random_pct=round(100 * beat, 1),
                PASS=beat >= 0.995 and h[0] > 0 and h[1] > 0 and all(v > 0 for v in per.values()))

# ---- G gold overnight
o, pip = opens('XAU/USD'); sp = 3.0; tr = []
for t in sorted(o):
    if t.hour == 23 and t.weekday() in (6, 0, 1, 2, 3):
        m = leg(o, pip, t, t + timedelta(hours=8), 1, 0)
        if m is not None: tr.append((t, m - sp, m, sp))
h = halves([(t[0], t[1]) for t in tr]); beat = coin(tr)
out['G'] = dict(trades=len(tr), total_pips=round(sum(t[1] for t in tr), 1), usd_per_001_lot=round(sum(t[1] for t in tr) * 0.1, 2),
                win_pct=round(100 * sum(t[1] > 0 for t in tr) / len(tr), 1), halves=h, beats_random_pct=round(100 * beat, 1),
                PASS=beat >= 0.995 and h[0] > 0 and h[1] > 0)
for k, v in out.items(): print(k, json.dumps(v, default=str))
json.dump(out, open(os.path.join(ROOT, 'research/results/batch13_2026-12-24.json'), 'w'), indent=1, default=str)
