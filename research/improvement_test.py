#!/usr/bin/env python3
"""Improvement ideas batch for Forex signals 2 (order block) and 3 (fair value gap), plus two new indicators.
Rules fixed in advance: research/PREREGISTRATION_improvements.md. Uses no API credits.
    python research/improvement_test.py          real prices
    python research/improvement_test.py --fake   fake random-walk prices (the test must find nothing there)
"""
import json
import math
import os
import random
import statistics
import sys
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "research"))
import signals as S
import save_history as SH
import smc_batch_test as B
import orderblock as OB
import fvg as F

RUNS = 1000
BAR = 0.99


# ------------------------------------------------------------------ trade simulation with exit management
def sim(c, hours, s, pip, spread, fair, mgmt=None, tp_r=2.0, wait=None, hold=None):
    """Same as smc_batch_test.one() (real direction, TP 2R) plus optional management: None | "be" | "half"."""
    i, sgn = s["i"], (1 if s["dir"] == "BUY" else -1)
    if s["kind"] == "market":
        if i + 1 >= len(c) or not hours.get(c[i + 1]["time"]):
            return None
        k, fh, entry = i + 1, 0, hours[c[i + 1]["time"]][0]["open"]
    else:
        entry, k, fh = s["entry"], None, None
        for kk in range(i + 1, min(i + 1 + (wait or B.WAIT), len(c))):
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
    sl0 = s["sl"]
    risk = sgn * (entry - sl0)
    if risk <= 0:
        return None
    rp = risk / pip
    tp, one_r = entry + sgn * tp_r * risk, entry + sgn * risk
    hold = hold or B.MAX_HOLD
    path = [(k, n, h) for n, h in enumerate(hours.get(c[k]["time"], [])) if n >= fh]
    for kk in range(k + 1, min(k + 1 + hold, len(c))):
        path += [(kk, n, h) for n, h in enumerate(hours.get(c[kk]["time"], []))]
    sl, banked, managed, res = sl0, None, False, None         # banked = pips locked by the half close
    for kk, n, h in path:
        first = kk == k and n == fh
        if first and fair:
            continue
        if (sgn == 1 and h["low"] <= sl) or (sgn == -1 and h["high"] >= sl):
            px = sl
            if managed and ((sgn == 1 and h["open"] < sl) or (sgn == -1 and h["open"] > sl)):
                px = h["open"]                      # moved stop is already behind price at this hour's open
            res, end = ("loss" if not managed else "be"), kk
            break
        if not first and ((sgn == 1 and h["high"] >= tp) or (sgn == -1 and h["low"] <= tp)):
            res, px, end = "win", tp, kk
            break
        if mgmt and not managed and not first and ((sgn == 1 and h["high"] >= one_r) or (sgn == -1 and h["low"] <= one_r)):
            managed, sl = True, entry                                   # active from the next hour
            if mgmt == "half":
                banked = rp - spread
    if res is None:
        if k + hold > len(c) - 1:
            return None
        end = k + hold
        res, px = "time", c[end]["close"]
    rest = sgn * (px - entry) / pip - spread
    net = rest if banked is None else 0.5 * banked + 0.5 * rest
    return {"k": k, "end": end, "fill_h": fh, "time": c[i]["time"], "res": res, "r": net / rp, "win": net > 0,
            "i": i}


def trades_for(ctx, finder, pairs, spreads, fair, mgmt=None, keep=None, drop=None):
    """keep(pair, setup) -> bool filter; drop = set of (pair, i) removed at random. Returns sequenced trades."""
    out = []
    for p in pairs:
        X = ctx[p]
        ts = []
        for s in _setups(finder, X, p):
            if keep and not keep(p, s, X):
                continue
            if drop and (p, s["i"]) in drop:
                continue
            key = (finder.__name__, p, s["i"], s["dir"], fair, mgmt, spreads[p])
            if key not in _SIM:
                t = sim(X["c"], X["hours"], s, S.pip_size(p), spreads[p], fair, mgmt)
                if t:
                    t["pair"] = p
                _SIM[key] = t
            if _SIM[key]:
                ts.append(_SIM[key])
        out += B.sequence(ts)
    return out


_C = {}
_SIM = {}


def _setups(finder, X, p):
    key = (finder.__name__, p, id(X))
    if key not in _C:
        _C[key] = finder(X["c"], X["atr"], X)
    return _C[key]


def total(ts):
    return sum(t["r"] for t in ts)


def halves(ts, mid):
    return total([t for t in ts if t["time"] < mid]), total([t for t in ts if t["time"] >= mid])


