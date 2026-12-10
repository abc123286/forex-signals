#!/usr/bin/env python3
"""Batch 6c (exploratory, asked by user): K1 = C3 with SL 1.5 ATR / TP 2R, but close on FRIDAY instead of next Monday.
Exit hours (UTC): Fri 15:00 (= 11pm MYT Fri), Fri 20:00 (= 4am MYT Sat, last full hour before close).
Same benchmarks as 6b. Not pre-registered as a pass/fail rule -> results are a guide only."""
import json, os, sys
from datetime import datetime, timedelta, timezone
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "research")]
import batch6_test as T, batch6b_c3_sltp as K, save_history as SH, signals as S, improvement_test as I


def weeks(h1s, k, tp_r, exit_hours_after):
    cot = T.load_cot(); rows = []
    for ccy, (p, sgn) in T.COT_PAIRS.items():
        h1 = h1s[p]; hidx = {h["time"]: i for i, h in enumerate(h1)}
        dly = T.daily(h1); didx = {c["time"]: i for i, c in enumerate(dly)}; atr = T.atr20(dly)
        pip = S.pip_size(p); w = cot[ccy]
        for j in range(len(w)):
            t0 = w[j]["date"] + timedelta(days=6)
            t1 = t0 + timedelta(hours=exit_hours_after)
            if t0 < T.START or t0 not in hidx or t1 not in hidx or t0 not in didx or atr[didx[t0] - 1] is None:
                continue
            a = atr[didx[t0] - 1]; i0, i1 = hidx[t0], hidx[t1]
            e, end = h1[i0]["open"], h1[i1]["open"]; path = h1[i0:i1]; cost = T.SPREAD[p] * pip
            rows.append((t0, p, ccy, T.cot_signal("C3", w, j),
                         K.sim(path, end, e, sgn, k * a, tp_r, cost), K.sim(path, end, e, -sgn, k * a, tp_r, cost)))
    return rows


def main():
    fake = "--fake" in sys.argv
    h1s = {p: SH.load(p) for p in SH.PAIRS}
    if fake:
        h1s = {p: I.fake_h1(h, 1700 + n) for n, (p, h) in enumerate(h1s.items())}
    R = {"fake_prices": fake}
    for name, hrs in [("Close next Monday 8am MYT (K1 original)", 168),
                      ("Close Friday 11pm MYT", 4 * 24 + 15), ("Close Saturday 4am MYT (just before market close)", 4 * 24 + 20)]:
        rows = weeks(h1s, 1.5, 2.0, hrs)
        R[name] = K.evaluate(rows)
        tr = [(r[4] if r[3] == 1 else r[5]) for r in rows if r[3]]
        R[name]["hit_TP_%"] = round(100 * sum(x > 1.9 for x in tr) / len(tr), 1)
        R[name]["hit_SL_%"] = round(100 * sum(x <= -0.99 for x in tr) / len(tr), 1)
        print(name, R[name], flush=True)
    now = datetime.now(timezone.utc)
    json.dump(R, open(os.path.join(ROOT, "research", "results", f"batch6c_friday_exit_{now:%Y-%m-%d}{'_FAKE' if fake else ''}.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
