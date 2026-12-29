#!/usr/bin/env python3
"""Batch 46: Timer-XL / FlowState / Kairos zero-shot direction tests (same design as batch 31/33/39).
Usage: python3 batch33_tsfm3.py <model: toto|sundial|lagllama> <model_dir> <d1|h1> [markets]
See PREREGISTRATION_batch33.md. Toto needs its GitHub code (TOTO_SRC); Lag-Llama needs its code (LAG_SRC)
and gluonts 0.14.4 on PYTHONPATH."""
import sys, os, json, math, time
import numpy as np, pandas as pd, torch
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "research"))
import batch16_search as B
MODEL, MD, MODE = sys.argv[1], sys.argv[2], sys.argv[3]
MKTS = sys.argv[4].split(",") if len(sys.argv) > 4 else (["XAU/USD", "EUR/USD", "GBP/USD", "USD/JPY"] if MODE == "d1" else ["XAU/USD", "EUR/USD"])
torch.manual_seed(0); np.random.seed(0); torch.set_num_threads(2)
LB, H, STEP = (400, 4, 8) if MODE == "h1" else (400, 1, 1)

if MODEL == "timerxl":
    LB = 384
    from transformers import AutoModelForCausalLM
    _m = AutoModelForCausalLM.from_pretrained(MD, trust_remote_code=True).eval()
    def fc(batch):
        x = torch.tensor(np.stack(batch), dtype=torch.float32)
        mu, sd = x.mean(-1, keepdim=True), x.std(-1, keepdim=True) + 1e-5
        with torch.no_grad():
            o = _m(input_ids=(x - mu) / sd, use_cache=False, max_output_length=H, return_dict=True).logits
        return (o[:, H - 1:H] * sd + mu)[:, 0].numpy()
elif MODEL == "flowstate":
    from tsfm_public.models.flowstate import FlowStateForPrediction
    from tsfm_public.models.flowstate.utils.utils import get_fixed_factor
    _m = FlowStateForPrediction.from_pretrained(MD).eval(); _sf = get_fixed_factor("H" if MODE == "h1" else "D")
    def fc(batch):
        x = torch.tensor(np.stack(batch), dtype=torch.float32).unsqueeze(-1)
        with torch.no_grad():
            o = _m(past_values=x, batch_first=True, scale_factor=_sf, prediction_length=H)
        return o.quantile_outputs[:, 4, H - 1, 0].numpy()
elif MODEL == "kairos":
    sys.path.insert(0, os.environ.get("KAIROS_SRC", "/home/claude/gh_src/kairos"))
    from tsfm.model.kairos import AutoModel
    _m = AutoModel.from_pretrained(MD, trust_remote_code=True).eval()
    def fc(batch):
        x = torch.tensor(np.stack(batch), dtype=torch.float32)
        with torch.no_grad():
            f = _m(past_target=x, prediction_length=H, generation=True, preserve_positivity=False, average_with_flipped_input=True)["prediction_outputs"]
        return np.median(f.numpy(), axis=1)[:, H - 1]

out = {}
for p in MKTS:
    df = pd.read_csv(os.path.join(ROOT, f"research/data/mt5_m5v/{p.replace('/', '')}_5m.csv.gz"))
    t = pd.to_datetime(df.time, utc=True)
    s = pd.DataFrame({"open": df.open.values, "high": df.high.values, "low": df.low.values, "close": df.close.values}, index=t)
    if MODE == "h1":
        b = s.resample("1h").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    else:
        ny = (s.index.tz_convert("America/New_York") + pd.Timedelta(hours=7)).date
        b = s.groupby(ny).agg({"open": "first", "high": "max", "low": "min", "close": "last"}); b.index = pd.to_datetime(b.index).tz_localize("UTC")
    pc = b.close.shift(); tr = np.maximum(b.high, pc.fillna(b.close)) - np.minimum(b.low, pc.fillna(b.close))
    atr = tr.ewm(alpha=1 / 14, adjust=False).mean().values * (2 if MODE == "h1" else 1)
    C = b.close.values
    START = os.environ.get("START", "2024-01-01")
    idx = [i for i in range(LB, len(b) - H, STEP) if b.index[i] >= pd.Timestamp(START, tz="UTC")]
    cost = B.SPREAD[p] * B.pip(p); rows = []; t0 = time.time()
    for k in range(0, len(idx), 32):
        ch = idx[k:k + 32]
        f = fc([C[i - LB:i] for i in ch])
        for i, v in zip(ch, f):
            d = 1 if v > C[i - 1] else -1; move = C[i - 1 + H] - C[i - 1]
            rows.append((b.index[i], d, move, (d * move - cost) / atr[i - 1]))
        if k % 640 == 0: print(MODEL, p, len(rows), "/", len(idx), f"{time.time() - t0:.0f}s", flush=True)
    R = pd.DataFrame(rows, columns=["t", "dir", "move", "R"])
    def summ(x):
        r = x.R.values
        return dict(n=len(x), hit_pct=round(100 * ((x.dir * x.move) > 0).mean(), 2), R=round(r.sum(), 1),
                    t=round(r.mean() / r.std(ddof=1) * math.sqrt(len(r)), 2), pct_long=round(100 * (x.dir > 0).mean(), 1))
    cut = pd.Timestamp("2025-07-01", tz="UTC")
    out[p] = {"2024-01..2025-06": summ(R[(R.t < cut) & (R.t >= pd.Timestamp("2024-01-01", tz="UTC"))]) if (R.t >= pd.Timestamp("2024-01-01", tz="UTC")).any() else None,
              "2025-07..2026-12 (unseen)": summ(R[R.t >= cut]) if (R.t >= cut).any() else None}
    if START < "2024": out[p]["by_year"] = {int(y): summ(g) for y, g in R.groupby(R.t.dt.year)}; out[p]["all"] = summ(R)
    print(MODEL, p, json.dumps(out[p]), flush=True)
json.dump(out, open(os.path.join(ROOT, f"research/results/batch46_{MODEL}_{MODE}{'_from'+START[:4] if START < '2024' else ''}_2026-12-29.json"), "w"), indent=1)
