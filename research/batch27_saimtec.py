#!/usr/bin/env python3
"""Batch 27: saimtec/Forex-Signal - its own 13 indicator modules vote UP/DOWN/NEUTRAL on the last 50 candles
(as the app does live); go with the majority, flat on NEUTRAL. News sentiment vote left out (no news history).
4-hour bars 2016-2026, 10 markets, act at next bar open, batch 16 spreads. Usage: python3 -I this.py <backend_dir>"""
import sys, os, json, math, warnings
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "research"))
import batch16_search as B
sys.path.insert(0, sys.argv[1])
import strategies as ST
MODS = [getattr(ST, m) if hasattr(ST, m) else __import__("strategies." + m, fromlist=["x"]) for m in
        ["rsi", "macd", "bollinger", "ema", "sma", "adx", "atr", "cci", "stochastic", "support_resistance", "ml_pattern",
         "gann_advanced", "fibonacci_advanced"]]
out = {}
for p in B.MARKETS:
    t, o, h, l, c = B.load(p)
    T, O, H, L, C = B.resample(t, o, h, l, c, 14400, 2)
    keep = T >= B.Y(2016) - 60 * 14400
    T, O, H, L, C = T[keep], O[keep], H[keep], L[keep], C[keep]
    df = pd.DataFrame({"datetime": pd.to_datetime(T, unit="s"), "open": O, "high": H, "low": L, "close": C, "volume": 0.0})
    cost = B.SPREAD[p] * B.pip(p); pos = 0; e = 0.0; pnl = []; times = []
    for i in range(50, len(df) - 1):
        w = df.iloc[i - 49:i + 1].reset_index(drop=True)
        cnt = {"UP": 0, "DOWN": 0, "NEUTRAL": 0}
        for m in MODS:
            try: cnt[m.analyze(w)["direction"]] += 1
            except Exception: cnt["NEUTRAL"] += 1
        want = 1 if cnt["UP"] > max(cnt["DOWN"], cnt["NEUTRAL"]) else (-1 if cnt["DOWN"] > max(cnt["UP"], cnt["NEUTRAL"]) else 0)
        if want != pos:
            px = O[i + 1]
            if pos != 0: pnl.append((pos * (px - e) - cost) / B.pip(p)); times.append(T[i + 1])
            pos = want; e = px
    pnl = np.array(pnl); yrs = pd.to_datetime(np.array(times), unit="s").year
    tt = lambda x: float(x.mean() / x.std(ddof=1) * math.sqrt(len(x))) if len(x) > 2 else 0
    out[p] = dict(trades=len(pnl), win=round(100 * (pnl > 0).mean(), 1), pips_2016_2026=round(pnl.sum()),
                  pips_2016_2020=round(pnl[yrs <= 2020].sum()), pips_2021_2026=round(pnl[yrs >= 2021].sum()),
                  t=round(tt(pnl), 2), avg_pips_per_trade=round(pnl.mean(), 2))
    print(p, out[p], flush=True)
json.dump(out, open(os.path.join(ROOT, "research/results/batch27_saimtec_2026-12-27.json"), "w"), indent=1)