# ------------------------------------------------------------------ filters
def f_fvg_in_ob(p, s, X):
    obs = X.setdefault("_obs", B.ideas_order_block(X["c"], X["atr"], X))
    for o in obs:
        if o["dir"] != s["dir"] or not (s["i"] - 20 <= o["i"] <= s["i"]):
            continue
        a = X["atr"][o["i"]]
        lo, hi = (o["sl"] + 0.25 * a, o["entry"]) if o["dir"] == "BUY" else (o["entry"], o["sl"] - 0.25 * a)
        if lo <= s["entry"] <= hi:
            return True
    return False


def f_ob_with_gap(p, s, X):
    fv = X.setdefault("_fvgs", B.ideas_fvg(X["c"], X["atr"], X))
    return any(g["dir"] == s["dir"] and abs(g["i"] - s["i"]) <= 2 for g in fv)


def f_volatility(p, s, X):
    a, i = X["atr"], s["i"]
    past = [x for x in a[max(0, i - 100):i] if x]
    if len(past) < 50:
        return False
    return 0.7 <= a[i] / statistics.median(past) <= 1.5


def f_session(p, s, X):
    return (X["c"][s["i"]]["time"] + timedelta(hours=4)).hour in (0, 4, 8)


def f_daily_trend(p, s, X):
    t = X["daily_trend"]((X["c"][s["i"]]["time"] + timedelta(hours=4)).date())
    return (t == 1 and s["dir"] == "BUY") or (t == -1 and s["dir"] == "SELL")


FILTERS = {"1a FVG inside an order block": ("fvg", f_fvg_in_ob),
           "1b order block with a gap": ("ob", f_ob_with_gap),
           "3 volatility (ATR 0.7-1.5x normal) - OB": ("ob", f_volatility),
           "3 volatility (ATR 0.7-1.5x normal) - FVG": ("fvg", f_volatility),
           "4 session 8am/12pm/4pm MYT - OB": ("ob", f_session),
           "4 session 8am/12pm/4pm MYT - FVG": ("fvg", f_session),
           "5 daily trend - FVG": ("fvg", f_daily_trend),
           "5 daily trend - OB (reference)": ("ob", f_daily_trend)}


def ob_finder(c, atr, X):
    return B.ideas_order_block(c, atr, X)


SYSTEMS = {"ob": (ob_finder, OB.PAIRS, OB.SPREADS), "fvg": (B.ideas_fvg, F.PAIRS, F.SPREADS)}


def test_filter(ctx, sysname, keep, mid):
    finder, pairs, sp = SYSTEMS[sysname]
    spreads = dict(B.SPREADS, **sp)
    out = {}
    ok = True
    for count, fair in (("cautious", False), ("fair", True)):
        base = trades_for(ctx, finder, pairs, spreads, fair)
        filt = trades_for(ctx, finder, pairs, spreads, fair, keep=keep)
        pool = [(p, s["i"]) for p in pairs for s in _setups(finder, ctx[p], p)]
        removed = [(p, s["i"]) for p in pairs for s in _setups(finder, ctx[p], p) if not keep(p, s, ctx[p])]
        rng = random.Random(5)
        rnd, rh1, rh2 = [], [], []
        for _ in range(RUNS):
            ts = trades_for(ctx, finder, pairs, spreads, fair, drop=set(rng.sample(pool, len(removed))))
            rnd.append(total(ts))
            a, b = halves(ts, mid)
            rh1.append(a)
            rh2.append(b)
        f1, f2 = halves(filt, mid)
        beat = sum(total(filt) > x for x in rnd) / RUNS
        h_ok = f1 > statistics.median(rh1) and f2 > statistics.median(rh2)
        ok = ok and beat >= BAR and h_ok
        out[count] = {"without": B.summ(base), "with": B.summ(filt), "setups_removed": f"{len(removed)}/{len(pool)}",
                      "random_removal_median_R": round(statistics.median(rnd), 1),
                      "beats_random_removal_%": round(100 * beat, 1),
                      "halves_R": [round(f1, 1), round(f2, 1)],
                      "random_halves_median_R": [round(statistics.median(rh1), 1), round(statistics.median(rh2), 1)]}
    out["pass_on_this_data"] = ok
    return out


