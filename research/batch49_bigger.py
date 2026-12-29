#!/usr/bin/env python3
"""Batch 49: bigger models (Chronos-Bolt-base, Moirai-1.1-R-large, Chronos-3 base/large) - EXACT batch 31 design.
Usage: TAG=<name> python3 batch49_bigger.py <model: chronos|moirai> <model_dir> <d1|h1> [markets]"""
import sys, os, json, math, time
import numpy as np, pandas as pd, torch
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "research"))
import batch16_search as B
MODEL, MD, MODE = sys.argv[1], sys.argv[2], sys.argv[3]
MKTS = sys.argv[4].split(",") if len(sys.argv) > 4 else (["XAU/USD", "EUR/USD", "GBP/USD", "USD/JPY"] if MODE == "d1" else ["XAU/USD", "EUR/USD"])
torch.manual_seed(0); np.random.seed(0); torch.set_num_threads(2)
LB, H, STEP = (400, 4, 8) if MODE == "h1" else (400, 1, 1)

if MODEL == "chronos":
    from chronos import BaseChronosPipeline
    pipe = BaseChronosPipeline.from_pretrained(MD, device_map="cpu", torch_dtype=torch.bfloat16 if os.environ.get("BF16") else torch.float32)
    def fc(batch):
        kw = {"cross_learning": False} if type(pipe).__name__ in ("Chronos2Pipeline", "Chronos3Pipeline") else {}   # no sharing between windows (leak!)
        q, _ = pipe.predict_quantiles([torch.tensor(x, dtype=torch.float32) for x in batch], prediction_length=H, quantile_levels=[0.5], **kw)
        if isinstance(q, list):                                   # Chronos-3: one (variates, H, Q) tensor per series
            return np.array([float(x[0, -1, 0]) for x in q])
        return q[:, -1, 0].numpy()
elif MODEL == "timesfm":
    import timesfm
    m = timesfm.TimesFM_2p5_200M_torch.from_pretrained(MD, local_files_only=True)
    m.compile(timesfm.ForecastConfig(max_context=512, max_horizon=128, normalize_inputs=True, per_core_batch_size=32))
    def fc(batch):
        point, _ = m.forecast(horizon=H, inputs=[np.asarray(x, float) for x in batch])
        return np.asarray(point)[:, H - 1]
elif MODEL == "ttm":
    from tsfm_public import TinyTimeMixerForPrediction
    LB = 512                                                          # TTM-r2 main branch needs exactly 512 points
    mdl = TinyTimeMixerForPrediction.from_pretrained(MD).eval()
    def fc(batch):
        x = torch.tensor(np.stack(batch), dtype=torch.float32).unsqueeze(-1)
        with torch.no_grad():
            out = mdl(past_values=x)
        return out.prediction_outputs[:, H - 1, 0].numpy()
else:
    from uni2ts.model.moirai import MoiraiForecast, MoiraiModule
    mod = MoiraiForecast(module=MoiraiModule.from_pretrained(MD), prediction_length=H, context_length=LB, patch_size=32,
                         num_samples=20, target_dim=1, feat_dynamic_real_dim=0, past_feat_dynamic_real_dim=0)
    def fc(batch):
        x = torch.tensor(np.stack(batch), dtype=torch.float32).unsqueeze(-1)
        with torch.no_grad():
            s = mod(past_target=x, past_observed_target=torch.ones_like(x, dtype=torch.bool), past_is_pad=torch.zeros(x.shape[:2], dtype=torch.bool))
        return s.median(dim=1).values[:, H - 1].numpy() if s.dim() == 3 else s.median(dim=1).values[:, H - 1, 0].numpy()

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
    # checkpoint (machine restarts): forecasts are saved after every chunk and reused on restart
    ck = f"/home/claude/b49ckpt/{os.environ['TAG']}_{MODE}_{p.replace('/', '')}.csv"; os.makedirs(os.path.dirname(ck), exist_ok=True)
    saved = {}
    if os.path.exists(ck):
        for line in open(ck):
            i_, v_ = line.split(","); saved[int(i_)] = float(v_)
    for k in range(0, len(idx), 32):
        ch = idx[k:k + 32]
        if all(i in saved for i in ch):
            f = [saved[i] for i in ch]
        else:
            f = fc([C[i - LB:i] for i in ch])
            with open(ck, "a") as fh:
                fh.write("".join(f"{i},{float(v)!r}\n" for i, v in zip(ch, f)))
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
json.dump(out, open(os.path.join(ROOT, f"research/results/batch49_{os.environ['TAG']}_{MODE}{'_from'+START[:4] if START < '2024' else ''}_2026-12-30.json"), "w"), indent=1)
