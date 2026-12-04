#!/usr/bin/env python3
"""
Research test: SCALPING on 1-minute candles (does NOT touch the live bot or dashboard).

RULES - written down on 4 Dec 2026 BEFORE running on real data.

Data   : about 2 months of 1-minute candles from Twelve Data for EUR/USD, GBP/USD, USD/JPY, XAU/USD.
         Fake quotes while the market is closed are removed.
Entry  : at the OPEN of the candle after the signal (no peeking at the signal candle's future).
Costs  : the full typical retail spread is paid on every trade (EUR/USD 1.0, GBP/USD 1.5,
         USD/JPY 1.5 pips, gold 3.0 pips = $0.30). A second line shows half spreads
         (a "raw spread" account), for comparison only.
         UPDATE 4 Dec 2026 (costs only, rules unchanged): main result now uses the user's broker
         spreads (EUR 0.7, GBP 0.8, JPY 0.8 pips, gold $0.18, no commission); the typical retail
         spreads are shown as a comparison line.
Exits  : stop loss / take profit checked on each 1-minute candle; if both are touched in the same
         minute it counts as a LOSS. If time runs out, close at that minute's close.
One trade at a time per pair and method.

Method 1 - TREND PULLBACK (London + New York hours, 07:00-16:00 UTC)
  Uptrend when EMA20 > EMA50 > EMA200 (downtrend: the reverse).
  BUY when a candle dips to touch EMA20 and closes back above it as a green candle (SELL: mirror).
  SL = 1 x ATR(14) (at least 3 pips), TP = 1.5 x SL, close after 60 minutes at most.

Method 2 - BOLLINGER BOUNCE (quiet Asian hours, 00:00-06:00 UTC)
  Only when ADX(14) < 20 (no strong trend).
  BUY when the previous candle closed below the lower Bollinger band (20, 2) with RSI(7) < 20 and
  the current candle closes back inside the band (SELL: mirror at the upper band, RSI > 80).
  TP = the middle band at entry, SL = 1 x ATR(14) (at least 3 pips), close after 30 minutes at most.

Method 3 - LONDON OPENING-RANGE BREAKOUT
  Range = high/low of 07:00-07:59 UTC. From 08:00 to 10:00 UTC, the first 1-minute close above the
  range high -> BUY (below the low -> SELL). SL = middle of the range, TP = 1 x range height.
  One trade per pair per day, close at 12:00 UTC at the latest. Skip days when the range is
  smaller than 5 pips or larger than 4 x the 14-day average range.

The four checks
  1. Makes money after full spreads in BOTH the first half and the second half of the data.
  2. Beats at least 95% of 1,000 random tests: same entry times, same SL/TP sizes, coin-flip direction.
  3. Rules fixed before the test (this header).
  4. Live demo - only later.
Output is printed to the log only.
"""
import json
import math
import os
import random
import sys
import time
from datetime import datetime, timedelta, timezone

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import signals as S

PAIRS = ["EUR/USD", "GBP/USD", "USD/JPY", "XAU/USD"]
TARGET_DAYS = 60
N_RANDOM = 1000
# The user's own broker spreads (MT5 screenshot, 4 Dec 2026, no commission). Used for the main
# result and the four checks; the original "typical retail" spreads are kept as a comparison line.
BROKER_SPREADS = {"EUR/USD": 0.7, "GBP/USD": 0.8, "USD/JPY": 0.8, "XAU/USD": 1.8}


# ---------------------------------------------------------------------------------- data
def fetch_1min(pair, key):
    raw, end = [], None
    while True:
        params = {"symbol": pair, "interval": "1min", "outputsize": 5000, "timezone": "UTC", "apikey": key}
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
        end = first - timedelta(minutes=1)
        if raw and (max(c["time"] for c in raw) - first).days >= TARGET_DAYS:
            break
        time.sleep(9)                       # free plan: max 8 requests a minute
    c = S.clean_candles(pair, S.merge_candles([], raw))
    print(f"[{pair}] {len(c)} real 1-minute candles {c[0]['time']} -> {c[-1]['time']}")
    return c


# ---------------------------------------------------------------------------- indicators
def ema(xs, n):
    k, out, e = 2 / (n + 1), [], None
    for x in xs:
        e = x if e is None else e + k * (x - e)
        out.append(e)
    return out


def wilder(xs, n):
    out, a = [], None
    for i, x in enumerate(xs):
        if i < n - 1:
            out.append(None)
            continue
        a = sum(xs[i - n + 1:i + 1]) / n if a is None else (a * (n - 1) + x) / n
        out.append(a)
    return out


