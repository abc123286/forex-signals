#!/usr/bin/env python3
"""Batch 6: retail-sentiment contrarian (CFTC small traders), COT big-trader positioning, Turtle breakout.
Rules: research/PREREGISTRATION_batch6.md.    python research/batch6_test.py [--fake]"""
import csv
import gzip
import json
import os
import random
import sys
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "research"))
import signals as S
import save_history as SH
import smc_batch_test as B
import improvement_test as I

SPLIT = datetime(2023, 4, 10, tzinfo=timezone.utc)
START = datetime(2020, 2, 1, tzinfo=timezone.utc)
SPREAD = dict(B.SPREADS, **{"XAU/USD": 3.0})          # gold: 3 "pips" = $0.30
COT_PAIRS = {"EUR": ("EUR/USD", 1), "GBP": ("GBP/USD", 1), "AUD": ("AUD/USD", 1), "NZD": ("NZD/USD", 1),
             "JPY": ("USD/JPY", -1), "CAD": ("USD/CAD", -1), "CHF": ("USD/CHF", -1), "XAU": ("XAU/USD", 1)}
RUNS = 5000


def daily(h1):
    out, cur = [], None
    for h in h1:
        d = h["time"].replace(hour=0, minute=0, second=0, microsecond=0)
        if cur is None or cur["time"] != d:
            cur = {"time": d, "open": h["open"], "high": h["high"], "low": h["low"], "close": h["close"]}
            out.append(cur)
        else:
            cur["high"], cur["low"], cur["close"] = max(cur["high"], h["high"]), min(cur["low"], h["low"]), h["close"]
    return out


def atr20(c):
    out, trs = [None] * len(c), []
    for i in range(1, len(c)):
        trs.append(max(c[i]["high"] - c[i]["low"], abs(c[i]["high"] - c[i - 1]["close"]), abs(c[i]["low"] - c[i - 1]["close"])))
        if len(trs) >= 20:
            out[i] = sum(trs[-20:]) / 20
    return out


def summarize(trades, n_mk, need):
    """trades: (time, market, real, opposite)."""
    real = sum(t[2] for t in trades)
    rng, beats = random.Random(6), 0
    for _ in range(RUNS):
        beats += real > sum(t[3] if rng.random() < .5 else t[2] for t in trades)
    pm = {}
    for t in trades:
        pm[t[1]] = pm.get(t[1], 0) + t[2]
    h1_ = sum(t[2] for t in trades if t[0] < SPLIT)
    h2_ = sum(t[2] for t in trades if t[0] >= SPLIT)
    pos = sum(v > 0 for v in pm.values())
    out = {"trades": len(trades), "win_%": round(100 * sum(t[2] > 0 for t in trades) / max(1, len(trades)), 1),
           "total": round(real, 1), "halves (unseen 2020-23, 2023-26)": [round(h1_, 1), round(h2_, 1)],
           "beats_coin_flip_%": round(100 * beats / RUNS, 1),
           "per_market": {p: round(v, 1) for p, v in pm.items()}, "markets_positive": f"{pos}/{n_mk}"}
    out["PASS"] = out["beats_coin_flip_%"] >= 99.5 and h1_ > 0 and h2_ > 0 and pos >= need
    return out


# ------------------------------------------------------------------ COT / sentiment
def load_cot():
    rows = {}
    with gzip.open(os.path.join(ROOT, "research", "data", "cot_legacy.csv.gz"), "rt") as f:
        for r in csv.DictReader(f):
            oi = int(r["oi"]) or 1
            rows.setdefault(r["ccy"], []).append({
                "date": datetime.fromisoformat(r["date"]).replace(tzinfo=timezone.utc),
                "nc": (int(r["nc_long"]) - int(r["nc_short"])) / oi,
                "nr": (int(r["nr_long"]) - int(r["nr_short"])) / oi})
    for v in rows.values():
        v.sort(key=lambda x: x["date"])
    return rows


def cot_signal(rule, w, k):
    x = w[k]
    if rule == "S1":
        return -1 if x["nr"] > 0 else 1 if x["nr"] < 0 else 0
    if rule == "S2":
        if k < 4:
            return 0
        ch = x["nr"] - w[k - 4]["nr"]
        return -1 if ch > 0 else 1 if ch < 0 else 0
    if rule == "C1":
        return 1 if x["nc"] > 0 else -1 if x["nc"] < 0 else 0
    if rule == "C2":
        if k < 4:
            return 0
        ch = x["nc"] - w[k - 4]["nc"]
        return 1 if ch > 0 else -1 if ch < 0 else 0
    if rule == "C3":
        if k < 156:
            return 0
        past = sorted(y["nc"] for y in w[k - 156:k])
        lo, hi = past[int(0.10 * 156)], past[int(0.90 * 156) - 1]
        return -1 if x["nc"] > hi else 1 if x["nc"] < lo else 0
    raise ValueError(rule)


