#!/usr/bin/env python3
"""
Research test: 4 popular technical methods on 4-hour and daily charts
(does NOT touch the live bot or dashboard).

RULES - written down on 4 Dec 2026 BEFORE running on real data.

Markets : EUR/USD, GBP/USD, USD/JPY, XAU/USD.
Charts  : 4H (built from hourly prices, weekend quotes removed, about 2.8 years) and
          DAILY (Monday-Friday candles, about 18 years).
Entries : at the OPEN of the next candle after the signal (except Method 4, see below).
Exits   : SL / TP checked on every candle; if both are touched in the same candle it is a LOSS.
          If neither is hit within the time limit, close at that candle's close.
Costs   : the user's broker spreads, no commission (EUR 0.7, GBP 0.8, JPY 0.8 pips, gold $0.18).
One trade at a time per market, method and chart.
ATR = 14-candle Average True Range.

Method 1 - MACD CROSSOVER WITH TREND
  MACD(12,26,9). BUY when the MACD line crosses above its signal line while the close is above
  the 200 EMA (SELL: crosses below while under the 200 EMA). SL 1.5 ATR, TP 3 ATR, max 30 candles.

Method 2 - ICHIMOKU CLOUD
  Tenkan 9, Kijun 26, Senkou B 52, cloud shifted 26 candles ahead. BUY on the first candle where
  ALL are true: close above the whole cloud, Tenkan above Kijun, close above the close 26 candles
  ago (SELL: mirror). SL 1.5 ATR, TP 3 ATR, max 30 candles.

Method 3 - SUPPORT / RESISTANCE BOUNCE (range markets)
  Support = lowest low of the previous 20 candles, resistance = highest high. Only when ADX < 25.
  BUY when a candle's low comes within 0.25 ATR of support (or below it) and the candle closes
  back above support as a green candle (SELL: mirror at resistance). SL 1 ATR, TP 1.5 ATR,
  max 20 candles.

Method 4 - SMC ORDER BLOCK (strict version)
  Displacement = a candle whose body is bigger than 1.5 ATR and closes beyond the highest high
  (BUY) / lowest low (SELL) of the previous 10 candles ("break of structure").
  Order block = the last opposite-colour candle before it (for BUY: last red candle).
  Then, within the next 20 candles, if price comes back to the order block, enter at the order
  block's edge (BUY at its high; if a candle opens below it, enter at that open).
  SL = order block's far edge -/+ 0.25 ATR, TP = 2 x the risk. Max 30 candles after entry.

The checks (stricter because many ideas have now been tested)
  1. Makes money after costs in BOTH the older half and the newer half of its trades.
  2. Beats at least 99% of 1,000 random tests: same entry times, same SL/TP sizes, coin-flip direction.
  3. Rules fixed before the test (this header).
  4. Live demo - only later.
Each method is judged separately on each chart. Output is printed to the log only.

NOTE added after the first run (4 Dec 2026): for Method 4 the random comparison was unfair - on the
fill candle, the opposite-direction random trade could be "stopped" by prices traded BEFORE it
entered. The re-run reports both: the original exit handling, and a FAIR version where no exit is
counted on the fill candle (applied equally to the real method and the random tests).
"""
import json
import math
import os
import random
import sys
import time
from datetime import datetime, timedelta, timezone

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "research"))
import signals as S
import scalping_test as T

PAIRS = ["EUR/USD", "GBP/USD", "USD/JPY", "XAU/USD"]
SPREADS = T.BROKER_SPREADS
N_RANDOM = 1000
FAIR_FILL = False   # see note at the end of the header


# ---------------------------------------------------------------------------------- data
def fetch_daily_ohlc(pair, key):
    js = requests.get(S.API_URL, params={"symbol": pair, "interval": "1day", "outputsize": 5000,
                                         "timezone": "UTC", "apikey": key}, timeout=60).json()
    if js.get("status") != "ok":
        raise RuntimeError(f"{pair}: {js.get('message')}")
    c = [{"time": datetime.strptime(v["datetime"][:10], "%Y-%m-%d").replace(tzinfo=timezone.utc),
          "open": float(v["open"]), "high": float(v["high"]), "low": float(v["low"]), "close": float(v["close"])}
         for v in js["values"]]
    c = sorted((x for x in c if x["time"].weekday() <= 4), key=lambda x: x["time"])
    return c[:-1]                                   # drop today's unfinished candle


def fetch_4h(pair, key):
    os.environ["INTERVAL_HOURS"] = "4"
    import backtest as B
    return B.fetch_history(pair, key)


# ---------------------------------------------------------------------------- indicators
def macd(cl):
    e12, e26 = T.ema(cl, 12), T.ema(cl, 26)
    line = [a - b for a, b in zip(e12, e26)]
    return line, T.ema(line, 9)


