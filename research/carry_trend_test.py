#!/usr/bin/env python3
"""
Research test: CARRY and LONG-TERM TREND FOLLOWING (does NOT touch the live bot or dashboard).

RULES - written down on 2 Dec 2026 BEFORE running on real data.

Data
  Prices : daily closes from Twelve Data for EUR/USD, GBP/USD, AUD/USD, NZD/USD, USD/JPY,
           USD/CAD, USD/CHF (+ XAU/USD for the trend test). Weekly = last weekday close of each week.
  Rates  : 3-month interbank interest rates (OECD, via the US Federal Reserve FRED database),
           monthly; if FRED cannot be reached, central-bank policy rates from the BIS (same idea:
           what each currency pays to hold). To avoid using information too early, a week in month M uses the rate for
           month M-1 (or older). If a country's rate series stops early, the carry test ends
           2 months after the earliest series stops.
  Costs  : 0.03% of the amount traded on every change (spread), PLUS 1% a year on the open
           position size, because retail brokers pay less / charge more swap than the interbank rate.

Test A - CARRY
  Every Friday rank the 8 currencies (USD EUR GBP JPY AUD NZD CAD CHF) by interest rate.
  BUY the 2 highest, SELL the 2 lowest (25% each side), hold one week, repeat.
  Weekly result = price change of those currencies vs USD + the interest earned/paid.

Test B - TREND FOLLOWING (200-day average)
  Every Friday, for each of the 8 markets (7 pairs + gold) separately:
  price above its 200-day average -> BUY, below -> SELL. Equal size (1/8 each). Hold one week.
  Interest earned/paid on each position is included (gold earns no interest).

The four checks (same as before)
  1. Makes money after costs in BOTH the older half and the newer half.
  2. Beats at least 95% of 1,000 random strategies that change positions as often, with the same costs.
  3. Rules fixed before the test (this header).
  4. Live demo - only later.
Output is printed to the log only.
"""
import csv
import io
import json
import os
import random
import sys
import time
from datetime import date, timedelta

import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import momentum_test as M

FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={}"
RATE_SERIES = {"USD": "IR3TIB01USM156N", "EUR": "IR3TIB01EZM156N", "GBP": "IR3TIB01GBM156N",
               "JPY": "IR3TIB01JPM156N", "AUD": "IR3TIB01AUM156N", "NZD": "IR3TIB01NZM156N",
               "CAD": "IR3TIB01CAM156N", "CHF": "IR3TIB01CHM156N"}
TREND_MKTS = dict(M.PAIRS, **{"XAU/USD": ("XAU", 1)})
CCYS = M.CCYS
SPREAD = 0.0003
SWAP_DRAG = 0.01 / 52
N_RANDOM = 1000
MA_DAYS = 200


# ----------------------------------------------------------------------------------- data
BIS_AREA = {"USD": "US", "EUR": "XM", "GBP": "GB", "JPY": "JP", "AUD": "AU", "NZD": "NZ", "CAD": "CA", "CHF": "CH"}
UA = {"User-Agent": "Mozilla/5.0 (research test)"}


def _monthly(pairs):
    """[('YYYY-MM[-DD]', value_percent)] -> {date(y,m,1): rate}"""
    ser = {}
    for per, v in pairs:
        try:
            y, m = int(per[:4]), int(per[5:7])
            ser[date(y, m, 1)] = float(v) / 100
        except (ValueError, TypeError):
            pass
    return ser


def _fred(c):
    txt = requests.get(FRED.format(RATE_SERIES[c]), timeout=30, headers=UA).text
    return _monthly([r[:2] for r in csv.reader(io.StringIO(txt)) if len(r) >= 2][1:])


def _bis(c):
    url = f"https://stats.bis.org/api/v1/data/WS_CBPOL/M.{BIS_AREA[c]}?format=csv"
    rows = list(csv.DictReader(io.StringIO(requests.get(url, timeout=60, headers=UA).text)))
    return _monthly([(r.get("TIME_PERIOD"), r.get("OBS_VALUE")) for r in rows])


def _dbnomics(c):
    url = f"https://api.db.nomics.world/v22/series/BIS/WS_CBPOL/M.{BIS_AREA[c]}?observations=1&format=json"
    doc = requests.get(url, timeout=60, headers=UA).json()["series"]["docs"][0]
    return _monthly(zip(doc["period"], doc["value"]))


def fetch_rates():
    """Monthly interest rates. Tries 3 public sources in order (FRED blocks some servers):
    FRED 3-month interbank rates -> BIS central-bank policy rates -> the same BIS data via DBnomics.
    One source is used for ALL currencies so they are comparable."""
    for name, fn in (("FRED 3-month interbank", _fred), ("BIS policy rate", _bis), ("BIS via DBnomics", _dbnomics)):
        rates, info = {}, {}
        try:
            for c in CCYS:
                ser = fn(c)
                if len(ser) < 60:
                    raise RuntimeError(f"{c}: only {len(ser)} months")
                rates[c] = ser
                ks = sorted(ser)
                info[c] = f"{ks[0]} -> {ks[-1]} ({len(ks)} months)"
                print(f"rate {c} [{name}]: {info[c]}")
            print(f"Using interest rates from: {name}")
            return rates, dict(info, source=name)
        except Exception as e:
            print(f"Rate source {name} failed: {e.__class__.__name__}: {str(e)[:120]}")
    raise RuntimeError("no interest-rate source worked")


