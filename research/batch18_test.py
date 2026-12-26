#!/usr/bin/env python3
"""Batch 18: currency strength ranking, pairs trading, calendar patterns, machine learning
(see PREREGISTRATION_batch18.md). Usage: python3 research/batch18_test.py [--fake]"""
import sys, os, json, math
from datetime import datetime, timezone
import numpy as np
import pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "research"))
import batch16_search as B

FAKE = "--fake" in sys.argv
Y = lambda y: pd.Timestamp(f"{y}-01-01")
FIND = (Y(2004), Y(2016)); SUBS = [(Y(2004), Y(2008)), (Y(2008), Y(2012)), (Y(2012), Y(2016))]
CONF = (Y(2016), Y(2027)); CSUBS = [(Y(2016), Y(2020)), (Y(2020), Y(2027))]

def tstat(x):
    x = np.asarray(x, float)
    if len(x) < 3 or x.std(ddof=1) == 0: return 0.0
    return float(x.mean() / (x.std(ddof=1) / math.sqrt(len(x))))

def summ(dates, rets, lo, hi):
    m = (dates >= lo) & (dates < hi); x = np.asarray(rets)[m]
    return dict(n=int(m.sum()), total=round(float(x.sum()), 4), avg=round(float(x.mean()) if len(x) else 0, 5), t=round(tstat(x), 2))

def judge(dates, rets, extra_find=True, extra_conf=True):
    dates = pd.to_datetime(pd.Series(dates)).values; rets = np.asarray(rets, float)
    f = summ(dates, rets, *FIND); subs = [summ(dates, rets, *s)["total"] for s in SUBS]
    c = summ(dates, rets, *CONF); cs = [summ(dates, rets, *s)["total"] for s in CSUBS]
    surv = f["avg"] > 0 and f["t"] >= 3.0 and sum(s > 0 for s in subs) >= 2 and extra_find
    ok = surv and c["avg"] > 0 and c["t"] >= 2.0 and all(s > 0 for s in cs) and extra_conf
    return dict(find=f, find_subs=subs, survives_find=bool(surv), confirm=c, confirm_subs=cs, PASS=bool(ok))

# ---------------- daily data
def daily(p, seed):
    t, o, h, l, c = B.load(p)
    if FAKE: t, o, h, l, c = B.fake(t, c, seed)
    T, O, H, L, C = B.resample(t, o, h, l, c, 86400, 4)
    day = pd.to_datetime(np.floor((T + 3 * 3600) / 86400) * 86400, unit="s")
    return pd.DataFrame({"open": O, "high": H, "low": L, "close": C}, index=day)

D = {p: daily(p, 900 + i) for i, p in enumerate(B.MARKETS)}
SPR = {p: B.SPREAD[p] * B.pip(p) for p in B.MARKETS}   # spread in price units
def spr_pct(p): return SPR[p] / D[p]["close"].median()

out = {}
# ---------------- 1. currency strength ranking
inv = {"JPY": "USD/JPY", "CAD": "USD/CAD", "CHF": "USD/CHF"}; dirc = {"EUR": "EUR/USD", "GBP": "GBP/USD", "AUD": "AUD/USD", "NZD": "NZD/USD"}
px = pd.DataFrame({k: D[v]["close"] for k, v in dirc.items()})
for k, v in inv.items(): px[k] = 1 / D[v]["close"]
px["USD"] = 1.0
px = px.dropna()
mpx = px.groupby(px.index.to_period("M")).last()
mdate = px.groupby(px.index.to_period("M")).apply(lambda g: g.index[-1])
res1 = {}
for L in (1, 3, 6, 12):
    dates, rets = [], []
    for i in range(L, len(mpx) - 1):
        past = mpx.iloc[i] / mpx.iloc[i - L] - 1
        nxt = mpx.iloc[i + 1] / mpx.iloc[i] - 1
        order = past.sort_values()
        r = nxt[order.index[-2:]].mean() - nxt[order.index[:2]].mean() - 0.0002
        dates.append(mdate.iloc[i + 1]); rets.append(100 * r)
    res1[f"Strength rank {L}m"] = judge(dates, rets)
out["1_currency_strength"] = res1

# ---------------- 2. pairs trading
def leg(p, invert=False):
    d = D[p]
    if not invert: return d["open"], d["close"], spr_pct(p)
    return 1 / d["open"], 1 / d["close"], spr_pct(p)
