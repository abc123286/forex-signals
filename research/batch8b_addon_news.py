#!/usr/bin/env python3
"""Batch 8b: does skipping news-driven dips help the add-on? Rules: PREREGISTRATION_batch8.md (8b)."""
import os, random, sys
from datetime import datetime, timedelta, timezone
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "research")]
import batch8_e1_checks as C, news_calendar as NC
END = datetime(2025, 3, 24, tzinfo=timezone.utc); SPLIT = datetime(2023, 4, 1, tzinfo=timezone.utc)
ev = NC.load()
tr = [t for t in C.rsi2(stop_atr=2.0) if C.dirs.get((t[1], C.wk(t[0]))) == t[2] and t[0] <= END]
def news_hit(t, p):
    cur = set(p.split("/")); lo, hi = t - timedelta(hours=4), t + timedelta(hours=4)   # previous + triggering candle
    return any(lo <= e[0] < hi and e[1] in cur for e in ev)
flag = [news_hit(t[0], t[1]) for t in tr]
kept = [t for t, f in zip(tr, flag) if not f]; skipped = [t for t, f in zip(tr, flag) if f]
s = lambda x: round(sum(t[3] for t in x), 1)
rng = random.Random(5); tot = sum(t[3] for t in kept)
beats = sum(tot > sum(t[3] for t in rng.sample(tr, len(kept))) for _ in range(5000)) / 50
halves = []
for h in (True, False):
    a = [t for t in tr if (t[0] < SPLIT) == h]; k = [t for t in kept if (t[0] < SPLIT) == h]
    halves.append((s(k), round(sum(t[3] for t in a) * len(k) / max(1, len(a)), 1)))
wr = lambda x: round(100 * sum(t[3] > 0 for t in x) / max(1, len(x)), 1)
print(f"window trades {len(tr)}: total {s(tr)}R, {wr(tr)}% wins")
print(f"news-driven dips (skipped): {len(skipped)} trades, {s(skipped)}R, {wr(skipped)}% wins, avg {round(sum(t[3] for t in skipped)/max(1,len(skipped)),3)}R")
print(f"kept (no news): {len(kept)} trades, {s(kept)}R, {wr(kept)}% wins, avg {round(tot/max(1,len(kept)),3)}R")
print(f"beats random removal: {beats}% | halves kept vs expected-at-random: {halves}")
print("PASS" if (tot > sum(t[3] for t in tr) and beats >= 99 and all(a > b for a, b in halves)) else "FAIL")
