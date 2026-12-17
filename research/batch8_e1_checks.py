#!/usr/bin/env python3
"""Extra checks on E1 (after the run; not part of the pass rule)."""
import random, sys, os
from datetime import timedelta, datetime, timezone
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "research")]
import batch8_test as E, batch6_test as T, batch5_test as B5, smc_batch_test as B, save_history as SH, signals as S, improvement_test as I
SPLIT = E.SPLIT
h1s = {p: SH.load(p) for p in B.PAIRS}
now = datetime.now(timezone.utc)
ctx = B.prepare(h1s, now)
dirs = E.cot_dirs(); pairs7 = [p for c, (p, s) in T.COT_PAIRS.items() if p != "XAU/USD"]
wk = lambda t: (t - timedelta(days=t.weekday())).date()

def rsi2(lo=10, hi=90, stop_atr=None, extra_pips=0.0):
    out = []
    for p in pairs7:
        c, atr = ctx[p]["c"], ctx[p]["atr"]; cl = [x["close"] for x in c]; r2 = I._rsi(cl, 2)
        pip, i, busy = S.pip_size(p), 201, -1
        while i < len(c) - 2:
            if i <= busy or atr[i] is None or r2[i] is None or c[i]["time"] < T.START: i += 1; continue
            s200 = B5.sma(cl, 200, i)
            d = 1 if (cl[i] > s200 and r2[i] < lo) else -1 if (cl[i] < s200 and r2[i] > hi) else 0
            if not d: i += 1; continue
            e = c[i + 1]["open"]; stop = e - d * stop_atr * atr[i] if stop_atr else None
            j, x_px, x_i = i + 1, None, None
            while j < len(c) - 1 and j <= i + 20:
                if stop is not None:
                    if j > i + 1 and ((d == 1 and c[j]["open"] <= stop) or (d == -1 and c[j]["open"] >= stop)): x_px, x_i = c[j]["open"], j; break
                    if (d == 1 and c[j]["low"] <= stop) or (d == -1 and c[j]["high"] >= stop): x_px, x_i = stop, j; break
                if (d == 1 and cl[j] > B5.sma(cl, 5, j)) or (d == -1 and cl[j] < B5.sma(cl, 5, j)) or j == i + 20:
                    x_i = j + 1; x_px = c[x_i]["open"] if x_i < len(c) else None; break
                j += 1
            if x_px is None: break
            cost = (B5.SPREAD[p] + extra_pips) * pip
            unit = stop_atr * atr[i] if stop_atr else atr[i]
            out.append((c[i]["time"], p, d, (d * (x_px - e) - cost) / unit))
            busy = x_i; i = x_i
    return out

def report(name, tr):
    agree = [t for t in tr if dirs.get((t[1], wk(t[0]))) == t[2]]
    other = [t for t in tr if dirs.get((t[1], wk(t[0]))) == -t[2]]
    none = [t for t in tr if (t[1], wk(t[0])) not in dirs]
    s = lambda x: round(sum(t[3] for t in x), 1)
    h = [s([t for t in agree if t[0] < SPLIT]), s([t for t in agree if t[0] >= SPLIT])]
    wr = round(100 * sum(t[3] > 0 for t in agree) / max(1, len(agree)), 1)
    # random subset of the same size from ALL RSI(2) trades in weeks that HAVE a COT signal (agree + against)
    pool = agree + other; rng = random.Random(1); k = len(agree); tot = sum(t[3] for t in agree)
    beats = sum(tot > sum(t[3] for t in rng.sample(pool, k)) for _ in range(5000)) / 50
    pool2 = tr; beats2 = sum(tot > sum(t[3] for t in rng.sample(pool2, k)) for _ in range(5000)) / 50
    print(f"{name}: agree {len(agree)} trades {wr}% wins total {s(agree)} halves {h} | against COT {len(other)} -> {s(other)} | no COT week {len(none)} -> {s(none)} | beats random subset of COT-week trades {beats}% | of all RSI2 trades {beats2}%")

report("E1 as tested (ATR units)", rsi2())
report("RSI 5/95", rsi2(5, 95))
report("RSI 15/85", rsi2(15, 85))
report("RSI 20/80", rsi2(20, 80))
report("+1 pip extra cost", rsi2(extra_pips=1.0))
report("with STOP 2 ATR (R units)", rsi2(stop_atr=2.0))
report("with STOP 3 ATR (R units)", rsi2(stop_atr=3.0))
report("STOP 2 ATR +1 pip (R units)", rsi2(stop_atr=2.0, extra_pips=1.0))
