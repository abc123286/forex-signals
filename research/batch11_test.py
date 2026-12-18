#!/usr/bin/env python3
"""Batch 11. Rules: PREREGISTRATION_batch11.md   [--fake]"""
import json, os, sys, math
from datetime import datetime, timedelta, timezone
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "research")]
import batch6_test as T, smc_batch_test as B, save_history as SH, signals as S, improvement_test as I
from batch9_test import hour_path, daily_path, both
U = timezone.utc

def prep(h):
    dly = T.daily(h); atr = T.atr20(dly); di = {x["time"].date(): i for i, x in enumerate(dly)}
    byday = {}
    for k, x in enumerate(h): byday.setdefault(x["time"].date(), []).append(k)
    return dly, atr, di, byday

def prev_atr(dly, atr, di, day):
    i = di.get(day); return atr[i - 1] if i and i > 0 else None

def ny_open(h1s):
    out = []
    for p in B.PAIRS:
        h = h1s[p]; cost = T.SPREAD[p] * S.pip_size(p); dly, atr, di, byday = prep(h)
        for day, ks in byday.items():
            if day.weekday() >= 5: continue
            a = prev_atr(dly, atr, di, day); r = [k for k in ks if h[k]["time"].hour == 13]
            if not a or not r or h[r[0]]["time"] < T.START: continue
            hi, lo = h[r[0]]["high"], h[r[0]]["low"]; rg = hi - lo
            if rg <= 0 or rg > 0.6 * a: continue
            tr = None
            for k in ks:
                if 14 <= h[k]["time"].hour <= 17 and k + 1 < len(h):
                    d = 1 if h[k]["close"] > hi else -1 if h[k]["close"] < lo else 0
                    if d:
                        e = h[k + 1]["open"]
                        if d * (e - (hi if d == 1 else lo)) > rg / 2: break
                        tr = (k + 1, d, e); break
            if not tr: continue
            k0, d, e = tr; k1 = next((k for k in ks if h[k]["time"].hour >= 20), None)
            if k1 is None or k1 <= k0: continue
            risk = abs(e - (lo if d == 1 else hi))
            if risk <= 0: continue
            rr = both(lambda dd, sl, tp: hour_path(h, k0, k1, dd, sl, tp), e, d, risk, cost, 1.5)
            out.append((h[k0]["time"], p, rr[0], rr[1]))
    return out

def round_numbers(h1s):
    out = []
    for p in B.PAIRS:
        h = h1s[p]; pip = S.pip_size(p); step = 100 * pip; cost = T.SPREAD[p] * pip; dly, atr, di, byday = prep(h)
        busy = -1
        for k in range(1, len(h) - 25):
            x = h[k]
            if k <= busy or x["time"] < T.START: continue
            a = prev_atr(dly, atr, di, x["time"].date())
            if not a: continue
            d = 0
            L = math.ceil(h[k - 1]["close"] / step) * step                 # next level above
            if x["high"] >= L > x["close"] and L - h[k - 1]["close"] >= 20 * pip: d, sl = -1, x["high"] + 0.1 * a
            else:
                L = math.floor(h[k - 1]["close"] / step) * step            # next level below
                if x["low"] <= L < x["close"] and h[k - 1]["close"] - L >= 20 * pip: d, sl = 1, x["low"] - 0.1 * a
            if not d: continue
            e = h[k + 1]["open"]; risk = abs(e - sl)
            if risk <= 0 or d * (e - sl) <= 0: continue
            rr = both(lambda dd, s_, tp: hour_path(h, k + 1, k + 25, dd, s_, tp), e, d, risk, cost, 1.5)
            out.append((x["time"], p, rr[0], rr[1])); busy = k + 24
    return out

def turtle_soup(h1s):
    out = []
    for p in B.PAIRS:
        h = h1s[p]; cost = T.SPREAD[p] * S.pip_size(p); dly, atr, di, byday = prep(h)
        for day, ks in byday.items():
            i = di.get(day)
            if day.weekday() >= 5 or not i or i < 1 or h[ks[0]]["time"] < T.START: continue
            a = atr[i - 1]; pdh, pdl = dly[i - 1]["high"], dly[i - 1]["low"]
            if not a: continue
            end = next((k for k in ks if h[k]["time"].hour >= 21), None)
            if end is None: continue
            for side in (-1, 1):
                lvl = pdh if side == -1 else pdl; poke_k = None; ext = None
                for k in ks:
                    if k >= end: break
                    x = h[k]
                    beyond = x["high"] > lvl if side == -1 else x["low"] < lvl
                    if beyond and poke_k is None: poke_k = k; ext = x["high"] if side == -1 else x["low"]
                    if poke_k is not None:
                        ext = max(ext, x["high"]) if side == -1 else min(ext, x["low"])
                        back = x["close"] < lvl if side == -1 else x["close"] > lvl
                        if back and k - poke_k <= 3 and k + 1 < end:
                            e = h[k + 1]["open"]; sl = ext + 0.1 * a if side == -1 else ext - 0.1 * a; risk = abs(e - sl)
                            if risk > 0 and side * (e - sl) > 0:
                                rr = both(lambda dd, s_, tp: hour_path(h, k + 1, end, dd, s_, tp), e, side, risk, cost, 2.0)
                                out.append((x["time"], p, rr[0], rr[1]))
                            break
                        if k - poke_k > 3: break
    return out

