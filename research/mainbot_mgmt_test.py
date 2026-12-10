#!/usr/bin/env python3
"""Forex signals 1: close-before-news, breakeven and half-profit test.
Rules: research/PREREGISTRATION_mainbot_news_mgmt.md.   python research/mainbot_mgmt_test.py [--fake]"""
import json
import os
import random
import sys
from bisect import bisect_left
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "research"))
import signals as S
import backtest as BT
import save_history as SH
import news_calendar as NC
import improvement_test as I

H = timedelta(hours=1)
START = datetime(2020, 2, 1, tzinfo=timezone.utc)
PROFS = ["low", "moderate", "focused"]
PAUSE = {"low": (2 * H, H), "moderate": (H, H / 2), "focused": (H, H / 2)}
RUNS = 1000


def any_in(news, a, b):
    j = bisect_left(news, a)
    return j < len(news) and news[j] <= b


def walk(pair, sig, hours, mode, news, rng=None):
    """Hour-by-hour exit. mode None | 'N' | 'BE' | 'HALF' | 'RAND'. Returns (R, exit_time)."""
    d = 1 if sig["direction"] == "BUY" else -1
    entry, sl0, tp = sig["entry"], sig["sl"], sig["tp"]
    risk = abs(entry - sl0)
    if risk <= 0:
        return None
    half = S.SPREAD_PIPS.get(pair, 0) * S.pip_size(pair) / 2
    created = S.from_iso(sig["created"])
    j0 = bisect_left(hours["t"], created)
    sl, managed, banked = sl0, False, None
    end = created + timedelta(hours=360)
    cut = None
    if mode == "RAND":
        n = bisect_left(hours["t"], end) - j0
        cut = j0 + rng.randrange(1, max(2, n))
    for j in range(j0, len(hours["c"])):
        h = hours["c"][j]
        if h["time"] >= end:
            break
        if j > j0 and ((mode == "N" and any_in(news, h["time"], h["time"] + 2 * H - timedelta(seconds=1)))
                       or (cut is not None and j == cut)):
            px = h["open"] - d * half
            return _r(d * (px - entry) / risk, banked), h["time"]
        if d == 1:
            hit_sl, hit_tp = h["low"] - half <= sl, h["high"] - half >= tp
        else:
            hit_sl, hit_tp = h["high"] + half >= sl, h["low"] + half <= tp
        if hit_sl:
            px = sl
            if managed and ((d == 1 and h["open"] - half < sl) or (d == -1 and h["open"] + half > sl)):
                px = h["open"] - d * half
            return _r(d * (px - entry) / risk, banked), h["time"]
        if hit_tp:
            return _r(d * (tp - entry) / risk, banked), h["time"]
        if mode in ("BE", "HALF") and not managed:
            fav = (h["high"] - half) if d == 1 else (h["low"] + half)
            if d * (fav - entry) >= risk:
                managed, sl = True, entry
                if mode == "HALF":
                    banked = 1.0
    if end > hours["c"][-1]["time"]:
        return None                                       # still open at the end of the data
    last = hours["c"][bisect_left(hours["t"], end) - 1]
    px = last["close"] - d * half
    return _r(d * (px - entry) / risk, banked), end


def _r(rest, banked):
    return rest if banked is None else 0.5 * banked + 0.5 * rest


def run(pair, ind, hours, prof, mode, news, t_end, rng=None):
    """Signals as the live bot (one trade at a time, news pause), exits by mode."""
    cand = ind["candles"]
    out, busy = [], None
    b4, af = PAUSE[prof]
    for i in range(BT.WARMUP, len(cand)):
        made = cand[i]["time"] + timedelta(hours=4)
        if made < START or made > t_end:
            continue
        if busy and made <= busy:
            continue
        sig, _ = S.evaluate(pair, ind, i, prof, True)
        if not sig:
            continue
        created = S.from_iso(sig["created"])
        if any_in(news, created - af, created + b4):       # news within [created-after, created+before]
            continue
        res = walk(pair, sig, hours, mode, news, rng)
        if res is None:
            continue
        r, t = res
        out.append((created, r))
        busy = t
    return out


