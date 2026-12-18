#!/usr/bin/env python3
"""Batch 11b: correlation-break (CB) on 2005-2019 with crosses rebuilt from old daily USD pairs."""
import json, os, sys
from datetime import datetime, timezone
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "research")]
import batch6_test as T, signals as S, batch10_signal2_old as O
U = timezone.utc
old = O.load_old()
def leg_cost(p, px): return (T.SPREAD[p] + 0.5) * S.pip_size(p) / px      # as a fraction of price
def cross(a, b, op):
    bb = {x["time"]: x for x in O.load_old()[b]} if False else {x["time"]: x for x in old[b]}
    out = []
    for x in old[a]:
        y = bb.get(x["time"])
        if not y or x["time"].weekday() >= 5: continue
        if op == "div":
            out.append({"time": x["time"], "open": x["open"] / y["open"], "high": x["high"] / y["low"], "low": x["low"] / y["high"],
                        "close": x["close"] / y["close"], "cf": leg_cost(a, x["close"]) + leg_cost(b, y["close"])})
        else:
            out.append({"time": x["time"], "open": x["open"] * y["open"], "high": x["high"] * y["high"], "low": x["low"] * y["low"],
                        "close": x["close"] * y["close"], "cf": leg_cost(a, x["close"]) + leg_cost(b, y["close"])})
    return out
mk = {"EUR/GBP": cross("EUR/USD", "GBP/USD", "div"), "EUR/JPY": cross("EUR/USD", "USD/JPY", "mul"),
      "GBP/JPY": cross("GBP/USD", "USD/JPY", "mul"), "AUD/NZD": cross("AUD/USD", "NZD/USD", "div")}
START, END = datetime(2005, 1, 3, tzinfo=U), datetime(2019, 12, 31, tzinfo=U)
tr = []
for name, c in mk.items():
    atr = T.atr20(c); cl = [x["close"] for x in c]
    def z(i):
        w = cl[i - 19:i + 1]; m = sum(w) / 20; sd = (sum((v - m) ** 2 for v in w) / 20) ** .5
        return (cl[i] - m) / sd if sd else 0
    i = 25
    while i < len(c) - 1:
        if not (START <= c[i]["time"] <= END) or atr[i] is None: i += 1; continue
        d = -1 if z(i) > 2 else 1 if z(i) < -2 else 0
        if not d: i += 1; continue
        e = c[i + 1]["open"]; risk = 2.5 * atr[i]; sl = e - d * risk; cst = c[i]["cf"] * e
        x_px, j = None, i + 1
        while j < len(c) - 1:
            y = c[j]
            if j > i + 1 and ((d == 1 and y["open"] <= sl) or (d == -1 and y["open"] >= sl)): x_px = y["open"]; break
            if (d == 1 and y["low"] <= sl) or (d == -1 and y["high"] >= sl): x_px = sl; break
            if (d == -1 and z(j) <= 0) or (d == 1 and z(j) >= 0) or j - i >= 10: x_px = c[j + 1]["open"]; j += 1; break
            j += 1
        if x_px is None: break
        mv = x_px - e; tr.append((c[i]["time"], name, (d * mv - cst) / risk, (-d * mv - cst) / risk)); i = j
r = O.summary(tr, datetime(2013, 1, 1, tzinfo=U))
r["pairs_positive"] = f"{sum(v > 0 for v in r['per_pair'].values())}/4"
r["PASS"] = r["total_R"] > 0 and r["beats_coin_flip_%"] >= 95 and all(x > 0 for x in r["halves"]) and sum(v > 0 for v in r["per_pair"].values()) >= 3
print(json.dumps(r, indent=1))
json.dump(r, open(os.path.join(ROOT, "research", "results", "batch11b_cb_old_years_2026-12-18.json"), "w"), indent=1)
