#!/usr/bin/env python3
"""Batch 44: je-suis-tm/quant-trading strategies + Big Mac currency value. See PREREGISTRATION_batch44.md"""
import sys, os, json, math
import numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "research"))
import batch16_search as B
from batch35_spm_agents import daily, P
CUT = pd.Timestamp("2015-01-01", tz="UTC")


def summ(r):
    r = np.array(r)
    if len(r) < 3: return dict(n=int(len(r)))
    return dict(n=int(len(r)), R=round(float(r.sum()), 1), avgR=round(float(r.mean()), 3),
                t=round(float(r.mean() / r.std(ddof=1) * math.sqrt(len(r))), 2), win_pct=round(float((r > 0).mean() * 100), 1))


def from_pos(b, pos, cost):
    C, A, ix = b.close.values, b.atr.values, b.index; out = []; cur = 0; e = None
    for i in range(len(C)):
        p = int(pos[i]) if not np.isnan(pos[i]) else 0
        if p != cur:
            if cur != 0: out.append((ix[e], (cur * (C[i] - C[e]) - cost) / A[e]))
            cur = p; e = i if p != 0 else None
    return out


def sma(x, n): return pd.Series(x).rolling(n).mean().values


def psar(h, l, af0=0.02, afmax=0.2):
    n = len(h); sar = np.zeros(n); up = True; ep = h[0]; af = af0; sar[0] = l[0]
    for i in range(1, n):
        s = sar[i - 1] + af * (ep - sar[i - 1])
        if up:
            s = min(s, l[i - 1], l[i - 2] if i > 1 else l[i - 1])
            if l[i] < s: up, s, ep, af = False, ep, l[i], af0
            elif h[i] > ep: ep, af = h[i], min(af + af0, afmax)
        else:
            s = max(s, h[i - 1], h[i - 2] if i > 1 else h[i - 1])
            if h[i] > s: up, s, ep, af = True, ep, h[i], af0
            elif l[i] < ep: ep, af = l[i], min(af + af0, afmax)
        sar[i] = s
    return sar


def rsi(c, n=14):
    d = np.diff(c, prepend=c[0]); up = pd.Series(np.maximum(d, 0)).ewm(alpha=1 / n, adjust=False).mean()
    dn = pd.Series(np.maximum(-d, 0)).ewm(alpha=1 / n, adjust=False).mean()
    return (100 - 100 / (1 + up / dn.replace(0, np.nan))).fillna(50).values


def strat(name, b, cost):
    O, H, L, C = b.open.values, b.high.values, b.low.values, b.close.values
    if name in ("A1", "A1s"):
        f, s = sma(C, 12), sma(C, 26); pos = np.where(np.isnan(s), 0, np.where(f >= s, 1, -1 if name == "A1s" else 0)); return from_pos(b, pos, cost)
    if name in ("A2", "A2s"):
        m = (H + L) / 2; f, s = sma(m, 5), sma(m, 34); pos = np.where(np.isnan(s), 0, np.where(f > s, 1, -1 if name == "A2s" else 0)); return from_pos(b, pos, cost)
    if name in ("A4", "A4s"):
        sar = psar(H, L); pos = np.where(sar < C, 1, -1 if name == "A4s" else 0); pos[:5] = 0; return from_pos(b, pos, cost)
    if name == "A6":
        r = rsi(C); pos = np.where(r < 30, 1, np.where(r > 70, -1, 0)); pos[:15] = 0; return from_pos(b, pos, cost)
    if name == "A3":
        hc = (O + H + L + C) / 4; ho = np.zeros(len(C)); ho[0] = (O[0] + C[0]) / 2
        for i in range(1, len(C)): ho[i] = (ho[i - 1] + hc[i - 1]) / 2
        hh = np.maximum.reduce([H, ho, hc]); hl = np.minimum.reduce([L, ho, hc]); pos = np.zeros(len(C)); cur = 0
        for n in range(1, len(C)):
            buy = ho[n] > hc[n] and ho[n] >= hh[n] and abs(ho[n] - hc[n]) > abs(ho[n - 1] - hc[n - 1]) and ho[n - 1] > hc[n - 1]
            sell = ho[n] < hc[n] and ho[n] <= hl[n] and ho[n - 1] < hc[n - 1]
            if cur == 0 and buy: cur = 1
            elif cur == 1 and sell: cur = 0
            pos[n] = cur
        return from_pos(b, pos, cost)
    if name == "A5":
        body = O - C; mb = pd.Series(body).expanding().mean().abs().values; out = []; A = b.atr.values; ix = b.index; i = 2
        while i < len(C) - 2:
            ok = (O[i] >= C[i] and (C[i] - L[i]) < 0.2 * abs(C[i] - O[i]) and abs(O[i] - C[i]) < mb[i] * 0.5 and
                  (H[i] - O[i]) >= 2 * (O[i] - C[i]) and C[i] >= C[i - 1] and C[i - 1] >= C[i - 2] and H[i + 1] <= H[i] and C[i + 1] <= C[i])
            if not ok: i += 1; continue
            e = i + 1; j = e
            for k, j in enumerate(range(e + 1, len(C)), 1):
                if abs(C[j] / C[e] - 1) > 0.05 or k >= 7: break
            out.append((ix[e], (-(C[j] - C[e]) - cost) / A[e])); i = j + 1
        return out
    raise ValueError(name)


