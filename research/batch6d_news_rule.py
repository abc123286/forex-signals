#!/usr/bin/env python3
"""Batch 6d: does closing signal 2 trades before red news help? Rules: PREREGISTRATION_batch6.md (6d)."""
import json, os, random, re, sys
from datetime import datetime, timedelta, timezone
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "research")]
import batch6_test as T, batch6b_c3_sltp as K, save_history as SH, signals as S, news_calendar as NC, improvement_test as I

END = datetime(2025, 3, 24, tzinfo=timezone.utc)
SPLIT = datetime(2023, 4, 1, tzinfo=timezone.utc)
CB = re.compile(r"Federal Funds Rate|Main Refinancing Rate|Official Bank Rate|^Cash Rate|Official Cash Rate|Overnight Rate|BOJ Policy Rate|SNB Policy Rate|Libor Rate")


def main():
    fake = "--fake" in sys.argv
    h1s = {p: SH.load(p) for p in SH.PAIRS}
    if fake:
        h1s = {p: I.fake_h1(h, 1800 + n) for n, (p, h) in enumerate(h1s.items())}
    ev = NC.load()
    cot = T.load_cot()
    rows = []
    for ccy, (p, sgn) in T.COT_PAIRS.items():
        if p == "XAU/USD":
            continue
        cur = set(p.split("/"))
        news_all = sorted(t for t, c, e in ev if c in cur)
        news_cb = sorted(t for t, c, e in ev if c in cur and CB.search(e))
        h1 = h1s[p]; hidx = {h["time"]: i for i, h in enumerate(h1)}
        dly = T.daily(h1); didx = {c["time"]: i for i, c in enumerate(dly)}; atr = T.atr20(dly)
        pip = S.pip_size(p); w = cot[ccy]; cost = T.SPREAD[p] * pip
        for j in range(len(w)):
            sig = T.cot_signal("C3", w, j)
            t0 = w[j]["date"] + timedelta(days=6)
            if not sig or t0 < T.START or t0 > END or t0 not in hidx or t0 not in didx or atr[didx[t0] - 1] is None:
                continue
            t1 = t0 + timedelta(days=4, hours=15)
            if t1 not in hidx:
                continue
            d = sig * sgn; a = atr[didx[t0] - 1]; risk = 1.5 * a; e = h1[hidx[t0]]["open"]
            res = []
            for news in (None, news_all, news_cb):
                stop = t1
                if news:
                    nx = next((t for t in news if t > t0 and t < t1), None)
                    if nx:
                        stop = max(t0, (nx - timedelta(hours=1)).replace(minute=0, second=0, microsecond=0))
                i0, i1 = hidx[t0], hidx.get(stop)
                if i1 is None:
                    i1 = next(k for k in range(i0, len(h1)) if h1[k]["time"] >= stop)
                res.append(K.sim(h1[i0:i1], h1[i1]["open"], e, d, risk, 2.0, cost))
            rows.append((t0, p) + tuple(res))
    R = {"fake_prices": fake, "trades": len(rows), "window": f"{min(r[0] for r in rows).date()} -> {max(r[0] for r in rows).date()}",
         "base_total_R": round(sum(r[2] for r in rows), 1)}
    rng = random.Random(4)
    for k, name in ((3, "N1 close 1h before any red news"), (4, "N2 close 1h before central-bank decisions")):
        diff = [r[k] - r[2] for r in rows]
        boot = sum(sum(rng.choice(diff) for _ in diff) > 0 for _ in range(5000)) / 50
        h1_ = sum(x for r, x in zip(rows, diff) if r[0] < SPLIT); h2_ = sum(x for r, x in zip(rows, diff) if r[0] >= SPLIT)
        res = [r[k] for r in rows]
        R[name] = {"total_R": round(sum(res), 1), "vs_base": round(sum(diff), 1), "win_%": round(100 * sum(x > 0 for x in res) / len(res), 1),
                   "trades_changed": sum(abs(x) > 1e-9 for x in diff), "bootstrap_improves_%": boot,
                   "improvement_halves": [round(h1_, 1), round(h2_, 1)],
                   "PASS": sum(diff) > 0 and boot >= 99 and h1_ > 0 and h2_ > 0}
    R["base_win_%"] = round(100 * sum(r[2] > 0 for r in rows) / len(rows), 1)
    print(json.dumps(R, indent=1))
    json.dump(R, open(os.path.join(ROOT, "research", "results", f"batch6d_news_rule_2026-12-12{'_FAKE' if fake else ''}.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