pairs = {"AUD vs NZD": (("AUD/USD", False), ("NZD/USD", False)), "EUR vs GBP": (("EUR/USD", False), ("GBP/USD", False)),
         "EUR vs CHF": (("EUR/USD", False), ("USD/CHF", True))}
res2 = {}
for name, ((pa, ia), (pb, ib)) in pairs.items():
    oa, ca, sa = leg(pa, ia); ob, cb, sb = leg(pb, ib)
    df = pd.DataFrame({"oa": oa, "ca": ca, "ob": ob, "cb": cb}).dropna()
    la, lb = np.log(df["ca"]), np.log(df["cb"])
    beta = la.rolling(120).cov(lb) / lb.rolling(120).var()
    s = la - beta * lb
    z = ((s - s.rolling(60).mean()) / s.rolling(60).std()).values
    oA, oB = df["oa"].values, df["ob"].values; idx = df.index; n = len(df)
    for thr in (2.0, 2.5):
        dates, rets = [], []; i = 0
        while i < n - 2:
            if np.isnan(z[i]) or abs(z[i]) <= thr: i += 1; continue
            d = -1 if z[i] > 0 else 1                     # z high -> A rich: short A, long B
            e = i + 1; j = e
            while j < n - 1:
                if abs(z[j]) < 0.5 or abs(z[j]) > 4 or j - e >= 20 or np.isnan(z[j]): break
                j += 1
            x = min(j + 1, n - 1)
            r = d * ((oA[x] / oA[e] - 1) - (oB[x] / oB[e] - 1)) - (sa + sb)
            dates.append(idx[e]); rets.append(100 * r); i = x
        res2[f"Pairs {name} z>{thr}"] = (dates, rets)
# 2 of 3 pairs positive in find/confirm, per threshold
out2 = {}
for thr in (2.0, 2.5):
    for name in pairs:
        dts, rs = res2[f"Pairs {name} z>{thr}"]
        out2[f"Pairs {name} z>{thr}"] = judge(dts, rs)
out["2_pairs_trading"] = out2

# ---------------- 3. calendar patterns
res3 = {"selected_cells": [], "conf_dates": [], "conf_rets": []}
cells_scanned = 0
for p in B.MARKETS:
    d = D[p].copy(); sp = spr_pct(p)
    d["r"] = 100 * (d["close"] / d["open"] - 1)
    for kind in ("weekday", "month"):
        if kind == "weekday":
            g = d.copy(); g["key"] = g.index.weekday
            g = g[g["key"] < 5]
            units = g[["r"]].copy(); units["key"] = g["key"]
        else:
            m = d.groupby(d.index.to_period("M")).agg(open=("open", "first"), close=("close", "last"))
            m.index = m.index.to_timestamp()
            units = pd.DataFrame({"r": 100 * (m["close"] / m["open"] - 1), "key": m.index.month}, index=m.index)
        for key in sorted(units["key"].unique()):
            cells_scanned += 1
            u = units[units["key"] == key]
            f = u[(u.index >= FIND[0]) & (u.index < FIND[1])]["r"]
            tt = tstat(f)
            if abs(tt) >= 3.5:
                sgn = 1 if tt > 0 else -1
                c = u[(u.index >= CONF[0]) & (u.index < CONF[1])]
                res3["selected_cells"].append(dict(market=p, kind=kind, key=int(key), find_t=round(tt, 2), direction="BUY" if sgn > 0 else "SELL",
                                                   conf_total=round(float((sgn * c["r"] - 100 * sp).sum()), 2)))
                res3["conf_dates"] += list(c.index); res3["conf_rets"] += list(sgn * c["r"] - 100 * sp)
cr = np.array(res3["conf_rets"]); cd = pd.to_datetime(pd.Series(res3["conf_dates"])).values
if len(cr):
    c = summ(cd, cr, *CONF); cs = [summ(cd, cr, *s)["total"] for s in CSUBS]
    ok3 = c["avg"] > 0 and c["t"] >= 2.0 and all(x > 0 for x in cs)
else:
    c, cs, ok3 = None, None, False
out["3_calendar"] = dict(cells_scanned=cells_scanned, selected=res3["selected_cells"], confirm=c, confirm_subs=cs, PASS=bool(ok3))

