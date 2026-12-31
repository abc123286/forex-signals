#!/usr/bin/env python3
"""Batch 54 checks for CB1 (pre-Fed drift) and CB2 (post-decision follow-through): random-day controls, 2x spread, by year."""
import sys, os, json
import numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [ROOT, os.path.join(ROOT, "research")]
import batch16_search as B, batch52_eas as E, batch53_more as M, batch54_more as X
USDP = M.USDP; H = {p: E.bars(p, "h1") for p in USDP}; D = {p: M.bars(p, "d1") for p in USDP}
decs = X.decisions(); fed = [t for c, t in decs if c == "USD"]
alld = sorted(t for _, t in decs)


def cb1(times, cm=1.0):
    out = []
    for t in times:
        for p in USDP:
            sgn = 1 if not p.startswith("USD") else -1
            r = X.path_trade(H[p], D[p], p, t - pd.Timedelta(hours=24), t - pd.Timedelta(minutes=15), sgn, B.SPREAD[p] * B.pip(p) * cm)
            if r is not None: out.append((t, p, r))
    return out


def cb2(events, cm=1.0):
    out = []
    for c, t in events:
        for p in (USDP if c == "USD" else [X.CCY_PAIR[c]]):
            h, dly = H[p], D[p]
            post = h[h.index < (t + pd.Timedelta(minutes=60)).ceil("h")]; p0 = h[h.index <= t - pd.Timedelta(minutes=5)]
            a = dly.atr[dly.index < t]
            if len(post) == 0 or len(p0) == 0 or len(a) == 0 or not a.iloc[-1] > 0: continue
            mv = post.close.iloc[-1] - p0.open.iloc[-1]
            if abs(mv) < 0.3 * a.iloc[-1]: continue
            t_in = (t + pd.Timedelta(minutes=60)).ceil("h")
            r = X.path_trade(h, dly, p, t_in, t_in + pd.Timedelta(hours=24), np.sign(mv), B.SPREAD[p] * B.pip(p) * cm)
            if r is not None: out.append((t, p, r))
    return out


def far(t, lst, days=3):
    i = np.searchsorted(np.array(lst, dtype="datetime64[ns]"), np.datetime64(t.tz_convert(None)))
    near = [lst[j] for j in (i - 1, i) if 0 <= j < len(lst)]
    return all(abs(t - x) > pd.Timedelta(days=days) for x in near)


def random_times(base, rng, avoid):
    out = []
    for t in base:
        for _ in range(50):
            shift = int(rng.integers(-40, 41)) * 7   # same weekday & clock time, a different week (±40 weeks)
            c = t + pd.Timedelta(days=shift)
            if far(c, avoid) and c < pd.Timestamp("2026-12-20", tz="UTC"): out.append(c); break
    return out


def summarize(tr):
    r = np.array([x[2] for x in tr]); yrs = {}
    for t, p, v in tr: yrs[t.year] = yrs.get(t.year, 0) + v
    late = np.array([x[2] for x in tr if x[0] >= E.CUT_H])
    return dict(total=round(float(r.sum()), 1), n=len(r), late=round(float(late.sum()), 1),
                late_t=round(float(late.mean() / late.std(ddof=1) * np.sqrt(len(late))), 2),
                by_year={y: round(v, 1) for y, v in sorted(yrs.items())},
                years_positive=f"{sum(v > 0 for v in yrs.values())}/{len(yrs)}",
                since_2021=round(float(sum(v for y, v in yrs.items() if y >= 2021)), 1))


res = {}
alld_s = sorted(alld)
for lab, fn, base in (("CB1", lambda ts, cm=1.0: cb1(ts, cm), fed), ("CB2", None, None)):
    if lab == "CB1":
        real = cb1(fed); res["CB1"] = summarize(real); res["CB1"]["two_x_spread"] = summarize(cb1(fed, 2.0))
        res["CB1"]["no_gold"] = round(sum(x[2] for x in real if x[1] != "XAU/USD"), 1)
        rnd = []
        for sd in range(100):
            rng = np.random.default_rng(sd); rnd.append(sum(x[2] for x in cb1(random_times(fed, rng, alld_s))))
    else:
        real = cb2(decs); res["CB2"] = summarize(real); res["CB2"]["two_x_spread"] = summarize(cb2(decs, 2.0))
        rnd = []
        for sd in range(100):
            rng = np.random.default_rng(sd); ev = []
            for c, t in decs:
                rt = random_times([t], rng, alld_s)
                if rt: ev.append((c, rt[0]))
            rnd.append(sum(x[2] for x in cb2(ev)))
    rnd = np.array(rnd)
    res[lab]["random_control"] = dict(median=round(float(np.median(rnd)), 1), p95=round(float(np.percentile(rnd, 95)), 1),
                                      max=round(float(rnd.max()), 1), beats_pct=float((res[lab]["total"] > rnd).mean() * 100))
    print(lab, json.dumps(res[lab]), flush=True)
    json.dump(res, open(os.path.join(ROOT, "research/results/batch54_checks_2027-01-01.json"), "w"), indent=1, default=str)
