#!/usr/bin/env python3
"""Batch 15: signal 2 add-on on 6 cross pairs, 2005-2019 (see PREREGISTRATION_batch15.md)."""
import sys, os, json, random
from datetime import datetime, timedelta, timezone
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "research"), ROOT]
import signals as S, smc_batch_test as B, batch6_test as T, batch5_test as B5, news_calendar as NC
import addon_demo as AD
import csv, gzip
END = datetime(2020, 1, 1, tzinfo=timezone.utc); NOW = datetime(2021, 6, 30, tzinfo=timezone.utc)
def load_old(pair):
    with gzip.open(os.path.join(ROOT, "research/data/mt5_old", pair.replace("/", "") + "_1h.csv.gz"), "rt") as f:
        return [{"time": S.from_iso(r["time"]), "open": float(r["open"]), "high": float(r["high"]),
                 "low": float(r["low"]), "close": float(r["close"])} for r in csv.DictReader(f)]
def halves(rows):
    rows = sorted(rows); m = len(rows) // 2
    return round(sum(r for _, r in rows[:m]), 1), round(sum(r for _, r in rows[m:]), 1), str(rows[m][0].date())
CROSSES = {"EUR/JPY": 1.2, "GBP/JPY": 1.8, "EUR/GBP": 1.0, "AUD/JPY": 1.4, "EUR/AUD": 1.8, "GBP/CHF": 2.0}
B5.SPREAD.update(CROSSES)
B.SPREADS.update(CROSSES)
cot = T.load_cot()
# currency value per week: +1 buy currency vs USD, -1 sell, from the USD pair signal (sig * sgn = pair direction)
ccy_week = {}
for ccy, (p, sgn) in T.COT_PAIRS.items():
    if p == "XAU/USD": continue
    base, quote = p.split("/")
    cur = base if quote == "USD" else quote
    w = cot[ccy]
    for j in range(len(w)):
        s = T.cot_signal("C3", w, j)
        if s:
            mon = (w[j]["date"] + timedelta(days=6)).date()
            d = s * sgn                                  # pair direction
            ccy_week[(cur, mon)] = d if quote == "USD" else -d
dirs = {}
mons = sorted({m for _, m in ccy_week})
for p in CROSSES:
    b, q = p.split("/")
    for m in mons:
        v = ccy_week.get((b, m), 0) - ccy_week.get((q, m), 0)
        if v: dirs[(p, m)] = 1 if v > 0 else -1
news = [(t, c) for t, c, _ in NC.load()]
start = datetime(2005, 1, 1, tzinfo=timezone.utc)
h1s = {p: load_old(p) for p in CROSSES}
ctx = B.prepare(h1s, NOW)
rows, per = [], {}
for p in CROSSES:
    for t in AD.scan(p, ctx[p]["c"], ctx[p]["atr"], dirs, news, start):
        if t["status"] != "closed": continue
        wk = datetime.fromisoformat(t["week_of"]).replace(tzinfo=timezone.utc)
        if wk >= END: continue
        rows.append((wk, t["r"])); per[p] = round(per.get(p, 0) + t["r"], 2)
R = [r for _, r in rows]
h1, h2, split = halves(rows)
rng = random.Random(3); boots = sorted(sum(rng.choice(R) for _ in R) / len(R) for _ in range(2000))
pos = sum(b > 0 for b in boots) / 2000
res = dict(weeks_with_direction=len(dirs), trades=len(R), win_pct=round(100 * sum(r > 0 for r in R) / len(R), 1),
           total_R=round(sum(R), 1), avg_R=round(sum(R) / len(R), 3), halves=[h1, h2], split=split, per_pair=per,
           bootstrap_mean_positive_pct=round(100 * pos, 1),
           PASS=h1 > 0 and h2 > 0 and sum(v > 0 for v in per.values()) >= 4 and pos >= 0.95)
print(json.dumps(res))
json.dump(res, open(os.path.join(ROOT, "research/results/batch15_addon_crosses_2026-12-24.json"), "w"), indent=1)
