#!/usr/bin/env python3
"""Batch 5: fix-time pattern, RSI(2), NR7 breakout. Rules: research/PREREGISTRATION_batch5.md.
    python research/batch5_test.py [--fake]"""
import json
import os
import random
import statistics
import sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "research"))
import signals as S
import save_history as SH
import smc_batch_test as B
import improvement_test as I

SPLIT = datetime(2023, 4, 10, tzinfo=timezone.utc)
START = datetime(2020, 2, 1, tzinfo=timezone.utc)
USD = {"EUR/USD": -1, "GBP/USD": -1, "AUD/USD": -1, "NZD/USD": -1, "USD/JPY": 1, "USD/CAD": 1, "USD/CHF": 1}
SPREAD = dict(B.SPREADS, **{"EUR/USD": 0.7, "GBP/USD": 0.8, "USD/JPY": 0.8, "AUD/USD": 0.6})
TOK, LON = ZoneInfo("Asia/Tokyo"), ZoneInfo("Europe/London")
FIX = {"F1 Tokyo pre-fix (buy USD 8-10am Tokyo)": (TOK, 8, 10, 1),
       "F2 Tokyo post-fix (sell USD 10am-1pm Tokyo)": (TOK, 10, 13, -1),
       "F3 London pre-fix (buy USD 1-4pm London)": (LON, 13, 16, 1),
       "F4 London post-fix (sell USD 4-7pm London)": (LON, 16, 19, -1)}


def fix_test(h1s, rule):
    tz, a_h, b_h, usd_side = FIX[rule]
    rows, null = [], {}
    for p, sgn in USD.items():
        idx = {h["time"]: h for h in h1s[p] if h["time"] >= START}
        pip = S.pip_size(p)
        days = sorted({t.astimezone(tz).date() for t in idx})
        for d in days:
            if d.weekday() > 4:
                continue
            a = datetime(d.year, d.month, d.day, a_h, tzinfo=tz).astimezone(timezone.utc)
            b = datetime(d.year, d.month, d.day, b_h, tzinfo=tz).astimezone(timezone.utc)
            if a in idx and b in idx:
                e, x = idx[a]["open"], idx[b]["open"]
                side = usd_side * sgn
                rows.append((a, p, side * (x - e) / pip - SPREAD[p], 1e4 * side * (x - e) / e))
        # null: same-length windows starting at other hours (same side), weekdays
        ts = sorted(idx)
        n_h = b_h - a_h
        for t in ts:
            if t.astimezone(tz).weekday() > 4 or a_h - n_h < t.astimezone(tz).hour < b_h:
                continue
            u = t + timedelta(hours=n_h)
            if u in idx:
                e, x = idx[t]["open"], idx[u]["open"]
                null.setdefault(p, []).append(usd_side * sgn * (x - e) / pip - SPREAD[p])
    n = len(rows)
    real = statistics.mean(r[2] for r in rows)
    k = {}
    for r in rows:
        k[r[1]] = k.get(r[1], 0) + 1
    rng, beats = random.Random(2), 0
    for _ in range(2000):
        s = sum(sum(rng.choice(null[p]) for _ in range(c)) for p, c in k.items()) / n
        beats += real > s
    pp = {}
    for r in rows:
        pp[r[1]] = pp.get(r[1], 0) + r[2]
    h1_ = sum(r[2] for r in rows if r[0] < SPLIT)
    h2_ = sum(r[2] for r in rows if r[0] >= SPLIT)
    out = {"trades": n, "avg_pips_after_spread": round(real, 2),
           "avg_move_bp_before_spread": round(statistics.mean(r[3] for r in rows), 2),
           "win_%": round(100 * sum(r[2] > 0 for r in rows) / n, 1),
           "total_pips": round(sum(r[2] for r in rows), 0), "halves_pips": [round(h1_, 0), round(h2_, 0)],
           "beats_other_hours_%": round(100 * beats / 2000, 1),
           "per_market_pips": {p: round(v, 0) for p, v in pp.items()},
           "markets_positive": f"{sum(v > 0 for v in pp.values())}/7"}
    out["PASS"] = out["beats_other_hours_%"] >= 99.5 and h1_ > 0 and h2_ > 0 and sum(v > 0 for v in pp.values()) >= 5
    return out


def summarize(trades, n_pairs, need):
    """trades: (time, pair, real, opposite). Coin-flip check + halves by date."""
    real = sum(t[2] for t in trades)
    rng, beats = random.Random(3), 0
    for _ in range(2000):
        beats += real > sum(t[3] if rng.random() < .5 else t[2] for t in trades)
    pp = {}
    for t in trades:
        pp[t[1]] = pp.get(t[1], 0) + t[2]
    h1_ = sum(t[2] for t in trades if t[0] < SPLIT)
    h2_ = sum(t[2] for t in trades if t[0] >= SPLIT)
    pos = sum(v > 0 for v in pp.values())
    out = {"trades": len(trades), "win_%": round(100 * sum(t[2] > 0 for t in trades) / max(1, len(trades)), 1),
           "total": round(real, 1), "halves": [round(h1_, 1), round(h2_, 1)],
           "beats_coin_flip_%": round(100 * beats / 2000, 1),
           "per_pair": {p: round(v, 1) for p, v in pp.items()}, "pairs_positive": f"{pos}/{n_pairs}"}
    out["PASS"] = out["beats_coin_flip_%"] >= 99.5 and h1_ > 0 and h2_ > 0 and pos >= need
    return out


