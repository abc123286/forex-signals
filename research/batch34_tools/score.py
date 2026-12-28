"""Score freqtrade-strategies runs (batch 34). Usage: python3 score.py <outdir> <stage: find|confirm>"""
import json, glob, os, sys, math
import numpy as np
d, stage = sys.argv[1], sys.argv[2]
rows = []
for f in sorted(glob.glob(os.path.join(d, "*.jsonl"))):
    name = os.path.basename(f)[:-6]
    recs = [json.loads(l) for l in open(f) if l.startswith("{\"strategy\"")]
    if not recs:
        rows.append(dict(strategy=name, status="could not run (no output)")); continue
    errs = [r for r in recs if "error" in r]
    if len(errs) == len(recs):
        rows.append(dict(strategy=name, status="could not run", error=errs[0]["error"][:160])); continue
    allr, per = [], {}
    for r in recs:
        if "error" in r: continue
        x = np.array(r["r"]); per[r["pair"]] = round(float(x.sum()) * 100, 2); allr += list(x)
    x = np.array(allr)
    t = float(x.mean() / x.std(ddof=1) * math.sqrt(len(x))) if len(x) > 2 and x.std() > 0 else 0.0
    pos = sum(1 for v in per.values() if v > 0)
    ok = (t >= 1.0 and pos >= 6) if stage == "find" else (t >= 2.0 and pos >= 6)
    rows.append(dict(strategy=name, tf=recs[0].get("tf"), trades=len(x), total_return_pct=round(float(x.sum()) * 100, 1),
                     win_pct=round(float((x > 0).mean()) * 100, 1) if len(x) else None, t=round(t, 2), markets_positive=pos,
                     markets_run=len(per), passes=bool(ok), per_market_return_pct=per))
json.dump(rows, open(os.path.join(d, f"summary_{stage}.json"), "w"), indent=1)
for r in sorted(rows, key=lambda r: -r.get("t", -99)):
    if "status" in r: print(f"{r['strategy']:32s} {r['status']} {r.get('error', '')[:90]}")
    else: print(f"{r['strategy']:32s} tf={r['tf']:4s} n={r['trades']:6d} ret={r['total_return_pct']:8.1f}% win={r['win_pct']}% t={r['t']:6.2f} pos={r['markets_positive']}/{r['markets_run']} {'PASS' if r['passes'] else ''}")
