#!/usr/bin/env python3
"""Batch 8d: add-on - does closing before red news help? Rules: PREREGISTRATION_batch8.md (8d).  [--fake]"""
import csv, gzip, os, random, re, sys
from datetime import datetime, timedelta, timezone
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "research")]
import addon_demo as A, batch6_test as T, batch5_test as B5, save_history as SH, smc_batch_test as B, signals as S, news_calendar as NC, improvement_test as I
U = timezone.utc
SPLIT = datetime(2023, 4, 10, tzinfo=U); END = datetime(2026, 12, 7, tzinfo=U)
CB = re.compile(r"Federal Funds Rate|Main Refinancing Rate|Official Bank Rate|^Cash Rate|Official Cash Rate|Overnight Rate|BOJ Policy Rate|SNB Policy Rate|Libor Rate")
ev = [(t, c, e) for t, c, e in NC.load() if t < datetime(2025, 4, 1, tzinfo=U)]
for r in csv.DictReader(gzip.open(os.path.join(ROOT, "research", "data", "ff_calendar_high_2025_2026.csv.gz"), "rt")):
    t = datetime.fromisoformat(r["time_utc"].replace("Z", "+00:00"))
    if t >= datetime(2025, 4, 1, tzinfo=U): ev.append((t, r["currency"], r["event"]))
ev.sort()

def run(fake):
    A.COT = T.load_cot(); dirs = A.cot_dirs(T.START)
    pairs = [p for c, (p, s) in T.COT_PAIRS.items() if p != "XAU/USD"]
    h1s = {p: SH.load(p) for p in pairs}
    if fake: h1s = {p: I.fake_h1(h, 2300 + n) for n, (p, h) in enumerate(h1s.items())}
    ctx = B.prepare(h1s, datetime.now(U))
    rows = []
    for p in pairs:
        c, atr = ctx[p]["c"], ctx[p]["atr"]; cl = [x["close"] for x in c]; r2 = I._rsi(cl, 2)
        h1 = h1s[p]; hidx = {h["time"]: k for k, h in enumerate(h1)}
        cur = set(p.split("/")); news_all = [t for t, cc, e in ev if cc in cur]; news_cb = [t for t, cc, e in ev if cc in cur and CB.search(e)]
        newsdip = [(t, cc) for t, cc, e in ev if cc in cur]
        pip = S.pip_size(p); cost = B5.SPREAD[p] * pip
        i, busy = 201, -1
        while i < len(c) - 1:
            if i <= busy or atr[i] is None or r2[i] is None or c[i]["time"] < T.START or c[i]["time"] > END: i += 1; continue
            want = dirs.get((p, A.week_monday(c[i]["time"]).date()))
            s200 = B5.sma(cl, 200, i)
            d = 1 if (cl[i] > s200 and r2[i] < 10) else -1 if (cl[i] < s200 and r2[i] > 90) else 0
            if not d or d != want: i += 1; continue
            # base 4H exit (same as live/research) to find the exit candle
            e = c[i + 1]["open"]; risk = 2 * atr[i]; stop = e - d * risk
            j, x_j = i + 1, None
            while j < len(c) and j <= i + 20:
                h = c[j]
                if (d == 1 and h["low"] <= stop) or (d == -1 and h["high"] >= stop): x_j = ("SL", j); break
                back = (d == 1 and cl[j] > B5.sma(cl, 5, j)) or (d == -1 and cl[j] < B5.sma(cl, 5, j))
                if back or j == i + 20:
                    if j + 1 < len(c): x_j = ("exit", j + 1)
                    break
                j += 1
            if x_j is None: break
            skip = A.news_hit(c[i]["time"], p, newsdip)
            how, jj = x_j
            t_entry = c[i + 1]["time"]; t_end = c[jj]["time"] + (timedelta(hours=4) if how == "SL" else timedelta(0))
            res = []
            for news in (None, news_all, news_cb):
                close_at = t_end
                if news:
                    nx = next((t for t in news if t_entry < t < t_end + timedelta(hours=1)), None)
                    if nx:
                        ca = (nx - timedelta(hours=1)).replace(minute=0)
                        if ca > t_entry: close_at = min(close_at, ca)
                # hourly walk from entry to close_at: stop checked hourly
                k = hidx.get(t_entry)
                x = None
                while k is not None and k < len(h1) and h1[k]["time"] < close_at:
                    hh = h1[k]
                    if (d == 1 and hh["open"] <= stop) or (d == -1 and hh["open"] >= stop): x = hh["open"]; break
                    if (d == 1 and hh["low"] <= stop) or (d == -1 and hh["high"] >= stop): x = stop; break
                    k += 1
                if x is None:
                    k2 = next((kk for kk in range(hidx.get(t_entry, 0), len(h1)) if h1[kk]["time"] >= close_at), None)
                    x = h1[k2]["open"] if k2 is not None else c[-1]["close"]
                res.append((d * (x - e) - cost) / risk)
            if not skip:
                rows.append((c[i]["time"], p) + tuple(res))
            busy = jj if how == "SL" else jj
            i = busy if how == "SL" else jj
    return rows

def report(rows, label):
    print(f"== {label}: {len(rows)} add-on trades, base {round(sum(r[2] for r in rows),1)}R, {round(100*sum(r[2]>0 for r in rows)/len(rows),1)}% wins")
    rng = random.Random(9)
    for k, name in ((3, "CN1 close 1h before ANY red news"), (4, "CN2 close 1h before central-bank decisions")):
        diff = [r[k] - r[2] for r in rows]; changed = sum(abs(x) > 1e-9 for x in diff)
        boot = sum(sum(rng.choice(diff) for _ in diff) > 0 for _ in range(5000)) / 50
        h = [round(sum(x for r, x in zip(rows, diff) if (r[0] < SPLIT) == f), 1) for f in (True, False)]
        tot = round(sum(r[k] for r in rows), 1); wins = round(100 * sum(r[k] > 0 for r in rows) / len(rows), 1)
        ok = sum(diff) > 0 and boot >= 99 and all(x > 0 for x in h)
        print(f"{name}: total {tot}R ({wins}% wins), vs base {round(sum(diff),1)}R, trades changed {changed}, bootstrap improves {boot}%, improvement halves {h} -> {'PASS' if ok else 'FAIL'}")

if __name__ == "__main__":
    report(run("--fake" in sys.argv), "FAKE prices" if "--fake" in sys.argv else "real prices")
