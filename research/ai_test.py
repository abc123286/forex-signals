#!/usr/bin/env python3
"""AI (machine learning) strategy test. Rules: research/PREREGISTRATION_ai_test.md. No API credits.
    python research/ai_test.py [--fake]"""
import json
import math
import os
import random
import statistics
import sys
from datetime import datetime, timezone

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "research"))
import signals as S
import save_history as SH
import smc_batch_test as B
import improvement_test as I

PAIRS = ["EUR/USD", "GBP/USD", "USD/JPY", "XAU/USD", "AUD/USD", "NZD/USD", "USD/CAD", "USD/CHF", "EUR/GBP"]
SPLIT = datetime(2023, 4, 1, tzinfo=timezone.utc)
START = datetime(2020, 2, 1, tzinfo=timezone.utc)
B.SPREADS.setdefault("XAU/USD", 1.8)


def ema(x, n):
    out, k, e = [], 2 / (n + 1), None
    for v in x:
        e = v if e is None else e + k * (v - e)
        out.append(e)
    return out


def features(X):
    c, atr = X["c"], X["atr"]
    cl = [x["close"] for x in c]
    rsi = I._rsi(cl)
    adx = I._adx(c)
    e20, e50, e200 = ema(cl, 20), ema(cl, 50), ema(cl, 200)
    rows = {}
    for i in range(220, len(c)):
        a = atr[i]
        if not a or rsi[i] is None or adx[i] is None:
            continue
        past = [v for v in atr[i - 100:i] if v]
        w = cl[i - 19:i + 1]
        m, sd = sum(w) / 20, statistics.pstdev(w) or 1e-12
        hi48, lo48 = max(x["high"] for x in c[i - 47:i + 1]), min(x["low"] for x in c[i - 47:i + 1])
        rng = max(c[i]["high"] - c[i]["low"], 1e-12)
        t = c[i]["time"]
        dt = X["daily_trend"](t.date())
        f = [(cl[i] - cl[i - n]) / a for n in (1, 2, 3, 6, 12, 24, 42)]
        f += [rsi[i], adx[i], a / statistics.median(past), (cl[i] - e20[i]) / a, (cl[i] - e50[i]) / a,
              (cl[i] - e200[i]) / a, dt or 0, (cl[i] - (m - 2 * sd)) / (4 * sd),
              (c[i]["close"] - c[i]["open"]) / rng, (c[i]["high"] - max(c[i]["open"], c[i]["close"])) / rng,
              (min(c[i]["open"], c[i]["close"]) - c[i]["low"]) / rng, (hi48 - cl[i]) / a, (cl[i] - lo48) / a,
              math.sin(2 * math.pi * (t.hour + 4) / 24), math.cos(2 * math.pi * (t.hour + 4) / 24), t.weekday()]
        rows[i] = f
    return rows


def labels(X, p, i):
    """Outcome (R) of a BUY and a SELL entered at the next candle's open (cautious counting for learning)."""
    a, c = X["atr"][i], X["c"]
    out = {}
    for d, sgn in (("BUY", 1), ("SELL", -1)):
        s = {"i": i, "dir": d, "kind": "market", "entry": None, "sl": c[i]["close"] - sgn * 1.5 * a}
        t = I.sim(c, X["hours"], s, S.pip_size(p), B.SPREADS[p], False)
        out[d] = t
    return out


def build(ctx):
    data = []
    for p in PAIRS:
        X = ctx[p]
        for i, f in features(X).items():
            if X["c"][i]["time"] < START:
                continue
            lb = labels(X, p, i)
            if not lb["BUY"] or not lb["SELL"]:
                continue
            data.append({"p": p, "i": i, "t": X["c"][i]["time"], "end": X["c"][max(lb["BUY"]["end"], lb["SELL"]["end"])]["time"],
                         "f": f, "buy": lb["BUY"], "sell": lb["SELL"]})
    return data


def trades_from(ctx, rows, pb, ps, thr, fair):
    """Pick a side when its predicted win chance > thr; re-simulate with the chosen counting; one per pair."""
    per = {}
    for r, b, s_ in zip(rows, pb, ps):
        if max(b, s_) <= thr:
            continue
        d = "BUY" if b >= s_ else "SELL"
        X = ctx[r["p"]]
        sgn = 1 if d == "BUY" else -1
        a = X["atr"][r["i"]]
        st = {"i": r["i"], "dir": d, "kind": "market", "entry": None, "sl": X["c"][r["i"]]["close"] - sgn * 1.5 * a}
        t = I.sim(X["c"], X["hours"], st, S.pip_size(r["p"]), B.SPREADS[r["p"]], fair)
        so = dict(st, dir="SELL" if d == "BUY" else "BUY", sl=X["c"][r["i"]]["close"] + sgn * 1.5 * a)
        o = I.sim(X["c"], X["hours"], so, S.pip_size(r["p"]), B.SPREADS[r["p"]], fair)
        if t and o:
            t["pair"], t["opp"] = r["p"], o["r"]
            per.setdefault(r["p"], []).append(t)
    out = []
    for p, ts in per.items():
        out += B.sequence(ts)
    return out


