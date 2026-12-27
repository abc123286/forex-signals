#!/usr/bin/env python3
"""Batch 26: hayatoy gradient-boosting daily direction (walk-forward) + SuperMao Bollinger/MACD robot."""
import sys, os, json, math
import numpy as np, pandas as pd
from sklearn.ensemble import GradientBoostingClassifier
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "research"))
import batch16_search as B
PART = sys.argv[1] if len(sys.argv) > 1 else "all"

def tstat(x):
    x = np.asarray(x, float); return float(x.mean() / x.std(ddof=1) * math.sqrt(len(x))) if len(x) > 2 else 0.0

out = {}
if PART in ("all", "ml"):
    rows = {}
    for p in B.MARKETS:
        t, o, h, l, c = B.load(p)
        T, O, H, L, C = B.resample(t, o, h, l, c, 86400, 4)
        r = np.diff(C, prepend=C[0])
        years = pd.to_datetime(T, unit="s", utc=True).year.values
        X = np.lib.stride_tricks.sliding_window_view(r, 60)            # row k = returns k..k+59 -> ends at day k+59
        idx = np.arange(59, len(r) - 1)                                  # feature day i, label = sign of r[i+1]
        Xi = X[idx - 59]; yi = (r[idx + 1] > 0).astype(int); yr = years[idx + 1]
        scale = np.std(r[:np.searchsorted(years, 2008)]) or 1
        cost = B.SPREAD[p] * B.pip(p)
        pnl = []; hits = []; yrs = []
        for Y in range(2008, 2027, 2):                                  # retrain every 2 years (speed)
            tr = yr < Y; te = (yr >= Y) & (yr < Y + 2)
            if te.sum() == 0 or tr.sum() < 500: continue
            clf = GradientBoostingClassifier(random_state=0, learning_rate=0.01, n_estimators=300)
            clf.fit(Xi[tr] / scale, yi[tr])
            pr = clf.predict(Xi[te] / scale)
            d = np.where(pr == 1, 1, -1); nxt = r[idx[te] + 1]
            pnl += list((d * nxt - cost) / (B.pip(p) * 10)); hits += list((d * nxt) > 0); yrs += list(yr[te])
        pnl = np.array(pnl); yrs = np.array(yrs); hits = np.array(hits)
        rows[p] = dict(days=len(pnl), hit_pct=round(100 * hits.mean(), 2),
                       hit_08_16=round(100 * hits[yrs <= 2016].mean(), 2), hit_17_26=round(100 * hits[yrs >= 2017].mean(), 2),
                       pnl_08_16_x10pips=round(pnl[yrs <= 2016].sum(), 1), pnl_17_26_x10pips=round(pnl[yrs >= 2017].sum(), 1),
                       t_08_16=round(tstat(pnl[yrs <= 2016]), 2), t_17_26=round(tstat(pnl[yrs >= 2017]), 2))
        print(p, rows[p], flush=True)
    out["hayatoy_gbm"] = rows

if PART in ("all", "mao"):
    res = {}
    for p in B.MARKETS:
        t, o, h, l, c = B.load(p)
        for tf, sec in (("1H", 3600), ("4H", 14400)):
            T, O, H, L, C = (t, o, h, l, c) if tf == "1H" else B.resample(t, o, h, l, c, sec, 2)
            s = pd.Series(C); ma = s.rolling(50).mean().values; sd = s.rolling(50).std(ddof=0).values
            macd = s.ewm(span=24, adjust=False).mean() - s.ewm(span=52, adjust=False).mean()
            sig = macd.ewm(span=18, adjust=False).mean(); mg = (macd > sig).values; ml = (macd < sig).values
            cost = B.SPREAD[p] * B.pip(p); pos = 0; ent = []; R = []
            i = 60
            while i < len(C) - 1:
                if np.isnan(sd[i]) or sd[i] == 0: i += 1; continue
                d = 0
                if ma[i] - 2 * sd[i] <= C[i] < ma[i] + sd[i] and mg[i]: d = 1
                elif ma[i] - sd[i] < C[i] <= ma[i] + 2 * sd[i] and ml[i]: d = -1
                if d == 0: i += 1; continue
                e = O[i + 1]; tp = ma[i] + d * sd[i]; sl = ma[i] - d * 6 * sd[i]
                risk = (e - sl) * d
                if risk <= 0 or (tp - e) * d <= 0: i += 1; continue
                x = None
                for j in range(i + 1, len(C)):
                    if (d == 1 and L[j] <= sl) or (d == -1 and H[j] >= sl): x = min(O[j], sl) if d == 1 else max(O[j], sl); break
                    if (d == 1 and H[j] >= tp) or (d == -1 and L[j] <= tp): x = max(O[j], tp) if d == 1 else min(O[j], tp); break
                if x is None: x, j = C[-1], len(C) - 1
                ent.append(T[i + 1]); R.append((d * (x - e) - cost) / risk); i = j + 1
            res.setdefault(f"SuperMao {tf}", {})[p] = (np.array(ent), np.array(R))
    rows = B.evaluate(res)
    for r in rows:
        mk = res[r["variant"]]; allR = np.concatenate([v[1] for v in mk.values()]); allt = np.concatenate([v[0] for v in mk.values()])
        l3 = allt >= B.Y(2024)
        r.update(win_pct=round(100 * float((allR > 0).mean()), 1), total_R_2004_2026=round(float(allR.sum()), 1),
                 avg_win_R=round(float(allR[allR > 0].mean()), 3), avg_loss_R=round(float(allR[allR <= 0].mean()), 3),
                 last3_R=round(float(allR[l3].sum()), 1), last3_win=round(100 * float((allR[l3] > 0).mean()), 1))
        print(json.dumps(r, default=float), flush=True)
    out["supermao"] = rows
json.dump(out, open(os.path.join(ROOT, f"research/results/batch26_{PART}_2026-12-27.json"), "w"), indent=1, default=float)