def indicators(c):
    cl = [x["close"] for x in c]
    tr = [c[0]["high"] - c[0]["low"]] + [max(c[i]["high"], cl[i - 1]) - min(c[i]["low"], cl[i - 1]) for i in range(1, len(c))]
    atr = wilder(tr, 14)
    up = [0] + [max(cl[i] - cl[i - 1], 0) for i in range(1, len(c))]
    dn = [0] + [max(cl[i - 1] - cl[i], 0) for i in range(1, len(c))]
    au, ad = wilder(up, 7), wilder(dn, 7)
    rsi = [None if a is None else (100 if d == 0 else 100 - 100 / (1 + a / d)) for a, d in zip(au, ad)]
    pdm = [0] + [max(c[i]["high"] - c[i - 1]["high"], 0) if c[i]["high"] - c[i - 1]["high"] > c[i - 1]["low"] - c[i]["low"] else 0 for i in range(1, len(c))]
    ndm = [0] + [max(c[i - 1]["low"] - c[i]["low"], 0) if c[i - 1]["low"] - c[i]["low"] > c[i]["high"] - c[i - 1]["high"] else 0 for i in range(1, len(c))]
    sp, sn = wilder(pdm, 14), wilder(ndm, 14)
    dx = []
    for a, p, n in zip(atr, sp, sn):
        if a in (None, 0) or p is None:
            dx.append(0)
        else:
            pdi, ndi = 100 * p / a, 100 * n / a
            dx.append(100 * abs(pdi - ndi) / (pdi + ndi) if pdi + ndi else 0)
    adx = wilder(dx, 14)
    mid, upb, lob = [], [], []
    for i in range(len(c)):
        if i < 19:
            mid.append(None); upb.append(None); lob.append(None)
            continue
        w = cl[i - 19:i + 1]
        m = sum(w) / 20
        sd = math.sqrt(sum((x - m) ** 2 for x in w) / 20)
        mid.append(m); upb.append(m + 2 * sd); lob.append(m - 2 * sd)
    return {"e20": ema(cl, 20), "e50": ema(cl, 50), "e200": ema(cl, 200), "atr": atr, "rsi": rsi,
            "adx": adx, "mid": mid, "up": upb, "lo": lob}


# ------------------------------------------------------------------------------- signals
def m1_signals(c, ind, pip):
    out = []
    for i in range(250, len(c) - 1):
        h = c[i]["time"].hour
        if not 7 <= h < 16 or ind["atr"][i] is None:
            continue
        e20, e50, e200, x = ind["e20"][i], ind["e50"][i], ind["e200"][i], c[i]
        sl = max(ind["atr"][i], 3 * pip)
        if e20 > e50 > e200 and x["low"] <= e20 < x["close"] and x["close"] > x["open"]:
            out.append((i + 1, "BUY", sl, 1.5 * sl, None, 60))
        elif e20 < e50 < e200 and x["high"] >= e20 > x["close"] and x["close"] < x["open"]:
            out.append((i + 1, "SELL", sl, 1.5 * sl, None, 60))
    return out


def m2_signals(c, ind, pip):
    out = []
    for i in range(250, len(c) - 1):
        h = c[i]["time"].hour
        if not 0 <= h < 6 or ind["adx"][i] is None or ind["adx"][i] >= 20 or ind["atr"][i] is None:
            continue
        p, x = c[i - 1], c[i]
        sl = max(ind["atr"][i], 3 * pip)
        if p["close"] < ind["lo"][i - 1] and (ind["rsi"][i - 1] or 50) < 20 and x["close"] > ind["lo"][i]:
            out.append((i + 1, "BUY", sl, None, ind["mid"][i], 30))
        elif p["close"] > ind["up"][i - 1] and (ind["rsi"][i - 1] or 50) > 80 and x["close"] < ind["up"][i]:
            out.append((i + 1, "SELL", sl, None, ind["mid"][i], 30))
    return out


def m3_signals(c, ind, pip, min_range_candles=50):
    out, days = [], {}
    for i, x in enumerate(c):
        days.setdefault(x["time"].date(), []).append(i)
    ranges = []
    for d in sorted(days):
        idx = days[d]
        rng = [i for i in idx if c[i]["time"].hour == 7]
        if len(rng) < min_range_candles:
            continue
        hi, lo = max(c[i]["high"] for i in rng), min(c[i]["low"] for i in rng)
        height = hi - lo
        avg = sum(ranges[-14:]) / len(ranges[-14:]) if ranges else None
        ranges.append(height)
        if height < 5 * pip or (avg and height > 4 * avg):
            continue
        for i in idx:
            t = c[i]["time"]
            if not (8 <= t.hour < 10) or i + 1 >= len(c):
                continue
            if c[i]["close"] > hi:
                out.append((i + 1, "BUY", c[i + 1]["open"] - (hi + lo) / 2, height, None, "12:00"))
                break
            if c[i]["close"] < lo:
                out.append((i + 1, "SELL", (hi + lo) / 2 - c[i + 1]["open"], height, None, "12:00"))
                break
    return out