def ichimoku(c):
    n = len(c)
    hh = lambda i, p: max(x["high"] for x in c[max(0, i - p + 1):i + 1])
    ll = lambda i, p: min(x["low"] for x in c[max(0, i - p + 1):i + 1])
    ten = [(hh(i, 9) + ll(i, 9)) / 2 for i in range(n)]
    kij = [(hh(i, 26) + ll(i, 26)) / 2 for i in range(n)]
    sb = [(hh(i, 52) + ll(i, 52)) / 2 for i in range(n)]
    sa = [(t + k) / 2 for t, k in zip(ten, kij)]
    cloud_top = [None] * n
    cloud_bot = [None] * n
    for i in range(78, n):                          # cloud at i was plotted from values at i-26
        a, b = sa[i - 26], sb[i - 26]
        cloud_top[i], cloud_bot[i] = max(a, b), min(a, b)
    return ten, kij, cloud_top, cloud_bot


# ------------------------------------------------------------------------------- signals
# each signal: (entry_index, direction, sl_distance, tp_distance, max_bars, entry_price or None)
def m_macd(c, ind):
    line, sig = macd([x["close"] for x in c])
    out = []
    for i in range(210, len(c) - 1):
        a = ind["atr"][i]
        if a is None:
            continue
        up = line[i - 1] <= sig[i - 1] and line[i] > sig[i]
        dn = line[i - 1] >= sig[i - 1] and line[i] < sig[i]
        if up and c[i]["close"] > ind["e200"][i]:
            out.append((i + 1, "BUY", 1.5 * a, 3 * a, 30, None))
        elif dn and c[i]["close"] < ind["e200"][i]:
            out.append((i + 1, "SELL", 1.5 * a, 3 * a, 30, None))
    return out


def m_ichimoku(c, ind):
    ten, kij, top, bot = ichimoku(c)
    out = []

    def state(i):
        if top[i] is None or i < 26:
            return 0
        cl = c[i]["close"]
        if cl > top[i] and ten[i] > kij[i] and cl > c[i - 26]["close"]:
            return 1
        if cl < bot[i] and ten[i] < kij[i] and cl < c[i - 26]["close"]:
            return -1
        return 0
    prev = 0
    for i in range(80, len(c) - 1):
        s, a = state(i), ind["atr"][i]
        if s != 0 and s != prev and a:
            out.append((i + 1, "BUY" if s == 1 else "SELL", 1.5 * a, 3 * a, 30, None))
        prev = s
    return out


def m_sr_bounce(c, ind):
    out = []
    for i in range(210, len(c) - 1):
        a, adx = ind["atr"][i], ind["adx"][i]
        if a is None or adx is None or adx >= 25:
            continue
        sup = min(x["low"] for x in c[i - 20:i])
        res = max(x["high"] for x in c[i - 20:i])
        x = c[i]
        if x["low"] <= sup + 0.25 * a and x["close"] > sup and x["close"] > x["open"]:
            out.append((i + 1, "BUY", a, 1.5 * a, 20, None))
        elif x["high"] >= res - 0.25 * a and x["close"] < res and x["close"] < x["open"]:
            out.append((i + 1, "SELL", a, 1.5 * a, 20, None))
    return out


def m_order_block(c, ind):
    out = []
    for i in range(210, len(c) - 1):
        a = ind["atr"][i]
        if a is None:
            continue
        x = c[i]
        body = abs(x["close"] - x["open"])
        if body <= 1.5 * a:
            continue
        hi10 = max(y["high"] for y in c[i - 10:i])
        lo10 = min(y["low"] for y in c[i - 10:i])
        if x["close"] > x["open"] and x["close"] > hi10:
            d = "BUY"
            ob = next((j for j in range(i - 1, i - 11, -1) if c[j]["close"] < c[j]["open"]), None)
        elif x["close"] < x["open"] and x["close"] < lo10:
            d = "SELL"
            ob = next((j for j in range(i - 1, i - 11, -1) if c[j]["close"] > c[j]["open"]), None)
        else:
            continue
        if ob is None:
            continue
        obh, obl = c[ob]["high"], c[ob]["low"]
        for k in range(i + 1, min(i + 21, len(c))):
            y = c[k]
            if d == "BUY" and y["low"] <= obh:
                entry = min(obh, y["open"])
                sl = obl - 0.25 * a
                if entry - sl > 0:
                    out.append((k, d, entry - sl, 2 * (entry - sl), 30, entry))
                break
            if d == "SELL" and y["high"] >= obl:
                entry = max(obl, y["open"])
                sl = obh + 0.25 * a
                if sl - entry > 0:
                    out.append((k, d, sl - entry, 2 * (sl - entry), 30, entry))
                break
    return out


METHODS = {"1_macd": m_macd, "2_ichimoku": m_ichimoku, "3_sr_bounce": m_sr_bounce, "4_order_block": m_order_block}


