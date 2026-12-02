#!/usr/bin/env python3
"""
Research test: currency MOMENTUM RANKING (does NOT touch the live bot or dashboard).

RULES - written down on 2 Dec 2026 BEFORE running the test on real data:
  Universe : 8 currencies - USD, EUR, GBP, JPY, AUD, NZD, CAD, CHF
             (prices from the 7 USD pairs: EUR/USD, GBP/USD, AUD/USD, NZD/USD, USD/JPY, USD/CAD, USD/CHF)
  Data     : daily closes from Twelve Data, turned into Friday-close weekly prices.
  Signal   : every Friday, rank the 8 currencies by how much they gained vs USD over the
             last 12 weeks.
  Trade    : BUY the top 2, SELL the bottom 2 (equal weights, 25% each side), hold one week,
             then re-rank. Nothing else - no stops, no filters.
  Costs    : 0.03% of the amount traded each time a position changes (roughly a 2-3 pip
             spread on major/cross pairs), applied on every rebalance.
  Main result = the 12-week version above. Other look-backs (4, 26, 52 weeks) are shown only
  to see if the idea is stable - they were NOT used to pick the rule.

THE FOUR CHECKS:
  1. Makes money after costs in BOTH the older half and the newer half of the data.
  2. Beats at least 95% of 1,000 random strategies (random 2 long / 2 short, changing picks
     as often as the real rule does, same costs).
  3. Rules fixed before the test (this header).
  4. Works on live demo trades - can only be checked later.
Output is printed to the log only.
"""
import json
import math
import os
import random
import sys
import time
from datetime import datetime

import requests

API = "https://api.twelvedata.com/time_series"
PAIRS = {"EUR/USD": ("EUR", 1), "GBP/USD": ("GBP", 1), "AUD/USD": ("AUD", 1), "NZD/USD": ("NZD", 1),
         "USD/JPY": ("JPY", -1), "USD/CAD": ("CAD", -1), "USD/CHF": ("CHF", -1)}
CCYS = ["USD", "EUR", "GBP", "JPY", "AUD", "NZD", "CAD", "CHF"]
MAIN_LOOKBACK = 12
LOOKBACKS = [4, 12, 26, 52]
N_SIDE = 2
COST = 0.0003
N_RANDOM = 1000


def fetch_daily(pair, key):
    js = requests.get(API, params={"symbol": pair, "interval": "1day", "outputsize": 5000,
                                   "timezone": "UTC", "apikey": key}, timeout=60).json()
    if js.get("status") != "ok":
        raise RuntimeError(f"{pair}: {js.get('message')}")
    return {datetime.strptime(v["datetime"][:10], "%Y-%m-%d").date(): float(v["close"]) for v in js["values"]}


def weekly(daily):
    """Last weekday close of each ISO week (ignores any weekend quotes)."""
    out = {}
    for d in sorted(daily):
        if d.weekday() <= 4:
            out[d.isocalendar()[:2]] = (d, daily[d])
    return out


def build_panel(data):
    """weeks (sorted) and, per week, each currency's value in USD (USD = 1)."""
    wk = {p: weekly(d) for p, d in data.items()}
    common = sorted(set.intersection(*[set(w) for w in wk.values()]))
    dates, vals = [], []
    for k in common:
        row = {"USD": 1.0}
        for p, (ccy, sgn) in PAIRS.items():
            px = wk[p][k][1]
            row[ccy] = px if sgn == 1 else 1.0 / px
        dates.append(max(wk[p][k][0] for p in PAIRS))
        vals.append(row)
    return dates, vals


def weekly_returns(vals):
    return [{c: vals[t][c] / vals[t - 1][c] - 1 for c in CCYS} for t in range(1, len(vals))]


def run_strategy(vals, lookback, picker=None, rng=None):
    """Returns list of (week_index, net_return). picker(t) -> (longs, shorts) overrides ranking."""
    rets = weekly_returns(vals)
    out, prev = [], {c: 0.0 for c in CCYS}
    for t in range(lookback, len(vals) - 1):
        if picker:
            longs, shorts = picker(rng)
        else:
            mom = {c: vals[t][c] / vals[t - lookback][c] - 1 for c in CCYS}
            order = sorted(CCYS, key=lambda c: mom[c], reverse=True)
            longs, shorts = order[:N_SIDE], order[-N_SIDE:]
        w = {c: 0.0 for c in CCYS}
        for c in longs:
            w[c] += 0.5 / N_SIDE
        for c in shorts:
            w[c] -= 0.5 / N_SIDE
        turnover = sum(abs(w[c] - prev[c]) for c in CCYS)
        gross = sum(w[c] * rets[t][c] for c in CCYS)          # rets[t] = week t -> t+1
        out.append((t + 1, gross - COST * turnover))
        prev = w
    return out