def main():
    fake = "--fake" in sys.argv
    now = datetime.now(timezone.utc)
    ev = NC.load()
    news_end = ev[-1][0] - timedelta(days=10)
    data = {}
    for n, p in enumerate(S.PAIRS):
        h1 = S.clean_candles(p, SH.load(p))
        if fake:
            h1 = I.fake_h1(h1, 1300 + n)
        closed = S.build_candles(h1, 4, now)
        cur = {"USD"} if p == "XAU/USD" else set(p.split("/"))
        data[p] = (S.indicators(closed, 4), {"c": h1, "t": [h["time"] for h in h1]},
                   sorted({t for t, c, e in ev if c in cur}))
    out = {"generated": S.iso(now), "fake_prices": fake, "levels": {}}
    for prof in PROFS:
        res = {}
        for mode, t_end in (("N", news_end), ("BE", now), ("HALF", now)):
            base, new = [], []
            for p, (ind, hours, news) in data.items():
                base += [(p,) + x for x in run(p, ind, hours, prof, None, news, t_end)]
                new += [(p,) + x for x in run(p, ind, hours, prof, mode, news, t_end)]
            tb, tn = sum(x[2] for x in base), sum(x[2] for x in new)
            mid = START + (t_end - START) / 2
            h = lambda xs, a: sum(x[2] for x in xs if (x[1] < mid) == a)
            row = {"without": {"trades": len(base), "win_%": round(100 * sum(x[2] > 0 for x in base) / len(base), 1),
                               "total_R": round(tb, 1)},
                   "with": {"trades": len(new), "win_%": round(100 * sum(x[2] > 0 for x in new) / len(new), 1),
                            "total_R": round(tn, 1)},
                   "halves_without": [round(h(base, True), 1), round(h(base, False), 1)],
                   "halves_with": [round(h(new, True), 1), round(h(new, False), 1)]}
            better_halves = h(new, True) > h(base, True) and h(new, False) > h(base, False)
            if mode == "N":
                rng, beats = random.Random(3), 0
                # random-close benchmark: same signals, closed at a random hour (as many trades as the rule cuts)
                cut_ids, base_by = set(), {}
                for p, (ind, hours, news) in data.items():
                    a = run(p, ind, hours, prof, None, news, t_end)
                    base_by[p] = a
                    b = run(p, ind, hours, prof, "N", news, t_end)
                    bd = dict(a)
                    cut_ids |= {(p, t) for t, r in b if t in bd and abs(bd[t] - r) > 1e-9}
                for _ in range(200):
                    tot = 0.0
                    for p, (ind, hours, news) in data.items():
                        for t, r in base_by[p]:
                            if (p, t) in cut_ids:
                                sig_r = run_one_random(p, ind, hours, prof, t, news, rng)
                                tot += sig_r if sig_r is not None else r
                            else:
                                tot += r
                    beats += tn > tot
                row["trades_closed_before_news"] = len(cut_ids)
                row["beats_random_close_%"] = round(100 * beats / 200, 1)
                ok = tn > tb and better_halves and row["beats_random_close_%"] >= 99
            else:
                bm = {(x[0], x[1]): x[2] for x in base}
                diffs = [x[2] - bm[(x[0], x[1])] for x in new if (x[0], x[1]) in bm] or [0]
                rng = random.Random(9)
                pos = sum(sum(rng.choice(diffs) for _ in diffs) > 0 for _ in range(RUNS)) / RUNS
                row["bootstrap_positive_%"] = round(100 * pos, 1)
                ok = tn > tb and better_halves and pos >= 0.99
            row["PASS"] = ok
            res[mode] = row
            print(prof, mode, json.dumps(row))
        out["levels"][prof] = res
    path = os.path.join(ROOT, "research", "results", f"mainbot_mgmt_{now.strftime('%Y-%m-%d')}{'_FAKE' if fake else ''}.json")
    json.dump(out, open(path, "w"), indent=1, default=str)
    print("saved", path)


_SIG = {}


def run_one_random(p, ind, hours, prof, created, news, rng):
    """Re-walk the trade that starts at `created` with a random-hour close."""
    key = (p, prof, created)
    if key not in _SIG:
        cand = ind["candles"]
        for i in range(BT.WARMUP, len(cand)):
            if cand[i]["time"] + timedelta(hours=4) == created:
                _SIG[key] = S.evaluate(p, ind, i, prof, True)[0]
                break
        else:
            _SIG[key] = None
    sig = _SIG[key]
    if not sig:
        return None
    res = walk(p, sig, hours, "RAND", news, rng)
    return res[0] if res else None


if __name__ == "__main__":
    main()
