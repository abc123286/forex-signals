#!/usr/bin/env python3
"""
Smart-money batch test - implements research/PREREGISTRATION_smc_batch.md exactly
(rules written on 4 Dec 2026 before the data was downloaded). Runs on saved hourly data
(research/data), so it uses no price-data credits. Does not touch the live bot or dashboard.
"""
import json
import math
import os
import random
import sys
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "research"))
import signals as S
import orderblock as OB

PAIRS = ["EUR/USD", "GBP/USD", "USD/JPY", "AUD/USD", "NZD/USD", "USD/CAD", "USD/CHF", "EUR/JPY", "GBP/JPY", "EUR/GBP"]
SPREADS = {"EUR/USD": 0.7, "GBP/USD": 0.8, "USD/JPY": 0.8, "AUD/USD": 0.6, "NZD/USD": 1.0, "USD/CAD": 1.0,
           "USD/CHF": 1.0, "EUR/JPY": 1.2, "GBP/JPY": 1.8, "EUR/GBP": 1.0}
HOLDOUT = datetime(2026, 6, 4, tzinfo=timezone.utc)
N_RANDOM = 1000
WAIT, MAX_HOLD = 20, 30


# ------------------------------------------------------------------------------ setup finders
# each returns list of dicts: i (setup candle), dir, kind ("limit"/"market"), entry (limit price or None), sl (price)
def ideas_fvg(c, atr, ctx):
    out = []
    for i in range(2, len(c)):
        a = atr[i - 1]
        if a is None or atr[i] is None:
            continue
        c1, c2, c3 = c[i - 2], c[i - 1], c[i]
        if abs(c2["close"] - c2["open"]) <= 1.0 * a:
            continue
        A = atr[i]
        if c1["high"] < c3["low"] and c3["low"] - c1["high"] >= 0.3 * A:
            out.append({"i": i, "dir": "BUY", "kind": "limit", "entry": c3["low"], "sl": c1["high"] - 0.25 * A})
        elif c1["low"] > c3["high"] and c1["low"] - c3["high"] >= 0.3 * A:
            out.append({"i": i, "dir": "SELL", "kind": "limit", "entry": c3["high"], "sl": c1["low"] + 0.25 * A})
    return out


def ideas_sweep(c, atr, ctx):
    out = []
    for i in range(20, len(c)):
        a = atr[i]
        if a is None:
            continue
        hi = max(x["high"] for x in c[i - 20:i])
        lo = min(x["low"] for x in c[i - 20:i])
        x = c[i]
        up = x["high"] > hi and x["close"] < hi
        dn = x["low"] < lo and x["close"] > lo
        if up and not dn:
            out.append({"i": i, "dir": "SELL", "kind": "market", "entry": None, "sl": x["high"] + 0.1 * a})
        elif dn and not up:
            out.append({"i": i, "dir": "BUY", "kind": "market", "entry": None, "sl": x["low"] - 0.1 * a})
    return out


def ideas_bos(c, atr, ctx):
    out = []
    for i in range(20, len(c)):
        a = atr[i]
        if a is None:
            continue
        hi = max(x["high"] for x in c[i - 20:i])
        lo = min(x["low"] for x in c[i - 20:i])
        if c[i]["close"] > hi:
            out.append({"i": i, "dir": "BUY", "kind": "limit", "entry": hi, "sl": hi - a})
        elif c[i]["close"] < lo:
            out.append({"i": i, "dir": "SELL", "kind": "limit", "entry": lo, "sl": lo + a})
    return out


def ideas_supply_demand(c, atr, ctx):
    out = []
    for i in range(4, len(c)):
        a = atr[i]
        if a is None:
            continue
        x = c[i]
        if abs(x["close"] - x["open"]) <= 1.5 * a:
            continue
        base = []
        for j in range(i - 1, i - 4, -1):
            if abs(c[j]["close"] - c[j]["open"]) < 0.5 * a:
                base.append(c[j])
            else:
                break
        if not base:
            continue
        top, bot = max(b["high"] for b in base), min(b["low"] for b in base)
        if x["close"] > x["open"]:
            out.append({"i": i, "dir": "BUY", "kind": "limit", "entry": top, "sl": bot - 0.25 * a})
        else:
            out.append({"i": i, "dir": "SELL", "kind": "limit", "entry": bot, "sl": top + 0.25 * a})
    return out