def pivots(h1s):
    out = []
    for p in B.PAIRS:
        h = h1s[p]; cost = T.SPREAD[p] * S.pip_size(p); dly, atr, di, byday = prep(h)
        for day, ks in byday.items():
            i = di.get(day)
            if day.weekday() >= 5 or not i or i < 1 or h[ks[0]]["time"] < T.START: continue
            y = dly[i - 1]; P = (y["high"] + y["low"] + y["close"]) / 3; S1, R1 = 2 * P - y["high"], 2 * P - y["low"]
            end = next((k for k in ks if h[k]["time"].hour >= 21), None)
            if end is None: continue
            for side, lvl in ((1, S1), (-1, R1)):
                for k in ks:
                    if k + 1 >= end: break
                    x = h[k]
                    hit = (x["low"] <= lvl < x["close"]) if side == 1 else (x["high"] >= lvl > x["close"])
                    if hit:
                        e = h[k + 1]["open"]; sl = lvl - side * 0.5 * abs(P - lvl); risk = abs(e - sl); tp_r = abs(P - e) / risk if risk else 0
                        if risk > 0 and side * (e - sl) > 0 and side * (P - e) > 0:
                            rr = both(lambda dd, s_, tp: hour_path(h, k + 1, end, dd, s_, tp), e, side, risk, cost, tp_r)
                            out.append((x["time"], p, rr[0], rr[1]))
                        break
    return out

def corr_break(h1s):
    out = []
    a, n = T.daily(h1s["AUD/USD"]), T.daily(h1s["NZD/USD"]); nz = {x["time"]: x for x in n}
    audnzd = [{"time": x["time"], "open": x["open"] / nz[x["time"]]["open"], "high": x["high"] / nz[x["time"]]["low"],
               "low": x["low"] / nz[x["time"]]["high"], "close": x["close"] / nz[x["time"]]["close"]} for x in a if x["time"] in nz]
    mk = {"EUR/GBP": (T.daily(h1s["EUR/GBP"]), T.SPREAD["EUR/GBP"] * S.pip_size("EUR/GBP")),
          "EUR/JPY": (T.daily(h1s["EUR/JPY"]), T.SPREAD["EUR/JPY"] * S.pip_size("EUR/JPY")),
          "GBP/JPY": (T.daily(h1s["GBP/JPY"]), T.SPREAD["GBP/JPY"] * S.pip_size("GBP/JPY")),
          "AUD/NZD": (audnzd, None)}
    for name, (c, cost) in mk.items():
        c = [x for x in c if x["time"].weekday() < 5]; atr = T.atr20(c); cl = [x["close"] for x in c]
        def z(i):
            w = cl[i - 19:i + 1]; m = sum(w) / 20; sd = (sum((v - m) ** 2 for v in w) / 20) ** .5
            return (cl[i] - m) / sd if sd else 0
        i = 25
        while i < len(c) - 1:
            if c[i]["time"] < T.START or atr[i] is None: i += 1; continue
            zi = z(i); d = -1 if zi > 2 else 1 if zi < -2 else 0
            if not d: i += 1; continue
            e = c[i + 1]["open"]; risk = 2.5 * atr[i]; sl = e - d * risk; cst = cost if cost else e * 0.00025
            x_px, j = None, i + 1
            while j < len(c) - 1:
                y = c[j]
                if j > i + 1 and ((d == 1 and y["open"] <= sl) or (d == -1 and y["open"] >= sl)): x_px = y["open"]; break
                if (d == 1 and y["low"] <= sl) or (d == -1 and y["high"] >= sl): x_px = sl; break
                if (d == -1 and z(j) <= 0) or (d == 1 and z(j) >= 0) or j - i >= 10: x_px = c[j + 1]["open"]; j += 1; break
                j += 1
            if x_px is None: break
            mv = x_px - e; out.append((c[i]["time"], name, (d * mv - cst) / risk, (-d * mv - cst) / risk)); i = j
    return out

def main():
    fake = "--fake" in sys.argv; now = datetime.now(U)
    h1s = {p: SH.load(p) for p in SH.PAIRS}
    if fake: h1s = {p: I.fake_h1(h, 2500 + n) for n, (p, h) in enumerate(h1s.items())}
    R = {"generated": S.iso(now), "fake_prices": fake}
    for name, fn, n_mk, need in [("N New York open breakout", ny_open, 10, 6), ("RN round-number rejection", round_numbers, 10, 6),
                                 ("TS previous-day sweep", turtle_soup, 10, 6), ("PV pivot bounce", pivots, 10, 6),
                                 ("CB correlation break", corr_break, 4, 3)]:
        R[name] = r = T.summarize(fn(h1s), n_mk, need); print(name, {k: v for k, v in r.items() if k != "per_market"}, flush=True)
    json.dump(R, open(os.path.join(ROOT, "research", "results", f"batch11_{now:%Y-%m-%d}{'_FAKE' if fake else ''}.json"), "w"), indent=1, default=str)

if __name__ == "__main__":
    main()
