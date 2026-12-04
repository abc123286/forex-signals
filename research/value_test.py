#!/usr/bin/env python3
"""
Research test: VALUE ("cheap vs expensive") and a CARRY + VALUE mix
(does NOT touch the live bot or dashboard).

RULES - written down on 4 Dec 2026 BEFORE running on real data.

Data
  Prices : daily closes from Twelve Data for the 7 USD pairs -> weekly (as in carry_trend_test.py).
  Value  : each currency's REAL effective exchange rate (BIS, broad basket, monthly) - how strong
           the currency is against its trading partners after allowing for inflation.
  Rates  : BIS central-bank policy rates (same as the carry test), so interest earned/paid is included.
  To avoid using information too early, a week in month M uses value data for month M-2 or older
  and interest rates for month M-1 or older.
  Costs  : 0.03% of the amount traded on every change + 1% a year on the open position size.

Test V - VALUE
  Value score = how far the real exchange rate is from its own average of the previous 60 months
  (log difference). Every Friday: BUY the 2 CHEAPEST currencies (lowest score), SELL the 2 most
  EXPENSIVE (25% each side), hold one week, repeat.

Test M - CARRY + VALUE MIX (decided now, before seeing any result)
  Half the money in the carry rule (buy 2 highest-interest, sell 2 lowest) and half in the value
  rule above, added together.

The four checks
  1. Makes money after costs in BOTH the older half and the newer half.
  2. Beats at least 95% of 1,000 random strategies that change positions as often, same costs.
  3. Rules fixed before the test (this header).
  4. Live demo - only later.
Output is printed to the log only.
"""
import csv
import io
import json
import math
import os
import random
import sys
import time
from datetime import date, timedelta

import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import momentum_test as M
import carry_trend_test as C

CCYS = M.CCYS
LOOKBACK_M = 60
UA = {"User-Agent": "Mozilla/5.0 (research test)"}


def _reer_bis(c):
    url = f"https://stats.bis.org/api/v1/data/WS_EER/M.R.B.{C.BIS_AREA[c]}?format=csv"
    rows = list(csv.DictReader(io.StringIO(requests.get(url, timeout=60, headers=UA).text)))
    return [(r.get("TIME_PERIOD"), r.get("OBS_VALUE")) for r in rows]


def _reer_dbn(c):
    url = f"https://api.db.nomics.world/v22/series/BIS/WS_EER/M.R.B.{C.BIS_AREA[c]}?observations=1&format=json"
    doc = requests.get(url, timeout=60, headers=UA).json()["series"]["docs"][0]
    return list(zip(doc["period"], doc["value"]))


def fetch_reer():
    for name, fn in (("BIS", _reer_bis), ("BIS via DBnomics", _reer_dbn)):
        try:
            out = {}
            for c in CCYS:
                ser = {}
                for per, v in fn(c):
                    try:
                        ser[date(int(per[:4]), int(per[5:7]), 1)] = float(v)
                    except (TypeError, ValueError):
                        pass
                if len(ser) < 120:
                    raise RuntimeError(f"{c}: only {len(ser)} months")
                out[c] = ser
                ks = sorted(ser)
                print(f"REER {c} [{name}]: {ks[0]} -> {ks[-1]} ({len(ks)} months)")
            return out
        except Exception as e:
            print(f"REER source {name} failed: {e.__class__.__name__}: {str(e)[:120]}")
    raise RuntimeError("no REER source worked")


def value_scores(reer, d):
    """Score per currency for week d, using data for month M-2 or older."""
    first = date(d.year, d.month, 1)
    cutoff = ((first - timedelta(days=1)).replace(day=1) - timedelta(days=1)).replace(day=1)   # month M-2
    out = {}
    for c in CCYS:
        ks = [k for k in sorted(reer[c]) if k <= cutoff]
        if len(ks) < LOOKBACK_M + 1:
            return None
        now = reer[c][ks[-1]]
        avg = sum(reer[c][k] for k in ks[-LOOKBACK_M - 1:-1]) / LOOKBACK_M
        out[c] = math.log(now / avg)
    return out