def dual_thrust(p, cost, A_daily):
    d = pd.read_csv(os.path.join(ROOT, f"research/data/combined/{p.replace('/', '')}_1h.csv.gz"))
    d.index = pd.to_datetime(d.time, utc=True); d = d[d.index.dayofweek < 5]
    day = d.index.normalize(); g = d.groupby(day).agg(high=("high", "max"), low=("low", "min"), close=("close", "last"))
    rng = np.maximum(g.high.rolling(5).max() - g.close.rolling(5).min(), g.close.rolling(5).max() - g.low.rolling(5).min()).shift(1)
    atr = A_daily.reindex(g.index, method="ffill"); out = []
    for dd, bars in d.groupby(day):
        r = rng.get(dd); a = atr.get(dd)
        if r is None or np.isnan(r) or a is None or np.isnan(a): continue
        s = bars[(bars.index.hour >= 3) & (bars.index.hour < 12)]
        if len(s) < 3 or s.index[0].hour != 3: continue
        up, lo = s.open.iloc[0] + 0.5 * r, s.open.iloc[0] - 0.5 * r; pos = 0; e = None; flips = 0
        for t, c in zip(s.index, s.close.values):
            if pos == 0 and c > up: pos, e = 1, c
            elif pos == 0 and c < lo: pos, e = -1, c
            elif pos == 1 and c < lo and flips == 0: out.append((t, (c - e - cost) / a)); pos, e, flips = -1, c, 1
            elif pos == -1 and c > up and flips == 0: out.append((t, (e - c - cost) / a)); pos, e, flips = 1, c, 1
        if pos: c = s.close.values[-1]; out.append((dd, (pos * (c - e) - cost) / a))
    return out


res = {}; D = {p: daily(p) for p in P}
for name in ["A1", "A1s", "A2", "A2s", "A3", "A4", "A4s", "A5", "A6", "A7"]:
    res[name] = {}; old, new = [], []
    for p in P:
        cost = B.SPREAD[p] * B.pip(p)
        t = dual_thrust(p, cost, D[p].atr) if name == "A7" else strat(name, D[p], cost)
        o = [r for x, r in t if pd.Timestamp(x) < CUT]; n = [r for x, r in t if pd.Timestamp(x) >= CUT]
        old += o; new += n; res[name][p] = {"2004-2014": summ(o), "2015-2026": summ(n)}
    pos = sum(1 for p in P if res[name][p]["2015-2026"].get("R", 0) > 0)
    P_ = {"2004-2014": summ(old), "2015-2026": summ(new), "markets_positive_2015_2026": pos}
    P_["passes"] = bool(P_["2015-2026"].get("t", 0) >= 2 and pos >= 6 and P_["2004-2014"].get("R", 0) > 0)
    res[name]["POOLED"] = P_; print(name, json.dumps(P_), flush=True)

# ---------------- B) Big Mac currency value ----------------
bm = pd.read_csv("/home/claude/gh_src/big-mac-data/output-data/big-mac-raw-index.csv")
ISO = {"EUZ": ("EUR/USD", 1), "GBR": ("GBP/USD", 1), "AUS": ("AUD/USD", 1), "NZL": ("NZD/USD", 1),
       "JPN": ("USD/JPY", -1), "CAN": ("USD/CAD", -1), "CHE": ("USD/CHF", -1)}
bm = bm[bm.iso_a3.isin(ISO)]; dates = sorted(bm.date.unique()); rows = []
for k, dt in enumerate(dates):
    start = (pd.Timestamp(dt) + pd.offsets.MonthBegin(1)).tz_localize("UTC")
    end = (pd.Timestamp(dates[k + 1]) + pd.offsets.MonthBegin(1)).tz_localize("UTC") if k + 1 < len(dates) else pd.Timestamp("2026-12-24", tz="UTC")
    snap = bm[bm.date == dt].set_index("iso_a3").USD.sort_values()          # most negative = most undervalued vs USD
    picks = [(c, 1) for c in snap.index[:2]] + [(c, -1) for c in snap.index[-2:]]
    for c, d in picks:
        pair, orient = ISO[c]; b = D[pair]; s = b[(b.index >= start) & (b.index < end)]
        if len(s) < 20: continue
        e, x = s.close.iloc[0], s.close.iloc[-1]; cost = B.SPREAD[pair] * B.pip(pair)
        pct = d * orient * (x / e - 1) - cost / e
        unit = 10 * s.atr.iloc[0] / e
        rows.append(dict(start=str(start.date()), cur=c, side=d, pct=round(100 * pct, 2), R=pct / unit))
R = pd.DataFrame(rows); o = R[R.start < "2014-01-01"]; n = R[R.start >= "2014-01-01"]
res["bigmac_value"] = {"2004-2013": summ(o.R), "2014-2026": summ(n.R), "all": summ(R.R),
                       "avg_pct_per_position": round(float(R.pct.mean()), 2), "positions": int(len(R))}
res["bigmac_value"]["passes"] = bool(o.R.mean() > 0 and n.R.mean() > 0 and res["bigmac_value"]["all"]["t"] >= 2)
print("bigmac", json.dumps(res["bigmac_value"]), flush=True)
json.dump(res, open(os.path.join(ROOT, "research/results/batch44_qt_value_2026-12-29.json"), "w"), indent=1)