# ----------------------------------------------------------------------------- simulator
def trade(c, k, d, sl_dist, tp_dist, max_bars, entry_px, pip, spread, limit_entry):
    if sl_dist <= 0 or k >= len(c):
        return None
    e = entry_px if entry_px is not None else c[k]["open"]
    sgn = 1 if d == "BUY" else -1
    sl, tp = e - sgn * sl_dist, e + sgn * tp_dist
    last = min(len(c) - 1, k + max_bars)
    for j in range(k, last + 1):
        x = c[j]
        hit_sl = x["low"] <= sl if sgn == 1 else x["high"] >= sl
        hit_tp = x["high"] >= tp if sgn == 1 else x["low"] <= tp
        if limit_entry and j == k:
            hit_tp = False          # limit fill candle: we can't know if TP came after the fill
            if FAIR_FILL:
                hit_sl = False      # nor whether the SL price was traded before or after the fill
        if hit_sl:
            px, res = sl, "loss"
            break
        if hit_tp:
            px, res = tp, "win"
            break
    else:
        if last == len(c) - 1 and last < k + max_bars:
            return None             # still open at the end of the data
        j, px, res = last, c[last]["close"], "time"
    net = sgn * (px - e) / pip - spread
    return {"k": k, "end": j, "time": c[k]["time"], "res": res, "net_pips": net,
            "r": net / (sl_dist / pip), "win": net > 0}


def run_method(c, pair, fn):
    pip, spread = S.pip_size(pair), SPREADS[pair]
    ind = T.indicators(c)
    sigs = fn(c, ind)
    real, both = [], []
    for (k, d, sl, tp, mb, ep) in sigs:
        lim = ep is not None
        t = trade(c, k, d, sl, tp, mb, ep, pip, spread, lim)
        real.append(t)
        both.append({dd: trade(c, k, dd, sl, tp, mb, ep, pip, spread, lim)      # same entry price both ways
                     if t is not None else None for dd in ("BUY", "SELL")})
    return T.sequence(real), both


def evaluate(data):
    res = {}
    rng_master = random.Random(99)
    for mname, fn in METHODS.items():
        trades, rand_tot = [], [0.0] * N_RANDOM
        per_pair = {}
        for pair, c in data.items():
            tr, both = run_method(c, pair, fn)
            per_pair[pair] = T.summ(tr)
            trades += tr
            rng = random.Random(rng_master.random())
            for r in range(N_RANDOM):
                rand_tot[r] += sum(t["r"] for t in T.sequence([b[rng.choice(("BUY", "SELL"))] for b in both]))
        trades.sort(key=lambda t: t["time"])
        if not trades:
            res[mname] = {"trades": 0}
            continue
        half = len(trades) // 2
        first, second = T.summ(trades[:half]), T.summ(trades[half:])
        real = sum(t["r"] for t in trades)
        rand_tot.sort()
        beat = sum(1 for x in rand_tot if x < real) / N_RANDOM
        res[mname] = {"all": T.summ(trades), "first_half": first, "second_half": second,
                      "period": f"{trades[0]['time'].date()} -> {trades[-1]['time'].date()}",
                      "split_at": str(trades[half]["time"].date()), "per_pair": per_pair,
                      "random": {"beats_%": round(beat * 100, 1), "median_R": round(rand_tot[N_RANDOM // 2], 1),
                                 "p99_R": round(rand_tot[int(N_RANDOM * .99)], 1)},
                      "checks": {"1_profit_both_halves": first["total_R"] > 0 and second["total_R"] > 0,
                                 "2_beats_99pct_random": beat >= 0.99, "3_rules_fixed_first": True}}
    return res


if __name__ == "__main__":
    key = os.getenv("TWELVEDATA_API_KEY")
    if not key:
        sys.exit("Missing TWELVEDATA_API_KEY")
    daily, h4 = {}, {}
    for i, p in enumerate(PAIRS):
        if i:
            time.sleep(60)
        daily[p] = fetch_daily_ohlc(p, key)
        print(f"[{p}] daily {len(daily[p])} candles {daily[p][0]['time'].date()} -> {daily[p][-1]['time'].date()}")
        time.sleep(9)
        h4[p] = fetch_4h(p, key)
    with open("/tmp/indicator_data.json", "w") as f:
        json.dump({"daily": daily, "h4": h4}, f, default=str)
    out = {"4H": evaluate(h4), "DAILY": evaluate(daily)}
    FAIR_FILL = True
    out["4H_fairfill_order_block"] = {k: v for k, v in evaluate(h4).items() if k == "4_order_block"}
    out["DAILY_fairfill_order_block"] = {k: v for k, v in evaluate(daily).items() if k == "4_order_block"}
    print("RESULTS_JSON " + json.dumps(out, default=str))
