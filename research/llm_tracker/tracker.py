#!/usr/bin/env python3
"""Claude daily direction tracker helper (see README.md). Does all the arithmetic so the daily run only makes calls.
  python3 research/llm_tracker/tracker.py status            -> latest prices, ATR, open calls, running score
  python3 research/llm_tracker/tracker.py score             -> scores calls whose reference time is >= 23 h old
  python3 research/llm_tracker/tracker.py add '<json list>' -> appends calls [{"pair","call","confidence","why"}]
"""
import csv, json, math, os, sys
from datetime import datetime, timedelta, timezone
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
CALLS = os.path.join(HERE, "calls.csv"); DESK = os.path.join(ROOT, "docs", "data", "claude_desk.json")
PAIRS = ["EUR/USD", "GBP/USD", "USD/JPY", "XAU/USD"]
PIP = {"EUR/USD": 0.0001, "GBP/USD": 0.0001, "USD/JPY": 0.01, "XAU/USD": 0.1}
SPREAD = {"EUR/USD": 0.7, "GBP/USD": 0.8, "USD/JPY": 0.8, "XAU/USD": 1.8}
FIELDS = ["id", "made_utc", "pair", "ref_time_utc", "ref_price", "call", "confidence", "why", "scored_utc", "later_price", "move", "win", "R"]


def now(): return datetime.now(timezone.utc)
def iso(t): return t.strftime("%Y-%m-%dT%H:%M:%SZ")
def parse(s): return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def desk():
    d = json.load(open(DESK)); out = {}
    for p in PAIRS:
        v = d["live"][p]; h1 = v["h1"]
        closed = [c for c in h1 if parse(c[0]) + timedelta(hours=1) <= parse(d["updated"])]
        last = closed[-1]; t_close = parse(last[0]) + timedelta(hours=1)
        days = {}
        for c in h1:                                   # daily bars, day boundary 21:00 UTC
            k = (parse(c[0]) + timedelta(hours=3)).date(); days.setdefault(k, []).append(c)
        ks = sorted(days); bars = [(max(c[2] for c in days[k]), min(c[3] for c in days[k]), days[k][-1][4]) for k in ks]
        trs = [max(h, pc) - min(l, pc) for (h, l, _), (_, _, pc) in zip(bars[1:], bars[:-1])]
        atr = sum(trs[-14:]) / max(1, len(trs[-14:]))
        out[p] = dict(price=float(last[4]), time=iso(t_close), atr=atr, updated=d["updated"])
    return out


def load():
    if not os.path.exists(CALLS): return []
    return list(csv.DictReader(open(CALLS)))


def save(rows):
    with open(CALLS, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS); w.writeheader(); w.writerows(rows)


def stats(rows):
    s = [r for r in rows if r["win"] != ""]; n = len(s); w = sum(r["win"] == "1" for r in s); R = sum(float(r["R"]) for r in s)
    p = sum(math.comb(n, k) for k in range(w, n + 1)) / 2 ** n if n else 1.0
    return dict(scored=n, wins=w, hit_pct=round(100 * w / n, 1) if n else None, total_R=round(R, 2), p_value_vs_coin=round(p, 4),
                open=sum(1 for r in rows if r["win"] == ""))


def score(rows, D):
    for r in rows:
        if r["win"] != "": continue
        p = r["pair"]; d = D[p]
        if parse(d["time"]) - parse(r["ref_time_utc"]) < timedelta(hours=23): continue
        move = d["price"] - float(r["ref_price"]); sgn = 1 if r["call"] == "UP" else -1
        r.update(scored_utc=iso(now()), later_price=f'{d["price"]:.5f}', move=f"{move:.5f}", win="1" if sgn * move > 0 else "0",
                 R=f'{(sgn * move - SPREAD[p] * PIP[p]) / d["atr"]:.4f}')
    return rows


if __name__ == "__main__":
    cmd = sys.argv[1]; D = desk(); rows = load()
    if cmd == "status":
        print(json.dumps({"prices": D, "open_calls": [r for r in rows if r["win"] == ""], "stats": stats(rows)}, indent=1))
    elif cmd == "score":
        save(score(rows, D)); print(json.dumps(stats(load())))
    elif cmd == "add":
        new = json.loads(sys.argv[2]); t = now()
        if parse(D["EUR/USD"]["updated"]) < t - timedelta(minutes=40): sys.exit("ERROR: desk file is stale - no calls added")
        today = {(r["pair"], r["made_utc"][:10]) for r in rows}
        for c in new:
            p = c["pair"]; assert p in PAIRS and c["call"] in ("UP", "DOWN") and int(c["confidence"]) in (1, 2, 3)
            if (p, iso(t)[:10]) in today: print("skip duplicate", p); continue
            rows.append(dict(id=f'{t:%Y%m%d}{p.replace("/", "")}', made_utc=iso(t), pair=p, ref_time_utc=D[p]["time"],
                             ref_price=f'{D[p]["price"]:.5f}', call=c["call"], confidence=str(int(c["confidence"])),
                             why=str(c.get("why", ""))[:200].replace("\n", " "), scored_utc="", later_price="", move="", win="", R=""))
        save(rows); print(json.dumps(stats(rows)))
