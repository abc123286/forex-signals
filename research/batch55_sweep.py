#!/usr/bin/env python3
"""Batch 55: previous-day sweep + wick POI. See PREREGISTRATION_batch55.md"""
import sys, os, json
import numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [ROOT, os.path.join(ROOT, "research")]
import batch16_search as B, batch52_eas as E, batch53_more as M


def trades(p, var, cm=1.0):
    d = M.bars(p, "d1"); h = E.bars(p, "h1")
    ny = h.index.tz_convert("America/New_York") + pd.Timedelta(hours=7); key = ny.floor("1D").tz_localize(None).tz_localize("UTC")
    hk = pd.Series(key, index=h.index); groups = {k: g.index for k, g in h.groupby(key)}
    O, Hh, L, C = h.open.values, h.high.values, h.low.values, h.close.values; pos = {t: i for i, t in enumerate(h.index)}
    cost = B.SPREAD[p] * B.pip(p) * cm; out = []; busy = -1
    dd = d.reset_index(); idx = list(d.index)
    for s in range(2, len(d) - 1):
        S, P0 = d.iloc[s], d.iloc[s - 1]; a = S.atr
        if not a > 0: continue
        up = S.high > P0.high and P0.low < S.close < P0.high
        dn = S.low < P0.low and P0.low < S.close < P0.high
        if up == dn: continue
        side = -1 if up else 1
        if side < 0:
            wb, wt = max(S.open, S.close), S.high; sl = S.high + 0.1 * a; tp = P0.low
        else:
            wb, wt = S.low, min(S.open, S.close); sl = S.low - 0.1 * a; tp = P0.high
        if var == "V1": e = wb if side < 0 else wt
        elif var == "V2": e = (wb + wt) / 2
        else:
            g = groups.get(idx[s]); e = None
            if g is None: continue
            ii = [pos[t] for t in g]
            for k in range(len(ii) - 2):
                i1, i3 = ii[k], ii[k + 2]
                if side < 0 and L[i1] > Hh[i3] and Hh[i3] >= wb and L[i1] <= wt:
                    cand = Hh[i3]; e = cand if e is None else max(e, cand)
                if side > 0 and Hh[i1] < L[i3] and L[i3] <= wt and Hh[i1] >= wb:
                    cand = L[i3]; e = cand if e is None else min(e, cand)
            if e is None: continue
        rk = abs(sl - e); rw = abs(tp - e)
        if rk <= 0 or rw < rk: continue
        nxt = groups.get(idx[s + 1])
        if nxt is None: continue
        ii = [pos[t] for t in nxt]
        if ii[0] <= busy: continue
        fill = None
        for i in ii:
            if (side < 0 and Hh[i] >= e) or (side > 0 and L[i] <= e): fill = i; break
        if fill is None: continue
        px = None; end = min(len(C) - 1, fill + 72)
        for i in range(fill, end + 1):
            if (side < 0 and Hh[i] >= sl) or (side > 0 and L[i] <= sl): px = sl; break
            if i > fill or True:
                if (side < 0 and L[i] <= tp and i > fill) or (side > 0 and Hh[i] >= tp and i > fill): px = tp; break
        if px is None: px = C[end]; i = end
        busy = i
        out.append((h.index[fill], (side * (px - e) - cost) / rk))
    return out


if __name__ == "__main__":
    res = {}
    for v in ("V1", "V2", "V3"):
        res[v] = E.evaluate(f"sweep_{v}", lambda p: trades(p, v), E.CUT_H)
        json.dump(res, open(os.path.join(ROOT, "research/results/batch55_sweep_2027-01-01.json"), "w"), indent=1, default=str)