def ideas_order_block(c, atr, ctx, buffer=0.25):
    out = []
    for s in OB.find_setups(c, atr):
        i, a = s["i"], atr[s["i"]]
        if buffer != 0.25:                      # health-check variant: different stop buffer
            s = dict(s, sl=s["sl"] + (0.25 - buffer) * a * (1 if s["dir"] == "BUY" else -1))
        out.append({"i": i, "dir": s["dir"], "kind": "limit", "entry": s["entry"], "sl": s["sl"]})
    return out


def ideas_ob_daily_trend(c, atr, ctx):
    trend = ctx["daily_trend"]
    out = []
    for s in ideas_order_block(c, atr, ctx):
        day = (c[s["i"]]["time"] + timedelta(hours=4)).date()
        t = trend(day)
        if (t == 1 and s["dir"] == "BUY") or (t == -1 and s["dir"] == "SELL"):
            out.append(s)
    return out


def daily_trend_fn(h1, now):
    """Previous completed day's close vs its 50-day EMA (days built from hourly candles)."""
    d = S.build_candles(h1, 24, now)
    k, e, ema = 2 / 51, None, {}
    for x in d:
        e = x["close"] if e is None else e + k * (x["close"] - e)
        ema[x["time"].date()] = (x["close"], e)
    days = sorted(ema)

    def f(day):
        prev = [x for x in days if x < day]
        if len(prev) < 50:
            return 0
        cl, em = ema[prev[-1]]
        return 1 if cl > em else -1 if cl < em else 0
    return f


# ------------------------------------------------------------------------------ trade engine
def make_trades(c, hours, setups, pair, spread, tp_r=2.0, wait=WAIT, fair=True):
    """For each setup: the real-direction trade plus BUY/SELL versions (same entry price/time)."""
    pip = S.pip_size(pair)
    real, both = [], []
    for s in setups:
        t = one(c, hours, s, s["dir"], pip, spread, tp_r, wait, fair)
        real.append(t)
        if t is None:
            both.append(None)
            continue
        dist = abs(t["entry"] - s["sl"])
        mirror = {}
        for d in ("BUY", "SELL"):
            if d == s["dir"]:
                mirror[d] = t
            else:
                s2 = dict(s, dir=d, sl=t["entry"] + (dist if d == "SELL" else -dist), entry=t["entry"],
                          kind="fixed", fill=(t["k"], t["fill_h"]))
                mirror[d] = one(c, hours, s2, d, pip, spread, tp_r, wait, fair)
        both.append(mirror)
    return real, both


def one(c, hours, s, d, pip, spread, tp_r, wait, fair):
    i, sgn = s["i"], (1 if d == "BUY" else -1)
    # ---- find the fill
    if s["kind"] == "fixed":                    # mirror trade: same fill as the real one
        k, fh = s["fill"]
        entry = s["entry"]
    elif s["kind"] == "market":
        if i + 1 >= len(c):
            return None
        k, fh = i + 1, 0
        hrs = hours.get(c[k]["time"], [])
        if not hrs:
            return None
        entry = hrs[0]["open"]
    else:
        entry, k, fh = s["entry"], None, None
        for kk in range(i + 1, min(i + 1 + wait, len(c))):
            for n, h in enumerate(hours.get(c[kk]["time"], [])):
                if (sgn == 1 and h["low"] <= entry) or (sgn == -1 and h["high"] >= entry):
                    if (sgn == 1 and h["open"] < entry) or (sgn == -1 and h["open"] > entry):
                        entry = h["open"]
                    k, fh = kk, n
                    break
            if k is not None:
                break
        if k is None:
            return None
    sl = s["sl"]
    risk = sgn * (entry - sl)
    if risk <= 0:
        return None
    tp = entry + sgn * tp_r * risk
    hrs = hours.get(c[k]["time"], [])
    res = None
    for n in range(fh, len(hrs)):
        h = hrs[n]
        if n == fh and fair:
            continue
        if (sgn == 1 and h["low"] <= sl) or (sgn == -1 and h["high"] >= sl):
            res, px, end = "loss", sl, k
            break
        if n > fh and ((sgn == 1 and h["high"] >= tp) or (sgn == -1 and h["low"] <= tp)):
            res, px, end = "win", tp, k
            break
    if res is None:
        for kk in range(k + 1, min(k + 1 + MAX_HOLD, len(c))):
            for h in hours.get(c[kk]["time"], []):
                if (sgn == 1 and h["low"] <= sl) or (sgn == -1 and h["high"] >= sl):
                    res, px, end = "loss", sl, kk
                    break
                if (sgn == 1 and h["high"] >= tp) or (sgn == -1 and h["low"] <= tp):
                    res, px, end = "win", tp, kk
                    break
            if res:
                break
        if res is None:
            if k + MAX_HOLD > len(c) - 1:
                return None                     # still open at the end of the data
            end = k + MAX_HOLD
            res, px = "time", c[end]["close"]
    net = sgn * (px - entry) / pip - spread
    return {"k": k, "end": end, "fill_h": fh, "_mirror": None, "entry": entry, "time": c[s["i"]]["time"], "res": res,
            "r": net / (risk / pip), "win": net > 0}