def cot_trades(rule, cot, h1s):
    out = []
    for ccy, (p, sgn) in COT_PAIRS.items():
        dly = daily(h1s[p])
        idx = {c["time"]: i for i, c in enumerate(dly)}
        atr = atr20(dly)
        pip = S.pip_size(p)
        w = cot[ccy]
        for k in range(len(w)):
            d = cot_signal(rule, w, k)
            if not d:
                continue
            t0 = w[k]["date"] + timedelta(days=6)          # Monday 00:00 UTC after Friday's release
            if t0 < START or t0 not in idx:
                continue
            i0 = idx[t0]
            t1 = t0 + timedelta(days=7)
            if t1 not in idx or atr[i0 - 1] is None:
                continue
            mv = dly[idx[t1]]["open"] - dly[i0]["open"]
            side = d * sgn                                  # currency direction -> pair direction
            cost = SPREAD[p] * pip
            a = atr[i0 - 1]
            out.append((t0, p, (side * mv - cost) / a, (-side * mv - cost) / a))
    return out


# ------------------------------------------------------------------ Turtle
def turtle_trades(h1s, n_in, n_out, markets):
    out = []
    for p in markets:
        c = daily(h1s[p])
        atr = atr20(c)
        pip = S.pip_size(p)
        cost = SPREAD[p] * pip
        i = n_in
        while i < len(c) - 1:
            if atr[i] is None or c[i]["time"] < START:
                i += 1
                continue
            hh = max(x["high"] for x in c[i - n_in:i])
            ll = min(x["low"] for x in c[i - n_in:i])
            d = 1 if c[i]["close"] > hh else -1 if c[i]["close"] < ll else 0
            if not d:
                i += 1
                continue
            e = c[i + 1]["open"]
            risk = 2 * atr[i]
            stop = e - d * risk
            x_px, j = None, i + 1
            while j < len(c):
                o = c[j]
                if j > i + 1 and ((d == 1 and o["open"] <= stop) or (d == -1 and o["open"] >= stop)):
                    x_px = o["open"]
                    break
                if (d == 1 and o["low"] <= stop) or (d == -1 and o["high"] >= stop):
                    x_px = stop
                    break
                lo_ch = min(x["low"] for x in c[max(0, j - n_out):j])
                hi_ch = max(x["high"] for x in c[max(0, j - n_out):j])
                if ((d == 1 and o["close"] < lo_ch) or (d == -1 and o["close"] > hi_ch)) and j + 1 < len(c):
                    x_px = c[j + 1]["open"]
                    j += 1
                    break
                j += 1
            if x_px is None:
                break
            mv = x_px - e
            out.append((c[i]["time"], p, (d * mv - cost) / risk, (-d * mv - cost) / risk))
            i = j + 1
    return out


def main():
    fake = "--fake" in sys.argv
    now = datetime.now(timezone.utc)
    h1s = {p: SH.load(p) for p in SH.PAIRS}
    if fake:
        h1s = {p: I.fake_h1(h, 1600 + n) for n, (p, h) in enumerate(h1s.items())}
    R = {"generated": S.iso(now), "fake_prices": fake}
    cot = load_cot()
    names = {"S1": "S1 retail contrarian (against small traders' position)",
             "S2": "S2 retail contrarian (against small traders' 4-week change)",
             "C1": "C1 follow big traders' position", "C2": "C2 follow big traders' 4-week change",
             "C3": "C3 fade crowded big-trader extremes (popular rule)"}
    for r, nm in names.items():
        R[nm] = summarize(cot_trades(r, cot, h1s), 8, 5)
        print(nm, R[nm])
    mk = B.PAIRS + ["XAU/USD"]
    R["T1 Turtle 20/10 daily"] = summarize(turtle_trades(h1s, 20, 10, mk), 11, 6)
    print("T1", R["T1 Turtle 20/10 daily"])
    R["T2 Turtle 55/20 daily"] = summarize(turtle_trades(h1s, 55, 20, mk), 11, 6)
    print("T2", R["T2 Turtle 55/20 daily"])
    path = os.path.join(ROOT, "research", "results", f"batch6_{now.strftime('%Y-%m-%d')}{'_FAKE' if fake else ''}.json")
    json.dump(R, open(path, "w"), indent=1, default=str)
    print("saved", path)


if __name__ == "__main__":
    main()
