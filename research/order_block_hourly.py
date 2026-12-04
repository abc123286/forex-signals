#!/usr/bin/env python3
"""
Re-check of Method 4 (SMC order block, 4H chart) from indicators_test.py using HOURLY prices
inside the candle where the entry fills (does NOT touch the live bot or dashboard).

Same rules as indicators_test.py Method 4. Only change: on the 4H candle where the limit entry
fills, we look at the 1-hour candles inside it to see WHEN the entry price was reached, and only
count stop-loss / take-profit hits AFTER that hour. Inside the fill hour itself: a stop touch counts
as a LOSS (cautious) and a take-profit touch is not counted. Exactly the same handling is used for
the random coin-flip comparison. A second run ("fair fill hour") counts no exit at all inside the
fill hour, because the price there came from one side and would unfairly stop out the opposite
direction in the random comparison. Bar to pass: profit in both halves + beat 99% of random tests.
"""
import json
import os
import random
import sys
import time
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "research"))
import signals as S
import scalping_test as T
import indicators_test as I

CHUNKS = 5
# Out-of-sample check (5 Dec 2026): the SAME rules on pairs never used before.
# Spreads: AUD/USD 0.6 is from the user's MT5 screenshot; the others are typical estimates for a
# low-spread account (the user's exact figures for them are unknown).
NEW_PAIR_SPREADS = {"AUD/USD": 0.6, "NZD/USD": 1.0, "USD/CAD": 1.0, "USD/CHF": 1.0,
                    "EUR/JPY": 1.2, "GBP/JPY": 1.8, "EUR/GBP": 1.0}
if os.getenv("TEST_PAIRS"):
    I.PAIRS = [p.strip() for p in os.getenv("TEST_PAIRS").split(",") if p.strip()]
    I.SPREADS = dict(I.SPREADS, **NEW_PAIR_SPREADS)
FAIR_HOUR = False   # True: no exit counted inside the fill hour (same for real and random)


def fetch_1h(pair, key):
    raw, end = [], None
    for k in range(CHUNKS):
        if k:
            time.sleep(9)
        params = {"symbol": pair, "interval": "1h", "outputsize": 5000, "timezone": "UTC", "apikey": key}
        if end:
            params["end_date"] = end.strftime("%Y-%m-%d %H:%M:%S")
        js = S.requests.get(S.API_URL, params=params, timeout=60).json()
        if js.get("status") != "ok" or not js.get("values"):
            break
        part = [{"time": S.parse_time(v["datetime"]), "open": float(v["open"]), "high": float(v["high"]),
                 "low": float(v["low"]), "close": float(v["close"])} for v in js["values"]]
        raw += part
        end = min(c["time"] for c in part) - timedelta(hours=1)
    return S.clean_candles(pair, S.merge_candles([], raw))


def trade_hourly(c, hours_of, k, d, sl_dist, tp_dist, max_bars, entry_px, pip, spread):
    e = entry_px
    sgn = 1 if d == "BUY" else -1
    sl, tp = e - sgn * sl_dist, e + sgn * tp_dist
    hrs = hours_of.get(c[k]["time"], [])
    filled = None
    for n, h in enumerate(hrs):                 # first hour that trades at the entry price
        if h["low"] <= e <= h["high"] or (n == 0 and abs(h["open"] - e) < 1e-12):
            filled = n
            break
    res = px = None
    if filled is None:                          # no hourly detail: fall back to the cautious rule
        hit = c[k]["low"] <= sl if sgn == 1 else c[k]["high"] >= sl
        if hit:
            res, px, j_end = "loss", sl, k
    else:
        for n in range(filled, len(hrs)):
            h = hrs[n]
            hit_sl = (h["low"] <= sl if sgn == 1 else h["high"] >= sl) and (n > filled or not FAIR_HOUR)
            hit_tp = (h["high"] >= tp if sgn == 1 else h["low"] <= tp) and n > filled
            if hit_sl:
                res, px, j_end = "loss", sl, k
                break
            if hit_tp:
                res, px, j_end = "win", tp, k
                break
    if res is None:
        last = min(len(c) - 1, k + max_bars)
        for j in range(k + 1, last + 1):
            x = c[j]
            hit_sl = x["low"] <= sl if sgn == 1 else x["high"] >= sl
            hit_tp = x["high"] >= tp if sgn == 1 else x["low"] <= tp
            if hit_sl:
                res, px, j_end = "loss", sl, j
                break
            if hit_tp:
                res, px, j_end = "win", tp, j
                break
        else:
            if last < k + max_bars:
                return None
            res, px, j_end = "time", c[last]["close"], last
    net = sgn * (px - e) / pip - spread
    return {"k": k, "end": j_end, "time": c[k]["time"], "res": res, "net_pips": net,
            "r": net / (sl_dist / pip), "win": net > 0}