def main(daily, rates, reer):
    weeks = C.build_weeks(daily)
    W = []
    for w in weeks:
        vs = value_scores(reer, w["date"])
        rt = {c: C.rate_on(rates[c], w["date"]) for c in CCYS}
        if vs is None or any(v is None for v in rt.values()):
            continue
        W.append(dict(w, value=vs, rate=rt))
    stop = min(min(max(s) for s in rates.values()), min(max(s) for s in reer.values())) + timedelta(days=92)
    W = [w for w in W if w["date"] <= stop]
    dates = [w["date"] for w in W]
    print(f"Test weeks: {dates[0]} -> {dates[-1]} ({len(W)})")

    def top_bottom(score, cheapest_first):
        o = sorted(CCYS, key=lambda c: score[c], reverse=not cheapest_first)
        w = {c: 0.25 for c in o[:2]}
        for c in o[-2:]:
            w[c] = w.get(c, 0) - 0.25
        return w

    def value_w(t):
        return top_bottom(W[t]["value"], True)          # buy cheapest, sell most expensive

    def carry_w(t):
        return top_bottom(W[t]["rate"], False)          # buy highest rate, sell lowest

    def mix_w(t):
        a, b = value_w(t), carry_w(t)
        return {c: 0.5 * a.get(c, 0) + 0.5 * b.get(c, 0) for c in set(a) | set(b) if 0.5 * a.get(c, 0) + 0.5 * b.get(c, 0) != 0}

    def income(t, w):
        return sum(x * W[t]["rate"].get(a, 0.0) for a, x in w.items()) / 52

    sim = lambda wf: C.simulate(W, wf, income, len(W))
    res = {}
    for name, wf in (("V_value", value_w), ("M_carry_plus_value", mix_w), ("ref_carry_same_period", carry_w)):
        real = sim(wf)
        r = C.summary(real, dates)
        sel = [frozenset(wf(t).items()) for t in range(len(W))]
        p_keep = sum(a == b for a, b in zip(sel, sel[1:])) / max(1, len(sel) - 1)
        r["weeks_unchanged_%"] = round(p_keep * 100, 1)
        size = sum(abs(x) for x in wf(0).values())

        def rand(rng, p_keep=p_keep, size=size):
            st = {}

            def f(t):
                if "w" not in st or rng.random() >= p_keep:
                    c = rng.sample(CCYS, 4)
                    s = size / 4
                    st["w"] = {c[0]: s, c[1]: s, c[2]: -s, c[3]: -s}
                return st["w"]
            return f
        r["random"] = C.random_check(r["all"]["total_%"], rand, len(W), sim)
        r["checks"] = {"1_profit_both_halves": r["older_half"]["total_%"] > 0 and r["newer_half"]["total_%"] > 0,
                       "2_beats_95pct_random": r["random"]["beats_%"] >= 95, "3_rules_fixed_first": True,
                       "4_live_demo": "not yet tested"}
        res[name] = r
    print("RESULTS_JSON " + json.dumps(res, default=str))
    return res


if __name__ == "__main__":
    key = os.getenv("TWELVEDATA_API_KEY")
    if not key:
        sys.exit("Missing TWELVEDATA_API_KEY")
    reer = fetch_reer()
    rates, info = C.fetch_rates()
    daily = {}
    for i, p in enumerate(M.PAIRS):
        if i:
            time.sleep(9)
        daily[p] = M.fetch_daily(p, key)
        ds = sorted(daily[p])
        print(f"{p}: {len(ds)} daily closes {ds[0]} -> {ds[-1]}")
    C.TREND_MKTS = dict(M.PAIRS)      # value test uses the 7 currency pairs only (no gold)
    main(daily, rates, reer)
