#!/usr/bin/env python3
"""Batch 4. Rules: research/PREREGISTRATION_batch4.md. No API credits.  python research/batch4_test.py [--fake]"""
import json
import math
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
import orderblock as OB
import fvg as F
import improvement_test as I
import batch3_test as B3
import news_calendar as NC

B.SPREADS.setdefault("XAU/USD", 1.8)
MARKETS = ["EUR/USD", "GBP/USD", "USD/JPY", "XAU/USD", "AUD/USD", "NZD/USD", "USD/CAD", "USD/CHF", "EUR/GBP"]
USD_PAIRS = {"EUR/USD": -1, "GBP/USD": -1, "AUD/USD": -1, "NZD/USD": -1, "XAU/USD": -1,
             "USD/JPY": 1, "USD/CAD": 1, "USD/CHF": 1}            # sign of the pair when BUYING USD
SPLIT = datetime(2023, 4, 10, tzinfo=timezone.utc)
START = datetime(2020, 2, 1, tzinfo=timezone.utc)
LON = ZoneInfo("Europe/London")


def cost_pct(p, price):
    return 100 * B.SPREADS[p] * S.pip_size(p) / price


# ------------------------------------------------------------------ 1 month end
def month_end(h1s, rule):
    rows, null = [], {}                                     # rows: (time, pair, ret%); null: per pair list of ordinary-day returns
    for p, sgn in USD_PAIRS.items():
        idx = {h["time"]: h for h in h1s[p] if h["time"] >= START}
        days = sorted({t.astimezone(LON).date() for t in idx if t.astimezone(LON).weekday() < 5})
        last = {}
        for d in days:
            last[(d.year, d.month)] = d
        lastdays = set(last.values())
        for n, d in enumerate(days):
            if rule == "M1":
                a = datetime(d.year, d.month, d.day, 8, tzinfo=LON).astimezone(timezone.utc)
                b = datetime(d.year, d.month, d.day, 16, tzinfo=LON).astimezone(timezone.utc)
                side = sgn
            else:
                if n + 1 >= len(days):
                    continue
                d2 = days[n + 1]
                a = datetime(d.year, d.month, d.day, 16, tzinfo=LON).astimezone(timezone.utc)
                b = datetime(d2.year, d2.month, d2.day, 16, tzinfo=LON).astimezone(timezone.utc)
                side = -sgn
            if a not in idx or b not in idx:
                continue
            e, x = idx[a]["open"], idx[b]["open"]
            r = side * 100 * (x - e) / e - cost_pct(p, e)
            if d in lastdays:
                rows.append((a, p, r))
            else:
                null.setdefault(p, []).append(r)
    n = len(rows)
    real = statistics.mean(r for _, _, r in rows)
    rng = random.Random(2)
    by_p = {}
    for _, p, _ in rows:
        by_p[p] = by_p.get(p, 0) + 1
    beats = 0
    for _ in range(2000):
        s = sum(sum(rng.choice(null[p]) for _ in range(k)) for p, k in by_p.items()) / n
        beats += real > s
    pp = {}
    for _, p, r in rows:
        pp[p] = pp.get(p, 0) + r
    h1 = [r for t, _, r in rows if t < SPLIT]
    h2 = [r for t, _, r in rows if t >= SPLIT]
    res = {"trades": n, "avg_%_per_trade": round(real, 4), "total_%": round(sum(r for *_, r in rows), 2),
           "first_half_total_%": round(sum(h1), 2), "second_half_total_%": round(sum(h2), 2),
           "ordinary_day_avg_%": round(statistics.mean(x for v in null.values() for x in v), 4),
           "beats_ordinary_days_%": round(100 * beats / 2000, 1),
           "per_market_total_%": {k: round(v, 2) for k, v in pp.items()},
           "markets_positive": f"{sum(v > 0 for v in pp.values())}/8"}
    res["PASS"] = (res["beats_ordinary_days_%"] >= 99.5 and sum(h1) > 0 and sum(h2) > 0
                   and sum(v > 0 for v in pp.values()) >= 5)
    return res


# ------------------------------------------------------------------ 2 daily trend following
def daily_closes(h1):
    d = {}
    for h in h1:
        if h["time"] >= START:
            d[h["time"].date()] = h["close"]
    return [d[k] for k in sorted(d)], sorted(d)


