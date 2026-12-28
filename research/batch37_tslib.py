#!/usr/bin/env python3
"""Batch 37: thuml/Time-Series-Library models (PatchTST, iTransformer, TimesNet, DLinear) - see PREREGISTRATION_batch37.md
Usage: python3 batch37_tslib.py <model> <seed>   (TSL code at $TSL_SRC, default /home/claude/gh_src/Time-Series-Library)"""
import sys, os, json, math, types, importlib
import numpy as np, pandas as pd, torch
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "research"))
import batch16_search as B
TSL = os.environ.get("TSL_SRC", "/home/claude/gh_src/Time-Series-Library"); sys.path.insert(0, TSL)
MODEL, SEED = sys.argv[1], int(sys.argv[2])
torch.manual_seed(SEED); np.random.seed(SEED); torch.set_num_threads(1)
P = ["XAU/USD", "EUR/USD", "GBP/USD", "USD/JPY", "AUD/USD", "NZD/USD", "USD/CAD", "USD/CHF", "EUR/GBP", "EUR/JPY"]
L = 96
T_VAL, T_TEST = pd.Timestamp("2017-01-01", tz="UTC"), pd.Timestamp("2019-01-01", tz="UTC")


def daily(p):
    d = pd.read_csv(os.path.join(ROOT, f"research/data/combined/{p.replace('/', '')}_1h.csv.gz"))
    t = pd.to_datetime(d.time, utc=True)
    ny = (t.dt.tz_convert("America/New_York") + pd.Timedelta(hours=7)).dt.date
    b = d.groupby(ny.values).agg({"open": "first", "high": "max", "low": "min", "close": "last"})
    b.index = pd.to_datetime(b.index).tz_localize("UTC"); b = b[b.index.dayofweek < 5]
    pc = b.close.shift(); tr = np.maximum(b.high, pc.fillna(b.close)) - np.minimum(b.low, pc.fillna(b.close))
    b["atr"] = tr.ewm(alpha=1 / 14, adjust=False).mean()
    return b


data = {}
for p in P:
    b = daily(p); lc = np.log(b.close.values); sd = np.std(np.diff(lc[b.index < T_VAL]))
    X = np.stack([(lc[i - L:i] - lc[i - 1]) / sd for i in range(L, len(lc))]).astype(np.float32)   # window ends at day i-1
    y = ((lc[L:] - lc[L - 1:-1]) / sd).astype(np.float32)                                             # return from i-1 to i
    idx = b.index[L:]
    data[p] = dict(X=X, y=y, idx=idx, C=b.close.values[L - 1:], A=b.atr.values[L - 1:], cost=B.SPREAD[p] * B.pip(p))


def split(mask_fn):
    xs, ys = [], []
    for p in P:
        m = mask_fn(data[p]["idx"]); xs.append(data[p]["X"][m]); ys.append(data[p]["y"][m])
    return torch.tensor(np.concatenate(xs)).unsqueeze(-1), torch.tensor(np.concatenate(ys))


Xtr, ytr = split(lambda ix: ix < T_VAL)
Xva, yva = split(lambda ix: (ix >= T_VAL) & (ix < T_TEST))

cfg = types.SimpleNamespace(task_name="long_term_forecast", seq_len=L, label_len=0, pred_len=1, enc_in=1, dec_in=1, c_out=1,
                            d_model=64, d_ff=128, e_layers=2, d_layers=1, n_heads=4, factor=3, dropout=0.1, embed="timeF",
                            freq="d", activation="gelu", output_attention=False, moving_avg=25, top_k=3, num_kernels=4,
                            individual=False, num_class=1, patch_len=16, stride=8, use_norm=1, channel_independence=1)
if MODEL == "TimesNet": cfg.d_model, cfg.d_ff = 32, 32
_pkg = types.ModuleType("models"); _pkg.__path__ = [os.path.join(TSL, "models")]; sys.modules["models"] = _pkg   # skip models/__init__ (it imports every model)
net = importlib.import_module(f"models.{MODEL}").Model(cfg)


def fwd(x):
    out = net(x, None, torch.zeros(x.shape[0], 1, 1), None)
    return out[:, -1, 0]


opt = torch.optim.Adam(net.parameters(), lr=1e-4); best, bad, best_state = 1e9, 0, None
for ep in range(10):
    net.train(); perm = torch.randperm(len(Xtr))
    for k in range(0, len(perm), 32):
        j = perm[k:k + 32]; opt.zero_grad(); loss = torch.mean((fwd(Xtr[j]) - ytr[j]) ** 2); loss.backward(); opt.step()
    net.eval()
    with torch.no_grad(): vl = float(torch.mean((torch.cat([fwd(Xva[k:k + 256]) for k in range(0, len(Xva), 256)]) - yva) ** 2))
    print(MODEL, SEED, "epoch", ep, "val", round(vl, 4), flush=True)
    if vl < best: best, bad, best_state = vl, 0, {k: v.clone() for k, v in net.state_dict().items()}
    else:
        bad += 1
        if bad >= 3: break
net.load_state_dict(best_state); net.eval()

res, pooled = {}, []
for p in P:
    D = data[p]; m = D["idx"] >= T_TEST; X = torch.tensor(D["X"][m]).unsqueeze(-1)
    with torch.no_grad(): f = torch.cat([fwd(X[k:k + 256]) for k in range(0, len(X), 256)]).numpy()
    pos = np.where(m)[0]; dirs = np.where(f > 0, 1, -1)
    move = D["C"][pos + 1] - D["C"][pos]                       # C is aligned so C[k] = close of day before idx[k]
    R = (dirs * move - D["cost"]) / D["A"][pos]
    res[p] = dict(n=int(len(R)), R=round(float(R.sum()), 1), t=round(float(R.mean() / R.std(ddof=1) * math.sqrt(len(R))), 2),
                  hit_pct=round(float(100 * (dirs * move > 0).mean()), 2), pct_long=round(float(100 * (dirs > 0).mean()), 1))
    pooled += list(R)
    print(MODEL, SEED, p, json.dumps(res[p]), flush=True)
r = np.array(pooled)
res["POOLED_test_2019_2026"] = dict(R=round(float(r.sum()), 1), t=round(float(r.mean() / r.std(ddof=1) * math.sqrt(len(r))), 2),
                                    markets_positive=int(sum(res[p]["R"] > 0 for p in P)), best_val_mse=round(float(best), 4))
print(MODEL, SEED, json.dumps(res["POOLED_test_2019_2026"]), flush=True)
json.dump(res, open(os.path.join(ROOT, f"research/results/batch37_{MODEL}_seed{SEED}_2026-12-28.json"), "w"), indent=1)