def sequence(ts):
    """One trade at a time, taken in the order trades FILL (realistic: whichever pending order fills first)."""
    out, busy = [], -1
    for t in sorted([t for t in ts if t is not None], key=lambda t: (t["k"], t["fill_h"], t["time"])):
        if t is None or t["k"] <= busy:
            continue
        out.append(t)
        busy = t["end"]
    return out


def summ(ts):
    if not ts:
        return {"trades": 0, "win_%": None, "total_R": 0.0, "avg_R": None}
    w = sum(t["win"] for t in ts)
    tot = sum(t["r"] for t in ts)
    return {"trades": len(ts), "win_%": round(100 * w / len(ts), 1), "total_R": round(tot, 1), "avg_R": round(tot / len(ts), 3)}


# ------------------------------------------------------------------------------ evaluation
def prepare(h1s, now):
    ctx_all = {}
    for p, h1 in h1s.items():
        c = S.build_candles(h1, 4, now)
        hours = {}
        for h in h1:
            b = h["time"].replace(hour=h["time"].hour - h["time"].hour % 4, minute=0, second=0, microsecond=0)
            hours.setdefault(b, []).append(h)
        ctx_all[p] = {"c": c, "hours": hours, "atr": OB._atr(c), "daily_trend": daily_trend_fn(h1, now)}
    return ctx_all