# ---------------- 4. machine learning
from sklearn.ensemble import HistGradientBoostingClassifier
def rsi(c, n=14):
    d = c.diff(); g = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean(); l = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + g / l.replace(0, np.nan))
rows = []
for mi, p in enumerate(B.MARKETS):
    d = D[p]; c = d["close"]; lr = np.log(c).diff()
    vol = lr.rolling(20).std()
    f = pd.DataFrame(index=d.index)
    for k in (1, 5, 20, 60): f[f"r{k}"] = np.log(c / c.shift(k)) / (vol * math.sqrt(k))
    f["d50"] = np.log(c / c.rolling(50).mean()) / vol; f["d200"] = np.log(c / c.rolling(200).mean()) / vol
    f["volr"] = vol / vol.rolling(250).mean(); f["rsi"] = rsi(c); f["dow"] = d.index.weekday; f["mon"] = d.index.month
    o = d["open"]
    f["fwd1"] = o.shift(-2) / o.shift(-1) - 1; f["fwd5"] = o.shift(-6) / o.shift(-1) - 1
    f["mkt"] = mi; f["sp"] = spr_pct(p)
    rows.append(f)
X = pd.concat(rows).dropna()
FEAT = ["r1", "r5", "r20", "r60", "d50", "d200", "volr", "rsi", "dow", "mon"]
def ml_trades(train_mask, test_mask, h):
    y = (X[f"fwd{h}"] > 0).astype(int)
    mdl = HistGradientBoostingClassifier(max_depth=3, max_iter=200, learning_rate=0.05, random_state=0)
    mdl.fit(X.loc[train_mask, FEAT], y[train_mask])
    te = X[test_mask].copy(); te["p"] = mdl.predict_proba(te[FEAT])[:, 1]
    dates, rets, mk = [], [], []
    for m, g in te.groupby("mkt"):
        g = g.sort_index(); nxt_ok = None
        for dt, r in g.iterrows():
            if nxt_ok is not None and dt < nxt_ok: continue
            sgn = 1 if r["p"] > 0.55 else -1 if r["p"] < 0.45 else 0
            if sgn == 0: continue
            dates.append(dt); rets.append(100 * (sgn * r[f"fwd{h}"] - r["sp"])); mk.append(m)
            if h > 1:
                pos = g.index.get_loc(dt); nxt_ok = g.index[min(pos + h, len(g) - 1)]
    return dates, rets, mk
res4 = {}
for h in (1, 5):
    buf = pd.Timedelta(days=h + 3)
    d1, r1, m1 = ml_trades((X.index >= Y(2004)) & (X.index < Y(2011) - buf), (X.index >= Y(2011)) & (X.index < Y(2016)), h)
    r1 = np.array(r1); m1 = np.array(m1)
    pos_f = sum(r1[m1 == m].sum() > 0 for m in range(len(B.MARKETS)))
    f = dict(n=len(r1), total=round(float(r1.sum()), 2), avg=round(float(r1.mean()), 5) if len(r1) else 0, t=round(tstat(r1), 2), markets_pos=int(pos_f))
    surv = f["avg"] > 0 and f["t"] >= 3.0 and pos_f >= 6
    dd, rr, mm = [], [], []
    for yr in range(2016, 2027):
        a, b_, c_ = ml_trades(X.index < Y(yr) - buf, (X.index >= Y(yr)) & (X.index < Y(yr + 1)), h)
        dd += a; rr += b_; mm += c_
    rr = np.array(rr); mm = np.array(mm); dd = pd.to_datetime(pd.Series(dd)).values
    c = summ(dd, rr, *CONF); cs = [summ(dd, rr, *s)["total"] for s in CSUBS]
    pos_c = sum(rr[mm == m].sum() > 0 for m in range(len(B.MARKETS)))
    res4[f"ML {h}-day"] = dict(find_2011_15=f, survives_find=bool(surv), walk_forward_2016_26=c, confirm_subs=cs,
                               confirm_markets_pos=int(pos_c), PASS=bool(surv and c["avg"] > 0 and c["t"] >= 2 and all(x > 0 for x in cs) and pos_c >= 6))
out["4_machine_learning"] = res4

tag = "FAKE" if FAKE else "REAL"
print(json.dumps(out, indent=1, default=str))
json.dump(out, open(os.path.join(ROOT, f"research/results/batch18_{tag}_2026-12-26.json"), "w"), indent=1, default=str)
