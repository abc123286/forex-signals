#!/usr/bin/env python3
"""Re-test the 3 live systems on the longer price library (from Jan 2020).
The years before Apr 2023 were NOT used when the systems were designed or their pairs chosen,
so they are a genuine out-of-sample check. Uses no API credits."""
import json
import os
import random
import sys
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "research"))
import signals as S
import save_history as SH
import smc_batch_test as B
import orderblock as OB
import fvg as F
import improvement_test as I
import backtest as BT

NEW_END = datetime(2023, 4, 10, tzinfo=timezone.utc)      # old library started here


def yearly(rows):
    out = {}
    for t, r in rows:
        y = out.setdefault(str(t.year), [0, 0, 0.0])
        y[0] += 1
        y[1] += r > 0
        y[2] += r
    return {k: {"trades": v[0], "win_%": round(100 * v[1] / v[0], 1), "R": round(v[2], 1)} for k, v in sorted(out.items())}


def part(rows, a, b):
    x = [r for t, r in rows if a <= t < b]
    return {"trades": len(x), "win_%": round(100 * sum(r > 0 for r in x) / max(len(x), 1), 1), "R": round(sum(x), 1)}


def coin(ctx, finder, pairs, spreads, fair, a, b, runs=2000):
    """Beats coin-flip direction on the same (sequenced) trades within [a, b)."""
    real, mirror = [], []
    for p in pairs:
        X = ctx[p]
        setups = finder(X["c"], X["atr"], X)
        rr, bb = B.make_trades(X["c"], X["hours"], setups, p, spreads[p], 2.0, B.WAIT, fair)
        ts = []
        for t, m in zip(rr, bb):
            if t is not None and a <= t["time"] < b:
                t["_m"] = m
                ts.append(t)
        for t in B.sequence(ts):
            m = t.pop("_m", None) or {}
            opp = next((v for v in m.values() if v is not t), None)
            real.append(t["r"])
            mirror.append(opp["r"] if opp else -t["r"])
    tot = sum(real)
    rng = random.Random(1)
    beats = sum(tot > sum(m if rng.random() < .5 else r for r, m in zip(real, mirror)) for _ in range(runs))
    return round(100 * beats / runs, 1)


def main():
    now = datetime.now(timezone.utc)
    pairs = SH.PAIRS
    h1s = {p: SH.load(p) for p in pairs}
    start = max(h1s[p][0]["time"] for p in ("EUR/USD", "GBP/USD", "USD/JPY", "XAU/USD", "USD/CAD", "NZD/USD", "EUR/GBP"))
    ctx = B.prepare(h1s, now)
    B.SPREADS.setdefault("XAU/USD", 1.8)
    out = {"generated": S.iso(now), "library_from": str(start.date()),
           "note": f"{start.date()} -> {NEW_END.date()} was never used to design the systems (out-of-sample)"}
    for name, (finder, own, sp) in (("Forex signals 2 (OB)", (I.ob_finder, OB.PAIRS, OB.SPREADS)),
                                    ("Forex signals 3 (FVG)", (B.ideas_fvg, F.PAIRS, F.SPREADS))):
        spreads = dict(B.SPREADS, **sp)
        others = [p for p in B.PAIRS if p not in own]
        res = {}
        for count, fair in (("cautious", False), ("fair", True)):
            rows, rows_o = [], []
            for grp, target in ((own, rows), (others, rows_o)):
                for t in I.trades_for(ctx, finder, grp, spreads, fair):
                    target.append((t["time"], t["r"]))
            per_pair = {}
            for t in I.trades_for(ctx, finder, own, spreads, fair):
                per_pair.setdefault(t["pair"], {}).setdefault("new", 0)
                k = "new" if t["time"] < NEW_END else "old"
                per_pair[t["pair"]][k] = round(per_pair[t["pair"]].get(k, 0) + t["r"], 1)
            res[count] = {"new_years_out_of_sample": part(rows, start, NEW_END),
                          "years_used_before": part(rows, NEW_END, now),
                          "beats_coin_flip_new_years_%": coin(ctx, finder, own, spreads, fair, start, NEW_END),
                          "per_year": yearly(rows), "per_pair_R_new_vs_old": per_pair,
                          "other_pairs_new_years": part(rows_o, start, NEW_END),
                          "other_pairs_old_years": part(rows_o, NEW_END, now)}
        out[name] = res
        print(name, json.dumps(res["cautious"], indent=0))
    # main bot (4 pairs, all levels) on the same library, cleaned like the live bot
    main = {}
    for prof in S.PROFILES:
        rows = []
        for p in S.PAIRS:
            closed = S.build_candles(S.clean_candles(p, h1s[p]), 4, now)
            ind = S.indicators(closed, 4)
            for t in BT.simulate(p, ind, prof, True):
                if t["status"] in ("win", "loss", "expired"):
                    rows.append((S.from_iso(t["created"]), t["r"]))
        main[prof] = {"new_years_out_of_sample": part(rows, start, NEW_END), "years_used_before": part(rows, NEW_END, now),
                      "per_year": yearly(rows)}
        print("main", prof, main[prof]["new_years_out_of_sample"], main[prof]["years_used_before"])
    out["Forex signals 1 (main bot)"] = main
    path = os.path.join(ROOT, "research", "results", f"long_history_{now.strftime('%Y-%m-%d')}.json")
    json.dump(out, open(path, "w"), indent=1, default=str)
    print("saved", path)


if __name__ == "__main__":
    main()