def stats(series):
    r = [x for _, x in series]
    if not r:
        return {}
    n = len(r)
    eq, peak, mdd = 1.0, 1.0, 0.0
    for x in r:
        eq *= 1 + x
        peak = max(peak, eq)
        mdd = min(mdd, eq / peak - 1)
    yrs = n / 52.0
    cagr = eq ** (1 / yrs) - 1 if eq > 0 else -1
    mean = sum(r) / n
    sd = math.sqrt(sum((x - mean) ** 2 for x in r) / (n - 1)) if n > 1 else 0
    sharpe = mean / sd * math.sqrt(52) if sd else 0
    return {"weeks": n, "years": round(yrs, 1), "total_%": round((eq - 1) * 100, 1),
            "per_year_%": round(cagr * 100, 2), "sharpe": round(sharpe, 2),
            "worst_drop_%": round(mdd * 100, 1), "winning_weeks_%": round(100 * sum(x > 0 for x in r) / n, 1)}


def main(data):
    dates, vals = build_panel(data)
    print(f"Weekly data: {dates[0]} -> {dates[-1]} ({len(dates)} weeks)")
    res = {"from": str(dates[0]), "to": str(dates[-1]), "variants": {}}
    for lb in LOOKBACKS:
        s = run_strategy(vals, lb)
        half = len(s) // 2
        yearly = {}
        for t, x in s:
            yearly.setdefault(dates[t].year, []).append((t, x))
        res["variants"][lb] = {
            "all": stats(s), "older_half": stats(s[:half]), "newer_half": stats(s[half:]),
            "older_half_dates": f"{dates[s[0][0]]} -> {dates[s[half - 1][0]]}",
            "newer_half_dates": f"{dates[s[half][0]]} -> {dates[s[-1][0]]}",
            "by_year_%": {y: stats(v)["total_%"] for y, v in sorted(yearly.items())}}
    # random benchmark for the MAIN rule (same period, same costs)
    main_s = run_strategy(vals, MAIN_LOOKBACK)
    main_total = stats(main_s)["total_%"]
    rng = random.Random(42)
    # random traders change their picks as often as the real rule does (fair costs)
    sel = []
    for t in range(MAIN_LOOKBACK, len(vals) - 1):
        mom = {c: vals[t][c] / vals[t - MAIN_LOOKBACK][c] - 1 for c in CCYS}
        o = sorted(CCYS, key=lambda c: mom[c], reverse=True)
        sel.append((frozenset(o[:N_SIDE]), frozenset(o[-N_SIDE:])))
    p_keep = sum(a == b for a, b in zip(sel, sel[1:])) / max(1, len(sel) - 1)
    res["main_weeks_unchanged_%"] = round(p_keep * 100, 1)

    def make_picker():
        state = {}

        def pick(r):
            if "cur" not in state or r.random() >= p_keep:
                c = r.sample(CCYS, 2 * N_SIDE)
                state["cur"] = (c[:N_SIDE], c[N_SIDE:])
            return state["cur"]
        return pick
    rand_tot = sorted(stats(run_strategy(vals, MAIN_LOOKBACK, picker=make_picker(), rng=rng))["total_%"]
                      for _ in range(N_RANDOM))
    beat = sum(1 for x in rand_tot if x < main_total) / N_RANDOM
    res["random"] = {"runs": N_RANDOM, "main_beats_%": round(beat * 100, 1),
                     "random_median_total_%": rand_tot[N_RANDOM // 2],
                     "random_95th_total_%": rand_tot[int(N_RANDOM * 0.95)]}
    m = res["variants"][MAIN_LOOKBACK]
    res["checks"] = {
        "1_profit_both_halves": m["older_half"]["total_%"] > 0 and m["newer_half"]["total_%"] > 0,
        "2_beats_95pct_random": beat >= 0.95,
        "3_rules_fixed_first": True,
        "4_live_demo": "not yet tested"}
    print(json.dumps(res, indent=2, default=str))
    return res


if __name__ == "__main__":
    key = os.getenv("TWELVEDATA_API_KEY")
    if not key:
        sys.exit("Missing TWELVEDATA_API_KEY")
    data = {}
    for i, p in enumerate(PAIRS):
        if i:
            time.sleep(9)
        data[p] = fetch_daily(p, key)
        ds = sorted(data[p])
        print(f"{p}: {len(ds)} daily closes {ds[0]} -> {ds[-1]}")
    main(data)
