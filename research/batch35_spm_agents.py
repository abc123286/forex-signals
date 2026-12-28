#!/usr/bin/env python3
"""Batch 35: huseinzol05/Stock-Prediction-Models agents on forex/gold daily bars. See PREREGISTRATION_batch35.md.
Usage: python3 batch35_spm_agents.py rules | es <seed>"""
import sys, os, json, math
import numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "research"))
import batch16_search as B
P = ["XAU/USD", "EUR/USD", "GBP/USD", "USD/JPY", "AUD/USD", "NZD/USD", "USD/CAD", "USD/CHF", "EUR/GBP", "EUR/JPY"]
CUT = pd.Timestamp("2015-01-01", tz="UTC")


def daily(p):
    d = pd.read_csv(os.path.join(ROOT, f"research/data/combined/{p.replace('/', '')}_1h.csv.gz"))
    t = pd.to_datetime(d.time, utc=True)
    ny = (t.dt.tz_convert("America/New_York") + pd.Timedelta(hours=7)).dt.date
    b = d.groupby(ny.values).agg({"open": "first", "high": "max", "low": "min", "close": "last"})
    b.index = pd.to_datetime(b.index).tz_localize("UTC")
    pc = b.close.shift()
    tr = np.maximum(b.high, pc.fillna(b.close)) - np.minimum(b.low, pc.fillna(b.close))
    b["atr"] = tr.ewm(alpha=1 / 14, adjust=False).mean()
    return b[b.index.dayofweek < 5]


def trades_from_signal(b, buy, sell, cost):
    """long-only, one unit: enter at the close of a buy-signal day, exit at the close of a sell-signal day"""
    C, A, out, pos = b.close.values, b.atr.values, [], None
    for i in range(len(b)):
        if pos is None and buy[i]:
            pos = i
        elif pos is not None and sell[i]:
            out.append((b.index[pos], (C[i] - C[pos] - cost) / A[pos])); pos = None
    return out


def turtle(b):
    c = b.close; mx = c.shift(1).rolling(25).max(); mn = c.shift(1).rolling(25).min()
    return (mn > c).values, (mx < c).values


def mavg(b):
    s = b.close.rolling(6, min_periods=1).mean(); l = b.close.rolling(12, min_periods=1).mean()
    sig = (s > l).astype(float); sig.iloc[:12] = 0; pos = sig.diff().fillna(0).values
    return pos == 1, pos == -1


def rolling_agent(b, delay=5):
    C = b.close.values; buy = np.zeros(len(C), bool); sell = np.zeros(len(C), bool)
    state, dec, cur = 1, 0, C[0]                       # initial_state = 1 as in the notebook
    for i in range(1, len(C)):
        if C[i] < cur and state == 0:
            if dec < delay: dec += 1
            else: state = 1; buy[i] = True; dec = 0
        if C[i] > cur and state == 1:
            if dec < delay: dec += 1
            else: state = 0; sell[i] = True; dec = 0
        cur = C[i]
    return buy, sell


def summ(rows):
    if not rows: return dict(n=0)
    r = np.array([x[1] for x in rows])
    return dict(n=len(r), R=round(r.sum(), 1), t=round(r.mean() / r.std(ddof=1) * math.sqrt(len(r)), 2) if len(r) > 2 else None,
                win_pct=round(100 * (r > 0).mean(), 1))


# ---------------- evolution-strategy agent (numpy, as in the notebook) ----------------
class Model:
    def __init__(self, n_in, n_hid, n_out, rng):
        self.weights = [rng.standard_normal((n_in, n_hid)), rng.standard_normal((n_hid, n_out)), rng.standard_normal((1, n_hid))]

    def predict(self, x):
        return np.dot(np.dot(x, self.weights[0]) + self.weights[-1], self.weights[1])


def es_rollout(w, model, X, C):
    """run the agent over a period; returns list of (entry_idx, exit_idx) round trips (FIFO inventory, as written)"""
    model.weights = w
    acts = np.argmax(model.predict(X), axis=1)
    inv, rt = [], []
    for t, a in enumerate(acts):
        if a == 1: inv.append(t)
        elif a == 2 and inv: rt.append((inv.pop(0), t))
    return rt


