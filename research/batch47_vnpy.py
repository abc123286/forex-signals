#!/usr/bin/env python3
"""Batch 47: vn.py built-in CTA strategies on 5-minute forex/gold bars (numba). See PREREGISTRATION_batch47.md"""
import sys, os, json, math
import numpy as np, pandas as pd, talib
from numba import njit
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "research"))
import batch16_search as B
P = ["XAU/USD", "EUR/USD", "GBP/USD", "USD/JPY", "AUD/USD", "NZD/USD", "USD/CAD", "USD/CHF", "EUR/GBP", "EUR/JPY"]
CUT = "2020-01-01"


def load(p, minutes):
    d = pd.read_csv(os.path.join(ROOT, f"research/data/mt5_m5v/{p.replace('/', '')}_5m.csv.gz"))
    d.index = pd.to_datetime(d.time, utc=True); d = d[["open", "high", "low", "close"]]
    if minutes != 5:
        d = d.resample(f"{minutes}min", label="left", closed="left").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    return d


@njit(cache=True)
def fill_stop_buy(o, h, stop):            # returns fill price or nan
    if h >= stop: return max(o, stop)
    return np.nan


@njit(cache=True)
def fill_stop_sell(o, l, stop):
    if l <= stop: return min(o, stop)
    return np.nan


@njit(cache=True)
def sim_trailing(o, h, l, c, enter_long, enter_short, trail_pct, oco_up, oco_dn, mode, cost):
    """mode 0 = AtrRsi (market entry at next open from enter_* flags, % trailing stop)
       mode 1 = KingKeltner (OCO stop entries at oco_up/oco_dn, % trailing stop)
       mode 2 = BollChannel (stop entry at oco_up if enter_long / oco_dn if enter_short; stop = best -/+ trail_pct (ATR x mult))"""
    n = len(c); eq = np.zeros(n); pos = 0; cash = 0.0; hi = 0.0; lo = 0.0; stop = 0.0
    for i in range(1, n):
        # orders decided at bar i-1 close act during bar i
        if pos == 0:
            if mode == 0:
                if enter_long[i - 1]: pos = 1; cash -= o[i] + cost; hi = h[i - 1]; lo = l[i - 1]
                elif enter_short[i - 1]: pos = -1; cash += o[i] - cost; hi = h[i - 1]; lo = l[i - 1]
            elif mode == 1:
                if not np.isnan(oco_up[i - 1]):
                    fb = fill_stop_buy(o[i], h[i], oco_up[i - 1]); fs = fill_stop_sell(o[i], l[i], oco_dn[i - 1])
                    if not np.isnan(fb): pos = 1; cash -= fb + cost; hi = h[i - 1]; lo = l[i - 1]
                    elif not np.isnan(fs): pos = -1; cash += fs - cost; hi = h[i - 1]; lo = l[i - 1]
            else:
                if enter_long[i - 1] and not np.isnan(oco_up[i - 1]):
                    fb = fill_stop_buy(o[i], h[i], oco_up[i - 1])
                    if not np.isnan(fb): pos = 1; cash -= fb + cost; hi = h[i - 1]; lo = l[i - 1]
                elif enter_short[i - 1] and not np.isnan(oco_dn[i - 1]):
                    fs = fill_stop_sell(o[i], l[i], oco_dn[i - 1])
                    if not np.isnan(fs): pos = -1; cash += fs - cost; hi = h[i - 1]; lo = l[i - 1]
        elif pos == 1:
            f = fill_stop_sell(o[i], l[i], stop)
            if not np.isnan(f): pos = 0; cash += f - cost
        else:
            f = fill_stop_buy(o[i], h[i], stop)
            if not np.isnan(f): pos = 0; cash -= f + cost
        # bar i close: update trailing values and next stop
        if pos == 1:
            hi = max(hi, h[i]); lo = l[i]
            stop = hi * (1 - trail_pct[i] / 100) if mode < 2 else hi - trail_pct[i]
        elif pos == -1:
            lo = min(lo, l[i]); hi = h[i]
            stop = lo * (1 + trail_pct[i] / 100) if mode < 2 else lo + trail_pct[i]
        eq[i] = cash + pos * c[i]
    return eq


