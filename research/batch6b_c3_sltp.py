#!/usr/bin/env python3
"""Batch 6b: C3 (fade crowded big-trader extremes) with SL/TP. Rules: PREREGISTRATION_batch6.md (6b).
    python research/batch6b_c3_sltp.py [--fake]"""
import json, os, random, sys
from datetime import datetime, timedelta, timezone
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "research")]
import batch6_test as T
import save_history as SH
import signals as S
import improvement_test as I

VARIANTS = {"K1 SL 1.5 ATR, TP 2R": (1.5, 2.0), "K2 SL 1.5 ATR, close Monday": (1.5, None),
            "K3 SL 2 ATR, TP 2R": (2.0, 2.0), "K4 SL 2 ATR, close Monday": (2.0, None)}


def sim(hours, end_px, e, d, risk, tp_r, cost):
    stop, tp = e - d * risk, (e + d * tp_r * risk if tp_r else None)
    for h in hours:
        if (d == 1 and h["open"] <= stop) or (d == -1 and h["open"] >= stop):
            return (d * (h["open"] - e) - cost) / risk
        hit_sl = (d == 1 and h["low"] <= stop) or (d == -1 and h["high"] >= stop)
        if hit_sl:
            return (-risk - cost) / risk
        if tp and ((d == 1 and h["high"] >= tp) or (d == -1 and h["low"] <= tp)):
            return (tp_r * risk - cost) / risk
    return (d * (end_px - e) - cost) / risk


def weeks(h1s, k, tp_r):
    """Every COT week x market: (t0, pair, ccy, signal, R if currency long, R if currency short)."""
    cot = T.load_cot()
    rows = []
    for ccy, (p, sgn) in T.COT_PAIRS.items():
        h1 = h1s[p]
        hidx = {h["time"]: i for i, h in enumerate(h1)}
        dly = T.daily(h1)
        didx = {c["time"]: i for i, c in enumerate(dly)}
        atr = T.atr20(dly)
        pip = S.pip_size(p)
        w = cot[ccy]
        for j in range(len(w)):
            t0 = w[j]["date"] + timedelta(days=6)
            t1 = t0 + timedelta(days=7)
            if t0 < T.START or t0 not in hidx or t1 not in hidx or t0 not in didx or atr[didx[t0] - 1] is None:
                continue
            a = atr[didx[t0] - 1]
            i0, i1 = hidx[t0], hidx[t1]
            e, end = h1[i0]["open"], h1[i1]["open"]
            # same-hour check uses the hours from entry up to (not including) the closing hour
            path = h1[i0:i1]
            cost = T.SPREAD[p] * pip
            r_up = sim(path, end, e, sgn, k * a, tp_r, cost)       # currency long
            r_dn = sim(path, end, e, -sgn, k * a, tp_r, cost)      # currency short
            rows.append((t0, p, ccy, T.cot_signal("C3", w, j), r_up, r_dn))
    return rows


def evaluate(rows):
    tr = [r for r in rows if r[3]]
    pick = lambda r, s: r[4] if s == 1 else r[5]
    real = sum(pick(r, r[3]) for r in tr)
    rng, N = random.Random(11), 3000
    coin = sum(real > sum(pick(r, rng.choice((1, -1))) for r in tr) for _ in range(N))
    dates = sorted({r[0] for r in rows}); di = {d: i for i, d in enumerate(dates)}; n = len(dates)
    sig = {(r[2], di[r[0]]): r[3] for r in rows}
    shift = 0
    for _ in range(N):
        off = rng.randrange(26, n - 26)
        v = sum(pick(r, s) for r in rows if (s := sig.get((r[2], (di[r[0]] + off) % n), 0)))
        shift += real > v
    pm = {}
    for r in tr:
        pm[r[1]] = pm.get(r[1], 0) + pick(r, r[3])
    h1_ = sum(pick(r, r[3]) for r in tr if r[0] < T.SPLIT)
    h2_ = sum(pick(r, r[3]) for r in tr if r[0] >= T.SPLIT)
    res = [pick(r, r[3]) for r in tr]
    pos = sum(v > 0 for v in pm.values())
    out = {"trades": len(tr), "win_%": round(100 * sum(x > 0 for x in res) / len(res), 1),
           "total_R": round(real, 1), "avg_R": round(real / len(tr), 3), "worst_trade_R": round(min(res), 2),
           "halves (2021-Apr23, Apr23-26)": [round(h1_, 1), round(h2_, 1)],
           "beats_coin_flip_%": round(100 * coin / N, 1), "beats_time_shift_%": round(100 * shift / N, 1),
           "per_market": {k: round(v, 1) for k, v in pm.items()}, "markets_positive": f"{pos}/8"}
    out["PASS"] = (out["beats_coin_flip_%"] >= 99.5 and out["beats_time_shift_%"] >= 99.5
                   and h1_ > 0 and h2_ > 0 and pos >= 5)
    return out


def main():
    fake = "--fake" in sys.argv
    now = datetime.now(timezone.utc)
    h1s = {p: SH.load(p) for p in SH.PAIRS}
    if fake:
        h1s = {p: I.fake_h1(h, 1700 + n) for n, (p, h) in enumerate(h1s.items())}
    R = {"generated": S.iso(now), "fake_prices": fake}
    for name, (k, tp) in VARIANTS.items():
        R[name] = evaluate(weeks(h1s, k, tp))
        print(name, R[name], flush=True)
    path = os.path.join(ROOT, "research", "results", f"batch6b_c3_sltp_{now.strftime('%Y-%m-%d')}{'_FAKE' if fake else ''}.json")
    json.dump(R, open(path, "w"), indent=1, default=str)
    print("saved", path)


if __name__ == "__main__":
    main()