def es_run(seed):
    out = {}
    for p in P:
        b = daily(p); C = b.close.values; A = b.atr.values; cost = B.SPREAD[p] * B.pip(p)
        d = np.diff(C, prepend=C[0])
        X = np.stack([np.concatenate([np.zeros(max(0, 30 - i)), d[max(1, i - 29):i + 1]])[-30:] for i in range(len(C))])
        X = X / np.nanstd(X[:np.searchsorted(b.index, CUT)])   # scale by training-period volatility only
        tr = b.index < CUT; Xtr, Ctr = X[tr], C[tr]
        rng = np.random.default_rng(seed); model = Model(30, 500, 3, rng); w = [x.copy() for x in model.weights]
        def reward(wt):
            rt = es_rollout(wt, model, Xtr, Ctr)
            return sum(Ctr[j] - Ctr[i] - cost for i, j in rt) / Ctr[0] * 100
        for it in range(500):                                  # population 15, sigma 0.1, lr 0.03 (notebook values)
            pop = [[rng.standard_normal(x.shape) for x in w] for _ in range(15)]
            rew = np.array([reward([w[k] + 0.1 * e[k] for k in range(3)]) for e in pop])
            if rew.std() == 0: continue
            rew = (rew - rew.mean()) / rew.std()
            for k in range(3):
                w[k] = w[k] + 0.03 / (15 * 0.1) * np.dot(np.array([e[k] for e in pop]).T, rew).T
        te = ~tr; Xte, Cte, Ate, ix = X[te], C[te], A[te], b.index[te]
        rt = es_rollout(w, model, Xte, Cte)
        rows = [(ix[i], (Cte[j] - Cte[i] - cost) / Ate[i]) for i, j in rt]
        agentR = float(sum(r for _, r in rows))
        def score_acts(a):
            inv, tot = [], 0.0
            for t, x in enumerate(a):
                if x == 1: inv.append(t)
                elif x == 2 and inv: i = inv.pop(0); tot += (Cte[t] - Cte[i] - cost) / Ate[i]
            return tot
        model.weights = w; acts = np.argmax(model.predict(Xte), axis=1); prng = np.random.default_rng(1000 + seed)
        shuf = np.array([score_acts(prng.permutation(acts)) for _ in range(200)])
        n = len(acts); shifts = prng.integers(60, n - 60, 200)
        circ = np.array([score_acts(np.roll(acts, int(k))) for k in shifts])
        unt = []
        for _ in range(50):
            m2 = Model(30, 500, 3, prng); unt.append(score_acts(np.argmax(m2.predict(Xte), axis=1)))
        unt = np.array(unt)
        out[p] = {"train_reward_pct": round(reward(w), 1), "test_2015_2026": summ(rows), "agent_R": round(agentR, 1),
                  "beats_shuffled_pct": round(float((shuf < agentR).mean() * 100), 1),
                  "beats_time_shifted_pct": round(float((circ < agentR).mean() * 100), 1), "time_shifted_median_R": round(float(np.median(circ)), 1),
                  "beats_untrained_pct": round(float((unt < agentR).mean() * 100), 1), "untrained_median_R": round(float(np.median(unt)), 1),
                  "actions_buy_sell_hold": [int((acts == 1).sum()), int((acts == 2).sum()), int((acts == 0).sum())]}
        print(p, json.dumps(out[p]), flush=True)
    return out


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "rules":
        res = {}
        for name, fn in [("turtle", turtle), ("moving_average", mavg), ("signal_rolling", rolling_agent)]:
            res[name] = {}; pooled = {"old": [], "new": []}
            for p in P:
                b = daily(p); buy, sell = fn(b)
                rows = trades_from_signal(b, buy, sell, B.SPREAD[p] * B.pip(p))
                old = [x for x in rows if x[0] < CUT]; new = [x for x in rows if x[0] >= CUT]
                pooled["old"] += old; pooled["new"] += new
                res[name][p] = {"2004-2014": summ(old), "2015-2026": summ(new)}
            res[name]["POOLED"] = {"2004-2014": summ(pooled["old"]), "2015-2026": summ(pooled["new"]),
                                   "markets_positive_2015_2026": sum(1 for p in P if res[name][p]["2015-2026"].get("R", 0) > 0)}
            print(name, json.dumps(res[name]["POOLED"]), flush=True)
        json.dump(res, open(os.path.join(ROOT, "research/results/batch35_spm_rules_2026-12-28.json"), "w"), indent=1)
    else:
        seed = int(sys.argv[2]); res = es_run(seed)
        json.dump(res, open(os.path.join(ROOT, f"research/results/batch35_spm_es_strict_seed{seed}_2026-12-28.json"), "w"), indent=1)