def rate_on(ser, d):
    """Rate known in week d: value for the previous month or older."""
    first = date(d.year, d.month, 1)
    prev = (first - timedelta(days=1)).replace(day=1)
    ks = [k for k in ser if k <= prev]
    return ser[max(ks)] if ks else None


# ------------------------------------------------------------------------------ simulators
def simulate(weeks, weights_fn, carry_fn, n):
    """weights_fn(t) -> {asset: weight}; returns list of (t, net_return)."""
    out, prev = [], {}
    for t in range(n):
        w = weights_fn(t)
        assets = set(w) | set(prev)
        turnover = sum(abs(w.get(a, 0) - prev.get(a, 0)) for a in assets)
        gross = sum(w[a] * weeks[t]["ret"][a] for a in w) + carry_fn(t, w)
        size = sum(abs(x) for x in w.values())
        out.append((t, gross - SPREAD * turnover - SWAP_DRAG * size))
        prev = w
    return out


def summary(series, dates):
    half = len(series) // 2
    yearly = {}
    for t, x in series:
        yearly.setdefault(dates[t].year, []).append((t, x))
    return {"all": M.stats(series), "older_half": M.stats(series[:half]), "newer_half": M.stats(series[half:]),
            "older_dates": f"{dates[series[0][0]]} -> {dates[series[half - 1][0]]}",
            "newer_dates": f"{dates[series[half][0]]} -> {dates[series[-1][0]]}",
            "by_year_%": {y: M.stats(v)["total_%"] for y, v in sorted(yearly.items())}}


