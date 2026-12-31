#!/usr/bin/env python3
"""Batch 54: central bank days, Larry Williams breakout, interest-rate gap, combining live signals.
See PREREGISTRATION_batch54.md. Usage: python3 batch54_more.py 1|2|3|4|all"""
import sys, os, json, math
import numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "research")]
import batch16_search as B, batch52_eas as E, batch53_more as M
P = E.P; CUT = E.CUT_H
USDP = M.USDP
CCY_PAIR = {"EUR": "EUR/USD", "GBP": "GBP/USD", "JPY": "USD/JPY", "AUD": "AUD/USD", "NZD": "NZD/USD",
            "CAD": "USD/CAD", "CHF": "USD/CHF"}
DEC = {"USD": ["FOMC Statement", "Federal Funds Rate"], "EUR": ["Main Refinancing Rate"], "GBP": ["Official Bank Rate"],
       "JPY": ["BOJ Policy Rate", "Overnight Call Rate", "Monetary Policy Statement"], "AUD": ["Cash Rate"],
       "NZD": ["Official Cash Rate"], "CAD": ["Overnight Rate"], "CHF": ["Libor Rate", "SNB Policy Rate"]}


def summ(r): return E.summ(r)


def pooled(name, per_market_trades, cut, need):
    per = {}; old, new = [], []
    for k, tr in per_market_trades.items():
        o_ = [r for t, r in tr if t < cut]; n_ = [r for t, r in tr if t >= cut]
        per[k] = {"early": summ(o_), "late": summ(n_)}; old += o_; new += n_
    pos = sum(1 for k in per if per[k]["late"].get("R", 0) > 0)
    PO = {"early": summ(old), "late": summ(new), "positive_late": f"{pos}/{len(per)}"}
    PO["passes"] = bool(PO["late"].get("t", 0) >= 2 and pos >= need and PO["early"].get("R", 0) > 0)
    per["POOLED"] = PO
    print(f"{name:22s} early {PO['early'].get('R')}R n{PO['early'].get('n')} | late {PO['late'].get('R')}R "
          f"t {PO['late'].get('t')} win {PO['late'].get('win_pct')}% pos {pos}/{len(per)-1} {'PASS' if PO['passes'] else ''}", flush=True)
    return per


# ---------------------------------------------------------------- 1. central bank days
def decisions():
    a = pd.read_csv(os.path.join(ROOT, "research/data/ff_calendar_high.csv.gz"))
    a["t"] = pd.to_datetime(a.wall_tehran + a.offset.fillna("+03:30"), utc=True, format="ISO8601")
    b = pd.read_csv(os.path.join(ROOT, "research/data/ff_calendar_high_2025_2026.csv.gz"))
    b["t"] = pd.to_datetime(b.time_utc, utc=True)
    f = pd.concat([a[["t", "currency", "event"]], b[["t", "currency", "event"]]])
    f = f[f.t < pd.Timestamp("2025-01-01", tz="UTC")].pipe(lambda x: pd.concat([x, b[["t", "currency", "event"]]]))
    out = []
    for c, evs in DEC.items():
        x = f[(f.currency == c) & f.event.isin(evs)].sort_values("t")
        x = x.groupby(x.t.dt.date).t.max()
        ts = sorted(pd.Timestamp(t) for t in x.values)
        ts = [t for i, t in enumerate(ts) if not (i + 1 < len(ts) and ts[i + 1] - t < pd.Timedelta(hours=48))]   # keep the later of near-duplicates
        out += [(c, t) for t in ts]
    return [(c, pd.Timestamp(t).tz_localize("UTC") if pd.Timestamp(t).tzinfo is None else pd.Timestamp(t)) for c, t in out]


def path_trade(h, dly, p, t_in, t_out, sgn, cost):
    seg = h[(h.index >= t_in.floor("h")) & (h.index < t_out)]
    a = dly.atr[dly.index < t_in]
    if len(seg) < 2 or len(a) == 0 or not a.iloc[-1] > 0: return None
    a = a.iloc[-1]; e = seg.open.iloc[0]; sl = e - sgn * a
    for _, r in seg.iterrows():
        if (sgn > 0 and r.low <= sl) or (sgn < 0 and r.high >= sl): return (sgn * (sl - e) - cost) / a
    return (sgn * (seg.close.iloc[-1] - e) - cost) / a


