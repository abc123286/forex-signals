#!/usr/bin/env python3
"""
Research test: LONDON OPENING-RANGE BREAKOUT over ~2 years of 5-minute candles
(does NOT touch the live bot or dashboard).

RULES - the same as Method 3 in scalping_test.py, fixed on 4 Dec 2026 before this run:
  Range = high/low of 07:00-07:59 UTC (needs at least 10 of the 12 five-minute candles).
  From 08:00 to 10:00 UTC, the first 5-minute close above the range high -> BUY at the next
  candle's open (below the low -> SELL). SL = middle of the range, TP = 1 x range height.
  One trade per pair per day, closed at 12:00 UTC at the latest. Skip days when the range is
  smaller than 5 pips or larger than 4 x the 14-day average range.
  If SL and TP are both touched in the same 5-minute candle it counts as a LOSS.
Costs : the user's broker spreads (EUR 0.7, GBP 0.8, JPY 0.8 pips, gold $0.18, no commission);
        typical retail spreads shown as a comparison.
Checks: 1. profit in BOTH halves (older year and newer year)  2. beats 95% of 1,000 coin-flip
        direction tests  3. rules fixed first  4. live demo later.
"""
import json
import os
import random
import sys
import time
from datetime import timedelta

import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import signals as S
import scalping_test as T

TARGET_DAYS = int(os.getenv("TEST_DAYS") or 730)   # how far back to download (default ~2 years)


def fetch_5min(pair, key):
    raw, end = [], None
    while True:
        params = {"symbol": pair, "interval": "5min", "outputsize": 5000, "timezone": "UTC", "apikey": key}
        if end:
            params["end_date"] = end.strftime("%Y-%m-%d %H:%M:%S")
        js = requests.get(S.API_URL, params=params, timeout=60).json()
        if js.get("status") != "ok" or not js.get("values"):
            print(f"[{pair}] stopped: {js.get('message', 'no data')}")
            break
        part = [{"time": S.parse_time(v["datetime"]), "open": float(v["open"]), "high": float(v["high"]),
                 "low": float(v["low"]), "close": float(v["close"])} for v in js["values"]]
        raw += part
        first = min(c["time"] for c in part)
        end = first - timedelta(minutes=5)
        if (max(c["time"] for c in raw) - first).days >= TARGET_DAYS:
            break
        time.sleep(9)
    c = S.clean_candles(pair, S.merge_candles([], raw))
    print(f"[{pair}] {len(c)} real 5-minute candles {c[0]['time']} -> {c[-1]['time']}")
    return c


def main(data):
    allt, allh, per_pair, rand_tot = [], [], {}, [0.0] * T.N_RANDOM
    by_year = {}
    for pair, c in data.items():
        pip = S.pip_size(pair)
        spread, typical = T.BROKER_SPREADS[pair], S.SPREAD_PIPS[pair]
        sigs = T.m3_signals(c, None, pip, min_range_candles=10)
        real, both = T.outcomes(c, sigs, pip, spread)
        tr = T.sequence(real)
        per_pair[pair] = T.summ(tr)
        allt += tr
        allh += T.sequence(T.outcomes(c, sigs, pip, typical)[0])
        rng = random.Random(5)
        for r in range(T.N_RANDOM):
            rand_tot[r] += sum(t["r"] for t in T.sequence([b[rng.choice(("BUY", "SELL"))] for b in both]))
    allt.sort(key=lambda t: t["time"])
    for t in allt:
        by_year.setdefault(t["time"].year, []).append(t)
    half = len(allt) // 2
    real = sum(t["r"] for t in allt)
    rand_tot.sort()
    beat = sum(1 for x in rand_tot if x < real) / T.N_RANDOM
    first, second = T.summ(allt[:half]), T.summ(allt[half:])
    res = {"from": str(allt[0]["time"]), "to": str(allt[-1]["time"]),
           "your_broker_spread": T.summ(allt), "typical_retail_spread": T.summ(allh),
           "first_half": first, "second_half": second, "split_at": str(allt[half]["time"]),
           "per_pair": per_pair, "by_year": {y: T.summ(v) for y, v in sorted(by_year.items())},
           "random": {"beats_%": round(beat * 100, 1), "random_median_R": round(rand_tot[T.N_RANDOM // 2], 1),
                      "random_95th_R": round(rand_tot[int(T.N_RANDOM * .95)], 1)},
           "checks": {"1_profit_both_halves": first["total_R"] > 0 and second["total_R"] > 0,
                      "2_beats_95pct_random": beat >= 0.95, "3_rules_fixed_first": True,
                      "4_live_demo": "not yet tested"}}
    print("RESULTS_JSON " + json.dumps(res, default=str))
    return res


if __name__ == "__main__":
    key = os.getenv("TWELVEDATA_API_KEY")
    if not key:
        sys.exit("Missing TWELVEDATA_API_KEY")
    data = {}
    for i, p in enumerate(T.PAIRS):
        if i:
            time.sleep(60)
        data[p] = fetch_5min(p, key)
    main(data)
