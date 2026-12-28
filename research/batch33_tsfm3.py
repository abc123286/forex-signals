#!/usr/bin/env python3
"""Batch 33: Toto / Sundial / Lag-Llama zero-shot direction tests (same design as batch 31).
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

if MODEL == "toto":
    sys.path.insert(0, os.environ.get("TOTO_SRC", "/home/claude/tsfm3_src/toto"))
    from toto.model.toto import Toto
    from toto.inference.forecaster import TotoForecaster
    from toto.data.util.dataset import MaskedTimeseries
    LB = 512                                                          # multiple of Toto's 64-step patch
    _f = TotoForecaster(Toto.load_from_checkpoint(MD, "cpu", False).eval().model)
    def fc(batch):
        x = torch.tensor(np.stack(batch), dtype=torch.float32).unsqueeze(1); n = x.shape[0]
        ts = MaskedTimeseries(series=x, padding_mask=torch.ones_like(x, dtype=torch.bool), id_mask=torch.zeros_like(x),
                              timestamp_seconds=torch.zeros_like(x), time_interval_seconds=torch.full((n, 1), 3600 if MODE == "h1" else 86400))
        with torch.no_grad():
            return _f.forecast(ts, prediction_length=H).mean[:, 0, H - 1].numpy()
elif MODEL == "sundial":
    from transformers import AutoModelForCausalLM
    _m = AutoModelForCausalLM.from_pretrained(MD, trust_remote_code=True).eval()
    for _r in _m.modules():                                           # rebuild rotary tables the new loader leaves empty
        if type(_r).__name__ == "SundialRotaryEmbedding":
            _r.inv_freq = 1.0 / (_r.base ** (torch.arange(0, _r.dim, 2, dtype=torch.int64).float() / _r.dim))
            _r._set_cos_sin_cache(_r.max_position_embeddings, "cpu", torch.float32)
    def fc(batch):
        x = torch.tensor(np.stack(batch), dtype=torch.float32)
        mu = x.mean(-1, keepdim=True); sd = x.std(-1, keepdim=True, unbiased=False) + 1e-5
        with torch.no_grad():
            o = _m(input_ids=(x - mu) / sd, use_cache=False, max_output_length=H, num_samples=20, return_dict=True).logits
        return (o.median(1).values[:, H - 1] * sd[:, 0] + mu[:, 0]).numpy()
elif MODEL == "lagllama":
    sys.path.insert(0, os.environ.get("LAG_SRC", "/home/claude/tsfm3_src/lagllama"))
    from lag_llama.gluon.estimator import LagLlamaEstimator
    from gluonts.dataset.common import ListDataset
    from gluonts.torch.distributions.studentT import StudentTOutput
    from gluonts.torch.modules.loss import NegativeLogLikelihood
    torch.serialization.add_safe_globals([StudentTOutput, NegativeLogLikelihood])
    LB = 1200                                                         # 32-step context + room for its long lags
    _a = torch.load(MD, map_location="cpu", weights_only=True)["hyper_parameters"]["model_kwargs"]
    _e = LagLlamaEstimator(ckpt_path=MD, prediction_length=H, context_length=32, input_size=_a["input_size"], n_layer=_a["n_layer"],
                           n_embd_per_head=_a["n_embd_per_head"], n_head=_a["n_head"], scaling=_a["scaling"], time_feat=_a["time_feat"],
                           num_parallel_samples=20, batch_size=32, device=torch.device("cpu"))
    _p = _e.create_predictor(_e.create_transformation(), _e.create_lightning_module())
    _fq = "h" if MODE == "h1" else "D"
    def fc(batch):
        ds = ListDataset([{"start": pd.Period("2000-01-01", freq=_fq), "target": np.asarray(x, np.float32)} for x in batch], freq=_fq)
        return np.array([np.median(f.samples, 0)[H - 1] for f in _p.predict(ds)])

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
json.dump(out, open(os.path.join(ROOT, f"research/results/batch33_{MODEL}_{MODE}{'_from'+START[:4] if START < '2024' else ''}_2026-12-28.json"), "w"), indent=1)