def cb_tests():
    decs = decisions(); res = {}
    H = {p: E.bars(p, "h1") for p in USDP}; D = {p: M.bars(p, "d1") for p in USDP}
    # CB1 pre-Fed drift
    tr = {p: [] for p in USDP}
    for c, t in decs:
        if c != "USD": continue
        for p in USDP:
            sgn = 1 if not p.startswith("USD") else -1        # sell USD
            r = path_trade(H[p], D[p], p, t - pd.Timedelta(hours=24), t - pd.Timedelta(minutes=15), sgn, B.SPREAD[p] * B.pip(p))
            if r is not None: tr[p].append((t, r))
    res["CB1_pre_fed"] = pooled("CB1 pre-Fed drift", tr, CUT, 5)
    # CB2 / CB3
    for lab, flip in (("CB2_follow", 1), ("CB3_fade", -1)):
        tr = {c: [] for c in DEC}
        for c, t in decs:
            pairs = USDP if c == "USD" else [CCY_PAIR[c]]
            for p in pairs:
                h = H[p]; dly = D[p]
                pre = h[h.index < (t - pd.Timedelta(minutes=5)).floor("h") + pd.Timedelta(hours=1)]
                post = h[h.index < (t + pd.Timedelta(minutes=60)).ceil("h")]
                a = dly.atr[dly.index < t]
                if len(pre) == 0 or len(post) == 0 or len(a) == 0 or not a.iloc[-1] > 0: continue
                p0 = h[h.index <= t - pd.Timedelta(minutes=5)]
                if len(p0) == 0: continue
                mv = post.close.iloc[-1] - p0.open.iloc[-1]
                if abs(mv) < 0.3 * a.iloc[-1]: continue
                sgn = flip * np.sign(mv)
                t_in = (t + pd.Timedelta(minutes=60)).ceil("h")
                r = path_trade(h, dly, p, t_in, t_in + pd.Timedelta(hours=24), sgn, B.SPREAD[p] * B.pip(p))
                if r is not None: tr[c].append((t, r))
        res[lab] = pooled(lab, tr, CUT, 5)
    return res


# ---------------------------------------------------------------- 2. Larry Williams
def lw_trades(p, k=0.6, cost_mult=1.0):
    h = E.bars(p, "h1"); ny = h.index.tz_convert("America/New_York") + pd.Timedelta(hours=7)
    key = ny.floor("1D")
    cost = B.SPREAD[p] * B.pip(p) * cost_mult; out = []; prev_rng = None
    for dkey, g in h.groupby(key):
        if len(g) < 4 or dkey.day_of_week >= 5: continue
        o = g.open.iloc[0]
        if prev_rng and prev_rng > 0:
            up, dn = o + k * prev_rng, o - k * prev_rng; side = None
            for i in range(len(g)):
                hu, hd = g.high.iloc[i] >= up, g.low.iloc[i] <= dn
                if hu and hd: out.append((g.index[i], -1 - cost / (k * prev_rng))); side = "x"; break
                if hu or hd:
                    side = 1 if hu else -1; e = up if hu else dn; sl = o; rk = abs(e - sl); px = None
                    if (side > 0 and g.low.iloc[i] <= sl) or (side < 0 and g.high.iloc[i] >= sl): px = sl
                    for j in range(i + 1, len(g)):
                        if px is not None: break
                        if (side > 0 and g.low.iloc[j] <= sl) or (side < 0 and g.high.iloc[j] >= sl): px = sl
                    if px is None: px = g.close.iloc[-1]
                    out.append((g.index[i], (side * (px - e) - cost) / rk)); break
        prev_rng = g.high.max() - g.low.min()
    return out


# ---------------------------------------------------------------- 3. rate gap
RATES = None
PAIR_CCY = {"EUR/USD": ("EUR", "USD"), "GBP/USD": ("GBP", "USD"), "USD/JPY": ("USD", "JPY"), "AUD/USD": ("AUD", "USD"),
            "NZD/USD": ("NZD", "USD"), "USD/CAD": ("USD", "CAD"), "USD/CHF": ("USD", "CHF"), "EUR/GBP": ("EUR", "GBP"),
            "EUR/JPY": ("EUR", "JPY")}


