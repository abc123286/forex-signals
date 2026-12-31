#!/usr/bin/env python3
"""Batch 54 part 4: Signal 3 + month-end S&P rule (+ Signal 2 COT from 2020) combined. See PREREGISTRATION_batch54.md."""
import sys, os, json
import numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [ROOT, os.path.join(ROOT, "research")]
import batch53_more as M, batch54_more as X
src = open(os.path.join(ROOT, "research/batch53_checks.py")).read().split("\nres = {}")[0]
G = {"__file__": os.path.join(ROOT, "research/batch53_checks.py")}; exec(src, G)

s3 = [(t, r) for p in M.P for (t, r, w) in M.s3_trades(p)]
me = [(t, r) for p in M.USDP for (t, r) in G["trades"](p)]
import batch6b_c3_sltp as K, save_history as SH
h1s = {p: SH.load(p) for p in SH.PAIRS}
rows = K.weeks(h1s, 1.5, 2.0)
cot = [(r[0], r[4] if r[3] == 1 else r[5]) for r in rows if r[3] and r[1] != "XAU/USD"]
print("COT trades", len(cot), "from", min(t for t, _ in cot))
res = {}
start_cot = pd.Timestamp(min(t for t, _ in cot)).tz_convert("UTC") if pd.Timestamp(min(t for t, _ in cot)).tzinfo else pd.Timestamp(min(t for t, _ in cot)).tz_localize("UTC")
for lab, start, parts in (("2004-2026", None, {"Signal 3": s3, "Month-end": me}),
                          ("2020-2026", start_cot, {"Signal 3": s3, "Month-end": me, "Signal 2 COT": cot})):
    out = {}; months = {}
    for k, tr in parts.items():
        m, st = X.stats_series(tr, start); out[k] = st; months[k] = m
    allt = [x for tr in parts.values() for x in tr]
    m, st = X.stats_series(allt, start); out["COMBINED"] = st
    mm = pd.DataFrame(months).fillna(0); out["monthly_correlation"] = mm.corr().round(2).to_dict()
    singles = [v["dd_share_of_profit"] for k, v in out.items() if k not in ("COMBINED", "monthly_correlation")]
    out["better"] = bool(st["dd_share_of_profit"] is not None and all(s is None or st["dd_share_of_profit"] < s for s in singles))
    res[lab] = out; print(lab, json.dumps(out, indent=1), flush=True)
json.dump(res, open(os.path.join(ROOT, "research/results/batch54_combine_2027-01-01.json"), "w"), indent=1, default=str)
