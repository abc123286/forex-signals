#!/usr/bin/env python3
"""
SIGNAL 2 ADD-ON - weekly RECORD for the dashboard. Runs every Saturday after research/cot_demo.py.
Live Telegram alerts for the same rule are sent by cot_addon.py inside the main bot (since 17 Dec 2026).

Rule (research batch 8 "E1", stop-loss version, news-driven dips skipped - user's choice 17 Dec 2026):
  In a week when signal 2 (weekly COT) has a trade on a pair, watch that pair's 4-hour candles (Mon 00:00 UTC to the
  next Mon 00:00 UTC). Signal 2 BUY  -> when a 4H candle closes above its 200-candle average with RSI(2) < 10, BUY at the
  next candle's open.  Signal 2 SELL -> close below the 200 average with RSI(2) > 90, SELL.
  Stop = 2 x ATR(14) of the 4H candles. Exit at the next open after a 4H close back above (BUY) / below (SELL) the
  5-candle average, or after 20 candles, or at the stop. One add-on trade per pair at a time.
  If a high-impact news event for either currency happened during the triggering 4H candle or the one before,
  the dip is logged as "skipped (news)" instead of traded.
Writes docs/data/addon_demo.json (shown on docs/cot.html). Uses no Twelve Data credits. Sends nothing itself.
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "research")]
import signals as S
import save_history as SH
import smc_batch_test as B
import improvement_test as I
import batch6_test as T
import batch5_test as B5

OUT = os.path.join(ROOT, "docs", "data", "addon_demo.json")
LIVE_START = datetime(2026, 12, 14, tzinfo=timezone.utc)
STOP_ATR = 2.0
MYT = timezone(timedelta(hours=8))
BACKTEST = {"trades": 382, "win_%": 65.4, "total_R": 28.4, "note": "2021-2026 test with the 2-ATR stop, news dips included; "
            "news dips alone: 57.5% wins, about +0.02R a trade; normal dips: 67.4% wins, about +0.10R a trade"}


def myt(t):
    return t.astimezone(MYT).strftime("%a %d %b %H:%M MYT") if t else ""


def cot_dirs(start):
    out = {}
    for ccy, (p, sgn) in T.COT_PAIRS.items():
        if p == "XAU/USD":
            continue
        w = COT[ccy]
        for j in range(len(w)):
            s = T.cot_signal("C3", w, j)
            mon = w[j]["date"] + timedelta(days=6)
            if s and mon >= start - timedelta(days=7):
                out[(p, mon.date())] = s * sgn
    return out


def week_monday(t):
    return (t - timedelta(days=t.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)


def news_hit(t, pair, news):
    cur = set(pair.split("/"))
    lo, hi = t - timedelta(hours=4), t + timedelta(hours=4)      # previous + triggering 4H candle
    return any(lo <= e[0] < hi and e[1] in cur for e in news)


def scan(pair, c, atr, dirs, news, start):
    """All add-on trades/skips for one pair from 'start'. c = 4H candles, atr = ATR(14)."""
    cl = [x["close"] for x in c]
    r2 = I._rsi(cl, 2)
    pip = S.pip_size(pair)
    out, i, busy = [], 201, -1
    while i < len(c) - 1:
        if i <= busy or atr[i] is None or r2[i] is None or c[i]["time"] < start:
            i += 1
            continue
        want = dirs.get((pair, week_monday(c[i]["time"]).date()))
        s200 = B5.sma(cl, 200, i)
        d = 1 if (cl[i] > s200 and r2[i] < 10) else -1 if (cl[i] < s200 and r2[i] > 90) else 0
        if not d or d != want:
            i += 1
            continue
        base = {"pair": pair, "dir": "BUY" if d == 1 else "SELL", "signal_candle": myt(c[i]["time"]),
                "week_of": str(week_monday(c[i]["time"]).date()), "rsi2": round(r2[i], 1)}
        skip = news_hit(c[i]["time"], pair, news)   # news-driven dip: follow the trade on paper but log it as skipped
        e = c[i + 1]["open"]
        risk = STOP_ATR * atr[i]
        stop = e - d * risk
        tr = dict(base, entry_time=myt(c[i + 1]["time"]), entry=round(e, 5), sl=round(stop, 5),
                  sl_pips=round(risk / pip, 1), status="open", how="")
        j, x_px, x_t, how = i + 1, None, None, ""
        while j < len(c) and j <= i + 20:
            h = c[j]
            if j > i + 1 and ((d == 1 and h["open"] <= stop) or (d == -1 and h["open"] >= stop)):
                x_px, x_t, how = h["open"], h["time"], "SL"
                break
            if (d == 1 and h["low"] <= stop) or (d == -1 and h["high"] >= stop):
                x_px, x_t, how = stop, h["time"], "SL"
                break
            back = (d == 1 and cl[j] > B5.sma(cl, 5, j)) or (d == -1 and cl[j] < B5.sma(cl, 5, j))
            if back or j == i + 20:
                if j + 1 < len(c):
                    x_px, x_t, how = c[j + 1]["open"], c[j + 1]["time"], ("bounce" if back else "time")
                break
            j += 1
        cost = B5.SPREAD[pair] * pip
        if skip:
            out.append(dict(base, status="skipped", how="news"))
            if x_px is None:
                break
            busy = j + 1 if how != "SL" else j
            i = busy
            continue
        if x_px is None:                                   # still open at the end of the data
            last = c[-1]["close"]
            tr.update(now_r=round((d * (last - e) - cost) / risk, 2))
            out.append(tr)
            break
        tr.update(status="closed", how=how, exit=round(x_px, 5), exit_time=myt(x_t),
                  r=round((d * (x_px - e) - cost) / risk, 2), pips=round(d * (x_px - e) / pip - B5.SPREAD[pair], 1))
        out.append(tr)
        busy = j + 1 if how != "SL" else j
        i = busy
    return out


def build(now=None, start=LIVE_START, extra_news=None):
    global COT
    now = now or datetime.now(timezone.utc)
    COT = T.load_cot()
    try:
        prev = json.load(open(OUT))
    except Exception:
        prev = {}
    # keep our own archive of high-impact news (the bot's news_log only keeps a few weeks)
    arch = {(n["time"], n["currency"]): n for n in prev.get("news_archive", [])}
    try:
        for n in json.load(open(os.path.join(ROOT, "docs", "data", "signals.json"))).get("news_log", []):
            arch[(n["time"], n["currency"])] = n
    except Exception:
        pass
    news = [(datetime.fromisoformat(n["time"].replace("Z", "+00:00")), n["currency"]) for n in arch.values()]
    news += extra_news or []
    dirs = cot_dirs(start)
    pairs = [p for c, (p, s) in T.COT_PAIRS.items() if p != "XAU/USD"]
    ctx = B.prepare({p: SH.load(p) for p in pairs}, now)
    trades = []
    for p in pairs:
        trades += scan(p, ctx[p]["c"], ctx[p]["atr"], dirs, news, start)
    trades.sort(key=lambda t: (t["week_of"], t["signal_candle"]), reverse=True)
    cl = [t for t in trades if t["status"] == "closed"]
    n = len(cl)
    stats = {"closed": n, "open": sum(t["status"] == "open" for t in trades),
             "skipped_news": sum(t["status"] == "skipped" for t in trades),
             "wins": sum(t["r"] > 0 for t in cl), "win_%": round(100 * sum(t["r"] > 0 for t in cl) / n, 1) if n else None,
             "total_R": round(sum(t["r"] for t in cl), 2),
             "hit_SL": sum(t["how"] == "SL" for t in cl), "bounce": sum(t["how"] == "bounce" for t in cl),
             "time": sum(t["how"] == "time" for t in cl)}
    return {"generated": S.iso(now), "live_start": S.iso(start), "backtest": BACKTEST, "stats": stats,
            "trades": trades, "news_archive": sorted(arch.values(), key=lambda x: x["time"])[-400:]}


def main():
    out = build()
    json.dump(out, open(OUT, "w"), indent=1, default=str)
    print("add-on:", out["stats"])


if __name__ == "__main__":
    main()
