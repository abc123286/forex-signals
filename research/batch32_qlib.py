#!/usr/bin/env python3
"""Batch 32A: Qlib benchmark (Alpha158 price features + LightGBM, benchmark params), walk-forward, daily."""
import sys, os, json, math, warnings
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, lightgbm as lgb
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "research"))
import batch16_search as B

def daily(p):
    t, o, h, l, c = B.load(p)
    T, O, H, L, C = B.resample(t, o, h, l, c, 86400, 4)
    d = pd.DataFrame({"open": O, "high": H, "low": L, "close": C}, index=pd.to_datetime(T, unit="s", utc=True))
    return d

def alpha158(d):
    o, h, l, c = d.open, d.high, d.low, d.close; f = {}
    f["KMID"] = (c - o) / o; f["KLEN"] = (h - l) / o; f["KMID2"] = (c - o) / (h - l + 1e-12)
    f["KUP"] = (h - np.maximum(o, c)) / o; f["KUP2"] = (h - np.maximum(o, c)) / (h - l + 1e-12)
    f["KLOW"] = (np.minimum(o, c) - l) / o; f["KLOW2"] = (np.minimum(o, c) - l) / (h - l + 1e-12)
    f["KSFT"] = (2 * c - h - l) / o; f["KSFT2"] = (2 * c - h - l) / (h - l + 1e-12)
    for k in range(5):
        f[f"OPEN{k}"] = o.shift(k) / c; f[f"HIGH{k}"] = h.shift(k) / c; f[f"LOW{k}"] = l.shift(k) / c
    r = c.pct_change()
    for w in (5, 10, 20, 30, 60):
        f[f"ROC{w}"] = c.shift(w) / c; f[f"MA{w}"] = c.rolling(w).mean() / c; f[f"STD{w}"] = c.rolling(w).std() / c
        x = np.arange(w); xm = x.mean()
        slope = c.rolling(w).apply(lambda y: np.polyfit(x, y, 1)[0], raw=True)
        f[f"BETA{w}"] = slope / c
        f[f"RSQR{w}"] = c.rolling(w).apply(lambda y: np.corrcoef(x, y)[0, 1] ** 2 if y.std() > 0 else 0, raw=True)
        f[f"MAX{w}"] = h.rolling(w).max() / c; f[f"MIN{w}"] = l.rolling(w).min() / c
        f[f"QTLU{w}"] = c.rolling(w).quantile(0.8) / c; f[f"QTLD{w}"] = c.rolling(w).quantile(0.2) / c
        f[f"RANK{w}"] = c.rolling(w).rank(pct=True)
        f[f"RSV{w}"] = (c - l.rolling(w).min()) / (h.rolling(w).max() - l.rolling(w).min() + 1e-12)
        f[f"IMAX{w}"] = h.rolling(w).apply(np.argmax, raw=True) / w; f[f"IMIN{w}"] = l.rolling(w).apply(np.argmin, raw=True) / w
        f[f"IMXD{w}"] = f[f"IMAX{w}"] - f[f"IMIN{w}"]
        up = r.clip(lower=0); dn = (-r).clip(lower=0)
        f[f"CNTP{w}"] = (r > 0).rolling(w).mean(); f[f"CNTN{w}"] = (r < 0).rolling(w).mean(); f[f"CNTD{w}"] = f[f"CNTP{w}"] - f[f"CNTN{w}"]
        f[f"SUMP{w}"] = up.rolling(w).sum() / (r.abs().rolling(w).sum() + 1e-12); f[f"SUMN{w}"] = dn.rolling(w).sum() / (r.abs().rolling(w).sum() + 1e-12)
        f[f"SUMD{w}"] = f[f"SUMP{w}"] - f[f"SUMN{w}"]
    return pd.DataFrame(f, index=d.index)

PARAMS = dict(objective="regression", learning_rate=0.2, max_depth=8, num_leaves=210, colsample_bytree=0.8879,
              subsample=0.8789, subsample_freq=1, reg_alpha=205.6999, reg_lambda=580.9768, n_estimators=200, verbose=-1, n_jobs=2)
if __name__ == "__main__":
    frames = []
    for p in B.MARKETS:
        d = daily(p); F = alpha158(d)
        pc = d.close.shift(); tr = np.maximum(d.high, pc.fillna(d.close)) - np.minimum(d.low, pc.fillna(d.close))
        atr = tr.ewm(alpha=1 / 14, adjust=False).mean()
        F["label"] = d.close.shift(-1) / d.close - 1                      # next day's return (known only tomorrow)
        F["move"] = d.close.shift(-1) - d.close; F["atr"] = atr; F["cost"] = B.SPREAD[p] * B.pip(p); F["mkt"] = p
        frames.append(F.dropna())
        print("features", p, len(frames[-1]), flush=True)
    D = pd.concat(frames); D["year"] = D.index.year
    feats = [c for c in D.columns if c not in ("label", "move", "atr", "cost", "mkt", "year")]
    preds = []
    for Y in range(2010, 2027):
        tr = D[D.year < Y]; te = D[D.year == Y]
        if te.empty: continue
        m = lgb.LGBMRegressor(**PARAMS).fit(tr[feats], tr["label"])
        te = te.copy(); te["pred"] = m.predict(te[feats]); preds.append(te)
        print("year", Y, flush=True)
    P = pd.concat(preds)
    P["R1"] = (np.sign(P.pred) * P.move - P.cost) / P.atr
    tt = lambda x: float(x.mean() / x.std(ddof=1) * math.sqrt(len(x)))
    out = {"per_market_sign": {}, "topk": {}}
    for lab, a, b in (("2010-2017", 2010, 2017), ("2018-2026", 2018, 2026)):
        s = P[(P.year >= a) & (P.year <= b)]
        out["per_market_sign"][lab] = dict(n=len(s), hit=round(100 * float((np.sign(s.pred) * s.move > 0).mean()), 2), R=round(float(s.R1.sum()), 1), t=round(tt(s.R1), 2),
                                           mk_pos=int((s.groupby("mkt").R1.sum() > 0).sum()))
    # TopK long/short: per day long top 2, short bottom 2
    rows = []
    for day, g in P.groupby(P.index):
        if len(g) < 6: continue
        g = g.sort_values("pred"); sel = pd.concat([g.head(2).assign(d=-1), g.tail(2).assign(d=1)])
        rows.append((day, float(((sel.d * sel.move - sel.cost) / sel.atr).mean())))
    T = pd.DataFrame(rows, columns=["t", "R"]).set_index("t")
    for lab, a, b in (("2010-2017", 2010, 2017), ("2018-2026", 2018, 2026)):
        s = T[(T.index.year >= a) & (T.index.year <= b)].R
        out["topk"][lab] = dict(days=len(s), R=round(float(s.sum()), 1), t=round(tt(s), 2), pct_days_up=round(100 * float((s > 0).mean()), 1))
    s = T[T.index >= "2024-01-01"].R; out["topk"]["2024-2026"] = dict(R=round(float(s.sum()), 1), t=round(tt(s), 2))
    s = P[P.index >= "2024-01-01"]; out["per_market_sign"]["2024-2026"] = dict(R=round(float(s.R1.sum()), 1), t=round(tt(s.R1), 2))
    out["per_market_sign"]["by_market_2018_2026"] = {k: round(float(v), 1) for k, v in P[P.year >= 2018].groupby("mkt").R1.sum().items()}
    print(json.dumps(out, indent=1))
    json.dump(out, open(os.path.join(ROOT, "research/results/batch32_qlib_2026-12-28.json"), "w"), indent=1)
