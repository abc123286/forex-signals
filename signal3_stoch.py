"""
FOREX SIGNALS 3 - DAILY STOCHASTIC (from 24 Dec 2026). Telegram alerts to the signal 3 group (TELEGRAM_FVG_CHAT_ID).

Rule = research batch 16 "D1 Stoch exitT*" (2004-2026: ~3,280 trades, 40% wins, +161R, avg +0.05R; NOT a proven edge -
the best near miss of a 90-idea search; it did not pass the strict bar). User chose to receive it as signal 3 (24 Dec 2026).
  Daily candles = 21:00 UTC to 21:00 UTC (Sunday evening joins Monday). Stochastic %K(14) smoothed by a 3-day average.
  BUY  when the smoothed %K rises back above 20 (was <= 20 the day before).
  SELL when it falls back below 80 (was >= 80 the day before).
  Entry at the next day's open (right after 21:00 UTC = 5am MYT). SL = 1.5 x ATR(14, daily), TP = 3 x ATR (2R).
  If neither is hit, close at the end of the 20th daily candle. One trade per pair at a time.
  Pairs alerted: EUR/USD GBP/USD USD/JPY AUD/USD NZD/USD USD/CAD USD/CHF EUR/GBP EUR/JPY.
  Gold (XAU/USD) is recorded only (stop ~ $35 at 0.01 lot - too large for the user's account), like signal 2.
Checked once a day, 21:10-21:55 UTC on weekdays. Pairs the main bot downloads are reused; the other 6 cost
1 request each per day. TP/SL on EUR/USD, GBP/USD, USD/JPY (and gold) are checked every run from the hourly candles; the other 6 pairs every
run from free Yahoo Finance 5-min candles (31 Dec 2026) - results within ~10 min. The 20-day limit is confirmed once a day.
Never raises: errors are printed and the main bot goes on.
"""
from datetime import datetime, timedelta, timezone
import os
import time

import signals as S

PAIRS = ["EUR/USD", "GBP/USD", "USD/JPY", "AUD/USD", "NZD/USD", "USD/CAD", "USD/CHF", "EUR/GBP", "EUR/JPY", "XAU/USD"]
RECORD_ONLY = set()  # gold alerts switched on 27 Dec 2026 at the user's request
SPREAD = {"EUR/USD": .7, "GBP/USD": .8, "USD/JPY": .8, "XAU/USD": 1.8, "AUD/USD": .6, "NZD/USD": 1.0,
          "USD/CAD": 1.0, "USD/CHF": 1.0, "EUR/GBP": 1.0, "EUR/JPY": 1.2}
SL_ATR, TP_ATR, HOLD_DAYS = 1.5, 3.0, 20
HEAD = "📈 <b>Forex signals 3 · daily Stochastic</b>"
FOOT = ("\n\nBest of a 90-idea test (2004-2026: 40% wins, small +0.05R a trade, losing years happen). "
        "NOT proven. Live test - not financial advice.")
MYT = timezone(timedelta(hours=8))


