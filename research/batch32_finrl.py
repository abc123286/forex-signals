#!/usr/bin/env python3
"""Batch 32B: FinRL-style PPO agent per market (see PREREGISTRATION_batch32.md). Usage: batch32_finrl.py <seed>"""
import sys, os, json, math, warnings
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, gymnasium as gym, torch
from stable_baselines3 import PPO
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "research"))
import batch16_search as B
from batch32_qlib import daily, alpha158
SEED = int(sys.argv[1]) if len(sys.argv) > 1 else 0
torch.set_num_threads(1)
KEEP = ["KMID", "KLEN", "KSFT", "ROC5", "ROC20", "ROC60", "MA5", "MA20", "MA60", "STD20", "RSV20", "RSQR20", "CNTD20", "SUMD20", "IMXD20"]

class Env(gym.Env):
    def __init__(self, X, R, cost):
        self.X, self.R, self.cost = X.astype(np.float32), R.astype(np.float32), cost
        self.observation_space = gym.spaces.Box(-10, 10, (X.shape[1] + 1,), np.float32)
        self.action_space = gym.spaces.Discrete(3)                         # 0 short, 1 flat, 2 long
    def reset(self, seed=None, options=None):
        super().reset(seed=seed); self.i = 0; self.pos = 0
        return np.r_[self.X[0], self.pos].astype(np.float32), {}
    def step(self, a):
        newp = int(a) - 1
        r = newp * self.R[self.i] - (abs(newp - self.pos) * self.cost[self.i])
        self.pos = newp; self.i += 1
        done = self.i >= len(self.R) - 1
        return np.r_[self.X[self.i], self.pos].astype(np.float32), float(r), done, False, {}

out = {}
for p in B.MARKETS:
    d = daily(p); F = alpha158(d)[KEEP]
    pc = d.close.shift(); tr = np.maximum(d.high, pc.fillna(d.close)) - np.minimum(d.low, pc.fillna(d.close))
    atr = tr.ewm(alpha=1 / 14, adjust=False).mean()
    rets = (d.close.diff() / atr.shift()).clip(-5, 5)
    lags = pd.concat({f"r{k}": rets.shift(k) for k in range(30)}, axis=1)
    X = pd.concat([lags, F], axis=1)
    nxt = (d.close.shift(-1) - d.close) / atr                               # next-day move in R
    cst = (B.SPREAD[p] * B.pip(p) / 2) / atr                                # half spread per side
    D = pd.concat([X, nxt.rename("R"), cst.rename("c")], axis=1).dropna()
    tr_ = D[D.index.year <= 2017]; te = D[D.index.year >= 2018]
    mu, sd = tr_[X.columns].mean(), tr_[X.columns].std() + 1e-9
    norm = lambda Z: ((Z[X.columns] - mu) / sd).clip(-10, 10).values
    env = Env(norm(tr_), tr_.R.values, tr_.c.values)
    model = PPO("MlpPolicy", env, seed=SEED, verbose=0, n_steps=1024, batch_size=128, ent_coef=0.01, device="cpu")
    model.learn(total_timesteps=60_000)
    Xt = norm(te); pos = 0; Rs = []
    for i in range(len(te) - 1):
        a, _ = model.predict(np.r_[Xt[i], pos].astype(np.float32), deterministic=True)
        newp = int(a) - 1
        Rs.append(newp * te.R.values[i] - abs(newp - pos) * te.c.values[i]); pos = newp
    Rs = np.array(Rs); yrs = te.index.year.values[:-1]
    t = float(Rs.mean() / Rs.std(ddof=1) * math.sqrt(len(Rs))) if Rs.std() > 0 else 0.0
    out[p] = dict(test_R=round(float(Rs.sum()), 1), t=round(t, 2), days_in_market_pct=round(100 * float((Rs != 0).mean()), 1),
                  R_2024_2026=round(float(Rs[yrs >= 2024].sum()), 1))
    print(SEED, p, out[p], flush=True)
json.dump(out, open(os.path.join(ROOT, f"research/results/batch32_finrl_seed{SEED}_2026-12-28.json"), "w"), indent=1)
