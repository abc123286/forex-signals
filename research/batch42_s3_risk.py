#!/usr/bin/env python3
"""Batch 42: Signal 3 risk check for a $300 account at 0.01 lot (information, not a strategy test).
Uses the exact live Signal 3 trades 2004-2026 (same engine as batch 41 BASE) and values each trade at TODAY's dollar
size per 1R for its market (1R = 1.5 x the latest ATR(14) in price x 0.01-lot units), so old years are not understated."""
import sys, os, json, math
import numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "research"))
src = open(os.path.join(ROOT, "research/batch41_s3_combos.py")).read()
exec(src.split("def run(variant):")[0])                           # imports, P, daily(), D, CUR (same engine as batch 41)

latest = {p: float(D[p].close.iloc[-1]) for p in P}
usd_per_quote = {"USD": 1.0, "JPY": 1 / latest["USD/JPY"], "CAD": 1 / latest["USD/CAD"], "CHF": 1 / latest["USD/CHF"],
                 "GBP": latest["GBP/USD"]}
UNITS = {p: (1.0 if p == "XAU/USD" else 1000.0) for p in P}          # 0.01 lot = 1 oz gold / 1,000 units of currency
USD_PER_R = {p: 1.5 * float(D[p].atr.iloc[-60:].mean()) * UNITS[p] * usd_per_quote[p.split("/")[1]] for p in P}


def trades(pairs, max_open=99):
    days = sorted(set().union(*[set(D[p].day) for p in pairs]))
    idx = {p: {d: i for i, d in enumerate(D[p].day)} for p in pairs}
    op, out = {}, []
    for day in days:
        for p in list(op):
            i = idx[p].get(day)
            if i is None: continue
            tr = op[p]; g = D[p]; s = tr["side"]; h, l, c = g.high[i], g.low[i], g.close[i]; tr["n"] += 1; px = None
            if (l <= tr["sl"]) if s > 0 else (h >= tr["sl"]): px = tr["sl"]
            elif (h >= tr["tp"]) if s > 0 else (l <= tr["tp"]): px = tr["tp"]
            elif tr["n"] >= 20: px = c
            if px is not None:
                R = (s * (px - tr["e"]) - tr["cost"]) / tr["risk"]
                out.append(dict(open=tr["day"], close=day, pair=p, R=R, usd=R * USD_PER_R[p])); del op[p]
        for p in pairs:
            i = idx[p].get(day)
            if i is None or p in op or len(op) >= max_open: continue
            g = D[p]; s = g.sig[i]; a = g.atr[i]
            if not s or np.isnan(a): continue
            e = g.close[i]
            op[p] = dict(side=s, e=e, sl=e - s * 1.5 * a, tp=e + s * 3.0 * a, risk=1.5 * a, n=0, day=day, cost=B.SPREAD[p] * B.pip(p))
    return pd.DataFrame(out)


def report(df, start=300.0):
    df = df.sort_values("close").reset_index(drop=True)
    cum = df.usd.cumsum().values; peak = np.maximum.accumulate(np.r_[0, cum])[1:]; dd = peak - cum
    streak = best = 0
    for x in df.R:
        streak = streak + 1 if x < 0 else 0; best = max(best, streak)
    # open trades at once and money at risk at once
    ev = sorted([(d, 1, p) for d, p in zip(df.open, df.pair)] + [(d, -1, p) for d, p in zip(df.close, df.pair)], key=lambda x: (x[0], x[1]))
    n = mx = 0; risk = mxr = 0.0
    for d, k, p in ev:
        n += k; risk += k * USD_PER_R[p]; mx = max(mx, n); mxr = max(mxr, risk)
    # every possible start month: does a $300 account reach $0 within 12 months / ever?
    months = pd.to_datetime(df.close).dt.to_period("M").unique(); bust12 = bust_any = 0; worst12 = []
    for m in months:
        sub = df[pd.to_datetime(df.close).dt.to_period("M") >= m]
        bal = start + sub.usd.cumsum().values
        in12 = sub[pd.to_datetime(sub.close) < (m.to_timestamp() + pd.DateOffset(months=12))]
        b12 = start + in12.usd.cumsum().values
        if len(b12) and b12.min() <= 0: bust12 += 1
        if len(bal) and bal.min() <= 0: bust_any += 1
        if len(b12): worst12.append(float(b12.min()))
    yr = df.groupby(pd.to_datetime(df.close).dt.year).usd.sum()
    return dict(trades=int(len(df)), per_year=round(len(df) / 23, 1), total_usd=round(float(cum[-1]), 0),
                avg_usd_per_trade=round(float(df.usd.mean()), 2), worst_drop_usd=round(float(dd.max()), 0),
                longest_losing_streak=int(best), most_trades_open_at_once=int(mx), most_usd_at_risk_at_once=round(mxr, 0),
                losing_years=int((yr < 0).sum()), years=int(len(yr)), worst_year_usd=round(float(yr.min()), 0),
                pct_start_months_hitting_zero_within_12m=round(100 * bust12 / len(months), 1),
                pct_start_months_hitting_zero_ever=round(100 * bust_any / len(months), 1),
                lowest_balance_within_12m_median=round(float(np.median(worst12)), 0))


res = {"usd_per_1R_at_0.01_lot_today": {p: round(v, 2) for p, v in USD_PER_R.items()}}
print(res, flush=True)
fx = [p for p in P if p != "XAU/USD"]
for name, pairs, mo in [("all 10 markets", P, 99), ("without gold", fx, 99), ("without gold, max 3 open", fx, 3),
                        ("without gold, max 1 open", fx, 1), ("gold only", ["XAU/USD"], 99)]:
    res[name] = report(trades(pairs, mo)); print(name, json.dumps(res[name]), flush=True)
json.dump(res, open(os.path.join(ROOT, "research/results/batch42_s3_risk_2026-12-29.json"), "w"), indent=1)