def sma(x, n, i):
    return sum(x[i - n + 1:i + 1]) / n


def rsi2_trades(ctx):
    out = []
    for p in B.PAIRS:
        c, atr = ctx[p]["c"], ctx[p]["atr"]
        cl = [x["close"] for x in c]
        r2 = I._rsi(cl, 2)
        pip, i, busy = S.pip_size(p), 201, -1
        while i < len(c) - 2:
            if i <= busy or atr[i] is None or r2[i] is None or c[i]["time"] < START:
                i += 1
                continue
            s200 = sma(cl, 200, i)
            d = 1 if (cl[i] > s200 and r2[i] < 10) else -1 if (cl[i] < s200 and r2[i] > 90) else 0
            if not d:
                i += 1
                continue
            e = c[i + 1]["open"]
            j, x_i = i + 1, None
            while j < len(c) - 1 and j <= i + 20:
                if (d == 1 and cl[j] > sma(cl, 5, j)) or (d == -1 and cl[j] < sma(cl, 5, j)) or j == i + 20:
                    x_i = j + 1
                    break
                j += 1
            if x_i is None or x_i >= len(c):
                break
            mv = c[x_i]["open"] - e
            cost = SPREAD[p] * pip
            out.append((c[i]["time"], p, (d * mv - cost) / atr[i], (-d * mv - cost) / atr[i]))
            busy = x_i
            i = x_i
    return out


def nr7_trades(ctx, h1s):
    out = []
    for p in B.PAIRS:
        c = ctx[p]["c"]
        h1 = [h for h in h1s[p]]
        hi_idx = {h["time"]: n for n, h in enumerate(h1)}
        pip, busy = S.pip_size(p), None
        for i in range(7, len(c) - 2):
            if c[i]["time"] < START:
                continue
            rng_i = c[i]["high"] - c[i]["low"]
            if rng_i <= 0 or rng_i > min(x["high"] - x["low"] for x in c[i - 6:i + 1]):
                continue
            nxt = ctx[p]["hours"].get(c[i + 1]["time"], [])
            brk = None
            for h in nxt:
                up, dn = h["high"] > c[i]["high"], h["low"] < c[i]["low"]
                if up and dn:
                    break
                if up or dn:
                    brk = (h, 1 if up else -1)
                    break
            if not brk:
                continue
            n0 = hi_idx.get(brk[0]["time"])
            if n0 is None or n0 + 1 >= len(h1):
                continue
            eh = h1[n0 + 1]
            if busy and eh["time"] <= busy:
                continue
            d, e = brk[1], eh["open"]
            stop_ref = c[i]["low"] if d == 1 else c[i]["high"]
            risk = d * (e - stop_ref)
            a_i = ctx[p]["atr"][i]
            if a_i is None or risk < 0.25 * a_i:          # entry back inside / tiny stop (see prereg change)
                continue
            res = []
            for dd in (d, -d):
                sl, tp = e - dd * risk, e + dd * 2 * risk
                px, end_t = None, None
                for h in h1[n0 + 1:n0 + 1 + 120]:
                    if (dd == 1 and h["low"] <= sl) or (dd == -1 and h["high"] >= sl):
                        px, end_t = sl, h["time"]
                        break
                    if (dd == 1 and h["high"] >= tp) or (dd == -1 and h["low"] <= tp):
                        px, end_t = tp, h["time"]
                        break
                if px is None:
                    if n0 + 121 >= len(h1):
                        break
                    px, end_t = h1[n0 + 120]["close"], h1[n0 + 120]["time"]
                res.append(((dd * (px - e) / pip - SPREAD[p]) / (risk / pip), end_t))
            if len(res) == 2:
                out.append((c[i]["time"], p, res[0][0], res[1][0]))
                busy = res[0][1]
    return out


def main():
    fake = "--fake" in sys.argv
    now = datetime.now(timezone.utc)
    h1s = {p: SH.load(p) for p in B.PAIRS}
    if fake:
        h1s = {p: I.fake_h1(h, 1500 + n) for n, (p, h) in enumerate(h1s.items())}
    R = {"generated": S.iso(now), "fake_prices": fake}
    for rule in FIX:
        R[rule] = fix_test(h1s, rule)
        print(rule, R[rule])
    ctx = B.prepare(h1s, now)
    R["RSI(2) 4H"] = summarize(rsi2_trades(ctx), 10, 6)
    print("RSI2", R["RSI(2) 4H"])
    R["NR7 breakout 4H"] = summarize(nr7_trades(ctx, h1s), 10, 6)
    print("NR7", R["NR7 breakout 4H"])
    path = os.path.join(ROOT, "research", "results", f"batch5_{now.strftime('%Y-%m-%d')}{'_FAKE' if fake else ''}.json")
    json.dump(R, open(path, "w"), indent=1, default=str)
    print("saved", path)


if __name__ == "__main__":
    main()