@njit(cache=True)
def sim_target(o, c, target, cost):
    """target position decided at bar close, traded at the next open"""
    n = len(c); eq = np.zeros(n); pos = 0.0; cash = 0.0
    for i in range(1, n):
        t = target[i - 1]
        if t != pos:
            cash -= (t - pos) * o[i] + abs(t - pos) * cost; pos = t
        eq[i] = cash + pos * c[i]
    return eq


@njit(cache=True)
def sim_close_reverse(c, target, cost):
    """DoubleMa: reversals executed at the signal bar's close"""
    n = len(c); eq = np.zeros(n); pos = 0.0; cash = 0.0
    for i in range(n):
        t = target[i]
        if t != pos:
            cash -= (t - pos) * c[i] + abs(t - pos) * cost; pos = t
        eq[i] = cash + pos * c[i]
    return eq


@njit(cache=True)
def sim_turtle(o, h, l, c, up20, dn20, up10, dn10, atr, cost):
    """as vn.py: orders are placed at a bar's close from the position at that close; exits only for a position that
    was already open at the previous close (no same-bar entry and exit); extra units every 0.5 ATR, up to 4."""
    n = len(c); eq = np.zeros(n); pos = 0; cash = 0.0
    eu = 0.0; ed = 0.0; a = 0.0; lstop = 0.0; sstop = 0.0
    for i in range(1, n):
        j = i - 1
        if np.isnan(up20[j]) or np.isnan(atr[j]) or np.isnan(dn10[j]):
            eq[i] = cash + pos * c[i]; continue
        p0 = pos
        if p0 == 0:
            eu = up20[j]; ed = dn20[j]; a = atr[j]; lstop = 0.0; sstop = 0.0
        if p0 > 0:                                           # exit stop first, then pyramid adds
            sp = max(lstop, dn10[j]); f = fill_stop_sell(o[i], l[i], sp)
            if not np.isnan(f):
                cash += pos * (f - cost); pos = 0; eq[i] = cash; continue
        elif p0 < 0:
            cp = min(sstop, up10[j]); f = fill_stop_buy(o[i], h[i], cp)
            if not np.isnan(f):
                cash -= (-pos) * (f + cost); pos = 0; eq[i] = cash; continue
        if p0 >= 0:
            for k in range(4):
                if pos >= 4 or pos > k: continue
                f = fill_stop_buy(o[i], h[i], eu + 0.5 * a * k)
                if not np.isnan(f): pos += 1; cash -= f + cost; lstop = f - 2 * a
        if p0 <= 0 and pos <= 0:
            for k in range(4):
                if -pos >= 4 or -pos > k: continue
                f = fill_stop_sell(o[i], l[i], ed - 0.5 * a * k)
                if not np.isnan(f): pos -= 1; cash += f - cost; sstop = f + 2 * a
        eq[i] = cash + pos * c[i]
    return eq


def daily_R(idx, eq, d_atr):
    s = pd.Series(eq, index=idx); day = (s.index + pd.Timedelta(hours=3)).normalize()
    e = s.groupby(day).last(); pnl = e.diff().dropna()
    a = d_atr.reindex(pnl.index).shift(1)
    return (pnl / a).dropna()


def daily_atr(p):
    d = load(p, 5); day = (d.index + pd.Timedelta(hours=3)).normalize()
    g = d.groupby(day).agg({"high": "max", "low": "min", "close": "last"})
    return pd.Series(talib.ATR(g.high.values, g.low.values, g.close.values, 14), index=g.index)


