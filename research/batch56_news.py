#!/usr/bin/env python3
"""Batch 56: follow the first hour after high-impact data releases. See PREREGISTRATION_batch56.md"""
import sys, os, json, re
import numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [ROOT, os.path.join(ROOT, "research")]
import batch16_search as B, batch52_eas as E, batch53_more as M, batch54_more as X
USDP = M.USDP
EXCL = re.compile(r"Speaks|Testif|Press Conference|Minutes|Statement|Votes|Summary|Report|Meeting|Summit|Announcement|"
                  r"Projections|Assessment|Budget|Auction|Eurogroup|Hearings|Asset Purchase|Reserves|Survey|Financial Stability|"
                  r"Crude Oil|Election|Vote|Holiday|Bank Holiday", re.I)
DECS = {e for v in X.DEC.values() for e in v}


def events():
    a = pd.read_csv(os.path.join(ROOT, "research/data/ff_calendar_high.csv.gz"))
    a = a[~a.wall_tehran.str.endswith("T00:00:00")]
    a["t"] = pd.to_datetime(a.wall_tehran + a.offset.fillna("+03:30"), utc=True, format="ISO8601")
    b = pd.read_csv(os.path.join(ROOT, "research/data/ff_calendar_high_2025_2026.csv.gz")); b["t"] = pd.to_datetime(b.time_utc, utc=True)
    f = pd.concat([a[a.t < pd.Timestamp("2025-01-01", tz="UTC")][["t", "currency", "event"]], b[["t", "currency", "event"]]])
    f = f[f.currency.isin(list(X.DEC)) & ~f.event.isin(DECS) & ~f.event.str.contains(EXCL)]
    f = f.drop_duplicates(["currency", "t"]).sort_values("t")
    return list(zip(f.currency, f.t))


H = {}; D = {}
def arrays(p):
    if p not in H:
        h = E.bars(p, "h1"); H[p] = (h.index.values, h.open.values, h.high.values, h.low.values, h.close.values)
        d = M.bars(p, "d1"); D[p] = (d.index.values, d.atr.values)
    return H[p], D[p]


def trades(evs, cm=1.0):
    out = {c: [] for c in X.DEC}; busy = {}
    for c, t in evs:
        for p in (USDP if c == "USD" else [X.CCY_PAIR[c]]):
            (hi, O, Hh, L, C), (di, A) = arrays(p)
            t64 = np.datetime64(t.tz_convert(None))
            i0 = np.searchsorted(hi, np.datetime64((t - pd.Timedelta(minutes=5)).floor("h").tz_convert(None)), side="left")
            t_in = (t + pd.Timedelta(minutes=60)).ceil("h"); ie = np.searchsorted(hi, np.datetime64(t_in.tz_convert(None)))
            if i0 >= len(hi) or ie >= len(hi) or ie <= i0: continue
            if hi[i0] > t64 or (hi[ie] - np.datetime64(t_in.tz_convert(None))) > np.timedelta64(3, "h"): continue
            if busy.get(p, np.datetime64("1970-01-01")) > hi[ie]: continue
            j = np.searchsorted(di, t64) - 1
            if j < 0 or not A[j] > 0: continue
            a = A[j]; mv = C[ie - 1] - O[i0]
            if abs(mv) < 0.3 * a: continue
            s = np.sign(mv); e = O[ie]; sl = e - s * a
            iend = np.searchsorted(hi, np.datetime64((t_in + pd.Timedelta(hours=24)).tz_convert(None)))
            px = None; k = ie
            for k in range(ie, min(iend, len(hi))):
                if (s > 0 and L[k] <= sl) or (s < 0 and Hh[k] >= sl): px = sl; break
            if px is None: k = min(iend, len(hi)) - 1; px = C[k]
            busy[p] = hi[k]
            out[c].append((t, (s * (px - e) - B.SPREAD[p] * B.pip(p) * cm) / a))
    return out


if __name__ == "__main__":
    evs = events(); print("events", len(evs), pd.Series([c for c, _ in evs]).value_counts().to_dict(), flush=True)
    tr = trades(evs); res = {"NEWS_follow": X.pooled("NEWS follow 1h", tr, pd.Timestamp("2015-01-01", tz="UTC"), 5)}
    if "--checks" in sys.argv or res["NEWS_follow"]["POOLED"]["passes"]:
        allr = [(t, r) for v in tr.values() for t, r in v]; yrs = {}
        for t, r in allr: yrs[t.year] = yrs.get(t.year, 0) + r
        tr2 = trades(evs, 2.0); late2 = [r for v in tr2.values() for t, r in v if t.year >= 2015]
        rnd = []
        for sd in range(20):
            rng = np.random.default_rng(sd); ev2 = []
            for c, t in evs:
                sh = int(rng.integers(-40, 41)) * 7
                if sh: ev2.append((c, t + pd.Timedelta(days=sh)))
            ev2.sort(key=lambda x: x[1]); rnd.append(sum(r for v in trades(ev2).values() for t, r in v))
        total = sum(r for _, r in allr)
        res["checks"] = dict(total=round(total, 1), by_year={y: round(v, 1) for y, v in sorted(yrs.items())},
                             years_positive=f"{sum(v > 0 for v in yrs.values())}/{len(yrs)}",
                             since_2021=round(sum(v for y, v in yrs.items() if y >= 2021), 1),
                             two_x_spread_late=E.summ(late2),
                             random=dict(median=round(float(np.median(rnd)), 1), max=round(float(max(rnd)), 1),
                                         beats_pct=float(np.mean([total > x for x in rnd]) * 100)))
        print(json.dumps(res["checks"]), flush=True)
    json.dump(res, open(os.path.join(ROOT, "research/results/batch56_news_2027-01-02.json"), "w"), indent=1, default=str)