def test_mgmt(ctx, sysname, mgmt, mid):
    finder, pairs, sp = SYSTEMS[sysname]
    spreads = dict(B.SPREADS, **sp)
    out, ok = {}, True
    for count, fair in (("cautious", False), ("fair", True)):
        base = trades_for(ctx, finder, pairs, spreads, fair)
        new = trades_for(ctx, finder, pairs, spreads, fair, mgmt=mgmt)
        # paired comparison per setup (same entry); sequencing of the new rule may add/drop a few trades
        bmap = {(t["pair"], t["i"]): t["r"] for t in base}
        diffs = [t["r"] - bmap[(t["pair"], t["i"])] for t in new if (t["pair"], t["i"]) in bmap]
        rng = random.Random(9)
        boots = [sum(rng.choice(diffs) for _ in diffs) for _ in range(RUNS)] if diffs else [0]
        pos = sum(x > 0 for x in boots) / len(boots)
        b1, b2 = halves(base, mid)
        n1, n2 = halves(new, mid)
        better = total(new) > total(base)
        ok = ok and better and pos >= BAR and n1 > b1 and n2 > b2
        out[count] = {"without": B.summ(base), "with": B.summ(new),
                      "bootstrap_improvement_positive_%": round(100 * pos, 1),
                      "halves_R_without": [round(b1, 1), round(b2, 1)], "halves_R_with": [round(n1, 1), round(n2, 1)]}
    out["pass_on_this_data"] = ok
    return out


# ------------------------------------------------------------------ new indicators
def _rsi(closes, n=14):
    out = [None] * len(closes)
    if len(closes) <= n:
        return out
    g = sum(max(closes[i] - closes[i - 1], 0) for i in range(1, n + 1)) / n
    l = sum(max(closes[i - 1] - closes[i], 0) for i in range(1, n + 1)) / n
    for i in range(n, len(closes)):
        if i > n:
            d = closes[i] - closes[i - 1]
            g = (g * (n - 1) + max(d, 0)) / n
            l = (l * (n - 1) + max(-d, 0)) / n
        out[i] = 100.0 if l == 0 else 100 - 100 / (1 + g / l)
    return out


def _adx(c, n=14):
    out = [None] * len(c)
    if len(c) < 2 * n + 2:
        return out
    tr, pdm, mdm = [], [], []
    for i in range(1, len(c)):
        up, dn = c[i]["high"] - c[i - 1]["high"], c[i - 1]["low"] - c[i]["low"]
        pdm.append(up if up > dn and up > 0 else 0)
        mdm.append(dn if dn > up and dn > 0 else 0)
        tr.append(max(c[i]["high"], c[i - 1]["close"]) - min(c[i]["low"], c[i - 1]["close"]))
    atr, p, m = sum(tr[:n]), sum(pdm[:n]), sum(mdm[:n])
    dx = []
    for j in range(n, len(tr)):
        atr, p, m = atr - atr / n + tr[j], p - p / n + pdm[j], m - m / n + mdm[j]
        pdi, mdi = 100 * p / atr if atr else 0, 100 * m / atr if atr else 0
        dx.append(100 * abs(pdi - mdi) / (pdi + mdi) if pdi + mdi else 0)
        if len(dx) == n:
            adx = sum(dx) / n
            out[j + 1] = adx
        elif len(dx) > n:
            adx = (adx * (n - 1) + dx[-1]) / n
            out[j + 1] = adx
    return out


def ideas_rsi_divergence(c, atr, X):
    r = X.setdefault("_rsi", _rsi([x["close"] for x in c]))
    lows, highs = [], []
    out = []
    for j in range(3, len(c) - 3):
        if c[j]["low"] == min(x["low"] for x in c[j - 3:j + 4]):
            lows.append(j)
        if c[j]["high"] == max(x["high"] for x in c[j - 3:j + 4]):
            highs.append(j)
    for seq, d in ((lows, "BUY"), (highs, "SELL")):
        for a, b in zip(seq, seq[1:]):
            if not (5 <= b - a <= 30) or r[a] is None or r[b] is None or atr[b + 3] is None:
                continue
            i = b + 3                                             # swing confirmed 3 candles later
            if d == "BUY" and c[b]["low"] < c[a]["low"] and r[b] > r[a] and r[b] < 40:
                out.append({"i": i, "dir": "BUY", "kind": "market", "entry": None, "sl": c[b]["low"] - 0.25 * atr[i]})
            if d == "SELL" and c[b]["high"] > c[a]["high"] and r[b] < r[a] and r[b] > 60:
                out.append({"i": i, "dir": "SELL", "kind": "market", "entry": None, "sl": c[b]["high"] + 0.25 * atr[i]})
    out.sort(key=lambda s: s["i"])
    return out


def ideas_bollinger(c, atr, X):
    adx = X.setdefault("_adx", _adx(c))
    cl = [x["close"] for x in c]
    out = []
    for i in range(21, len(c)):
        if atr[i] is None or adx[i] is None or adx[i] >= 20:
            continue
        bands = []
        for k in (i - 1, i):
            w = cl[k - 19:k + 1]
            m, sd = sum(w) / 20, statistics.pstdev(w)
            bands.append((m - 2 * sd, m + 2 * sd))
        (lo1, hi1), (lo2, hi2) = bands
        if cl[i - 1] < lo1 and lo2 < cl[i] < hi2:
            out.append({"i": i, "dir": "BUY", "kind": "market", "entry": None,
                        "sl": min(c[i - 1]["low"], c[i]["low"]) - 0.25 * atr[i]})
        elif cl[i - 1] > hi1 and lo2 < cl[i] < hi2:
            out.append({"i": i, "dir": "SELL", "kind": "market", "entry": None,
                        "sl": max(c[i - 1]["high"], c[i]["high"]) + 0.25 * atr[i]})
    return out


