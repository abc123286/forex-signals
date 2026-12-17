#!/usr/bin/env python3
"""Batch 8. Rules: PREREGISTRATION_batch8.md.   python research/batch8_test.py [--fake]"""
import csv, gzip, json, os, random, sys
from datetime import datetime, timedelta, timezone, date
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "research")]
import batch6_test as T, batch6c_friday_exit as F, batch5_test as B5, smc_batch_test as B, save_history as SH, signals as S, improvement_test as I

SPLIT = datetime(2023, 4, 10, tzinfo=timezone.utc)
UTC = timezone.utc
COST_PCT = {"SPY": .0002, "QQQ": .0002, "TLT": .0002, "USO": .0005, "BTC/USD": .001}


def load_extra():
    out = {}
    with gzip.open(os.path.join(ROOT, "research", "data", "extra_daily.csv.gz"), "rt") as f:
        for r in csv.DictReader(f):
            out.setdefault(r["symbol"], []).append({"time": datetime.fromisoformat(r["date"]).replace(tzinfo=UTC),
                "open": float(r["open"]), "high": float(r["high"]), "low": float(r["low"]), "close": float(r["close"])})
    for v in out.values():
        v.sort(key=lambda x: x["time"])
    return out


def fake_daily(c, seed):
    rng = random.Random(seed); out = []; px = c[0]["open"]
    rets = [c[i]["close"] / c[i - 1]["close"] - 1 for i in range(1, len(c))]
    sd = (sum(r * r for r in rets) / len(rets)) ** .5
    for x in c:
        o = px; path = [o]
        for _ in range(24):
            px *= 1 + rng.gauss(0, sd / 24 ** .5); path.append(px)
        out.append({"time": x["time"], "open": o, "high": max(path), "low": min(path), "close": px})
    return out


def sim(hours, end_px, e, d, sl, tp):
    for h in hours:
        if (d == 1 and h["open"] <= sl) or (d == -1 and h["open"] >= sl): return h["open"]
        if (d == 1 and h["low"] <= sl) or (d == -1 and h["high"] >= sl): return sl
        if tp is not None and ((d == 1 and h["high"] >= tp) or (d == -1 and h["low"] <= tp)): return tp
    return end_px


def next_weekday(d):
    d = d + timedelta(days=1)
    while d.weekday() >= 5: d += timedelta(days=1)
    return d


def event_trades(trigger, thr, pairs, h1s, flip):
    """flip=-1: risk-off (trigger down) -> SELL pair; for oil the sign flips via 'flip'."""
    rets = {trigger[i]["time"].date(): trigger[i]["close"] / trigger[i - 1]["close"] - 1 for i in range(1, len(trigger))}
    out = []
    for p in pairs:
        h1 = h1s[p]; hidx = {h["time"]: i for i, h in enumerate(h1)}
        dly = T.daily(h1); didx = {c["time"].date(): i for i, c in enumerate(dly)}; atr = T.atr20(dly)
        cost = T.SPREAD[p] * S.pip_size(p)
        for day, r in rets.items():
            if abs(r) < thr: continue
            d = flip * (1 if r > 0 else -1)
            td = next_weekday(day)
            t0 = datetime(td.year, td.month, td.day, tzinfo=UTC); t1 = t0 + timedelta(hours=21)
            if t0 < T.START or t0 not in hidx or td not in didx or didx[td] < 1 or atr[didx[td] - 1] is None: continue
            i0 = hidx[t0]; i1 = next((k for k in range(i0, min(len(h1), i0 + 30)) if h1[k]["time"] >= t1), None)
            if i1 is None: continue
            e = h1[i0]["open"]; risk = 1.5 * atr[didx[td] - 1]; res = []
            for dd in (d, -d):
                x = sim(h1[i0:i1], h1[i1]["open"], e, dd, e - dd * risk, e + dd * 2 * risk)
                res.append((dd * (x - e) - cost) / risk)
            out.append((t0, p, res[0], res[1]))
    return out


def trend_trades(markets):
    out = []
    for name, (c, cost_fn) in markets.items():
        atr = T.atr20(c); i = 50
        while i < len(c) - 1:
            if atr[i] is None or c[i]["time"] < T.START: i += 1; continue
            hh = max(x["high"] for x in c[i - 50:i]); ll = min(x["low"] for x in c[i - 50:i])
            d = 1 if c[i]["close"] > hh else -1 if c[i]["close"] < ll else 0
            if not d: i += 1; continue
            e = c[i + 1]["open"]; risk = 3 * atr[i]; stop = e - d * risk; cost = cost_fn(e)
            x_px, j = None, i + 1
            while j < len(c):
                o = c[j]
                if j > i + 1 and ((d == 1 and o["open"] <= stop) or (d == -1 and o["open"] >= stop)): x_px = o["open"]; break
                if (d == 1 and o["low"] <= stop) or (d == -1 and o["high"] >= stop): x_px = stop; break
                lo = min(x["low"] for x in c[j - 25:j]); hi = max(x["high"] for x in c[j - 25:j])
                if ((d == 1 and o["close"] < lo) or (d == -1 and o["close"] > hi)) and j + 1 < len(c):
                    x_px = c[j + 1]["open"]; j += 1; break
                j += 1
            if x_px is None: break
            mv = x_px - e
            out.append((c[i]["time"], name, (d * mv - cost) / risk, (-d * mv - cost) / risk))
            i = j + 1
    return out


def cot_dirs():
    """{(pair, monday_date): direction} for signal 2 (C3)."""
    cot = T.load_cot(); out = {}
    for ccy, (p, sgn) in T.COT_PAIRS.items():
        if p == "XAU/USD": continue
        w = cot[ccy]
        for j in range(len(w)):
            s = T.cot_signal("C3", w, j)
            if s: out[(p, (w[j]["date"] + timedelta(days=6)).date())] = s * sgn
    return out