def random_check(real_total, make_weights, n, sim):
    rng = random.Random(7)
    tots = sorted(M.stats(sim(make_weights(rng)))["total_%"] for _ in range(N_RANDOM))
    beat = sum(1 for x in tots if x < real_total) / N_RANDOM
    return {"runs": N_RANDOM, "beats_%": round(beat * 100, 1), "random_median_total_%": tots[N_RANDOM // 2],
            "random_95th_total_%": tots[int(N_RANDOM * 0.95)]}


# ------------------------------------------------------------------------------------ main
def build_weeks(daily):
    """Weekly rows with value of each asset in USD, forward weekly return, and 200-day trend."""
    wk = {p: M.weekly(d) for p, d in daily.items()}
    common = sorted(set.intersection(*[set(w) for w in wk.values()]))
    sorted_days = {p: sorted(d) for p, d in daily.items()}
    rows = []
    for k in common:
        dt = max(wk[p][k][0] for p in wk)
        val, trend = {"USD": 1.0}, {}
        for p, (a, sgn) in TREND_MKTS.items():
            if p not in daily:
                continue
            px = wk[p][k][1]
            val[a] = px if sgn == 1 else 1 / px
            days = [x for x in sorted_days[p] if x <= wk[p][k][0] and x.weekday() <= 4][-MA_DAYS:]
            if len(days) == MA_DAYS:
                ma = sum(daily[p][x] for x in days) / MA_DAYS
                up = px > ma
                trend[a] = (1 if up else -1) * sgn      # direction for the asset vs USD
        rows.append({"date": dt, "val": val, "trend": trend})
    weeks = []
    for t in range(len(rows) - 1):
        ret = {a: rows[t + 1]["val"][a] / rows[t]["val"][a] - 1 for a in rows[t]["val"]}
        weeks.append({"date": rows[t]["date"], "ret": ret, "trend": rows[t]["trend"]})
    return weeks


def main(daily, rates):
    weeks = build_weeks(daily)
    res = {}
    # ---------------- Test A: carry
    if rates:
        stop = min(max(s) for s in rates.values() if s) + timedelta(days=62)
        start_ok = [t for t, w in enumerate(weeks) if all(rate_on(rates[c], w["date"]) is not None for c in CCYS)]
        A = [w for t, w in enumerate(weeks) if t >= (start_ok[0] if start_ok else 10 ** 9) and w["date"] <= stop]
        for w in A:
            w["rate"] = {c: rate_on(rates[c], w["date"]) for c in CCYS}
        dates = [w["date"] for w in A]
        print(f"Carry test weeks: {dates[0]} -> {dates[-1]} ({len(A)})")

        def carry_weights(t):
            r = A[t]["rate"]
            o = sorted(CCYS, key=lambda c: r[c], reverse=True)
            w = {c: 0.25 for c in o[:2]}
            w.update({c: -0.25 for c in o[-2:]})
            return w

        def carry_income(t, w):
            return sum(x * A[t]["rate"].get(a, 0.0) for a, x in w.items()) / 52

        sim = lambda wf: simulate(A, wf, carry_income, len(A))
        real = sim(carry_weights)
        res["A_carry"] = summary(real, dates)
        res["A_carry"]["avg_interest_gap_%"] = round(sum(
            sum(sorted(w["rate"].values())[-2:]) / 2 - sum(sorted(w["rate"].values())[:2]) / 2 for w in A) / len(A) * 100, 2)
        sel = [frozenset(carry_weights(t).items()) for t in range(len(A))]
        p_keep = sum(a == b for a, b in zip(sel, sel[1:])) / max(1, len(sel) - 1)
        res["A_carry"]["weeks_unchanged_%"] = round(p_keep * 100, 1)

        def rand_carry(rng):
            st = {}

            def wf(t):
                if "w" not in st or rng.random() >= p_keep:
                    c = rng.sample(CCYS, 4)
                    st["w"] = {c[0]: .25, c[1]: .25, c[2]: -.25, c[3]: -.25}
                return st["w"]
            return wf
        res["A_carry"]["random"] = random_check(res["A_carry"]["all"]["total_%"], rand_carry, len(A), sim)
        r = res["A_carry"]
        r["checks"] = {"1_profit_both_halves": r["older_half"]["total_%"] > 0 and r["newer_half"]["total_%"] > 0,
                       "2_beats_95pct_random": r["random"]["beats_%"] >= 95, "3_rules_fixed_first": True,
                       "4_live_demo": "not yet tested"}
    # ---------------- Test B: trend following
    B = [w for w in weeks if len(w["trend"]) == len(TREND_MKTS)]
    if rates:
        for w in B:
            w["rate"] = {c: rate_on(rates[c], w["date"]) for c in CCYS}
    dates = [w["date"] for w in B]
    print(f"Trend test weeks: {dates[0]} -> {dates[-1]} ({len(B)})")
    size = 1.0 / len(TREND_MKTS)

    def trend_weights(t):
        return {a: size * d for a, d in B[t]["trend"].items()}

    def trend_income(t, w):
        r = B[t].get("rate") or {}
        usd = r.get("USD") or 0.0
        inc = 0.0
        for a, x in w.items():          # long asset vs USD earns (asset rate - USD rate)
            ra = r.get(a)
            ra = 0.0 if a == "XAU" else (ra if ra is not None else usd)
            inc += x * (ra - usd)
        return inc / 52

    simB = lambda wf: simulate(B, wf, trend_income, len(B))
    realB = simB(trend_weights)
    res["B_trend"] = summary(realB, dates)
    per_asset = {}
    for a in TREND_MKTS.values():
        s = simulate(B, lambda t, a=a[0]: {a: B[t]["trend"][a]}, lambda t, w: trend_income(t, w), len(B))
        per_asset[a[0]] = M.stats(s)["per_year_%"]
    res["B_trend"]["per_market_per_year_%_full_size"] = per_asset
    flips = {a: sum(B[t]["trend"][a] != B[t - 1]["trend"][a] for t in range(1, len(B))) / (len(B) - 1)
             for a in B[0]["trend"]}
    res["B_trend"]["avg_weeks_between_flips"] = round(1 / (sum(flips.values()) / len(flips)), 1)

    def rand_trend(rng):
        st = {}

        def wf(t):
            if "w" not in st:
                st["w"] = {a: size * rng.choice((1, -1)) for a in flips}
            else:
                for a in flips:
                    if rng.random() < flips[a]:
                        st["w"][a] = -st["w"][a]
            return dict(st["w"])
        return wf
    res["B_trend"]["random"] = random_check(res["B_trend"]["all"]["total_%"], rand_trend, len(B), simB)
    r = res["B_trend"]
    r["checks"] = {"1_profit_both_halves": r["older_half"]["total_%"] > 0 and r["newer_half"]["total_%"] > 0,
                   "2_beats_95pct_random": r["random"]["beats_%"] >= 95, "3_rules_fixed_first": True,
                   "4_live_demo": "not yet tested"}
    print("RESULTS_JSON " + json.dumps(res, default=str))
    return res


if __name__ == "__main__":
    key = os.getenv("TWELVEDATA_API_KEY")
    if not key:
        sys.exit("Missing TWELVEDATA_API_KEY")
    try:
        rates, info = fetch_rates()
        if any(not s for k, s in rates.items()):
            print("Some interest-rate series are missing - carry test skipped, trend runs without interest.")
            rates = None
    except Exception as e:
        print("Could not download interest rates:", e)
        rates = None
    daily = {}
    for i, p in enumerate(TREND_MKTS):
        if i:
            time.sleep(9)
        daily[p] = M.fetch_daily(p, key)
        ds = sorted(daily[p])
        print(f"{p}: {len(ds)} daily closes {ds[0]} -> {ds[-1]}")
    main(daily, rates)