def run(name, p):
    cost = B.SPREAD[p] * B.pip(p) / 2
    if name == "S2":
        d = load(p, 15)
    else:
        d = load(p, 5)
    o, h, l, c = (d[x].values.astype(np.float64) for x in ["open", "high", "low", "close"])
    nanarr = np.full(len(c), np.nan); F = np.zeros(len(c), np.bool_)
    if name == "S1":
        atr = talib.ATR(h, l, c, 22); atr_ma = pd.Series(atr).rolling(10).mean().values; rsi = talib.RSI(c, 5)
        go = (atr > atr_ma)
        eq = sim_trailing(o, h, l, c, go & (rsi > 66), go & (rsi < 34), np.full(len(c), 0.8), nanarr, nanarr, 0, cost)
    elif name == "S2":
        mid = talib.SMA(c, 18); sd = talib.STDDEV(c, 18, 1); up, dn = mid + 3.4 * sd, mid - 3.4 * sd
        cci = talib.CCI(h, l, c, 10); atr = talib.ATR(h, l, c, 30)
        eq = sim_trailing(o, h, l, c, cci > 0, cci < 0, np.nan_to_num(atr * 5.2, nan=1e9), up, dn, 2, cost)
    elif name == "S3":
        f, s = talib.SMA(c, 10), talib.SMA(c, 20); pos = np.zeros(len(c)); cur = 0.0
        for i in range(1, len(c)):
            if f[i] > s[i] and f[i - 1] < s[i - 1]: cur = 1.0
            elif f[i] < s[i] and f[i - 1] > s[i - 1]: cur = -1.0
            pos[i] = cur
        eq = sim_close_reverse(c, pos, cost)
    elif name == "S4":
        mid = talib.SMA(c, 11); atr = talib.ATR(h, l, c, 11)
        eq = sim_trailing(o, h, l, c, F, F, np.full(len(c), 0.8), mid + 1.6 * atr, mid - 1.6 * atr, 1, cost)
    elif name == "S5":
        rsi = talib.RSI(c, 14); cci = talib.CCI(h, l, c, 30); f, s = talib.SMA(c, 5), talib.SMA(c, 20)
        t = (np.where(rsi >= 70, 1, np.where(rsi <= 30, -1, 0)) + np.where(cci >= 10, 1, np.where(cci <= -10, -1, 0)) +
             np.where(np.isnan(s), 0, np.where(f > s, 1, np.where(f < s, -1, 0)))).astype(np.float64)
        eq = sim_target(o, c, t, cost)
    elif name == "S6":
        d15 = load(p, 15); f15, s15 = talib.SMA(d15.close.values, 5), talib.SMA(d15.close.values, 20)
        tr = pd.Series(np.where(np.isnan(s15), 0, np.where(f15 > s15, 1, -1)), index=d15.index + pd.Timedelta(minutes=15))
        trend = tr.reindex(d.index, method="ffill").fillna(0).values       # only completed 15-min bars
        rsi = talib.RSI(c, 14); t = np.zeros(len(c)); cur = 0.0
        for i in range(len(c)):
            if trend[i] == 0 or np.isnan(rsi[i]): t[i] = cur; continue
            if cur == 0:
                if trend[i] > 0 and rsi[i] >= 70: cur = 1.0
                elif trend[i] < 0 and rsi[i] <= 30: cur = -1.0
            elif cur > 0 and (trend[i] < 0 or rsi[i] < 50): cur = 0.0
            elif cur < 0 and (trend[i] > 0 or rsi[i] > 50): cur = 0.0
            t[i] = cur
        eq = sim_target(o, c, t, cost)
    elif name == "S7":
        eq = sim_turtle(o, h, l, c, talib.MAX(h, 20), talib.MIN(l, 20), talib.MAX(h, 10), talib.MIN(l, 10), talib.ATR(h, l, c, 20), cost)
    return daily_R(d.index, eq, DATR[p])


def summ(r):
    r = np.asarray(r)
    if len(r) < 3: return dict(days=int(len(r)))
    return dict(days=int(len(r)), R=round(float(r.sum()), 1), t=round(float(r.mean() / r.std(ddof=1) * math.sqrt(len(r))), 2))


DATR = {p: daily_atr(p) for p in P}
res = {}
for name in (sys.argv[1].split(",") if len(sys.argv) > 1 else ["S1", "S2", "S3", "S4", "S5", "S6", "S7"]):
    res[name] = {}; old, new = [], []
    for p in P:
        r = run(name, p); o_ = r[r.index < CUT]; n_ = r[r.index >= CUT]; old += list(o_); new += list(n_)
        res[name][p] = {"2014-2019": summ(o_), "2020-2026": summ(n_)}
    pos = sum(1 for p in P if res[name][p]["2020-2026"].get("R", 0) > 0)
    PO = {"2014-2019": summ(old), "2020-2026": summ(new), "markets_positive_2020_2026": pos}
    PO["passes"] = bool(PO["2020-2026"]["t"] >= 2 and pos >= 6 and PO["2014-2019"]["R"] > 0)
    res[name]["POOLED"] = PO; print(name, json.dumps(PO), flush=True)
out = os.path.join(ROOT, "research/results/batch47_vnpy_2026-12-29.json")
old = json.load(open(out)) if os.path.exists(out) else {}
old.update(res); json.dump(old, open(out, "w"), indent=1)
