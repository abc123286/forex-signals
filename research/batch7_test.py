#!/usr/bin/env python3
"""Batch 7: currency momentum ranking (monthly) + London open breakout. Rules: PREREGISTRATION_batch7.md
    python research/batch7_test.py [--fake]"""
import json, os, random, sys
from datetime import datetime, timedelta, timezone
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "research")]
import batch6_test as T, save_history as SH, signals as S, smc_batch_test as B, improvement_test as I

SPLIT = datetime(2023, 4, 10, tzinfo=timezone.utc)
CCY = {"EUR": ("EUR/USD", 1), "GBP": ("GBP/USD", 1), "AUD": ("AUD/USD", 1), "NZD": ("NZD/USD", 1),
       "JPY": ("USD/JPY", -1), "CAD": ("USD/CAD", -1), "CHF": ("USD/CHF", -1)}
RUNS = 5000


def daily_walk(dly, i_entry, i_end, d, stop):
    """Daily path from entry day to the exit day's close. Returns exit price."""
    for k in range(i_entry, i_end + 1):
        c = dly[k]
        if k > i_entry and ((d == 1 and c["open"] <= stop) or (d == -1 and c["open"] >= stop)):
            return c["open"]
        if (d == 1 and c["low"] <= stop) or (d == -1 and c["high"] >= stop):
            return stop
    return dly[i_end]["close"]


# ---------------------------------------------------------------- A. momentum
def momentum(h1s, lb):
    D = {c: T.daily(h1s[p]) for c, (p, s) in CCY.items()}
    A = {c: T.atr20(D[c]) for c in CCY}
    # common month-end dates (last daily candle of each month present in all series)
    idx = {c: {x["time"].date(): i for i, x in enumerate(D[c])} for c in CCY}
    days = sorted(set.intersection(*[set(v) for v in idx.values()]))
    days = [d for d in days if d.weekday() < 5]
    ends = [d for k, d in enumerate(days) if k + 1 == len(days) or days[k + 1].month != d.month]
    months = []      # each: (t_entry, {ccy: (score, R_long, R_short)})
    for m in range(lb, len(ends) - 1):
        e0, e_back, e1 = ends[m], ends[m - lb], ends[m + 1]
        row = {}
        for c, (p, sgn) in CCY.items():
            dl, ix = D[c], idx[c]
            close0, closeb = dl[ix[e0]]["close"], dl[ix[e_back]]["close"]
            score = sgn * (close0 / closeb - 1)          # currency return vs USD
            ie = ix[e0] + 1
            while ie < len(dl) and dl[ie]["time"].weekday() >= 5:
                ie += 1
            iend = ix[e1]
            a = A[c][ix[e0]]
            if ie > iend or a is None:
                row = None; break
            e = dl[ie]["open"]; risk = 2.5 * a; cost = T.SPREAD[p] * S.pip_size(p)
            res = []
            for side in (1, -1):                         # currency long / short
                d = side * sgn
                x = daily_walk(dl, ie, iend, d, e - d * risk)
                res.append((d * (x - e) - cost) / risk)
            row[c] = (score, res[0], res[1])
        if row:
            row["USD"] = (0.0, 0.0, 0.0)
            months.append((datetime.combine(e0, datetime.min.time(), tzinfo=timezone.utc), row))
    return months


def momentum_score(months, order_fn):
    tot, h1_, h2_, legs = 0, 0, 0, []
    for t, row in months:
        rank = order_fn(row)                 # list of ccys, strongest first
        r = sum(row[c][1] for c in rank[:2]) + sum(row[c][2] for c in rank[-2:])
        legs += [row[c][1] for c in rank[:2] if c != "USD"] + [row[c][2] for c in rank[-2:] if c != "USD"]
        tot += r; h1_ += r if t < SPLIT else 0; h2_ += r if t >= SPLIT else 0
    return tot, h1_, h2_, legs


