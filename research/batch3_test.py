#!/usr/bin/env python3
"""Batch 3 (8 ideas). Rules: research/PREREGISTRATION_batch3.md. No API credits.
    python research/batch3_test.py [--fake]"""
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
import improvement_test as I
import backtest as BT

B.SPREADS.setdefault("XAU/USD", 1.8)
RUNS = 1000
NEXT_OPEN = "--level-fill" not in sys.argv      # see PREREGISTRATION_batch3.md "Change made during testing"


def coin_flip_eval(trade_pairs, mid, holdout):
    """trade_pairs: list of (time, pair, real_r, opposite_r). Returns summary + beats%."""
    dev = [t for t in trade_pairs if t[0] < holdout]
    hold = [t for t in trade_pairs if t[0] >= holdout]
    real = sum(t[2] for t in dev)
    rng = random.Random(3)
    rnd = [sum(t[3] if rng.random() < 0.5 else t[2] for t in dev) for _ in range(RUNS)]
    devs = sorted(dev)
    h = len(devs) // 2
    pairs = {}
    for t in dev:
        pairs[t[1]] = pairs.get(t[1], 0) + t[2]
    wins = sum(t[2] > 0 for t in dev)
    return {"trades": len(dev), "win_%": round(100 * wins / max(len(dev), 1), 1), "total": round(real, 2),
            "first_half": round(sum(t[2] for t in devs[:h]), 2), "second_half": round(sum(t[2] for t in devs[h:]), 2),
            "beats_coin_flip_%": round(100 * sum(real > x for x in rnd) / RUNS, 1),
            "per_pair": {k: round(v, 2) for k, v in pairs.items()},
            "hidden_period": {"trades": len(hold), "total": round(sum(t[2] for t in hold), 2)}}


# ------------------------------------------------------------------ 1 + 2: OB / FVG on gold and other charts
def prepare_tf(h1s, tf, now):
    ctx = {}
    for p, h1 in h1s.items():
        c = h1 if tf == 1 else S.build_candles(h1, tf, now)
        hours = {}
        for h in h1:
            if tf == 24:
                b = h["time"].replace(hour=0, minute=0, second=0, microsecond=0)
            else:
                b = h["time"].replace(hour=h["time"].hour - h["time"].hour % tf, minute=0, second=0, microsecond=0)
            hours.setdefault(b, []).append(h)
        ctx[p] = {"c": c, "hours": hours, "atr": OB._atr(c), "daily_trend": B.daily_trend_fn(h1, now)}
    return ctx


def standalone(ctx, finder, pairs, need_pairs):
    out = {}
    for count, fair in (("fair", True), ("cautious", False)):
        r = B.evaluate(ctx, finder, pairs, fair=fair)
        r.pop("_dev_trades")
        r["pass"] = (r["first_half"]["total_R"] > 0 and r["second_half"]["total_R"] > 0 and r["beats_random_%"] >= 99.5
                     and int(r["pairs_positive"].split("/")[0]) >= need_pairs)
        out[count] = r
    out["PASS"] = out["fair"]["pass"] and out["cautious"]["dev"]["total_R"] > 0
    return out


# ------------------------------------------------------------------ 3: TP size
def tp_test(ctx, sysname, tp_r, mid):
    finder, pairs, sp = I.SYSTEMS[sysname]
    spreads = dict(B.SPREADS, **sp)
    out, ok = {}, True
    for count, fair in (("cautious", False), ("fair", True)):
        base = _seq(ctx, finder, pairs, spreads, fair, 2.0)
        new = _seq(ctx, finder, pairs, spreads, fair, tp_r)
        bmap = {(t["pair"], t["i"]): t["r"] for t in base}
        diffs = [t["r"] - bmap[(t["pair"], t["i"])] for t in new if (t["pair"], t["i"]) in bmap] or [0]
        rng = random.Random(9)
        pos = sum(sum(rng.choice(diffs) for _ in diffs) > 0 for _ in range(RUNS)) / RUNS
        b1, b2 = I.halves(base, mid)
        n1, n2 = I.halves(new, mid)
        ok = ok and I.total(new) > I.total(base) and n1 > b1 and n2 > b2 and pos >= 0.99
        out[count] = {"TP_2R": B.summ(base), f"TP_{tp_r}R": B.summ(new), "bootstrap_positive_%": round(100 * pos, 1),
                      "halves_2R": [round(b1, 1), round(b2, 1)], f"halves_{tp_r}R": [round(n1, 1), round(n2, 1)]}
    out["PASS"] = ok
    return out


