#!/usr/bin/env python3
"""Batch 43: Kronos-BASE daily (copy of batch 30, see PREREGISTRATION_batch43.md). Usage: python3 batch30_kronos.py <kronos_repo_dir> [model_dir] [h1|d1] [markets]"""
import sys, os, json, math, time
import numpy as np, pandas as pd, torch
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "research"))
import batch16_search as B
sys.path.insert(0, sys.argv[1])
from model import Kronos, KronosTokenizer, KronosPredictor
MD = sys.argv[2] if len(sys.argv) > 2 else None
MODE = sys.argv[3] if len(sys.argv) > 3 else "h1"
MKTS = sys.argv[4].split(",") if len(sys.argv) > 4 else ["XAU/USD", "EUR/USD", "GBP/USD", "USD/JPY"]
torch.manual_seed(0); np.random.seed(0)
tok = KronosTokenizer.from_pretrained(os.path.join(MD, "Kronos-Tokenizer-base") if MD else "NeoQuasar/Kronos-Tokenizer-base")
mdl = Kronos.from_pretrained(os.path.join(MD, "Kronos-base") if MD else "NeoQuasar/Kronos-base")
pred = KronosPredictor(mdl, tok, device="cpu", max_context=512)
LB, H, STEP = (400, 4, 8) if MODE == "h1" else (400, 1, 1)
out = {}
for p in MKTS:
    df = pd.read_csv(os.path.join(ROOT, f"research/data/mt5_m5v/{p.replace('/', '')}_5m.csv.gz"))
    t = pd.to_datetime(df.time, utc=True)
    s = pd.DataFrame({"open": df.open.values, "high": df.high.values, "low": df.low.values, "close": df.close.values,
                      "volume": df.tick_volume.values.astype(float)}, index=t)
    if MODE == "h1":
        b = s.resample("1h").agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna()
    else:
        ny = (s.index.tz_convert("America/New_York") + pd.Timedelta(hours=7)).date
        b = s.groupby(ny).agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"})
        b.index = pd.to_datetime(b.index).tz_localize("UTC"); b = b[b.volume > 0]
    b["amount"] = b.volume * b.close
    idx = [i for i in range(LB, len(b) - H, STEP) if b.index[i] >= pd.Timestamp("2024-01-01", tz="UTC")]
    step = pd.Timedelta(hours=1) if MODE == "h1" else pd.Timedelta(days=1)
    cost = B.SPREAD[p] * B.pip(p); rows = []; t0 = time.time()
    for k in range(0, len(idx), 16):
        chunk = idx[k:k + 16]
        dfl = [b.iloc[i - LB:i][["open", "high", "low", "close", "volume", "amount"]].reset_index(drop=True) for i in chunk]
        xts = [pd.Series(b.index[i - LB:i].tz_localize(None)) for i in chunk]
        yts = [pd.Series(pd.date_range(b.index[i - 1].tz_localize(None) + step, periods=H, freq=step)) for i in chunk]
        with torch.no_grad():
            res = pred.predict_batch(dfl, xts, yts, pred_len=H, T=1.0, top_p=0.9, sample_count=1, verbose=False)
        for i, r in zip(chunk, res):
            last = b.close.iloc[i - 1]; fc = float(r["close"].iloc[-1]); d = 1 if fc > last else -1
            move = b.close.iloc[i - 1 + H] - last
            rows.append((b.index[i].isoformat(), d, float(move), float((d * move - cost) / B.pip(p))))
        if k % 320 == 0: print(p, len(rows), "/", len(idx), f"{time.time() - t0:.0f}s", flush=True)
    R = pd.DataFrame(rows, columns=["t", "dir", "move", "pips"]); R["t"] = pd.to_datetime(R.t)
    def summ(x):
        hit = ((x.dir * x.move) > 0).mean(); pp = x.pips.values
        return dict(n=len(x), hit_pct=round(100 * hit, 2), pips=round(pp.sum(), 1), t=round(pp.mean() / pp.std(ddof=1) * math.sqrt(len(pp)), 2) if len(pp) > 2 else 0,
                    pct_long=round(100 * (x.dir > 0).mean(), 1))
    a = R[R.t < pd.Timestamp("2025-07-01", tz="UTC")]; bb = R[R.t >= pd.Timestamp("2025-07-01", tz="UTC")]
    out[p] = {"2024-01..2025-06 (may overlap training)": summ(a), "2025-07..2026-12 (out of sample)": summ(bb)}
    print(p, json.dumps(out[p]), flush=True)
    R.to_csv(f"/tmp/kronosbase_{MODE}_{p.replace('/', '')}.csv", index=False)
json.dump(out, open(os.path.join(ROOT, f"research/results/batch43_kronosbase_{MODE}_" + os.environ.get("PART", "all") + "_2026-12-29.json"), "w"), indent=1)