# ---- daily candles and indicators (same as research/batch16_search.py)
def daily(h1, now):
    """Complete daily candles; day = 21:00 UTC -> 21:00 UTC; days with < 4 hourly bars are dropped."""
    out, cur, key = [], None, None
    for c in h1:
        k = int((c["time"].timestamp() + 3 * 3600) // 86400)
        if k != key:
            if cur and cur["n"] >= 4:
                out.append(cur)
            key = k
            cur = {"key": k, "time": c["time"], "open": c["open"], "high": c["high"], "low": c["low"],
                   "close": c["close"], "n": 1}
        else:
            cur["high"] = max(cur["high"], c["high"]); cur["low"] = min(cur["low"], c["low"])
            cur["close"] = c["close"]; cur["n"] += 1
    if cur and cur["n"] >= 4:
        out.append(cur)
    # keep only days whose 24h window has ended
    return [d for d in out if (d["key"] + 1) * 86400 - 3 * 3600 <= now.timestamp()]


def atr14(d):
    tr = [max(x["high"], d[i - 1]["close"] if i else x["close"]) - min(x["low"], d[i - 1]["close"] if i else x["close"])
          for i, x in enumerate(d)]
    out = [None] * len(d)
    if len(d) < 14:
        return out
    a = sum(tr[:14]) / 14
    out[13] = a
    for i in range(14, len(d)):
        a = (a * 13 + tr[i]) / 14
        out[i] = a
    return out


def stoch_smooth(d):
    k = []
    for i in range(len(d)):
        if i < 13:
            k.append(50.0)
            continue
        hh = max(x["high"] for x in d[i - 13:i + 1]); ll = min(x["low"] for x in d[i - 13:i + 1])
        k.append(100 * (d[i]["close"] - ll) / (hh - ll) if hh > ll else 50.0)
    ks = [50.0] * len(d)
    for i in range(2, len(d)):
        ks[i] = sum(k[i - 2:i + 1]) / 3
    return ks


def signal_on(d, i):
    ks = stoch_smooth(d[:i + 1])
    if i < 1:
        return 0
    if ks[i] > 20 and ks[i - 1] <= 20:
        return 1
    if ks[i] < 80 and ks[i - 1] >= 80:
        return -1
    return 0


def pip_value_001(pair, price):
    if pair.startswith("XAU"):
        return 0.10
    pip = S.pip_size(pair)
    return 1000 * pip if pair.endswith("/USD") else 1000 * pip / price


def fmt(pair, x):
    return f"{x:.{S.decimals(pair)}f}"


def follow(tr, d, pair, send):
    """Check an open trade against the complete daily candles after entry. Returns True if closed."""
    buy = tr["side"] == "BUY"
    after = [x for x in d if x["key"] >= tr["entry_key"]]
    for n, x in enumerate(after, 1):
        hit_sl = x["low"] <= tr["sl"] if buy else x["high"] >= tr["sl"]
        hit_tp = x["high"] >= tr["tp"] if buy else x["low"] <= tr["tp"]
        how = px = None
        if hit_sl:
            how, px = "sl", tr["sl"]
        elif hit_tp:
            how, px = "tp", tr["tp"]
        elif n >= HOLD_DAYS:
            how, px = "time", x["close"]
        if how:
            close_trade(tr, pair, how, px, x["time"], send)
            return True
    return False


def close_trade(tr, pair, how, px, when, send):
    buy = tr["side"] == "BUY"
    pip = S.pip_size(pair)
    pips = (px - tr["entry"]) / pip * (1 if buy else -1) - SPREAD[pair]
    tr.update(status="closed", how=how, exit=px, closed_day=when.isoformat(), pips=round(pips, 1),
              r=round(pips / tr["sl_pips"], 2))
    if send and not tr.get("record_only") and pair not in RECORD_ONLY:
        icon = {"tp": "✅ take profit hit", "sl": "❌ stop loss hit",
                "time": "⏱ 20 days up - CLOSE now"}[how]
        send(f"{HEAD}\n{icon}: <b>{tr['side']} {pair}</b>\n"
             f"Entry {fmt(pair, tr['entry'])} → {fmt(pair, px)} = {pips:+.0f} pips ({tr['r']:+.2f}R)" + FOOT)


def follow_intraday(st, h1_by_pair, send):
    """Every run: check open trades on pairs the main bot already downloads (no extra requests) against the
    hourly candles since the entry day began, so TP/SL results arrive within ~10 minutes. SL first in one candle.
    The 20-day time limit and the other pairs are still handled once a day. Returns True if anything closed."""
    changed = False
    for pair in list(st.get("open", {})):
        h1 = h1_by_pair.get(pair)
        if not h1:
            continue
        tr = st["open"][pair]
        buy = tr["side"] == "BUY"
        start = tr["entry_key"] * 86400 - 3 * 3600
        for c in h1:
            if c["time"].timestamp() < start:
                continue
            how = None
            if (c["low"] <= tr["sl"]) if buy else (c["high"] >= tr["sl"]):
                how, px = "sl", tr["sl"]
            elif (c["high"] >= tr["tp"]) if buy else (c["low"] <= tr["tp"]):
                how, px = "tp", tr["tp"]
            if how:
                close_trade(tr, pair, how, px, c["time"], send)
                st["done"].append(tr)
                del st["open"][pair]
                print(f"[signal 3] {pair} closed intraday: {how}")
                changed = True
                break
    return changed


def follow_yahoo(st, h1_by_pair, send, yahoo=None):
    """Every run (added 31 Dec 2026): open trades on the 6 pairs the main bot does not download are checked against
    free Yahoo Finance 5-min candles (no Twelve Data requests), so their TP/SL messages also arrive within ~10 min.
    A Yahoo failure is skipped quietly - the once-a-day check still catches it."""
    try:
        import dshape_test as D
        yahoo = yahoo or D.yahoo_5m
        bars = {}
        for pair in st.get("open", {}):
            if h1_by_pair.get(pair) or pair not in D.YAHOO:
                continue
            try:
                bars[pair] = yahoo(pair)
            except Exception as e:
                print(f"[signal 3] {pair}: Yahoo check skipped ({e})")
        return follow_intraday(st, bars, send) if bars else False
    except Exception as e:
        print(f"[signal 3] Yahoo check error: {e}")
        return False


def get_h1(pair, h1_by_pair, fetch, api_key):
    if h1_by_pair.get(pair) and len(h1_by_pair[pair]) >= 900:
        return [c for c in h1_by_pair[pair] if not c.get("forming")]
    return fetch(pair, api_key, 2000)


def run_signal3(data, h1_by_pair, now, fetch, api_key, send=None, yahoo=None):
    """Returns True if data changed."""
    try:
        st = data.setdefault("signal3", {"open": {}, "done": [], "checked": {}})
        if not st.get("holiday_fix_v1"):                              # one-time (27 Dec 2026)
            for pair in list(st["open"]):
                tr = st["open"][pair]
                sd = datetime.fromisoformat(tr["signal_day"])          # start of the signal day (21:00 UTC)
                if S.holiday_closed((sd + timedelta(hours=12)).astimezone(S.NY)):
                    tr.update(status="void", void_reason="Signal day was Christmas Day (brokers closed). Not counted.")
                    st["done"].append(tr)
                    del st["open"][pair]
                    print(f"[signal 3] {pair}: voided (signal day was a market holiday)")
            st["holiday_fix_v1"] = S.iso(now)
        moved = follow_intraday(st, h1_by_pair, send)
        moved = follow_yahoo(st, h1_by_pair, send, yahoo) or moved
        if now.weekday() >= 5 or not (now.hour == 21 and 10 <= now.minute <= 55):
            return moved
        day_key = int((now.timestamp() + 3 * 3600) // 86400)          # the new day that just started
        changed = moved
        for n, pair in enumerate(PAIRS):
            if st["checked"].get(pair) == day_key:
                continue
            try:
                if n and not h1_by_pair.get(pair):
                    time.sleep(8)                                     # free plan: 8 requests a minute
                h1 = get_h1(pair, h1_by_pair, fetch, api_key)
            except Exception as e:
                print(f"[signal 3] {pair}: no prices ({e}) - will retry")
                continue
            d = daily(h1, now)
            if len(d) < 30 or d[-1]["key"] != day_key - 1:
                print(f"[signal 3] {pair}: last complete day not in the data yet - will retry")
                continue
            st["checked"][pair] = day_key
            changed = True
            # 1) follow an open trade
            tr = st["open"].get(pair)
            if tr and follow(tr, d, pair, send):
                st["done"].append(tr)
                del st["open"][pair]
                tr = None
            # 2) new signal on the day that just closed
            if tr:
                continue
            i = len(d) - 1
            sig = signal_on(d, i)
            a = atr14(d)[i]
            if not sig or a is None:
                continue
            e = d[i]["close"]                                         # next open ~ this close
            pip = S.pip_size(pair)
            side = "BUY" if sig == 1 else "SELL"
            sl, tp = e - sig * SL_ATR * a, e + sig * TP_ATR * a
            sl_pips, tp_pips = SL_ATR * a / pip, TP_ATR * a / pip
            st["open"][pair] = {"pair": pair, "side": side, "entry": e, "sl": sl, "tp": tp,
                                "sl_pips": round(sl_pips, 1), "signal_day": d[i]["time"].isoformat(),
                                "entry_key": day_key, "alerted": S.iso(now), "status": "open",
                                "record_only": pair in RECORD_ONLY}
            print(f"[signal 3] {side} {pair} entry~{e} SL {sl_pips:.0f}p TP {tp_pips:.0f}p")
            if send and pair not in RECORD_ONLY:
                pv = pip_value_001(pair, e)
                send(f"{HEAD}\n{'🟢' if sig == 1 else '🔴'} <b>{side} {pair} now</b> (market order, price ≈ {fmt(pair, e)})\n"
                     f"SL: {fmt(pair, sl)} ({sl_pips:.0f} pips ≈ ${sl_pips * pv:.2f} risk at 0.01 lot)\n"
                     f"TP: {fmt(pair, tp)} ({tp_pips:.0f} pips ≈ ${tp_pips * pv:.2f} at 0.01 lot)\n"
                     f"Why: daily Stochastic turned {'up from below 20' if sig == 1 else 'down from above 80'}.\n"
                     f"Hold up to 20 trading days. Please set the SL and TP in MT5 when you enter - "
                     f"I send the TP/SL result within about 10 minutes." + FOOT)
        del st["done"][:-3000]
        return changed
    except Exception as e:
        print(f"[signal 3] error (main bot not affected): {e}")
        return False