def main(h1s):
    now = datetime.now(timezone.utc)
    trades, rand_tot, per_pair = [], [0.0] * I.N_RANDOM, {}
    rng_master = random.Random(123)
    for pair, h1 in h1s.items():
        c = S.build_candles(h1, 4, now)
        hours_of = {}
        for h in h1:
            b = h["time"].replace(hour=h["time"].hour - h["time"].hour % 4, minute=0, second=0)
            hours_of.setdefault(b, []).append(h)
        pip, spread = S.pip_size(pair), I.SPREADS[pair]
        ind = T.indicators(c)
        sigs = I.m_order_block(c, ind)
        real, both = [], []
        for (k, d, sl, tp, mb, ep) in sigs:
            t = trade_hourly(c, hours_of, k, d, sl, tp, mb, ep, pip, spread)
            real.append(t)
            both.append({dd: trade_hourly(c, hours_of, k, dd, sl, tp, mb, ep, pip, spread) if t else None
                         for dd in ("BUY", "SELL")})
        tr = T.sequence(real)
        per_pair[pair] = T.summ(tr)
        trades += tr
        rng = random.Random(rng_master.random())
        for r in range(I.N_RANDOM):
            rand_tot[r] += sum(x["r"] for x in T.sequence([b[rng.choice(("BUY", "SELL"))] for b in both]))
        print(f"[{pair}] {len(c)} 4H candles, {len(sigs)} signals, {len(tr)} trades")
    trades.sort(key=lambda t: t["time"])
    half = len(trades) // 2
    first, second = T.summ(trades[:half]), T.summ(trades[half:])
    real = sum(t["r"] for t in trades)
    rand_tot.sort()
    beat = sum(1 for x in rand_tot if x < real) / I.N_RANDOM
    by_year = {}
    for t in trades:
        by_year.setdefault(t["time"].year, []).append(t)
    res = {"period": f"{trades[0]['time'].date()} -> {trades[-1]['time'].date()}", "all": T.summ(trades),
           "first_half": first, "second_half": second, "split_at": str(trades[half]["time"].date()),
           "per_pair": per_pair, "by_year": {y: T.summ(v) for y, v in sorted(by_year.items())},
           "random": {"beats_%": round(beat * 100, 1), "median_R": round(rand_tot[I.N_RANDOM // 2], 1),
                      "p99_R": round(rand_tot[int(I.N_RANDOM * .99)], 1)},
           "checks": {"1_profit_both_halves": first["total_R"] > 0 and second["total_R"] > 0,
                      "2_beats_99pct_random": beat >= 0.99}}
    print("RESULTS_JSON " + json.dumps(res, default=str))
    return res


if __name__ == "__main__":
    key = os.getenv("TWELVEDATA_API_KEY")
    if not key:
        sys.exit("Missing TWELVEDATA_API_KEY")
    h1s = {}
    for i, p in enumerate(I.PAIRS):
        if i:
            time.sleep(60)
        h1s[p] = fetch_1h(p, key)
        print(f"[{p}] {len(h1s[p])} hourly candles {h1s[p][0]['time']} -> {h1s[p][-1]['time']}")
    with open("/tmp/indicator_data.json", "w") as f:
        json.dump({"h1": h1s}, f, default=str)
    print("=== cautious fill hour ===")
    main(h1s)
    FAIR_HOUR = True
    print("=== fair fill hour ===")
    main(h1s)
