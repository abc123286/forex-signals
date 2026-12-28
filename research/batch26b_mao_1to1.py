#!/usr/bin/env python3
"""Batch 26b: SuperMao entries with 1:1 stop/target (see PREREGISTRATION_batch26.md)."""
import sys, os, json
import numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "research"))
import batch16_search as B
res = {}
for p in B.MARKETS:
    t, o, h, l, c = B.load(p)
    for tf, sec in (("1H", 3600), ("4H", 14400)):
        T, O, H, L, C = (t, o, h, l, c) if tf == "1H" else B.resample(t, o, h, l, c, sec, 2)
        s = pd.Series(C); ma = s.rolling(50).mean().values; sd = s.rolling(50).std(ddof=0).values
        macd = s.ewm(span=24, adjust=False).mean() - s.ewm(span=52, adjust=False).mean()
        sig = macd.ewm(span=18, adjust=False).mean(); mg = (macd > sig).values; ml = (macd < sig).values
        atr = B.atr(H, L, C); cost = B.SPREAD[p] * B.pip(p)
        for mode in ("a", "b", "c"):
            ent, R = [], []; i = 60
            while i < len(C) - 1:
                if np.isnan(sd[i]) or sd[i] == 0 or np.isnan(atr[i]): i += 1; continue
                d = 0
                if ma[i] - 2 * sd[i] <= C[i] < ma[i] + sd[i] and mg[i]: d = 1
                elif ma[i] - sd[i] < C[i] <= ma[i] + 2 * sd[i] and ml[i]: d = -1
                if d == 0: i += 1; continue
                e = O[i + 1]
                if mode == "a": dist = (ma[i] + d * sd[i] - e) * d
                elif mode == "b": dist = (e - (ma[i] - d * 6 * sd[i])) * d
                else: dist = 1.5 * atr[i]
                if dist <= 0: i += 1; continue
                tp = e + d * dist; sl = e - d * dist; x = None
                for j in range(i + 1, len(C)):
                    if (d == 1 and L[j] <= sl) or (d == -1 and H[j] >= sl): x = min(O[j], sl) if d == 1 else max(O[j], sl); break
                    if (d == 1 and H[j] >= tp) or (d == -1 and L[j] <= tp): x = max(O[j], tp) if d == 1 else min(O[j], tp); break
                if x is None: x, j = C[-1], len(C) - 1
                ent.append(T[i + 1]); R.append((d * (x - e) - cost) / dist); i = j + 1
            name = {"a": "1:1 small (robot's target)", "b": "1:1 big (robot's stop)", "c": "1:1 1.5 ATR"}[mode]
            res.setdefault(f"{tf} {name}", {})[p] = (np.array(ent), np.array(R))
rows = B.evaluate(res)
for r in rows:
    mk = res[r["variant"]]; allR = np.concatenate([v[1] for v in mk.values()]); allt = np.concatenate([v[0] for v in mk.values()])
    l3 = allt >= B.Y(2024)
    r.update(trades=len(allR), win_pct=round(100 * float((allR > 0).mean()), 1), total_R=round(float(allR.sum()), 1),
             last3_R=round(float(allR[l3].sum()), 1), markets_pos=int(sum(v[1].sum() > 0 for v in mk.values())))
    print(f"{r['variant']:32s} trades={r['trades']:6d} win={r['win_pct']}% total={r['total_R']}R last3={r['last3_R']}R mk+={r['markets_pos']} find_t={r.get('find_t')} conf_t={r.get('conf_t')} PASS={r.get('PASS')}", flush=True)
json.dump(rows, open(os.path.join(ROOT, "research/results/batch26b_mao_1to1_2026-12-28.json"), "w"), indent=1, default=float)
