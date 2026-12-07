#!/usr/bin/env python3
"""
DEMO-ONLY tracker for the FAIR VALUE GAP method on 4-hour charts ("Forex signals 3").

Rules are exactly those that passed research/smc_batch_test.py (idea 1, pre-registered on 4 Dec 2026):
  * Three 4H candles where candle 2's body is bigger than 1 x ATR(14) and there is a gap:
    candle 1's high below candle 3's low (bullish) / candle 1's low above candle 3's high (bearish),
    at least 0.3 x ATR wide.
  * BUY LIMIT at the top of the gap (candle 3's low); SL = bottom of the gap (candle 1's high) - 0.25 ATR.
    (SELL: mirror.) TP = 2 x the risk. Order valid 20 four-hour candles, trade closed after 30 at most.
  * Fills/exits checked on hourly candles, one trade at a time per pair (same engine as the order-block
    demo tracker). Pairs: EUR/USD, GBP/USD, USD/JPY.
"""
import os
from datetime import datetime, timedelta, timezone

import signals as S
import orderblock as OB

PAIRS = ["GBP/USD", "USD/CAD", "NZD/USD", "EUR/GBP"]
EXTRA_PAIRS = ["USD/CAD", "NZD/USD", "EUR/GBP"]          # not downloaded by the main bot
SPREADS = {"GBP/USD": 0.8, "USD/CAD": 1.0, "NZD/USD": 1.0, "EUR/GBP": 1.0}

START = datetime(2026, 12, 5, 4, 0, tzinfo=timezone.utc)      # demo record starts 5 Dec 2026, 12pm MYT
DATA_FILE = os.path.join(S.ROOT, "docs", "data", "fvg.json")
HEAD = "🧪 <b>[DEMO] Fair value gap</b>"
RULES = ("Fair value gap, 4H: candle 2 body > 1 ATR and a gap of at least 0.3 ATR between candle 1 and 3. "
         "Limit at the gap edge, SL beyond the gap + 0.25 ATR, TP 2R, valid 20 candles, max 30 candles, "
         "one trade per pair. News rules (since 7 Dec 2026): no fills from 1h before to 2h after red news for the "
         "pair, and open trades are closed 1-2h before red news. DEMO ONLY.")
BACKTEST = {"period": "Apr 2023 - Jun 2026, then hidden Jun-Dec 2026",
            "trades": "about 814 before June + 136 in the hidden months (these 4 pairs)",
            "pairs": "GBP/USD, USD/CAD, NZD/USD, EUR/GBP",
            "avg_r": "before June about +0.1R, hidden months about +0.27R per trade (pairs chosen after seeing results)",
            "win_rate": "about 38-40%"}


def find_setups(c, atr):
    out = []
    for i in range(2, len(c)):
        a1, a = atr[i - 1], atr[i]
        if a1 is None or a is None:
            continue
        c1, c2, c3 = c[i - 2], c[i - 1], c[i]
        if abs(c2["close"] - c2["open"]) <= 1.0 * a1:
            continue
        if c1["high"] < c3["low"] and c3["low"] - c1["high"] >= 0.3 * a:
            entry, sl, d = c3["low"], c1["high"] - 0.25 * a, "BUY"
        elif c1["low"] > c3["high"] and c1["low"] - c3["high"] >= 0.3 * a:
            entry, sl, d = c3["high"], c1["low"] + 0.25 * a, "SELL"
        else:
            continue
        risk = abs(entry - sl)
        if risk > 0:
            out.append({"i": i, "dir": d, "entry": entry, "sl": sl, "risk": risk})
    return out


def extra_prices(now, api_key, fetch=None):
    """Hourly candles for the 3 extra pairs. Downloads once an hour (first run of the hour, plus one
    catch-up at :30 if the saved prices are more than 2 hours old), never while the market is closed;
    otherwise uses the saved history."""
    fetch = fetch or S.fetch_candles
    out = {}
    for pair in EXTRA_PAIRS:
        hist = S.load_history(pair)
        stale = not hist or now - hist[-1]["time"] > timedelta(hours=2)
        if S.nothing_new(pair, now):
            pass                                          # market closed: nothing new to download
        elif now.minute < 10 or (stale and 30 <= now.minute < 40):
            try:
                hist = S.merge_candles(hist, fetch(pair, api_key, 300))
                S.save_history(pair, hist[-6000:])
            except Exception as e:
                print(f"[fvg] {pair}: price download failed ({e}); using saved prices")
        out[pair] = [c for c in S.clean_candles(pair, hist) if c["time"] + timedelta(hours=1) <= now]
    return out


NEWS_RULES = {"skip": True, "close": True}   # since 7 Dec 2026 (user's choice: safer; passed the 5-year test)


def update(h1_by_pair, now, send=None, data_file=None, news_log=None):
    return OB.update(h1_by_pair, now, send=send, data_file=data_file or DATA_FILE, news_log=news_log,
                     finder=find_setups, start=START, head=HEAD, rules=RULES, backtest=BACKTEST,
                     pairs=PAIRS, spreads=SPREADS, news_rules=NEWS_RULES)
