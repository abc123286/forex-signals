#!/usr/bin/env python3
"""Score the VOLUME version of the D-shape forward test from an MT5 5-minute export (same files/format as
research/data/mt5_m5v: time,open,high,low,close,tick_volume). Same rules as dshape_test.py, but the profile uses
MT5 tick volume - exactly the backtested rule. Writes docs/data/dshape_volume.json for the dashboard.
  python research/dshape_mt5_score.py [folder]      (default research/data/mt5_m5v)"""
import sys, os, json
from datetime import datetime, timezone
import pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import dshape_test as T

folder = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "research/data/mt5_m5v")
start = sys.argv[2] if len(sys.argv) > 2 else T.START
done, last = [], None
for pair in T.PAIRS:
    d = pd.read_csv(os.path.join(folder, f"{pair.replace('/', '')}_5m.csv.gz"))
    t = pd.to_datetime(d.time, utc=True)
    bars = [{"time": x.to_pydatetime(), "open": o, "high": h, "low": l, "close": c, "volume": v}
            for x, o, h, l, c, v in zip(t, d.open, d.high, d.low, d.close, d.tick_volume) if x >= pd.Timestamp(start, tz="UTC") - pd.Timedelta(days=7)]
    by = {}
    for b in bars:
        by.setdefault(T.day_of(b["time"]), []).append(b)
    days = [k for k in sorted(by) if len(by[k]) >= 100]
    last_bar = bars[-1]["time"] if bars else None
    for i in range(1, len(days)):
        prev, day = days[i - 1], days[i]
        if str(day) < start or (last_bar and T.day_of(last_bar) == day):     # skip the unfinished last day
            continue
        pl = T.make_plan(pair, by[prev], by[day][0]["open"], use_volume=True)
        if pl["trade"]:
            sc = T.score(pair, pl, by[day])
            if sc["result"] != "none":
                done.append({"day": str(day), "pair": pair, **sc})
        last = max(last or str(day), str(day))
R = [x["R"] for x in done]
out = {"summary": {"from": start, "to": last, "trades": len(R), "wins": sum(1 for r in R if r > 0),
                   "total_R": round(sum(R), 2), "checked": datetime.now(timezone.utc).isoformat(timespec="seconds")},
       "trades": sorted(done, key=lambda x: (x["day"], x["pair"]))}
json.dump(out, open(os.path.join(ROOT, "docs/data/dshape_volume.json"), "w"), indent=1, default=str)
print(json.dumps(out["summary"]))