def rg_trades(p, mode, cost_mult=1.0):
    global RATES
    if RATES is None:
        RATES = pd.read_csv(os.path.join(ROOT, "research/data/policy_rates_monthly.csv"), index_col=0)
        RATES.index = pd.PeriodIndex(RATES.index, freq="M"); RATES = RATES.ffill()
    b_, q_ = PAIR_CCY[p]; gap = RATES[b_] - RATES[q_]
    h = E.bars(p, "h1"); dly = M.bars(p, "d1"); cost = B.SPREAD[p] * B.pip(p) * cost_mult; out = []
    mondays = pd.date_range("2004-01-05", h.index[-1].tz_convert(None), freq="W-MON", tz="UTC")
    for t0 in mondays:
        pm = (t0.tz_convert(None).to_period("M") - 1)
        if pm not in gap.index or (pm - 6) not in gap.index: continue
        if mode == "level":
            g = gap[pm]; sgn = np.sign(g) if abs(g) >= 0.5 else 0
        else:
            ch = gap[pm] - gap[pm - 6]; sgn = np.sign(ch) if abs(ch) >= 0.25 else 0
        if sgn == 0: continue
        seg = h[(h.index >= t0) & (h.index < t0 + pd.Timedelta(days=4, hours=21))]
        a = dly.atr[dly.index < t0]
        if len(seg) < 20 or len(a) == 0 or not a.iloc[-1] > 0: continue
        a = a.iloc[-1]; e = seg.open.iloc[0]; sl, tp = e - sgn * 1.5 * a, e + sgn * 3 * a; px = None
        for _, r in seg.iterrows():
            if (sgn > 0 and r.low <= sl) or (sgn < 0 and r.high >= sl): px = sl; break
            if (sgn > 0 and r.high >= tp) or (sgn < 0 and r.low <= tp): px = tp; break
        if px is None: px = seg.close.iloc[-1]
        out.append((t0, (sgn * (px - e) - cost) / (1.5 * a)))
    return out


# ---------------------------------------------------------------- 4. combine
def combine():
    import batch53_checks as C   # month-end D3 (runs its own checks on import -> avoid): re-implemented below
    raise RuntimeError


def stats_series(tr, start=None):
    s = pd.Series([r for _, r in tr], index=pd.DatetimeIndex([pd.Timestamp(t).tz_convert("UTC") if pd.Timestamp(t).tzinfo else pd.Timestamp(t).tz_localize("UTC") for t, _ in tr]))
    if start is not None: s = s[s.index >= start]
    s = s.sort_index(); m = s.resample("ME").sum()
    cum = m.cumsum(); peak = cum.cummax(); ddv = (cum - peak.clip(lower=0))
    under = (cum < peak).astype(int); longest = cur = 0
    for u in under: cur = cur + 1 if u else 0; longest = max(longest, cur)
    tot = float(s.sum())
    return m, dict(trades=len(s), total_R=round(tot, 1), t=round(float(s.mean() / s.std(ddof=1) * math.sqrt(len(s))), 2) if len(s) > 2 else None,
                   worst_drawdown_R=round(float(ddv.min()), 1), dd_share_of_profit=round(float(-ddv.min() / tot), 2) if tot > 0 else None,
                   longest_underwater_months=int(longest), months_positive_pct=round(float((m > 0).mean() * 100), 1))


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"; res = {}
    outp = os.path.join(ROOT, f"research/results/batch54_{which}_2027-01-01.json")
    save = lambda: json.dump(res, open(outp, "w"), indent=1, default=str)
    if which in ("1", "all"):
        res.update(cb_tests()); save()
    if which in ("2", "all"):
        res["LW_breakout"] = E.evaluate("LW_breakout_0.6", lambda p: lw_trades(p), CUT); save()
    if which in ("3", "all"):
        for mode in ("level", "change"):
            tr = {p: rg_trades(p, mode) for p in PAIR_CCY}
            res[f"RG_{mode}"] = pooled(f"RG {mode}", tr, CUT, 6); save()