def tf_returns(closes, spread_frac):
    """Daily strategy returns (risk-scaled) for EMA20/100 trend following."""
    e20, e100 = _ema(closes, 20), _ema(closes, 100)
    rets, pos = [], 0
    out = []
    for t in range(1, len(closes)):
        rets.append(closes[t] / closes[t - 1] - 1)
    for t in range(120, len(closes) - 1):
        vol = statistics.pstdev(rets[t - 20:t]) or 1e-9
        new = 1 if e20[t] > e100[t] else -1
        w = 0.01 / vol                                    # equal risk: ~1% daily move per market
        cost = abs(new - pos) * spread_frac * w if pos != 0 else spread_frac * w
        pos = new
        out.append(new * w * rets[t] - cost)              # rets[t] = close[t+1]/close[t]-1
    return out


def B4_ema(x, n):
    return I.ema(x, n) if hasattr(I, "ema") else _ema(x, n)


def _ema(x, n):
    out, k, e = [], 2 / (n + 1), None
    for v in x:
        e = v if e is None else e + k * (v - e)
        out.append(e)
    return out


def trend_following(h1s):
    series, dates = {}, {}
    for p in MARKETS:
        c, d = daily_closes(h1s[p])
        sp = B.SPREADS[p] * S.pip_size(p) / statistics.mean(c)
        series[p] = (c, sp)
        dates[p] = d

    def run(ser):
        per = {}
        for p, (c, sp) in ser.items():
            per[p] = tf_returns(c, sp)
        n = min(len(v) for v in per.values())
        port = [sum(per[p][-n + k] for p in per) / len(per) for k in range(n)]
        return port, per
    port, per = run(series)

    def sharpe(x):
        sd = statistics.pstdev(x) or 1e-12
        return statistics.mean(x) / sd * math.sqrt(260)
    real = sharpe(port)
    half = len(port) // 2
    rng = random.Random(6)
    beats = 0
    for _ in range(500):
        sh = {}
        for p, (c, sp) in series.items():
            r = [c[t] / c[t - 1] for t in range(1, len(c))]
            rng.shuffle(r)
            x = [c[0]]
            for v in r:
                x.append(x[-1] * v)
            sh[p] = (x, sp)
        beats += real > sharpe(run(sh)[0])
    res = {"days": len(port), "sharpe": round(real, 2), "total_return_risk_units_%": round(100 * sum(port), 1),
           "first_half_%": round(100 * sum(port[:half]), 1), "second_half_%": round(100 * sum(port[half:]), 1),
           "beats_shuffled_%": round(100 * beats / 500, 1),
           "per_market_sharpe": {p: round(sharpe(v), 2) for p, v in per.items()}}
    res["PASS"] = real >= 0.5 and sum(port[:half]) > 0 and sum(port[half:]) > 0 and res["beats_shuffled_%"] >= 99.5
    return res


# ------------------------------------------------------------------ 3 post-news drift
def news_drift(h1s):
    ev = [t for t, c, e in NC.load() if c == "USD" and START <= t
          and t.astimezone(ZoneInfo("America/New_York")).strftime("%H:%M") == "08:30"]
    times = sorted(set(ev))
    end = times[-1]
    rows = []
    for p in ("EUR/USD", "GBP/USD", "USD/JPY", "XAU/USD", "AUD/USD", "USD/CAD"):
        hs = [h for h in h1s[p] if START <= h["time"] <= end + timedelta(days=2)]
        idx = {h["time"]: n for n, h in enumerate(hs)}
        trs = [max(h["high"], hs[n - 1]["close"]) - min(h["low"], hs[n - 1]["close"]) if n else h["high"] - h["low"]
               for n, h in enumerate(hs)]
        for t in times:
            b = t.replace(minute=0)
            n = idx.get(b)
            if n is None or n < 15 or n + 5 >= len(hs):
                continue
            atr = sum(trs[n - 14:n]) / 14
            move = hs[n]["close"] - hs[n]["open"]
            if abs(move) < 0.5 * atr or hs[n + 5]["time"] - hs[n]["time"] > timedelta(hours=6):
                continue
            d = 1 if move > 0 else -1
            e, x = hs[n + 1]["open"], hs[n + 5]["open"]
            sp = B.SPREADS[p] * S.pip_size(p)
            rows.append((t, p, (d * (x - e) - sp) / atr, (-d * (x - e) - sp) / atr))
    r = B3.coin_flip_eval(rows, SPLIT, datetime(2100, 1, 1, tzinfo=timezone.utc))
    r["events_used"] = len(times)
    r["archive_end"] = str(end.date())
    r["PASS"] = (r["beats_coin_flip_%"] >= 99.5 and r["first_half"] > 0 and r["second_half"] > 0
                 and sum(v > 0 for v in r["per_pair"].values()) >= 4)
    return r


