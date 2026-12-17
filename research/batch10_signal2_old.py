#!/usr/bin/env python3
"""Batch 10: signal 2 on 2006-2019 daily data. Rules: PREREGISTRATION_batch10.md"""
import csv, gzip, json, os, random, sys
from datetime import datetime, timedelta, timezone
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "research")]
import batch6_test as T, save_history as SH, signals as S
U = timezone.utc

def load_old():
    out = {}
    for r in csv.DictReader(gzip.open(os.path.join(ROOT, "research", "data", "old_daily.csv.gz"), "rt")):
        out.setdefault(r["pair"], []).append({"time": datetime.fromisoformat(r["date"]).replace(tzinfo=U),
            "open": float(r["open"]), "high": float(r["high"]), "low": float(r["low"]), "close": float(r["close"])})
    for v in out.values(): v.sort(key=lambda x: x["time"])
    return out

def trades(D, start, end, extra_spread):
    cot = T.load_cot(); out = []
    for ccy, (p, sgn) in T.COT_PAIRS.items():
        if p == "XAU/USD": continue
        c = [x for x in D[p] if x["time"].weekday() < 5]
        idx = {x["time"].date(): i for i, x in enumerate(c)}; atr = T.atr20(c)
        cost = (T.SPREAD[p] + extra_spread) * S.pip_size(p)
        w = cot[ccy]
        for j in range(len(w)):
            sig = T.cot_signal("C3", w, j)
            mon = (w[j]["date"] + timedelta(days=6)).date()
            if not sig or not (start <= mon <= end) or mon not in idx: continue
            i0 = idx[mon]
            if i0 < 21 or atr[i0 - 1] is None: continue
            fri = next((k for k in range(i0, min(i0 + 6, len(c))) if c[k]["time"].weekday() == 4), None)
            if fri is None: continue
            d = sig * sgn; e = c[i0]["open"]; risk = 1.5 * atr[i0 - 1]; res = []
            for dd in (d, -d):
                sl, tp = e - dd * risk, e + dd * 2 * risk; x = None
                for k in range(i0, fri + 1):
                    y = c[k]
                    if k > i0 and ((dd == 1 and y["open"] <= sl) or (dd == -1 and y["open"] >= sl)): x = y["open"]; break
                    if (dd == 1 and y["low"] <= sl) or (dd == -1 and y["high"] >= sl): x = sl; break
                    if (dd == 1 and y["high"] >= tp) or (dd == -1 and y["low"] <= tp): x = tp; break
                if x is None: x = c[fri]["close"]
                res.append((dd * (x - e) - cost) / risk)
            out.append((c[i0]["time"], p, res[0], res[1]))
    return out

def summary(tr, split):
    real = sum(t[2] for t in tr); rng = random.Random(10)
    beats = sum(real > sum(t[3] if rng.random() < .5 else t[2] for t in tr) for _ in range(5000)) / 50
    pp = {}
    for t in tr: pp[t[1]] = pp.get(t[1], 0) + t[2]
    h = [round(sum(t[2] for t in tr if (t[0] < split) == f), 1) for f in (True, False)]
    yrs = {}
    for t in tr: yrs[t[0].year] = yrs.get(t[0].year, 0) + t[2]
    out = {"trades": len(tr), "win_%": round(100 * sum(t[2] > 0 for t in tr) / len(tr), 1), "total_R": round(real, 1),
           "avg_R": round(real / len(tr), 3), "beats_coin_flip_%": beats, "halves": h,
           "per_pair": {k: round(v, 1) for k, v in pp.items()}, "pairs_positive": f"{sum(v > 0 for v in pp.values())}/7",
           "by_year": {k: round(v, 1) for k, v in sorted(yrs.items())},
           "hit_TP_%": round(100 * sum(t[2] > 1.9 for t in tr) / len(tr), 1), "hit_SL_%": round(100 * sum(t[2] <= -0.99 for t in tr) / len(tr), 1)}
    return out

if __name__ == "__main__":
    from datetime import date
    old = load_old()
    R = {}
    R["NEW YEARS 2006-2019"] = r = summary(trades(old, date(2006, 1, 2), date(2019, 12, 30), 0.5), datetime(2013, 1, 1, tzinfo=U))
    r["PASS"] = r["total_R"] > 0 and r["beats_coin_flip_%"] >= 95 and all(x > 0 for x in r["halves"]) and int(r["pairs_positive"][0]) >= 4
    print(json.dumps(R, indent=1))
    lib = {p: T.daily(SH.load(p)) for c_, (p, s) in T.COT_PAIRS.items() if p != "XAU/USD"}
    R["calibration 2021-2026 same daily engine"] = c = summary(trades(lib, date(2021, 1, 4), date(2026, 11, 30), 0.0), datetime(2023, 4, 10, tzinfo=U))
    print("calibration:", {k: v for k, v in c.items() if k not in ("per_pair", "by_year")})
    json.dump(R, open(os.path.join(ROOT, "research", "results", "batch10_signal2_old_years_2026-12-17.json"), "w"), indent=1)