def _seq(ctx, finder, pairs, spreads, fair, tp_r, wait=None):
    allt = []
    for p in pairs:
        X = ctx[p]
        ts = []
        for s in I._setups(finder, X, p):
            t = I.sim(X["c"], X["hours"], s, S.pip_size(p), spreads[p], fair, None, tp_r, wait)
            if t:
                t["pair"] = p
                ts.append(t)
        allt += B.sequence(ts)
    return allt


# ------------------------------------------------------------------ 4: shorter expiry (as a filter on fills)
def expiry_keep(ctx, finder, spreads, fair):
    def keep(p, s, X):
        t = I.sim(X["c"], X["hours"], s, S.pip_size(p), spreads[p], fair)
        return t is not None and t["k"] - s["i"] <= 6
    return keep


# ------------------------------------------------------------------ 5: AUD/NZD
def aud_nzd(h1s, now, mid, holdout):
    a = {c["time"]: c for c in S.build_candles(h1s["AUD/USD"], 4, now)}
    n = {c["time"]: c for c in S.build_candles(h1s["NZD/USD"], 4, now)}
    ts = sorted(set(a) & set(n))
    x = [math.log(a[t]["close"]) - math.log(n[t]["close"]) for t in ts]
    trades, i = [], 120
    while i < len(ts) - 1:
        w = x[i - 120:i]
        m, sd = statistics.mean(w), statistics.pstdev(w)
        if sd == 0:
            i += 1
            continue
        z = (x[i] - m) / sd
        if abs(z) < 2:
            i += 1
            continue
        d = -1 if z > 0 else 1                              # z>0: AUD expensive -> sell AUD, buy NZD
        e = i + 1                                           # enter at next candle open
        x_in = math.log(a[ts[e]]["open"]) - math.log(n[ts[e]]["open"])
        j, exit_x = e, None
        while j < len(ts) and j <= e + 30:
            w2 = x[j - 120:j]
            zj = (x[j] - statistics.mean(w2)) / (statistics.pstdev(w2) or 1)
            if (z > 0 and zj <= 0) or (z < 0 and zj >= 0) or abs(zj) >= 3.5 or j == e + 30:
                exit_x = x[j]
                break
            j += 1
        if exit_x is None:
            break
        cost = 0.6e-4 / a[ts[e]]["close"] + 1.0e-4 / n[ts[e]]["close"]
        gross = d * (exit_x - x_in)
        trades.append((ts[i], "AUD/NZD", 100 * (gross - cost), 100 * (-gross - cost)))
        i = j + 1
    return coin_flip_eval(trades, mid, holdout)