# ------------------------------------------------------------------ 4 near misses on unseen years
def near_misses(h1s, now):
    unseen = {p: [h for h in h1s[p] if START <= h["time"] < SPLIT + timedelta(days=10)] for p in h1s}
    out = {}
    keep_h = B.HOLDOUT
    B.HOLDOUT = SPLIT
    try:
        # Tokyo
        t = {}
        for count, fair in (("fair", True), ("cautious", False)):
            t[count] = B3.tokyo(unseen, START + (SPLIT - START) / 2, SPLIT, fair)
        f = t["fair"]
        t["PASS"] = (f["total"] > 0 and t["cautious"]["total"] > 0 and f["beats_coin_flip_%"] >= 99.5
                     and sum(v > 0 for v in f["per_pair"].values()) >= 2)
        out["Tokyo breakout"] = t
        ctx4 = B.prepare(unseen, now)
        times = sorted(c["time"] for p in B.PAIRS for c in ctx4[p]["c"])
        mid = times[len(times) // 2]
        r = B3.tp_test(ctx4, "fvg", 3.0, mid)
        out["FVG TP 3R vs 2R"] = r
        ctxd = B3.prepare_tf({p: unseen[p] for p in B.PAIRS}, 24, now)
        out["OB on daily charts"] = B3.standalone(ctxd, I.ob_finder, B.PAIRS, 6)
        r = I.test_filter(ctx4, "ob", I.f_volatility, mid)
        out["OB volatility filter"] = r
        _, pairs, sp = I.SYSTEMS["fvg"]
        r = I.test_filter(ctx4, "fvg", B3.expiry_keep(ctx4, B.ideas_fvg, dict(B.SPREADS, **sp), False), mid)
        out["FVG 1-day expiry"] = r
    finally:
        B.HOLDOUT = keep_h
    return out


def main():
    fake = "--fake" in sys.argv
    now = datetime.now(timezone.utc)
    pairs = sorted(set(MARKETS + B.PAIRS))
    h1s = {p: SH.load(p) for p in pairs}
    if fake:
        h1s = {p: I.fake_h1(h, 700 + n) for n, (p, h) in enumerate(h1s.items())}
    R = {"generated": S.iso(now), "fake_prices": fake}
    for rule in ("M1", "M2"):
        R[f"1 month-end {rule}"] = month_end(h1s, rule)
        print("1", rule, R[f"1 month-end {rule}"])
    R["2 daily trend following"] = trend_following(h1s)
    print("2", R["2 daily trend following"])
    R["3 after US news"] = news_drift(h1s)
    print("3", R["3 after US news"])
    R["4 near misses (unseen years)"] = nm = near_misses(h1s, now)
    for k, v in nm.items():
        short = {c: (v[c].get("total") if "total" in v.get(c, {}) else
                     v[c].get("dev", {}).get("total_R") if "dev" in v.get(c, {}) else
                     (v[c].get("TP_2R", {}).get("total_R"), v[c].get("TP_3.0R", {}).get("total_R")) if "TP_2R" in v.get(c, {}) else
                     (v[c]["without"]["total_R"], v[c]["with"]["total_R"], v[c]["beats_random_removal_%"]))
                 for c in ("fair", "cautious") if c in v}
        print("4", k, short, "PASS" if v.get("PASS") or v.get("pass_on_this_data") else "")
    path = os.path.join(ROOT, "research", "results", f"batch4_{now.strftime('%Y-%m-%d')}{'_FAKE' if fake else ''}.json")
    json.dump(R, open(path, "w"), indent=1, default=str)
    print("saved", path)


if __name__ == "__main__":
    main()
