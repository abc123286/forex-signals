#!/usr/bin/env python3
"""Batch 14: confirm gold overnight, signal 2 add-on and the main bot on 2004-2019 MT5 history (see PREREGISTRATION_batch14.md)."""
import sys, os, csv, gzip, json, random
from datetime import datetime, timedelta, timezone
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "research"), ROOT]
import signals as S, smc_batch_test as B, batch6_test as T, batch5_test as B5, news_calendar as NC
import addon_demo as AD, backtest as BT
END = datetime(2020, 1, 1, tzinfo=timezone.utc)
NOW = datetime(2021, 6, 30, tzinfo=timezone.utc)

def load_old(pair):
    with gzip.open(os.path.join(ROOT, "research/data/mt5_old", pair.replace("/", "") + "_1h.csv.gz"), "rt") as f:
        return [{"time": S.from_iso(r["time"]), "open": float(r["open"]), "high": float(r["high"]),
                 "low": float(r["low"]), "close": float(r["close"])} for r in csv.DictReader(f)]

def halves(rows):
    rows = sorted(rows); m = len(rows) // 2
    return round(sum(r for _, r in rows[:m]), 1), round(sum(r for _, r in rows[m:]), 1), str(rows[m][0].date())

out = {}
# ---------- G gold overnight
h = [c for c in load_old("XAU/USD") if c["time"] < END]
o = {c["time"]: c["open"] for c in h}; pip = 0.1; sp = 3.0; tr = []
for t in sorted(o):
    if t.hour == 23 and t.weekday() in (6, 0, 1, 2, 3) and t + timedelta(hours=8) in o:
        m = (o[t + timedelta(hours=8)] - o[t]) / pip
        tr.append((t, m - sp, m))
real = sum(x[1] for x in tr); rng = random.Random(7)
rs = [sum((m if rng.random() < .5 else -m) - sp for _, _, m in tr) for _ in range(400)]
beat = sum(x < real for x in rs) / 400
h1, h2, split = halves([(t, v) for t, v, _ in tr])
by = {}
for t, v, _ in tr: by[t.year] = by.get(t.year, 0) + v
gold_change = (h[-1]["close"] - h[0]["open"]) / pip
out["G"] = dict(period=f"{tr[0][0].date()}..{tr[-1][0].date()}", trades=len(tr), total_pips=round(real, 1),
                usd_per_001_lot=round(real * 0.1, 1), halves=[h1, h2], split=split, beats_random_pct=round(100 * beat, 1),
                gold_total_move_pips=round(gold_change, 1), per_year={y: round(v) for y, v in sorted(by.items())},
                PASS=h1 > 0 and h2 > 0 and beat >= 0.95)
print("G", json.dumps(out["G"]))

# ---------- A add-on
AD.COT = T.load_cot()
pairs = [p for c, (p, s) in T.COT_PAIRS.items() if p != "XAU/USD"]
start = datetime(2005, 1, 1, tzinfo=timezone.utc)
dirs = AD.cot_dirs(start)
news = [(t, c) for t, c, _ in NC.load()]
h1s = {p: load_old(p) for p in pairs}
ctx = B.prepare(h1s, NOW)
rows = []; per = {}
for p in pairs:
    for t in AD.scan(p, ctx[p]["c"], ctx[p]["atr"], dirs, news, start):
        if t["status"] != "closed": continue
        wk = datetime.fromisoformat(t["week_of"]).replace(tzinfo=timezone.utc)
        if wk >= END: continue
        rows.append((wk, t["r"])); per[p] = round(per.get(p, 0) + t["r"], 2)
R = [r for _, r in rows]
h1, h2, split = halves(rows)
rng = random.Random(3); boots = sorted(sum(rng.choice(R) for _ in R) / len(R) for _ in range(2000))
pos = sum(b > 0 for b in boots) / 2000
out["A"] = dict(trades=len(R), win_pct=round(100 * sum(r > 0 for r in R) / len(R), 1), total_R=round(sum(R), 1),
                avg_R=round(sum(R) / len(R), 3), halves=[h1, h2], split=split, per_pair=per,
                bootstrap_mean_positive_pct=round(100 * pos, 1),
                PASS=h1 > 0 and h2 > 0 and sum(v > 0 for v in per.values()) >= 4 and pos >= 0.95)
print("A", json.dumps(out["A"]))

# ---------- M main bot
main = {}
mh = {p: load_old(p) for p in S.PAIRS}
for prof in S.PROFILES:
    rows = []; pp = {}
    for p in S.PAIRS:
        closed = S.build_candles(S.clean_candles(p, mh[p]), 4, NOW)
        ind = S.indicators(closed, 4)
        for t in BT.simulate(p, ind, prof, True):
            if t["status"] in ("win", "loss", "expired"):
                ct = S.from_iso(t["created"])
                if ct < END:
                    rows.append((ct, t["r"])); pp[p] = round(pp.get(p, 0) + t["r"], 1)
    R = [r for _, r in rows]; h1, h2, split = halves(rows)
    main[prof] = dict(trades=len(R), win_pct=round(100 * sum(r > 0 for r in R) / len(R), 1), total_R=round(sum(R), 1),
                      halves=[h1, h2], split=split, per_pair=pp, PASS=h1 > 0 and h2 > 0)
    print("M", prof, json.dumps(main[prof]))
out["M"] = main
json.dump(out, open(os.path.join(ROOT, "research/results/batch14_old_years_2026-12-24.json"), "w"), indent=1, default=str)