def eval_momentum(months):
    real_order = lambda row: sorted(row, key=lambda c: -row[c][0])
    tot, h1_, h2_, legs = momentum_score(months, real_order)
    rng = random.Random(7); beats = 0
    for _ in range(RUNS):
        beats += tot > momentum_score(months, lambda row: rng.sample(list(row), len(row)))[0]
    real_legs = [x for x in legs if x != 0.0]
    out = {"months": len(months), "trades": len(real_legs), "win_%": round(100 * sum(x > 0 for x in real_legs) / len(real_legs), 1),
           "total_R": round(tot, 1), "halves (unseen 2020-23, 2023-26)": [round(h1_, 1), round(h2_, 1)],
           "beats_random_%": round(100 * beats / RUNS, 1), "worst_trade_R": round(min(real_legs), 2)}
    out["PASS"] = out["beats_random_%"] >= 99.5 and h1_ > 0 and h2_ > 0
    return out


# ---------------------------------------------------------------- B. London breakout
def sim_h(hours, end_px, e, d, sl, tp):
    for h in hours:
        if (d == 1 and h["open"] <= sl) or (d == -1 and h["open"] >= sl):
            return h["open"]
        if (d == 1 and h["low"] <= sl) or (d == -1 and h["high"] >= sl):
            return sl
        if (d == 1 and h["high"] >= tp) or (d == -1 and h["low"] <= tp):
            return tp
    return end_px


def london(h1s, tp_r):
    out = []
    for p in B.PAIRS:
        h1 = h1s[p]; pip = S.pip_size(p); cost = T.SPREAD[p] * pip
        dly = T.daily(h1); atr = T.atr20(dly); didx = {c["time"].date(): i for i, c in enumerate(dly)}
        byday = {}
        for i, h in enumerate(h1):
            byday.setdefault(h["time"].date(), []).append(i)
        for day, ids in byday.items():
            if day.weekday() >= 5 or day not in didx:
                continue
            di = didx[day]
            a = atr[di - 1] if di > 0 else None
            if a is None or h1[ids[0]]["time"] < T.START:
                continue
            asia = [h1[i] for i in ids if h1[i]["time"].hour < 7]
            if len(asia) < 6:
                continue
            hi, lo = max(x["high"] for x in asia), min(x["low"] for x in asia)
            rng_w = hi - lo
            if rng_w <= 0 or rng_w > a:
                continue
            trade = None
            for i in ids:
                h = h1[i]
                if not (7 <= h["time"].hour <= 11) or i + 1 >= len(h1):
                    continue
                d = 1 if h["close"] > hi else -1 if h["close"] < lo else 0
                if d:
                    e = h1[i + 1]["open"]
                    lvl = hi if d == 1 else lo
                    if d * (e - lvl) > rng_w / 2:
                        break                    # already ran too far
                    trade = (i + 1, d, e)
                    break
            if not trade:
                continue
            ie, d, e = trade
            end_i = next((k for k in ids if h1[k]["time"].hour >= 16), None)
            if end_i is None or end_i <= ie:
                continue
            res = []
            for dd in (d, -d):
                sl = lo if dd == 1 else hi                 # other side of the range
                if dd != d:                                 # opposite trade: mirror stop distance
                    sl = e - dd * abs(e - (lo if d == 1 else hi))
                risk = abs(e - sl)
                if risk <= 0:
                    res = None; break
                tp = e + dd * tp_r * risk
                x = sim_h(h1[ie:end_i], h1[end_i]["open"], e, dd, sl, tp)
                res.append((dd * (x - e) - cost) / risk)
            if res:
                out.append((h1[ie]["time"], p, res[0], res[1]))
    return out


def main():
    fake = "--fake" in sys.argv
    now = datetime.now(timezone.utc)
    h1s = {p: SH.load(p) for p in SH.PAIRS}
    if fake:
        h1s = {p: I.fake_h1(h, 1900 + n) for n, (p, h) in enumerate(h1s.items())}
    R = {"generated": S.iso(now), "fake_prices": fake}
    for lb in (1, 3):
        R[f"M{lb} momentum, look-back {lb} month(s)"] = r = eval_momentum(momentum(h1s, lb)); print(f"M{lb}", r, flush=True)
    for name, tp in (("L1 London breakout, TP 1R", 1.0), ("L2 London breakout, TP 2R", 2.0)):
        R[name] = r = T.summarize(london(h1s, tp), 10, 6); print(name, r, flush=True)
    path = os.path.join(ROOT, "research", "results", f"batch7_{now:%Y-%m-%d}{'_FAKE' if fake else ''}.json")
    json.dump(R, open(path, "w"), indent=1, default=str); print("saved", path)


if __name__ == "__main__":
    main()