# ------------------------------------------------------------------ 6: Tokyo breakout
def tokyo(h1s, mid, holdout, fair):
    out = []
    for p in ("USD/JPY", "EUR/JPY", "GBP/JPY"):
        pip, spread = S.pip_size(p), B.SPREADS[p]
        days = {}
        for h in h1s[p]:
            days.setdefault(h["time"].date(), []).append(h)
        for day, hs in days.items():
            if hs[0]["time"].weekday() > 4:
                continue
            rng_h = [h for h in hs if h["time"].hour < 3]
            if len(rng_h) < 3:
                continue
            hi, lo = max(h["high"] for h in rng_h), min(h["low"] for h in rng_h)
            if hi <= lo:
                continue
            after = [h for h in hs if 3 <= h["time"].hour < 20]
            fill = None
            for n, h in enumerate(after):
                if h["time"].hour >= 12:
                    break
                up, dn = h["high"] >= hi, h["low"] <= lo
                if up and dn:
                    break
                if up or dn:
                    fill = (n, 1 if up else -1)
                    break
            if not fill:
                continue
            n0, d = fill
            if NEXT_OPEN:                                    # corrected: market order at the next hour's open
                if n0 + 1 >= len(after):
                    continue
                n0 += 1
            h0 = after[n0]
            res = []
            for dd in (d, -d):                               # real and opposite direction, same entry
                entry = h0["open"] if NEXT_OPEN else (max(hi, h0["open"]) if d == 1 else min(lo, h0["open"]))
                risk = abs(entry - (lo if d == 1 else hi))
                if risk <= 0:
                    break
                sl = entry - dd * risk
                tp = entry + dd * 2 * risk
                px = None
                for m, h in enumerate(after[n0:]):
                    first = m == 0 and not NEXT_OPEN
                    if first and fair:
                        continue
                    if (dd == 1 and h["low"] <= sl) or (dd == -1 and h["high"] >= sl):
                        px = sl
                        break
                    if not first and ((dd == 1 and h["high"] >= tp) or (dd == -1 and h["low"] <= tp)):
                        px = tp
                        break
                if px is None:
                    px = after[-1]["close"]
                res.append((dd * (px - entry) / pip - spread) / (risk / pip))
            if len(res) == 2:
                out.append((hs[0]["time"], p, res[0], res[1]))
    return coin_flip_eval(out, mid, holdout)


# ------------------------------------------------------------------ 7: weekday filters
def skip_day(wd):
    def keep(p, s, X):
        return (X["c"][s["i"]]["time"] + timedelta(hours=4)).weekday() != wd
    return keep