# ----------------------------------------------------------------------------- simulator
def one_trade(c, k, d, sl_dist, tp_dist, tp_price, limit, pip, spread_pips, keep_tp_price):
    """Outcome of one trade entered at candle k. Returns dict or None (no trade)."""
    if sl_dist is None or sl_dist <= 0:
        return None
    e = c[k]["open"]
    sgn = 1 if d == "BUY" else -1
    sl = e - sgn * sl_dist
    if tp_price is not None and keep_tp_price:
        tp = tp_price
        if sgn * (tp - e) <= 0:
            return None                      # band already passed - no trade
    else:
        dist = tp_dist if tp_dist is not None else abs(tp_price - e)
        if dist <= 0:
            return None
        tp = e + sgn * dist
    end_t = c[k]["time"].replace(hour=12, minute=0) if limit == "12:00" else c[k]["time"] + timedelta(minutes=limit)
    for j in range(k, len(c)):
        x = c[j]
        if x["time"] > end_t or (j > k and (x["time"] - c[j - 1]["time"]) > timedelta(hours=2)):
            res, exit_px, j = "time", c[j - 1]["close"], j - 1
            break
        if (x["low"] <= sl) if sgn == 1 else (x["high"] >= sl):
            res, exit_px = "loss", sl
            break
        if (x["high"] >= tp) if sgn == 1 else (x["low"] <= tp):
            res, exit_px = "win", tp
            break
    else:
        return None                          # data ended while open
    net = sgn * (exit_px - e) / pip - spread_pips
    return {"k": k, "end": j, "time": c[k]["time"], "res": res, "net_pips": net,
            "r": net / (sl_dist / pip), "win": net > 0}


def outcomes(c, sigs, pip, spread_pips):
    """For every signal: the real-direction trade, plus BUY and SELL versions for the random test."""
    real, both = [], []
    for (k, d, sl_dist, tp_dist, tp_price, limit) in sigs:
        t = one_trade(c, k, d, sl_dist, tp_dist, tp_price, limit, pip, spread_pips, True)
        real.append(t)
        both.append({dd: (one_trade(c, k, dd, sl_dist, tp_dist, tp_price, limit, pip, spread_pips, False)
                          if t is not None else None) for dd in ("BUY", "SELL")})
    return real, both


def sequence(trades):
    """One trade at a time: skip signals that come while a trade is still open."""
    out, busy = [], -1
    for t in trades:
        if t is None or t["k"] <= busy:
            continue
        out.append(t)
        busy = t["end"]
    return out


def summ(tr):
    if not tr:
        return {"trades": 0}
    n = len(tr)
    w = sum(t["win"] for t in tr)
    return {"trades": n, "win_%": round(100 * w / n, 1), "avg_pips": round(sum(t["net_pips"] for t in tr) / n, 2),
            "total_R": round(sum(t["r"] for t in tr), 1), "avg_R": round(sum(t["r"] for t in tr) / n, 3)}


def main(data):
    methods = {"1_trend_pullback": m1_signals, "2_bollinger_bounce": m2_signals, "3_london_breakout": m3_signals}
    res = {}
    for mname, fn in methods.items():
        allt, allh, per_pair, rand_tot = [], [], {}, [0.0] * N_RANDOM
        split_time = None
        for pair, c in data.items():
            pip = S.pip_size(pair)
            spread = BROKER_SPREADS.get(pair, 1.0)
            typical = S.SPREAD_PIPS.get(pair, 1.0)
            ind = indicators(c)
            sigs = fn(c, ind, pip)
            real, both = outcomes(c, sigs, pip, spread)
            tr = sequence(real)
            th = sequence(outcomes(c, sigs, pip, typical)[0])
            per_pair[pair] = summ(tr)
            allt += tr
            allh += th
            rng = random.Random(11)
            for r in range(N_RANDOM):
                pick = [b[rng.choice(("BUY", "SELL"))] for b in both]
                rand_tot[r] += sum(t["r"] for t in sequence(pick))
        allt.sort(key=lambda t: t["time"])
        half = len(allt) // 2
        real = sum(t["r"] for t in allt)
        rand_tot.sort()
        beat = sum(1 for x in rand_tot if x < real) / N_RANDOM
        first, second = summ(allt[:half]), summ(allt[half:])
        res[mname] = {
            "your_broker_spread": summ(allt), "typical_retail_spread": summ(allh), "per_pair": per_pair,
            "first_half": first, "second_half": second,
            "split_at": str(allt[half]["time"]) if allt else None,
            "random": {"beats_%": round(beat * 100, 1), "random_median_R": round(rand_tot[N_RANDOM // 2], 1),
                       "random_95th_R": round(rand_tot[int(N_RANDOM * .95)], 1)},
            "checks": {"1_profit_both_halves": first.get("total_R", 0) > 0 and second.get("total_R", 0) > 0,
                       "2_beats_95pct_random": beat >= 0.95, "3_rules_fixed_first": True,
                       "4_live_demo": "not yet tested"}}
        print(f"\n=== {mname} ===")
        print(json.dumps(res[mname], default=str, indent=1))
    print("RESULTS_JSON " + json.dumps(res, default=str))
    return res


if __name__ == "__main__":
    key = os.getenv("TWELVEDATA_API_KEY")
    if not key:
        sys.exit("Missing TWELVEDATA_API_KEY")
    data = {}
    for i, p in enumerate(PAIRS):
        if i:
            time.sleep(60)
        data[p] = fetch_1min(p, key)
    main(data)