def evaluate(ctx_all, finder, pairs, fair=True, tp_r=2.0, wait=WAIT, spread_mult=1.0, seed=1):
    dev, hold, per_pair, rand = [], [], {}, [0.0] * N_RANDOM
    rng_m = random.Random(seed)
    for p in pairs:
        X = ctx_all[p]
        setups = finder(X["c"], X["atr"], X)
        real, both = make_trades(X["c"], X["hours"], setups, p, SPREADS[p] * spread_mult, tp_r, wait, fair)
        # dev / holdout split by setup time; sequencing done separately inside each period
        for t, b in zip(real, both):
            if t is not None:
                t["_mirror"] = b
        rd = [t for t in real if t and t["time"] < HOLDOUT]
        rh = [t for t in real if t and t["time"] >= HOLDOUT]
        sd = sequence(rd)
        dev += sd
        hold += sequence(rh)
        per_pair[p] = summ(sd)
        # random test: the SAME trades (same times, same count), direction flipped by coin toss
        pairs_rm = []
        for t in sd:
            b = t["_mirror"] or {}
            other = [x for d, x in b.items() if x is not None and x is not t]
            pairs_rm.append((t["r"], other[0]["r"] if other else None))
        rng = random.Random(rng_m.random())
        flip = [(x, o) for x, o in pairs_rm if o is not None]
        for r in range(N_RANDOM):
            rand[r] += sum(o if rng.random() < 0.5 else x for x, o in flip)

    dev.sort(key=lambda t: t["time"])
    half = len(dev) // 2
    real_tot = sum(t["r"] for t in dev if (t["_mirror"] or {}) and any(x is not None and x is not t for x in t["_mirror"].values()))
    rand.sort()
    beat = sum(1 for x in rand if x < real_tot) / N_RANDOM
    first, second = summ(dev[:half]), summ(dev[half:])
    pos_pairs = sum(1 for v in per_pair.values() if v["total_R"] > 0)
    return {"dev": summ(dev), "first_half": first, "second_half": second,
            "dev_period": f"{dev[0]['time'].date()} -> {dev[-1]['time'].date()}" if dev else "",
            "beats_random_%": round(100 * beat, 1), "random_median_R": round(rand[N_RANDOM // 2], 1),
            "pairs_positive": f"{pos_pairs}/{len(pairs)}", "per_pair": per_pair,
            "holdout": summ(hold), "_dev_trades": dev,
            "pass": first["total_R"] > 0 and second["total_R"] > 0 and beat >= 0.995 and pos_pairs >= 6}


def monte_carlo(trades, runs=1000, seed=3):
    rs = [t["r"] for t in trades]
    rng = random.Random(seed)
    dds, streaks = [], []
    for _ in range(runs):
        rng.shuffle(rs)
        eq = peak = dd = 0.0
        cur = best = 0
        for x in rs:
            eq += x
            peak = max(peak, eq)
            dd = min(dd, eq - peak)
            cur = cur + 1 if x <= 0 else 0
            best = max(best, cur)
        dds.append(dd)
        streaks.append(best)
    dds.sort()
    streaks.sort()
    return {"worst_drop_R_typical": round(dds[runs // 2], 1), "worst_drop_R_bad_case_5pct": round(dds[int(runs * 0.05)], 1),
            "longest_losing_streak_typical": streaks[runs // 2], "longest_losing_streak_bad_case_5pct": streaks[int(runs * 0.95)]}


IDEAS = {"1_fair_value_gap": ideas_fvg, "2_liquidity_sweep": ideas_sweep, "3_bos_retest": ideas_bos,
         "4_supply_demand": ideas_supply_demand, "5_ob_plus_daily_trend": ideas_ob_daily_trend}


def run_all(h1s, now):
    ctx = prepare(h1s, now)
    out = {"ideas": {}, "ideas_cautious": {}, "ob_health": {}}
    for name, fn in IDEAS.items():
        r = evaluate(ctx, fn, PAIRS, fair=True)
        rc = evaluate(ctx, fn, PAIRS, fair=False)
        r.pop("_dev_trades")
        rc.pop("_dev_trades")
        out["ideas"][name] = r
        out["ideas_cautious"][name] = {k: rc[k] for k in ("dev", "first_half", "second_half", "pairs_positive", "holdout")}
        print(f"{name}: dev {r['dev']} | halves {r['first_half']['total_R']} / {r['second_half']['total_R']} | "
              f"beats {r['beats_random_%']}% | pairs+ {r['pairs_positive']} | holdout {r['holdout']} | PASS {r['pass']}")
    # order-block health checks on the 3 demo pairs, all data (dev + holdout)
    demo = ["EUR/USD", "GBP/USD", "USD/JPY"]
    global HOLDOUT
    keep = HOLDOUT
    HOLDOUT = datetime(2100, 1, 1, tzinfo=timezone.utc)
    variants = {"as_tested": {}, "TP_1.5R": {"tp_r": 1.5}, "TP_2.5R": {"tp_r": 2.5}, "wait_10": {"wait": 10},
                "wait_30": {"wait": 30}, "buffer_0": {"buffer": 0.0}, "buffer_0.5": {"buffer": 0.5},
                "spread_x1.5": {"spread_mult": 1.5}, "spread_x2": {"spread_mult": 2.0}}
    for vname, kw in variants.items():
        b = kw.pop("buffer", 0.25)
        fn = (lambda c, a, x, b=b: ideas_order_block(c, a, x, buffer=b))
        r = evaluate(ctx, fn, demo, fair=True, **kw)
        rc = evaluate(ctx, fn, demo, fair=False, **kw)
        out["ob_health"][vname] = {"fair": r["dev"], "cautious": rc["dev"], "beats_random_%": r["beats_random_%"]}
        if vname == "as_tested":
            out["ob_health"]["monte_carlo_cautious"] = monte_carlo(rc["_dev_trades"])
        print(f"OB {vname}: fair {r['dev']} | cautious {rc['dev']}")
    HOLDOUT = keep
    return out


if __name__ == "__main__":
    import save_history as SH
    now = datetime.now(timezone.utc)
    h1s = {p: SH.load(p) for p in PAIRS}
    res = run_all(h1s, now)
    print("RESULTS_JSON " + json.dumps(res, default=str))