# ------------------------------------------------------------------ 8: all three together
def portfolio(h1s, ctx, now):
    rows = []
    for p in ("GBP/USD", "XAU/USD"):
        closed = S.build_candles(S.clean_candles(p, h1s[p]), 4, now)
        ind = S.indicators(closed, 4)
        for t in BT.simulate(p, ind, "focused", True):
            if t["status"] in ("win", "loss", "expired"):
                rows.append((S.from_iso(t["closed"]), "1 main Focused", p, t["r"], None))
    for sysname, label in (("ob", "2 OB"), ("fvg", "3 FVG")):
        finder, pairs, sp = I.SYSTEMS[sysname]
        spreads = dict(B.SPREADS, **sp)
        for t in _seq(ctx, finder, pairs, spreads, False, 2.0):
            X = ctx[t["pair"]]
            s = I._setups(finder, X, t["pair"])
            sl_pips = None
            for x in s:
                if x["i"] == t["i"]:
                    sl_pips = abs(x["entry"] - x["sl"]) / S.pip_size(t["pair"])
                    break
            rows.append((X["c"][t["end"]]["time"] + timedelta(hours=4), label, t["pair"], t["r"], sl_pips))
    rows.sort()
    start = max(min(r[0] for r in rows if r[1] == lab) for lab in ("1 main Focused", "2 OB", "3 FVG"))
    rows = [r for r in rows if r[0] >= start]

    def stats(rs):
        eq = peak = dd = 0.0
        cur = best = 0
        for x in rs:
            eq += x
            peak = max(peak, eq)
            dd = min(dd, eq - peak)
            cur = cur + 1 if x <= 0 else 0
            best = max(best, cur)
        return round(eq, 1), round(dd, 1), best
    rs = [r[3] for r in rows]
    tot, dd, streak = stats(rs)
    rng = random.Random(4)
    sh = []
    for _ in range(RUNS):
        x = rs[:]
        rng.shuffle(x)
        sh.append(stats(x))
    dds = sorted(s[1] for s in sh)
    sts = sorted(s[2] for s in sh)
    weeks = (rows[-1][0] - rows[0][0]).days / 7
    acct = 300.0
    risk = {}
    for pct in (0.5, 1, 2):
        usd = acct * pct / 100
        risk[f"{pct}%"] = {"risk_per_trade_usd": usd, "actual_worst_drop_usd": round(dd * usd, 2),
                           "actual_worst_drop_%": round(100 * dd * usd / acct, 1),
                           "bad_case_drop_usd": round(dds[int(RUNS * 0.05)] * usd, 2),
                           "bad_case_drop_%": round(100 * dds[int(RUNS * 0.05)] * usd / acct, 1),
                           "total_profit_usd": round(tot * usd, 2)}
    last = {p: ctx[p]["c"][-1]["close"] for p in ctx}

    def pip_usd_001(p):                                     # value of 1 pip for 0.01 lot (1,000 units / 1 oz gold)
        if p == "XAU/USD":
            return 0.10
        if p.endswith("/USD"):
            return 0.10
        if p.startswith("USD/"):
            return 1000 * S.pip_size(p) / last[p]
        if p == "EUR/GBP":
            return 1000 * 0.0001 * last["GBP/USD"]
        return None
    stops = {}
    for r in rows:
        if r[4]:
            stops.setdefault((r[1], r[2]), []).append(r[4])
    min_lot = {f"{k[1]} ({k[0]})": {"typical_stop_pips": round(statistics.median(v), 1),
                                    "usd_at_0.01_lot": round(statistics.median(v) * pip_usd_001(k[1]), 2)}
               for k, v in sorted(stops.items())}
    by_sys = {}
    for r in rows:
        b = by_sys.setdefault(r[1], [0, 0.0])
        b[0] += 1
        b[1] += r[3]
    return {"period": f"{rows[0][0].date()} -> {rows[-1][0].date()}", "trades": len(rows),
            "trades_per_week": round(len(rows) / weeks, 1),
            "by_system": {k: {"trades": v[0], "total_R": round(v[1], 1)} for k, v in by_sys.items()},
            "total_R": tot, "worst_drop_R_actual": dd, "longest_losing_streak_actual": streak,
            "worst_drop_R_typical_shuffle": dds[RUNS // 2], "worst_drop_R_bad_case_5%": dds[int(RUNS * 0.05)],
            "losing_streak_bad_case_5%": sts[int(RUNS * 0.95)], "account_300": risk, "min_lot_risk": min_lot}


# ------------------------------------------------------------------ main
def main():
    fake = "--fake" in sys.argv
    now = datetime.now(timezone.utc)
    pairs_all = B.PAIRS + ["XAU/USD"]
    h1s = {p: SH.load(p) for p in pairs_all}
    if fake:
        st = 60 if "--coarse" in sys.argv else 240
        h1s = {p: I.fake_h1(h, 200 + n, st) for n, (p, h) in enumerate(h1s.items())}
    ctx4 = B.prepare(h1s, now)
    times = sorted(c["time"] for p in B.PAIRS for c in ctx4[p]["c"] if c["time"] < B.HOLDOUT)
    mid = times[len(times) // 2]
    R = {"generated": S.iso(now), "fake_prices": fake}

    # 1 gold
    g = {}
    for name, fn in (("OB", I.ob_finder), ("FVG", B.ideas_fvg)):
        g[name] = standalone(ctx4, fn, ["XAU/USD"], 1)
        print("1 gold", name, g[name]["fair"]["dev"], g[name]["fair"]["first_half"]["total_R"],
              g[name]["fair"]["second_half"]["total_R"], "beats", g[name]["fair"]["beats_random_%"],
              "cautious", g[name]["cautious"]["dev"]["total_R"], "hidden", g[name]["fair"]["holdout"], "PASS" if g[name]["PASS"] else "")
    R["1_gold"] = g

    # 2 other charts
    tf = {}
    for t_h, label in ((1, "1-hour"), (24, "daily")):
        ctx = prepare_tf({p: h1s[p] for p in B.PAIRS}, t_h, now)
        for name, fn in (("OB", I.ob_finder), ("FVG", B.ideas_fvg)):
            r = standalone(ctx, fn, B.PAIRS, 6)
            tf[f"{name} {label}"] = r
            print("2", name, label, r["fair"]["dev"], "halves", r["fair"]["first_half"]["total_R"],
                  r["fair"]["second_half"]["total_R"], "beats", r["fair"]["beats_random_%"], "pairs+",
                  r["fair"]["pairs_positive"], "cautious", r["cautious"]["dev"]["total_R"], "PASS" if r["PASS"] else "")
    R["2_other_charts"] = tf

    # 3 TP size
    R["3_tp_size"] = {}
    for sysname in ("ob", "fvg"):
        for tp_r in (1.5, 3.0):
            r = tp_test(ctx4, sysname, tp_r, mid)
            R["3_tp_size"][f"{sysname.upper()} TP {tp_r}R"] = r
            c = r["cautious"]
            print("3", sysname, tp_r, c["TP_2R"]["total_R"], "->", c[f"TP_{tp_r}R"]["total_R"], "win%",
                  c[f"TP_{tp_r}R"]["win_%"], "boot", c["bootstrap_positive_%"], "PASS" if r["PASS"] else "")

    # 4 shorter expiry + 7 weekdays (filters)
    R["4_expiry_1_day"], R["7_weekday"] = {}, {}
    for sysname in ("ob", "fvg"):
        finder, pairs, sp = I.SYSTEMS[sysname]
        spreads = dict(B.SPREADS, **sp)
        r = I.test_filter(ctx4, sysname, expiry_keep(ctx4, finder, spreads, False), mid)
        R["4_expiry_1_day"][sysname.upper()] = r
        print("4 expiry", sysname, {k: (v["without"]["total_R"], v["with"]["total_R"], v["beats_random_removal_%"])
                                    for k, v in r.items() if isinstance(v, dict)}, "PASS" if r["pass_on_this_data"] else "")
        for wd, lab in ((0, "skip Monday"), (4, "skip Friday")):
            r = I.test_filter(ctx4, sysname, skip_day(wd), mid)
            R["7_weekday"][f"{sysname.upper()} {lab}"] = r
            print("7", sysname, lab, {k: (v["without"]["total_R"], v["with"]["total_R"], v["beats_random_removal_%"])
                                      for k, v in r.items() if isinstance(v, dict)}, "PASS" if r["pass_on_this_data"] else "")

    # 5 AUD/NZD
    r = aud_nzd(h1s, now, mid, B.HOLDOUT)
    r["PASS"] = r["first_half"] > 0 and r["second_half"] > 0 and r["beats_coin_flip_%"] >= 99.5
    R["5_aud_nzd"] = r
    print("5 AUD/NZD", r)

    # 6 Tokyo
    t6 = {c: tokyo(h1s, mid, B.HOLDOUT, f) for c, f in (("fair", True), ("cautious", False))}
    f = t6["fair"]
    t6["PASS"] = (f["first_half"] > 0 and f["second_half"] > 0 and f["beats_coin_flip_%"] >= 99.5
                  and sum(v > 0 for v in f["per_pair"].values()) >= 2 and t6["cautious"]["total"] > 0)
    R["6_tokyo_breakout"] = t6
    print("6 Tokyo", t6)

    # 8 portfolio (real prices only)
    if not fake:
        R["8_all_three"] = portfolio(h1s, ctx4, now)
        print("8", json.dumps(R["8_all_three"], indent=0))

    path = os.path.join(ROOT, "research", "results", f"batch3_{now.strftime('%Y-%m-%d')}{'_FAKE' if fake else ''}.json")
    json.dump(R, open(path, "w"), indent=1, default=str)
    print("saved", path)


if __name__ == "__main__":
    main()
