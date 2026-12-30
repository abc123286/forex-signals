#!/usr/bin/env python3
"""Batch 53 checks on D3 (month-end, SPY month-to-date -> USD direction): random-day control, 2x spread, by year, by market."""
import sys, os, json, math
import numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ROOT, "research"))
import batch16_search as B, batch52_eas as E, batch53_more as M
L_ = pd.read_csv(os.path.join(ROOT, "research/data/long_daily.csv.gz")); s = L_[L_.symbol == "SPY"]
SPY = pd.Series(s.close.values.astype(float), index=pd.to_datetime(s.date))
PREP = {}


def prep(p):
    if p in PREP: return PREP[p]
    h = E.bars(p, "h1"); dly = M.bars(p, "d1")
    lon = h.index.tz_convert("Europe/London"); days = pd.DatetimeIndex(sorted(set(lon.normalize().tz_localize(None))))
    days = days[days.day_of_week < 5]
    months = [g for _, g in pd.Series(days, index=days).groupby([days.year, days.month]) if len(g) >= 10]
    PREP[p] = (h, dly, months); return PREP[p]


def trades(p, pick=None, cost_mult=1.0, rng=None):
    h, dly, months = prep(p); usd_base = p.startswith("USD"); out = []; cost = B.SPREAD[p] * B.pip(p) * cost_mult
    hi = h.index.values; O, Hh, Ll, Cc = h.open.values, h.high.values, h.low.values, h.close.values
    for g in months:
        k = len(g) - 2 if rng is None else int(rng.integers(3, len(g) - 4))   # random window away from month end
        d2, d1 = g.iloc[k], g.iloc[k + 1]
        t_in = pd.Timestamp(d2).tz_localize("Europe/London") + pd.Timedelta(hours=8)
        t_out = pd.Timestamp(d1).tz_localize("Europe/London") + pd.Timedelta(hours=16)
        a0 = np.searchsorted(hi, pd.Timestamp(g.iloc[0]).tz_localize("Europe/London").tz_convert("UTC").to_datetime64())
        i0 = np.searchsorted(hi, t_in.tz_convert("UTC").to_datetime64()); i1 = np.searchsorted(hi, t_out.tz_convert("UTC").to_datetime64())
        if a0 == 0 or i1 - i0 < 10: continue
        sp0 = SPY[SPY.index < pd.Timestamp(g.iloc[0])]; sp1 = SPY[SPY.index < pd.Timestamp(d2)]
        if len(sp0) == 0 or len(sp1) == 0: continue
        usd_dir = -np.sign(sp1.iloc[-1] / sp0.iloc[-1] - 1)
        if usd_dir == 0: continue
        sgn = usd_dir * (1 if usd_base else -1)
        a = dly.atr[dly.index < t_in]
        if len(a) == 0 or not a.iloc[-1] > 0: continue
        a = a.iloc[-1]; e = O[i0]; sl = e - sgn * a; px = None
        for j in range(i0, i1):
            if (sgn > 0 and Ll[j] <= sl) or (sgn < 0 and Hh[j] >= sl): px = sl; break
        if px is None: px = Cc[i1 - 1]
        out.append((t_in, (sgn * (px - e) - cost) / a))
    return out


res = {}
real = {p: trades(p) for p in M.USDP}
allr = [r for p in M.USDP for _, r in real[p]]
res["real_total_R"] = round(sum(allr), 1); print("real total", res["real_total_R"], flush=True)
# by year and market
by = {}
for p in M.USDP:
    for t, r in real[p]: by.setdefault(t.year, []).append(r)
res["by_year"] = {y: round(sum(v), 1) for y, v in sorted(by.items())}
res["years_positive"] = f"{sum(1 for v in by.values() if sum(v) > 0)}/{len(by)}"
res["by_market_all"] = {p: round(sum(r for _, r in real[p]), 1) for p in M.USDP}
print(json.dumps(res, default=str), flush=True)
# 2x spread
r2 = E.evaluate("D3_2x_spread", lambda p: trades(p, cost_mult=2.0), E.CUT_H, markets=M.USDP)
res["two_x_spread"] = r2["POOLED"]
# random windows
rnd = []
for sd in range(100):
    rng = np.random.default_rng(sd)
    rnd.append(sum(r for p in M.USDP for _, r in trades(p, rng=rng)))
rnd = np.array(rnd)
res["random_window"] = dict(median=round(float(np.median(rnd)), 1), p95=round(float(np.percentile(rnd, 95)), 1),
                            max=round(float(rnd.max()), 1), real_beats_pct=float((res["real_total_R"] > rnd).mean() * 100))
print("random", res["random_window"], flush=True)
json.dump(res, open(os.path.join(ROOT, "research/results/batch53_D3_checks_2026-12-31.json"), "w"), indent=1, default=str)