# ------------------------------------------------------------------ fake prices
def fake_h1(h1, seed, steps=240):
    """Same timestamps and hour-by-hour volatility as the real data, random direction (240 sub-steps per hour;
    12 was too coarse: price 'jumped' over levels, which flatters stop-entry breakouts)."""
    rng = random.Random(seed)
    px = h1[0]["open"]
    out = []
    for h in h1:
        rng_h = max(h["high"] - h["low"], 1e-9)
        step = rng_h / (2.2 * math.sqrt(steps))           # typical range of an n-step walk ~ 2.2*sqrt(n)*step
        o, hi, lo, x = px, px, px, px
        for _ in range(steps):
            x += rng.gauss(0, step)
            hi, lo = max(hi, x), min(lo, x)
        out.append({"time": h["time"], "open": o, "high": hi, "low": lo, "close": x})
        px = x
    return out


# ------------------------------------------------------------------ main
def main():
    fake = "--fake" in sys.argv
    now = datetime.now(timezone.utc)
    h1s = {p: SH.load(p) for p in B.PAIRS}
    if fake:
        h1s = {p: fake_h1(h, 100 + n) for n, (p, h) in enumerate(h1s.items())}
    ctx = B.prepare(h1s, now)
    # self-check: no management = the research engine exactly
    for p in ("GBP/USD", "USD/JPY"):
        X = ctx[p]
        for s in (B.ideas_fvg(X["c"], X["atr"], X)[:300] + ob_finder(X["c"], X["atr"], X)[:150]):
            for fair in (True, False):
                a = sim(X["c"], X["hours"], s, S.pip_size(p), 0.8, fair)
                b = B.one(X["c"], X["hours"], s, s["dir"], S.pip_size(p), 0.8, 2.0, B.WAIT, fair)
                if bool(a) != bool(b) or (a and abs(a["r"] - b["r"]) > 1e-9):
                    raise SystemExit(f"self-check failed {p} {s['i']}")
    print("self-check ok")
    times = sorted(c["time"] for p in B.PAIRS for c in ctx[p]["c"])
    mid = times[len(times) // 2]
    res = {"generated": S.iso(now), "fake_prices": fake, "filters": {}, "management": {}, "new_indicators": {}}
    for name, (sysname, keep) in FILTERS.items():
        r = test_filter(ctx, sysname, keep, mid)
        res["filters"][name] = r
        print(name, "|", {k: (v["with"]["total_R"], v["without"]["total_R"], v["beats_random_removal_%"])
                          for k, v in r.items() if isinstance(v, dict)}, "PASS" if r["pass_on_this_data"] else "")
    for sysname in ("ob", "fvg"):
        for mg, label in (("be", "2a breakeven at +1R"), ("half", "2b half profit at +1R")):
            r = test_mgmt(ctx, sysname, mg, mid)
            res["management"][f"{label} - {sysname.upper()}"] = r
            print(label, sysname, "|", {k: (v["without"]["total_R"], v["without"]["win_%"], v["with"]["total_R"],
                                            v["with"]["win_%"], v["bootstrap_improvement_positive_%"])
                                        for k, v in r.items() if isinstance(v, dict)}, "PASS" if r["pass_on_this_data"] else "")
    for name, fn in (("6a RSI divergence", ideas_rsi_divergence), ("6b Bollinger bounce", ideas_bollinger)):
        row = {}
        for count, fair in (("fair", True), ("cautious", False)):
            r = B.evaluate(ctx, fn, B.PAIRS, fair=fair)
            r.pop("_dev_trades")
            row[count] = r
        res["new_indicators"][name] = row
        f = row["fair"]
        print(name, "| dev", f["dev"], "halves", f["first_half"]["total_R"], f["second_half"]["total_R"],
              "beats", f["beats_random_%"], "pairs+", f["pairs_positive"], "holdout", f["holdout"], "PASS" if f["pass"] else "")
    os.makedirs(os.path.join(ROOT, "research", "results"), exist_ok=True)
    path = os.path.join(ROOT, "research", "results",
                        f"improvements_{now.strftime('%Y-%m-%d')}{'_FAKE' if fake else ''}.json")
    json.dump(res, open(path, "w"), indent=1, default=str)
    print("saved", path)


if __name__ == "__main__":
    main()
