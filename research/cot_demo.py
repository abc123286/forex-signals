#!/usr/bin/env python3
"""
COT CROWDED-FADE = FOREX SIGNALS 2 (from 10 Dec 2026). Runs every Saturday after weekly.py.
This file only builds the plan + record; Telegram messages are sent by cot_signal.py (main bot).

Rule (K1 from research batch 6b/6c, see research/PREREGISTRATION_batch6.md):
  Each week the CFTC publishes (Friday) where big speculators stand on each currency and gold.
  If their net position (% of open interest) is in the top 10% of the last 3 years -> SELL that currency;
  bottom 10% -> BUY it.  Entry: Monday 00:00 UTC open (8am MYT).  SL = 1.5 x daily ATR(20), TP = 2 x SL.
  Two versions are tracked side by side:
    - "monday": if neither SL nor TP is hit, close next Monday 00:00 UTC (8am MYT)
    - "friday": if neither is hit, close Friday 15:00 UTC (11pm MYT)
Writes docs/data/cot_demo.json (read by docs/cot.html). Uses NO Twelve Data credits.
Never sends alerts itself and never changes any other signal.
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "research")]
import signals as S
import save_history as SH
import batch6_test as T

OUT = os.path.join(ROOT, "docs", "data", "cot_demo.json")
LIVE_START = datetime(2026, 12, 14, tzinfo=timezone.utc)     # first Monday after the demo was set up
SL_ATR, TP_R = 1.5, 2.0
EXITS = {"monday": timedelta(days=7), "friday": timedelta(days=4, hours=15)}
MYT = timezone(timedelta(hours=8))
EXCLUDE = {"XAU/USD"}   # gold dropped 10 Dec 2026 (user decision): lost in the test and its stop is too wide for a small account
BACKTEST = {   # research results 2021 -> Dec 2026 (batch 6b / 6c), 7 currency pairs (no gold), shown for comparison
    "monday": {"trades": 558, "win_%": 51.3, "total_R": 63.7, "hit_TP_%": 10.4, "hit_SL_%": 32.3},
    "friday": {"trades": 551, "win_%": 52.1, "total_R": 61.9, "hit_TP_%": 9.3, "hit_SL_%": 30.7},
}


def trade_monday(asof):
    """First Monday 00:00 UTC after the Friday release (as-of date + 3 days)."""
    rel = asof + timedelta(days=3)
    d = (rel + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    while d.weekday() != 0:
        d += timedelta(days=1)
    return d


def walk(hours, e, d, sl, tp, end_t):
    """Returns (status, exit_price, exit_time, how)."""
    for h in hours:
        if h["time"] >= end_t:
            return "closed", h["open"], h["time"], "time"
        if (d == 1 and h["open"] <= sl) or (d == -1 and h["open"] >= sl):
            return "closed", h["open"], h["time"], "SL"
        if (d == 1 and h["low"] <= sl) or (d == -1 and h["high"] >= sl):
            return "closed", sl, h["time"], "SL"
        if (d == 1 and h["high"] >= tp) or (d == -1 and h["low"] <= tp):
            return "closed", tp, h["time"], "TP"
    last = hours[-1] if hours else None
    return "open", (last["close"] if last else e), (last["time"] if last else None), ""


def myt(t):
    return t.astimezone(MYT).strftime("%a %d %b %H:%M MYT") if t else ""


def build(now=None, download=True):
    now = now or datetime.now(timezone.utc)
    note = ""
    if download:
        try:
            import get_cot
            get_cot.main()
        except Exception as e:                     # keep last saved COT file
            note = f"COT download failed this week ({e}); used the saved copy."
    try:
        prev = json.load(open(OUT))
    except Exception:
        prev = {}
    seen = prev.get("first_seen", {})
    planned = prev.get("planned", {})
    cot = T.load_cot()
    out = {"generated": S.iso(now), "note": note, "live_start": S.iso(LIVE_START),
           "rules": {"sl_atr": SL_ATR, "tp_r": TP_R}, "backtest": BACKTEST,
           "upcoming": [], "versions": {k: {"trades": []} for k in EXITS}, "first_seen": seen, "planned": planned}
    for ccy, (p, sgn) in T.COT_PAIRS.items():
        if p in EXCLUDE:
            continue
        h1 = SH.load(p)
        hidx = {h["time"]: i for i, h in enumerate(h1)}
        dly = T.daily(h1)
        atr = T.atr20(dly)
        dtimes = [c["time"] for c in dly]
        pip = S.pip_size(p)
        w = cot[ccy]
        for j in range(len(w)):
            t0 = trade_monday(w[j]["date"])
            if t0 < LIVE_START:
                continue
            sig = T.cot_signal("C3", w, j)
            if not sig:
                continue
            d = sig * sgn                                   # currency direction -> pair direction
            key = f"{p}|{t0.date()}"
            seen.setdefault(key, S.iso(now))
            late = datetime.fromisoformat(seen[key].replace("Z", "+00:00")) > t0
            k = max(i for i, t in enumerate(dtimes) if t < t0) if dtimes and dtimes[0] < t0 else None
            a = planned.get(key, {}).get("atr") or (atr[k] if k is not None else None)
            if a is None:
                continue
            base = {"pair": p, "dir": "BUY" if d == 1 else "SELL", "week_of": str(t0.date()),
                    "entry_time": myt(t0), "atr": round(a, 5), "sl_pips": round(SL_ATR * a / pip, 1),
                    "tp_pips": round(SL_ATR * TP_R * a / pip, 1), "big_traders_net_%": round(100 * w[j]["nc"], 1),
                    "late_report": late, "gold_warning": p == "XAU/USD"}
            if t0 not in hidx:                              # Monday open not in the library yet
                if t0 > now - timedelta(days=1):
                    base["ref_price"] = round(h1[-1]["close"], 5)
                    planned.setdefault(key, {"atr": a, "planned_at": S.iso(now)})
                    out["upcoming"].append(base)
                continue
            i0 = hidx[t0]
            e = h1[i0]["open"]
            risk = SL_ATR * a
            sl, tp = e - d * risk, e + d * TP_R * risk
            for ver, span in EXITS.items():
                st, x, xt, how = walk(h1[i0:], e, d, sl, tp, t0 + span)
                cost = T.SPREAD[p] * pip
                r = (d * (x - e) - cost) / risk
                tr = dict(base, entry=round(e, 5), sl=round(sl, 5), tp=round(tp, 5), status=st,
                          close_by=myt(t0 + span), exit=round(x, 5), exit_time=myt(xt), how=how,
                          r=round(r, 2), pips=round(d * (x - e) / pip - T.SPREAD[p], 1))
                out["versions"][ver]["trades"].append(tr)
    for ver, v in out["versions"].items():
        v["trades"].sort(key=lambda t: (t["week_of"], t["pair"]), reverse=True)
        cl = [t for t in v["trades"] if t["status"] == "closed"]
        n = len(cl)
        v["stats"] = {"closed": n, "open": sum(t["status"] == "open" for t in v["trades"]),
                      "wins": sum(t["r"] > 0 for t in cl), "losses": sum(t["r"] <= 0 for t in cl),
                      "win_%": round(100 * sum(t["r"] > 0 for t in cl) / n, 1) if n else None,
                      "total_R": round(sum(t["r"] for t in cl), 2),
                      "hit_TP": sum(t["how"] == "TP" for t in cl), "hit_SL": sum(t["how"] == "SL" for t in cl),
                      "time_close": sum(t["how"] == "time" for t in cl)}
    out["upcoming"].sort(key=lambda t: t["pair"])
    return out


def main():
    out = build()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(out, open(OUT, "w"), indent=1, default=str)
    print("upcoming:", [(t["pair"], t["dir"], t["week_of"]) for t in out["upcoming"]])
    for k, v in out["versions"].items():
        print(k, v["stats"])


if __name__ == "__main__":
    main()