def summary(ts, mid):
    tot = sum(t["r"] for t in ts)
    rng = random.Random(1)
    beats = sum(tot > sum(t["opp"] if rng.random() < .5 else t["r"] for t in ts) for _ in range(2000)) / 2000 if ts else 0
    pp = {}
    for t in ts:
        pp[t["pair"]] = round(pp.get(t["pair"], 0) + t["r"], 1)
    return {"trades": len(ts), "win_%": round(100 * sum(t["r"] > 0 for t in ts) / max(len(ts), 1), 1),
            "total_R": round(tot, 1), "first_half_R": round(sum(t["r"] for t in ts if t["time"] < mid), 1),
            "second_half_R": round(sum(t["r"] for t in ts if t["time"] >= mid), 1),
            "beats_coin_flip_%": round(100 * beats, 1), "per_market_R": pp,
            "markets_positive": f"{sum(v > 0 for v in pp.values())}/{len(PAIRS)}"}


def main():
    fake = "--fake" in sys.argv
    now = datetime.now(timezone.utc)
    h1s = {p: SH.load(p) for p in PAIRS}
    if fake:
        h1s = {p: I.fake_h1(h, 500 + n) for n, (p, h) in enumerate(h1s.items())}
    ctx = B.prepare(h1s, now)
    data = build(ctx)
    learn = sorted([r for r in data if r["end"] < SPLIT], key=lambda r: r["t"])     # purge: outcome known before split
    exam = [r for r in data if r["t"] >= SPLIT]
    cut = int(len(learn) * 0.75)
    fit, val = learn[:cut], learn[cut:]
    Xf = np.array([r["f"] for r in fit])
    yb = np.array([r["buy"]["r"] > 0 for r in fit])
    ys = np.array([r["sell"]["r"] > 0 for r in fit])
    print(f"learning rows {len(learn)} (fit {len(fit)}, pick-level {len(val)}), exam rows {len(exam)}; "
          f"BUY win rate in learning {yb.mean():.2f}, SELL {ys.mean():.2f}")
    out = {"generated": S.iso(now), "fake_prices": fake, "learning": f"{START.date()} -> {SPLIT.date()}",
           "exam": f"{SPLIT.date()} -> {exam[-1]['t'].date()}", "models": {}}
    texam = sorted(r["t"] for r in exam)
    mid = texam[len(texam) // 2]
    models = {"main: gradient-boosted trees": lambda: HistGradientBoostingClassifier(max_iter=200, learning_rate=0.05, random_state=0),
              "info: logistic regression": lambda: make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000))}
    for name, mk in models.items():
        mb, ms = mk().fit(Xf, yb), mk().fit(Xf, ys)
        # pick the confidence level on the held-back part of the learning period
        Xv = np.array([r["f"] for r in val])
        pb, ps = mb.predict_proba(Xv)[:, 1], ms.predict_proba(Xv)[:, 1]
        best = None
        for thr in np.arange(0.30, 0.70, 0.01):
            ts = trades_from(ctx, val, pb, ps, thr, False)
            if len(ts) >= 100 and (best is None or sum(t["r"] for t in ts) > best[1]):
                best = (round(float(thr), 2), sum(t["r"] for t in ts), len(ts))
        if best is None:
            out["models"][name] = {"error": "no confidence level gave 100 trades in the learning check"}
            print(name, "no level")
            continue
        thr = best[0]
        # learning-period result (in-sample, for comparison), then the exam
        Xl = np.array([r["f"] for r in learn])
        tl = trades_from(ctx, learn, mb.predict_proba(Xl)[:, 1], ms.predict_proba(Xl)[:, 1], thr, False)
        Xe = np.array([r["f"] for r in exam])
        pbe, pse = mb.predict_proba(Xe)[:, 1], ms.predict_proba(Xe)[:, 1]
        res = {"confidence_level": thr, "level_check": {"trades": best[2], "R": round(best[1], 1)},
               "learning_period_cautious": {"trades": len(tl), "total_R": round(sum(t["r"] for t in tl), 1)}}
        for count, fair in (("cautious", False), ("fair", True)):
            res[f"exam_{count}"] = summary(trades_from(ctx, exam, pbe, pse, thr, fair), mid)
        c, f = res["exam_cautious"], res["exam_fair"]
        res["PASS"] = (c["total_R"] > 0 and f["total_R"] > 0 and f["first_half_R"] > 0 and f["second_half_R"] > 0
                       and f["beats_coin_flip_%"] >= 99.5 and int(f["markets_positive"].split("/")[0]) >= 6)
        out["models"][name] = res
        print(name, json.dumps(res))
    path = os.path.join(ROOT, "research", "results", f"ai_test_{now.strftime('%Y-%m-%d')}{'_FAKE' if fake else ''}.json")
    json.dump(out, open(path, "w"), indent=1, default=str)
    print("saved", path)


if __name__ == "__main__":
    main()
