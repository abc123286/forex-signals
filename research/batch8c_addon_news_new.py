#!/usr/bin/env python3
"""Batch 8c: news rule for the add-on on Apr 2025 - Nov 2026 with the newfac calendar. Rules: PREREGISTRATION_batch8.md (8c)."""
import csv, gzip, os, random, sys
from datetime import datetime, timedelta, timezone
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "research")]
import addon_demo as A
U = timezone.utc
ev = [(datetime.fromisoformat(r["time_utc"].replace("Z", "+00:00")), r["currency"])
      for r in csv.DictReader(gzip.open(os.path.join(ROOT, "research", "data", "ff_calendar_high_2025_2026.csv.gz"), "rt"))]
A.OUT = "/tmp/addon_8c.json"
o = A.build(start=datetime(2025, 3, 31, tzinfo=U), extra_news=ev)       # skip-aware (logs news dips as skipped)
o0 = A.build(start=datetime(2025, 3, 31, tzinfo=U), extra_news=[])      # base: every dip traded
inwin = lambda t: "2025-04-07" <= t["week_of"] <= "2026-11-30"
base = [t for t in o0["trades"] if t["status"] == "closed" and inwin(t)]
kept = [t for t in o["trades"] if t["status"] == "closed" and inwin(t)]
skipped = [t for t in o["trades"] if t["status"] == "skipped" and inwin(t)]
s = lambda x: round(sum(t["r"] for t in x), 1)
wr = lambda x: round(100 * sum(t["r"] > 0 for t in x) / max(1, len(x)), 1)
keyset = {(t["pair"], t["signal_candle"]) for t in skipped}
skipped_r = [t for t in base if (t["pair"], t["signal_candle"]) in keyset]     # how the news dips did when traded
print(f"base (all dips): {len(base)} trades, {s(base)}R, {wr(base)}% wins")
print(f"news dips: {len(skipped)} (as trades: {s(skipped_r)}R, {wr(skipped_r)}% wins, avg {round(sum(t['r'] for t in skipped_r)/max(1,len(skipped_r)),3)}R)")
print(f"kept normal dips: {len(kept)} trades, {s(kept)}R, {wr(kept)}% wins, avg {round(sum(t['r'] for t in kept)/max(1,len(kept)),3)}R")
rng = random.Random(6); tot = sum(t["r"] for t in kept)
beats = sum(tot > sum(t["r"] for t in rng.sample(base, min(len(kept), len(base)))) for _ in range(5000)) / 50
h = []
for first in (True, False):
    sel = lambda t: (t["week_of"] < "2026-01-01") == first
    b_ = [t for t in base if sel(t)]; k_ = [t for t in kept if sel(t)]
    h.append((s(k_), round(sum(t["r"] for t in b_) * len(k_) / max(1, len(b_)), 1)))
print(f"beats random removal: {beats}% | halves kept vs expected-at-random: {h}")
print("PASS" if tot > sum(t["r"] for t in base) and beats >= 99 and all(a > b for a, b in h) else "FAIL")