def rsi2_with_dir(ctx, pairs):
    out = []
    for p in pairs:
        c, atr = ctx[p]["c"], ctx[p]["atr"]; cl = [x["close"] for x in c]; r2 = I._rsi(cl, 2)
        pip, i, busy = S.pip_size(p), 201, -1
        while i < len(c) - 2:
            if i <= busy or atr[i] is None or r2[i] is None or c[i]["time"] < T.START: i += 1; continue
            s200 = B5.sma(cl, 200, i)
            d = 1 if (cl[i] > s200 and r2[i] < 10) else -1 if (cl[i] < s200 and r2[i] > 90) else 0
            if not d: i += 1; continue
            e = c[i + 1]["open"]; j, x_i = i + 1, None
            while j < len(c) - 1 and j <= i + 20:
                if (d == 1 and cl[j] > B5.sma(cl, 5, j)) or (d == -1 and cl[j] < B5.sma(cl, 5, j)) or j == i + 20: x_i = j + 1; break
                j += 1
            if x_i is None or x_i >= len(c): break
            mv = c[x_i]["open"] - e; cost = B5.SPREAD[p] * pip
            out.append((c[i]["time"], p, d, (d * mv - cost) / atr[i], (-d * mv - cost) / atr[i]))
            busy = x_i; i = x_i
    return out


def main():
    fake = "--fake" in sys.argv
    now = datetime.now(UTC)
    h1s = {p: SH.load(p) for p in SH.PAIRS}
    ex = load_extra()
    if fake:
        h1s = {p: I.fake_h1(h, 2000 + n) for n, (p, h) in enumerate(h1s.items())}
        ex = {k: fake_daily(v, 2100 + n) for n, (k, v) in enumerate(ex.items())}
    R = {"generated": S.iso(now), "fake_prices": fake}
    R["S stocks->yen"] = r = T.summarize(event_trades(ex["SPY"], .015, ["USD/JPY", "EUR/JPY", "GBP/JPY"], h1s, 1), 3, 2); print("S", r, flush=True)
    R["O oil->CAD"] = r = T.summarize(event_trades(ex["USO"], .02, ["USD/CAD"], h1s, -1), 1, 1); print("O", r, flush=True)
    mk = {p: (T.daily(h1s[p]), (lambda e, p=p: T.SPREAD[p] * S.pip_size(p))) for p in B.PAIRS + ["XAU/USD"]}
    for k in ("SPY", "QQQ", "USO", "TLT", "BTC/USD"):
        mk[k] = (ex[k], (lambda e, k=k: e * COST_PCT[k]))
    R["T multi-market trend 50/25"] = r = T.summarize(trend_trades(mk), 16, 9); print("T", r, flush=True)
    # E1
    ctx = B.prepare({p: h1s[p] for p in B.PAIRS}, now)
    dirs = cot_dirs(); pairs7 = [p for c, (p, s) in T.COT_PAIRS.items() if p != "XAU/USD"]
    def week_of(t):
        m = (t - timedelta(days=t.weekday())).date(); return m
    e1 = [(t, p, a, b) for t, p, d, a, b in rsi2_with_dir(ctx, pairs7) if dirs.get((p, week_of(t))) == d]
    R["E1 RSI(2) with COT direction"] = r = T.summarize(e1, 7, 1); r["PASS"] = r["beats_coin_flip_%"] >= 99.5 and all(x > 0 for x in r["halves (unseen 2020-23, 2023-26)"]); print("E1", r, flush=True)
    # E2
    rows = [r_ for r_ in F.weeks(h1s, 1.5, 2.0, 111) if r_[3] and r_[1] != "XAU/USD"]
    keep, allr = [], []
    for t0, p, ccy, sig, ru, rd in rows:
        sgn = T.COT_PAIRS[ccy][1]; d = sig * sgn; rr = ru if sig == 1 else rd
        dl = T.daily(h1s[p]); k = max(i for i, c in enumerate(dl) if c["time"] < t0 - timedelta(days=2))
        cl = [c["close"] for c in dl[k - 49:k + 1]]
        agree = (dl[k]["close"] > sum(cl) / 50) == (d == 1)
        allr.append((t0, rr, agree))
    kept = [x for x in allr if x[2]]; n = len(kept)
    tot_k = sum(x[1] for x in kept); rng = random.Random(8); beats = 0
    for _ in range(5000):
        beats += tot_k > sum(x[1] for x in rng.sample(allr, n))
    hk = [sum(x[1] for x in kept if (x[0] < SPLIT) == h) for h in (True, False)]
    hb = [sum(x[1] for x in allr if (x[0] < SPLIT) == h) * len([x for x in kept if (x[0] < SPLIT) == h]) / max(1, len([x for x in allr if (x[0] < SPLIT) == h])) for h in (True, False)]
    R["E2 signal 2 only with 50-day trend"] = r = {"all_trades": len(allr), "kept": n, "kept_total_R": round(tot_k, 1),
        "all_total_R": round(sum(x[1] for x in allr), 1), "kept_win_%": round(100 * sum(x[1] > 0 for x in kept) / n, 1),
        "beats_random_removal_%": round(100 * beats / 5000, 1), "halves kept vs expected": [[round(a, 1), round(b, 1)] for a, b in zip(hk, hb)],
        "PASS": beats / 5000 >= .995 and all(a > b for a, b in zip(hk, hb))}
    print("E2", r, flush=True)
    json.dump(R, open(os.path.join(ROOT, "research", "results", f"batch8_{now:%Y-%m-%d}{'_FAKE' if fake else ''}.json"), "w"), indent=1, default=str)


if __name__ == "__main__":
    main()
