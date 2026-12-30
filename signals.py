#!/usr/bin/env python3
"""
Forex signal bot with three risk levels (Low / Moderate / High),
smart filters and a confidence score.

Runs on GitHub Actions every 15 minutes:
  1. Downloads recent 1-hour candles for each pair (Twelve Data, free plan).
  2. Reads the Forex Factory economic calendar (high/medium impact news).
  3. For each risk level: checks open suggestions (TP hit = win, SL hit = loss),
     warns about big news for open trades, and looks for new setups.
     Every setup gets a confidence score (0-100) with reasons for and against.
  4. Sends alerts (Telegram and/or Gmail).
  5. Saves everything to docs/data/signals.json (shown on the website),
     including an hourly "market snapshot" used by the Claude check-ins.

This is a rule-based educational tool, not financial advice.
"""
import json
import os
import smtplib
import sys
import time
from datetime import datetime, timedelta, timezone
from email.mime.text import MIMEText

import requests
from zoneinfo import ZoneInfo

# ----------------------------------------------------------------------------
# Settings (safe to change)
# ----------------------------------------------------------------------------
PAIRS = ["EUR/USD", "GBP/USD", "USD/JPY", "XAU/USD"]
INTERVAL_HOURS = int(os.getenv("INTERVAL_HOURS", "1"))   # 1-hour candles (4 = test the 4-hour version)
HTF_HOURS = 4 if INTERVAL_HOURS < 4 else 24                # "bigger picture" chart: 4-hour, or daily for 4H candles
HTF_LABEL = "4-hour" if HTF_HOURS == 4 else "daily"
CANDLES = 2000              # candles to download each run (also builds the 4-hour and daily charts)
EMA_FAST, EMA_SLOW = 50, 200        # 1-hour trend
H4_FAST, H4_SLOW = 20, 50           # 4-hour (bigger picture) trend
RSI_LEN = 14
ATR_LEN = 14
ADX_LEN = 14                # trend strength
ATR_AVG_LEN = 100           # "normal" volatility, to spot unusually quiet or wild markets
SWING_BARS = 48             # look back 48 hours for recent highs / lows
EXPIRE_HOURS = 120 if INTERVAL_HOURS == 1 else 360   # close as "expired" after 5 days (15 days on 4H) with no TP/SL
NEWS_WARN_MIN = 60          # warn about open trades when high-impact news is within 60 min
NEWS_ALERT_HOURS = 24       # list high-impact news for the next 24h inside each new alert
SNAPSHOT_EVERY_MIN = 55     # save a market snapshot about once an hour
MAX_ALERT_DELAY_MIN = 30    # never send a setup more than 30 min after its candle closed (price may have moved)
MAX_PRICE_DRIFT_R = 0.3     # never send a setup if price already moved more than 0.3 x the stop distance from entry
MY_TIMEZONE = timezone(timedelta(hours=8))   # Malaysia time for alert messages

# Typical broker spread (in pips). Prices from Twelve Data are MID prices, but a broker closes a
# BUY at the lower "bid" price and a SELL at the higher "ask" price. Using half the spread when
# checking TP/SL makes the bot (and the backtest) judge trades the way the broker does.
SPREAD_PIPS = {"EUR/USD": 1.0, "GBP/USD": 1.5, "USD/JPY": 1.5, "XAU/USD": 3.0}

# Which risk levels send Telegram/Gmail alerts. All levels are always recorded on the website.
# High risk alerts are ON at the user's request (for demo practice), with a clear warning,
# because the backtest showed it losing clearly (about -81R over ~8 months).
ALERT_PROFILES = ["low", "moderate", "focused"]   # High risk: recorded on the website only (user's choice)
ALERT_WARNINGS = {"high": "⚠️ Backtest: this level LOST over ~8 months (about -81R). Demo practice only."}

PROFILES = {
    # Since 10 Nov 2026 every level uses 4-hour candles (built from the 1-hour data) with the DAILY
    # trend as the bigger picture: in the backtest 4H beat 1H at every level. Older trades were 1H.
    "low": {
        "label": "Low risk", "icon": "🛡️", "interval": 4,
        "rsi_buy": 35, "rsi_sell": 65,      # needs a deeper pullback
        "sl_atr": 2.0, "tp_atr": 2.0,       # wide SL, TP same size as SL (1 : 1)
        "trend_slope": True,                # long-term trend must also be rising/falling
        "price_filter": True,               # price must be on the right side of EMA200
        "h4_rule": "agree",                 # DAILY trend must point the same way
        "min_adx": 20,                      # trend must have some strength
        "min_score": 70,                    # only high-confidence setups
        "news_before": 120, "news_after": 60, "news_medium": True,
        "desc": "4-hour candles. Very picky: only strong, clear trends where the daily chart agrees, after a deep "
                "pullback, with a confidence score of 70+. Wide stop loss and TP equal to SL. Pauses 2h before "
                "to 1h after high AND medium impact news. Backtest (3.5 years, spreads, weekend quotes removed): about break-even (-2R).",
    },
    "moderate": {
        "label": "Moderate", "icon": "⚖️", "interval": 4,
        "rsi_buy": 40, "rsi_sell": 60,
        "sl_atr": 1.5, "tp_atr": 2.25,      # reward : risk = 1.5 : 1
        "trend_slope": False,
        "price_filter": True,
        "h4_rule": "not_against",           # DAILY trend must not point the other way
        "min_adx": 0,
        "min_score": 55,
        "news_before": 60, "news_after": 30, "news_medium": False,
        "desc": "4-hour candles. Balanced: trend + normal pullback, daily trend not against it, confidence 55+. "
                "TP is 1.5x the SL. Pauses 1h before to 30 min after high impact news. "
                "Backtest (3.5 years, spreads, weekend quotes removed): slightly losing (-18R).",
    },
    "high": {
        "label": "High risk", "icon": "🔥", "interval": 4,
        "rsi_buy": 45, "rsi_sell": 55,      # small pullbacks count -> more trades
        "sl_atr": 1.0, "tp_atr": 2.0,       # tight SL, TP = 2x SL (2 : 1)
        "trend_slope": False,
        "price_filter": False,
        "h4_rule": None,
        "min_adx": 0,
        "min_score": 40,
        "news_before": 15, "news_after": 15, "news_medium": False,
        "desc": "4-hour candles. Least picky: more trades, tight stop loss, TP is 2x the SL, confidence 40+. "
                "Backtest (3.5 years, spreads, weekend quotes removed): losing (-22R). Recorded here only; "
                "Telegram/Gmail alerts are OFF.",
    },
    "focused": {
        "label": "Focused", "icon": "🎯", "interval": 4,
        "rsi_buy": 40, "rsi_sell": 60,      # same rules as Moderate...
        "sl_atr": 1.5, "tp_atr": 2.25,
        "trend_slope": False,
        "price_filter": True,
        "h4_rule": "not_against",
        "min_adx": 0,
        "min_score": 55,
        "news_before": 60, "news_after": 30, "news_medium": False,
        "only_pairs": ["GBP/USD", "XAU/USD"],   # ...but only these pairs
        "hours_utc": [0, 12],                    # ...4H candles closing 00/04/08 UTC (8am, 12pm, 4pm Malaysia time)
        "desc": "4-hour candles. Moderate rules, but only GBP/USD and gold, signals at 8am, 12pm or 4pm Malaysia time. "
                "Best backtest so far: +7.6R over 3.5 years (spreads, weekend quotes removed; 43% wins, "
                "profit factor 1.15), +6.1R in the latest 16 months. Almost all of it came from gold "
                "(+8.6R); GBP/USD was about break-even. About 3 trades a month with wider stops. Still demo-test it first.",
    },
}

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(ROOT, "docs", "data", "signals.json")
HISTORY_DIR = os.path.join(ROOT, "data", "history")   # growing 1-hour price history, added to every Saturday
API_URL = "https://api.twelvedata.com/time_series"
NEWS_URL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"   # Forex Factory calendar feed


# ----------------------------------------------------------------------------
# Indicators (all only look at past candles, so they are safe for backtests)
# ----------------------------------------------------------------------------
def ema(values, n):
    out = [None] * len(values)
    if len(values) < n:
        return out
    k = 2 / (n + 1)
    prev = sum(values[:n]) / n
    out[n - 1] = prev
    for i in range(n, len(values)):
        prev = values[i] * k + prev * (1 - k)
        out[i] = prev
    return out


def sma(values, n):
    out = [None] * len(values)
    s, cnt, q = 0.0, 0, []
    for i, v in enumerate(values):
        if v is None:
            continue
        q.append(v)
        s += v
        if len(q) > n:
            s -= q.pop(0)
        if len(q) == n:
            out[i] = s / n
    return out


def rsi(closes, n=14):
    out = [None] * len(closes)
    if len(closes) <= n:
        return out
    gains = losses = 0.0
    for i in range(1, n + 1):
        ch = closes[i] - closes[i - 1]
        gains += max(ch, 0)
        losses += max(-ch, 0)
    avg_g, avg_l = gains / n, losses / n
    out[n] = 100 if avg_l == 0 else 100 - 100 / (1 + avg_g / avg_l)
    for i in range(n + 1, len(closes)):
        ch = closes[i] - closes[i - 1]
        avg_g = (avg_g * (n - 1) + max(ch, 0)) / n
        avg_l = (avg_l * (n - 1) + max(-ch, 0)) / n
        out[i] = 100 if avg_l == 0 else 100 - 100 / (1 + avg_g / avg_l)
    return out


def true_ranges(highs, lows, closes):
    trs = [highs[0] - lows[0]]
    for i in range(1, len(closes)):
        trs.append(max(highs[i] - lows[i], abs(highs[i] - closes[i - 1]), abs(lows[i] - closes[i - 1])))
    return trs


def atr(highs, lows, closes, n=14):
    out = [None] * len(closes)
    if len(closes) <= n:
        return out
    trs = true_ranges(highs, lows, closes)
    prev = sum(trs[1:n + 1]) / n
    out[n] = prev
    for i in range(n + 1, len(closes)):
        prev = (prev * (n - 1) + trs[i]) / n
        out[i] = prev
    return out


def adx(highs, lows, closes, n=14):
    """Average Directional Index: trend strength (under 20 = weak/choppy, over 25 = strong)."""
    L = len(closes)
    out = [None] * L
    if L < 2 * n + 1:
        return out
    trs = true_ranges(highs, lows, closes)
    pdm, mdm = [0.0] * L, [0.0] * L
    for i in range(1, L):
        up, dn = highs[i] - highs[i - 1], lows[i - 1] - lows[i]
        pdm[i] = up if (up > dn and up > 0) else 0.0
        mdm[i] = dn if (dn > up and dn > 0) else 0.0
    tr_s, p_s, m_s = sum(trs[1:n + 1]), sum(pdm[1:n + 1]), sum(mdm[1:n + 1])
    dxs, a = [], None
    for i in range(n, L):
        if i > n:
            tr_s += trs[i] - tr_s / n
            p_s += pdm[i] - p_s / n
            m_s += mdm[i] - m_s / n
        pdi = 100 * p_s / tr_s if tr_s else 0
        mdi = 100 * m_s / tr_s if tr_s else 0
        dx = 100 * abs(pdi - mdi) / (pdi + mdi) if (pdi + mdi) else 0
        dxs.append(dx)
        if len(dxs) == n:
            a = sum(dxs) / n
            out[i] = a
        elif len(dxs) > n:
            a = (a * (n - 1) + dx) / n
            out[i] = a
    return out


NY = ZoneInfo("America/New_York")


def market_closed(t, pair):
    """True if a 1-hour candle starting at time t (UTC) falls while the market is shut.
    Forex: closed from Friday 5pm to Sunday 5pm New York time (moves with US summer time).
    Gold:  also reopens an hour later on Sunday (6pm NY) and has a daily 5-6pm NY break.
    The price feed keeps sending leftover quotes in these hours; they are not real prices."""
    n = t.astimezone(NY)
    wd, h = n.weekday(), n.hour
    gold = pair.startswith("XAU")
    if wd == 5 or (wd == 4 and h >= 17) or (wd == 6 and h < (18 if gold else 17)):
        return True
    if holiday_closed(n):
        return True
    return gold and wd < 4 and h == 17


# Days when brokers don't trade forex or gold at all (added 27 Dec 2026 at the user's request: "based on the real
# market"). The trading day runs 5pm to 5pm New York time, so Christmas Day = 24 Dec 5pm to 25 Dec 5pm NY
# (22:00 UTC), and the same for New Year's Day. The price feed still sends thin quotes then; they are ignored.
HOLIDAYS = {(12, 25), (1, 1)}


def holiday_closed(n):
    """n = time in New York. True inside a full-day market holiday."""
    day = (n + timedelta(hours=7)).date()                             # 5pm NY starts the next trading day
    return (day.month, day.day) in HOLIDAYS


def nothing_new(pair, now):
    """True while the market is shut and no real candle has closed in the last 2 hours: downloading
    would only use up the daily request limit (800) for leftover weekend quotes."""
    return market_closed(now - timedelta(hours=1), pair) and market_closed(now - timedelta(hours=2), pair)


def clean_candles(pair, candles, hours=1):
    """Drop candles that lie entirely inside market-closed hours."""
    out = []
    for c in candles:
        if all(market_closed(c["time"] + timedelta(hours=k), pair) for k in range(hours)):
            continue
        out.append(c)
    return out


def to_h4(closed, htf_hours=None):
    """Group candles into a bigger chart: 4-hour candles (for the 1H levels) or daily candles (for 4H levels)."""
    htf_hours = htf_hours or HTF_HOURS
    out = []
    for c in closed:
        t = c["time"]
        key = t.replace(hour=t.hour - t.hour % htf_hours, minute=0, second=0, microsecond=0)
        if out and out[-1]["time"] == key:
            g = out[-1]
            g["high"] = max(g["high"], c["high"])
            g["low"] = min(g["low"], c["low"])
            g["close"] = c["close"]
            g["last"] = t
        else:
            out.append({"time": key, "open": c["open"], "high": c["high"], "low": c["low"],
                        "close": c["close"], "last": t})
    return out


def build_candles(closed_1h, hours, now):
    """Turn 1-hour candles into bigger candles (e.g. 4-hour), keeping only fully finished ones."""
    out = to_h4(closed_1h, hours)
    return [{k: g[k] for k in ("time", "open", "high", "low", "close")} for g in out
            if g["time"] + timedelta(hours=hours) <= now]


def indicators(closed, interval=None):
    """Everything the strategy needs, computed once for the whole candle list."""
    interval = interval or INTERVAL_HOURS
    htf = 4 if interval < 4 else 24
    closes = [c["close"] for c in closed]
    highs = [c["high"] for c in closed]
    lows = [c["low"] for c in closed]
    a = atr(highs, lows, closes, ATR_LEN)
    h4 = to_h4(closed, htf)
    h4c = [g["close"] for g in h4]
    h4f, h4s = ema(h4c, H4_FAST), ema(h4c, H4_SLOW)
    # For each 1H candle, the latest 4H candle that had fully finished by then
    h4idx, j = [], -1
    for c in closed:
        close_time = c["time"] + timedelta(hours=interval)
        while j + 1 < len(h4) and h4[j + 1]["time"] + timedelta(hours=htf) <= close_time:
            j += 1
        h4idx.append(j)
    return {
        "candles": closed, "close": closes, "high": highs, "low": lows,
        "ef": ema(closes, EMA_FAST), "es": ema(closes, EMA_SLOW),
        "rsi": rsi(closes, RSI_LEN), "atr": a, "atr_avg": sma(a, ATR_AVG_LEN),
        "adx": adx(highs, lows, closes, ADX_LEN),
        "h4": h4, "h4c": h4c, "h4f": h4f, "h4s": h4s, "h4idx": h4idx,
        "interval": interval, "htf_label": "4-hour" if htf == 4 else "daily",
    }


# ----------------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------------
def decimals(pair):
    return 3 if "JPY" in pair else 2 if "XAU" in pair else 5


def pip_size(pair):
    return 0.01 if "JPY" in pair else 0.1 if "XAU" in pair else 0.0001


def parse_time(s):
    return datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)


def iso(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def from_iso(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def my_time(dt):
    return dt.astimezone(MY_TIMEZONE).strftime("%a %d %b, %I:%M %p (MYT)")


def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, encoding="utf-8") as f:
            data = json.load(f)
    else:
        data = {"signals": []}
    data.setdefault("signals", [])
    for s in data["signals"]:
        s.setdefault("profile", "moderate")      # older suggestions = moderate
    return data


def save_data(data):
    os.makedirs(os.path.dirname(DATA_FILE), exist_ok=True)
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")


def strategy_info():
    return {
        "name": "Trend + RSI pullback + smart filters",
        "timeframe": f"{INTERVAL_HOURS}H",
        "pairs": PAIRS,
        "profiles": {
            k: {"label": p["label"], "icon": p["icon"], "desc": p["desc"],
                "reward_risk": round(p["tp_atr"] / p["sl_atr"], 2),
                "sl_atr": p["sl_atr"], "tp_atr": p["tp_atr"],
                "rsi_buy": p["rsi_buy"], "rsi_sell": p["rsi_sell"],
                "min_score": p["min_score"], "h4_rule": p["h4_rule"], "min_adx": p["min_adx"],
                "only_pairs": p.get("only_pairs"), "hours_utc": p.get("hours_utc"),
                "interval": p.get("interval", INTERVAL_HOURS),
                "alerts": k in ALERT_PROFILES}
            for k, p in PROFILES.items()
        },
    }


# ----------------------------------------------------------------------------
# Price data
# ----------------------------------------------------------------------------
def history_file(pair):
    return os.path.join(HISTORY_DIR, pair.replace("/", "") + "_1h.csv")


def load_history(pair):
    """Saved 1-hour candles (oldest first). Empty list if none saved yet."""
    path = history_file(pair)
    if not os.path.exists(path):
        return []
    out = []
    with open(path, encoding="utf-8") as f:
        next(f, None)                      # header
        for line in f:
            p = line.strip().split(",")
            if len(p) == 5:
                out.append({"time": from_iso(p[0]), "open": float(p[1]), "high": float(p[2]),
                            "low": float(p[3]), "close": float(p[4])})
    return clean_candles(pair, out)


def save_history(pair, candles):
    os.makedirs(HISTORY_DIR, exist_ok=True)
    with open(history_file(pair), "w", encoding="utf-8") as f:
        f.write("time,open,high,low,close\n")
        for c in candles:
            f.write(f"{iso(c['time'])},{c['open']},{c['high']},{c['low']},{c['close']}\n")


def merge_candles(old, new):
    """Join saved history with freshly downloaded candles (newer download wins on overlaps)."""
    by_time = {c["time"]: c for c in old}
    by_time.update({c["time"]: c for c in new})
    return [by_time[t] for t in sorted(by_time)]


def fetch_candles(pair, api_key, size=CANDLES):
    params = {"symbol": pair, "interval": f"{INTERVAL_HOURS}h", "outputsize": size,
              "timezone": "UTC", "apikey": api_key}
    r = requests.get(API_URL, params=params, timeout=60)
    r.raise_for_status()
    js = r.json()
    if js.get("status") != "ok" or "values" not in js:
        raise RuntimeError(js.get("message", "unknown error from Twelve Data"))
    candles = [{"time": parse_time(v["datetime"]), "open": float(v["open"]),
                "high": float(v["high"]), "low": float(v["low"]), "close": float(v["close"])}
               for v in js["values"]]
    candles.sort(key=lambda c: c["time"])
    return clean_candles(pair, candles, INTERVAL_HOURS)


# ----------------------------------------------------------------------------
# News (Forex Factory calendar feed)
# ----------------------------------------------------------------------------
def fetch_news():
    r = requests.get(NEWS_URL, timeout=20, headers={"User-Agent": "forex-signals-bot"})
    r.raise_for_status()
    events = []
    for e in r.json():
        try:
            t = datetime.fromisoformat(e["date"]).astimezone(timezone.utc)
        except Exception:
            continue
        events.append({"time": iso(t), "currency": e.get("country", ""),
                       "impact": e.get("impact", ""), "title": e.get("title", ""),
                       "forecast": e.get("forecast", ""), "previous": e.get("previous", "")})
    events.sort(key=lambda x: x["time"])
    return events


def pair_currencies(pair):
    base, quote = pair.split("/")
    return {"USD"} if base == "XAU" else {base, quote}   # gold mostly reacts to US news


def news_for(pair, events, now, start_min, end_min, impacts=("High",)):
    """Events for this pair's currencies between now+start_min and now+end_min."""
    cur = pair_currencies(pair)
    out = []
    for e in events or []:
        if e["impact"] not in impacts or e["currency"] not in cur:
            continue
        mins = (from_iso(e["time"]) - now).total_seconds() / 60
        if start_min <= mins <= end_min:
            out.append(e)
    return out


def news_line(e):
    return f"• {my_time(from_iso(e['time']))} {e['currency']} {e['title']}"


# ----------------------------------------------------------------------------
# Strategy
# ----------------------------------------------------------------------------
def h4_trend(ind, i):
    j = ind["h4idx"][i]
    if j < 0 or ind["h4f"][j] is None or ind["h4s"][j] is None:
        return None
    f, s, c = ind["h4f"][j], ind["h4s"][j], ind["h4c"][j]
    if f > s and c > s:
        return "up"
    if f < s and c < s:
        return "down"
    return "flat"


def active_session(pair, hour_utc):
    """London 07-16 UTC and New York 12-21 UTC are the busy hours. Tokyo (00-07) also counts for JPY."""
    if 7 <= hour_utc < 21:
        return True
    return "JPY" in pair and 0 <= hour_utc < 7


def raw_setup(ind, i, p):
    """Basic trend + RSI pullback rule. Returns (direction, reason) or (None, None)."""
    ef, es, r, closes = ind["ef"], ind["es"], ind["rsi"], ind["close"]
    if i < 11 or None in (ef[i], es[i], es[i - 10], r[i], r[i - 1], ind["atr"][i]):
        return None, None
    price = closes[i]
    up, down = ef[i] > es[i], ef[i] < es[i]
    if p["price_filter"]:
        up, down = up and price > es[i], down and price < es[i]
    if p["trend_slope"]:
        up, down = up and es[i] > es[i - 10], down and es[i] < es[i - 10]
    if up and r[i - 1] < p["rsi_buy"] <= r[i]:
        return "BUY", f"Uptrend (EMA{EMA_FAST} above EMA{EMA_SLOW}); RSI bounced back above {p['rsi_buy']}"
    if down and r[i - 1] > p["rsi_sell"] >= r[i]:
        return "SELL", f"Downtrend (EMA{EMA_FAST} below EMA{EMA_SLOW}); RSI dropped back below {p['rsi_sell']}"
    return None, None


def score_setup(pair, ind, i, direction, sl_dist, tp_dist, news_6h=None):
    """Confidence score 0-100 with reasons for (pros) and against (cons)."""
    score, pros, cons = 50, [], []
    pip = pip_size(pair)
    c = ind["candles"][i]

    h4 = h4_trend(ind, i)
    want = "up" if direction == "BUY" else "down"
    if h4 == want:
        score += 15; pros.append(f"{ind['htf_label']} trend agrees".capitalize())
    elif h4 in ("up", "down"):
        score -= 20; cons.append(f"{ind['htf_label']} trend points the other way".capitalize())
    else:
        score -= 5; cons.append(f"{ind['htf_label']} trend is unclear".capitalize())

    a = ind["adx"][i]
    if a is not None:
        if a >= 25:
            score += 10; pros.append(f"Strong trend (ADX {a:.0f})")
        elif a >= 20:
            score += 5; pros.append(f"Moderate trend strength (ADX {a:.0f})")
        else:
            score -= 10; cons.append(f"Weak / choppy trend (ADX {a:.0f})")

    lo = max(0, i - SWING_BARS)
    entry = ind["close"][i]
    if i > lo:
        if direction == "BUY":
            level = max(ind["high"][lo:i]); room = level - entry; name = "recent high"
        else:
            level = min(ind["low"][lo:i]); room = entry - level; name = "recent low"
        if room <= 0:
            score += 5; pros.append(f"Price is beyond the {name} (no nearby barrier)")
        elif room >= tp_dist:
            score += 10; pros.append(f"Clear room to TP before the {name}")
        elif room < sl_dist:
            score -= 15; cons.append(f"The {name} is very close ({room / pip:.0f} pips away)")
        else:
            score -= 5; cons.append(f"The {name} sits before TP ({room / pip:.0f} pips away)")

    if (direction == "BUY" and c["close"] > c["open"]) or (direction == "SELL" and c["close"] < c["open"]):
        score += 5; pros.append("Signal candle closed in the trade's direction")
    else:
        score -= 5; cons.append("Signal candle closed against the trade")

    hour = (c["time"] + timedelta(hours=ind["interval"])).hour
    if active_session(pair, hour):
        score += 5; pros.append("Busy market hours (good liquidity)")
    else:
        score -= 10; cons.append("Quiet market hours (low liquidity)")

    avg = ind["atr_avg"][i]
    if avg:
        ratio = ind["atr"][i] / avg
        if ratio < 0.6:
            score -= 10; cons.append("Market is unusually quiet")
        elif ratio > 2.0:
            score -= 10; cons.append("Market is unusually wild")

    if news_6h:
        score -= 10; cons.append(f"High-impact news within 6h ({news_6h[0]['currency']} {news_6h[0]['title']})")

    return max(0, min(100, score)), pros, cons, h4, a


def evaluate(pair, ind, i, profile, use_filters=True, news_6h=None):
    """Return (signal or None, note). The signal is entered at the close of candle i."""
    p = PROFILES[profile]
    if p.get("only_pairs") and pair not in p["only_pairs"]:
        return None, "pair not traded at this level"
    if p.get("hours_utc"):
        h = (ind["candles"][i]["time"] + timedelta(hours=ind["interval"])).hour
        if not (p["hours_utc"][0] <= h < p["hours_utc"][1]):
            return None, "outside this level's trading hours"
    direction, reason = raw_setup(ind, i, p)
    if not direction:
        return None, "no setup"
    price, a = ind["close"][i], ind["atr"][i]
    risk, reward = p["sl_atr"] * a, p["tp_atr"] * a
    score, pros, cons, h4, adx_v = score_setup(pair, ind, i, direction, risk, reward, news_6h)
    if use_filters:
        want = "up" if direction == "BUY" else "down"
        against = h4 in ("up", "down") and h4 != want
        if p["h4_rule"] == "agree" and h4 != want:
            return None, f"{direction} setup filtered: {ind['htf_label']} trend does not agree"
        if p["h4_rule"] == "not_against" and against:
            return None, f"{direction} setup filtered: {ind['htf_label']} trend is against it"
        if p["min_adx"] and (adx_v is None or adx_v < p["min_adx"]):
            return None, f"{direction} setup filtered: trend too weak (ADX {adx_v or 0:.0f})"
        if score < p["min_score"]:
            return None, f"{direction} setup filtered: confidence {score} < {p['min_score']}"
    d = decimals(pair)
    sl, tp = (price - risk, price + reward) if direction == "BUY" else (price + risk, price - reward)
    t = ind["candles"][i]["time"] + timedelta(hours=ind["interval"])   # candle close time
    return {
        "id": f"{profile}-{pair.replace('/', '')}-{t.strftime('%Y%m%d%H%M')}",
        "profile": profile, "pair": pair, "direction": direction,
        "entry": round(price, d), "sl": round(sl, d), "tp": round(tp, d),
        "sl_pips": round(risk / pip_size(pair), 1), "tp_pips": round(reward / pip_size(pair), 1),
        "rsi": round(ind["rsi"][i], 1), "adx": None if adx_v is None else round(adx_v, 1),
        "h4_trend": h4, "score": score, "pros": pros, "cons": cons,
        "session": session_label(t.hour),
        "interval": ind["interval"],
        "reason": reason, "created": iso(t),
        "status": "open", "closed_at": None, "exit_price": None,
    }, "setup"


def update_open_signal(sig, candles, now):
    """Check candles after entry. Returns True if the signal was closed."""
    created = from_iso(sig["created"])
    for c in candles:
        if c["time"] < created:
            continue
        half = SPREAD_PIPS.get(sig["pair"], 0) * pip_size(sig["pair"]) / 2
        if sig["direction"] == "BUY":      # a BUY is closed at the bid (mid - half spread)
            hit_sl, hit_tp = c["low"] - half <= sig["sl"], c["high"] - half >= sig["tp"]
        else:                              # a SELL is closed at the ask (mid + half spread)
            hit_sl, hit_tp = c["high"] + half >= sig["sl"], c["low"] + half <= sig["tp"]
        # If both happen inside one candle we cannot know which came first,
        # so we count it as a loss (the honest, conservative choice).
        if hit_sl:
            sig.update(status="loss", exit_price=sig["sl"], closed_at=iso(c["time"]))
            return True
        if hit_tp:
            sig.update(status="win", exit_price=sig["tp"], closed_at=iso(c["time"]))
            return True
    expire = EXPIRE_HOURS if sig.get("interval", 1) < 4 else 360
    if now - created > timedelta(hours=expire) and candles:
        sig.update(status="expired", exit_price=round(candles[-1]["close"], decimals(sig["pair"])),
                   closed_at=iso(now))
        return True
    return False


def snapshot(pair, ind, candles, ind4=None):
    """Plain-numbers summary of the chart, for the website and the Claude check-ins."""
    i = len(ind["close"]) - 1
    if i < EMA_SLOW:
        return None
    d, pip = decimals(pair), pip_size(pair)
    ef, es = ind["ef"][i], ind["es"][i]
    lo = max(0, i - SWING_BARS + 1)
    return {
        "pair": pair,
        "price": round(candles[-1]["close"], d),
        "trend_1h": "up" if ef > es else "down",
        "trend_4h": h4_trend(ind, i),
        "trend_daily": h4_trend(ind4, len(ind4["close"]) - 1) if ind4 else None,
        "rsi": round(ind["rsi"][i], 1),
        "adx": None if ind["adx"][i] is None else round(ind["adx"][i], 1),
        "atr_pips": round(ind["atr"][i] / pip, 1),
        "high_48h": round(max(ind["high"][lo:]), d),
        "low_48h": round(min(ind["low"][lo:]), d),
    }


# ----------------------------------------------------------------------------
# Trade review: why did a trade hit TP or SL?
# ----------------------------------------------------------------------------
def session_label(hour_utc):
    if 0 <= hour_utc < 7:
        return "Asian"
    if 7 <= hour_utc < 12:
        return "London"
    if 12 <= hour_utc < 16:
        return "London + New York"
    if 16 <= hour_utc < 21:
        return "New York"
    return "Late / rollover"


def excursions(sig, candles, start, end):
    """Best (in favour) and worst (against) price move while the trade was open, in R and pips."""
    span = [c for c in candles if start <= c["time"] <= end]
    if not span:
        return None
    risk = abs(sig["entry"] - sig["sl"]) or 1e-9
    pip = pip_size(sig["pair"])
    if sig["direction"] == "BUY":
        best, worst = max(c["high"] for c in span) - sig["entry"], sig["entry"] - min(c["low"] for c in span)
        mid_reached_sl = min(c["low"] for c in span) <= sig["sl"]
    else:
        best, worst = sig["entry"] - min(c["low"] for c in span), max(c["high"] for c in span) - sig["entry"]
        mid_reached_sl = max(c["high"] for c in span) >= sig["sl"]
    return {"mfe_r": round(best / risk, 2), "mae_r": round(worst / risk, 2),
            "mfe_pips": round(best / pip, 1), "mae_pips": round(worst / pip, 1),
            "mid_reached_sl": mid_reached_sl}


def review_trade(sig, candles, ind, news_log):
    """Plain-English reasons why a closed trade won or lost, plus tags for the 'lessons' stats."""
    created = from_iso(sig["created"])
    closed = from_iso(sig["closed_at"]) if sig.get("closed_at") else created
    ex = excursions(sig, candles, created, closed)
    if ex is None:
        return None
    hours = max(1, round((closed - created).total_seconds() / 3600) + 1)
    cur = pair_currencies(sig["pair"])
    news = [e for e in (news_log or []) if e["currency"] in cur
            and created - timedelta(minutes=30) <= from_iso(e["time"]) <= closed + timedelta(hours=1)]
    want = "up" if sig["direction"] == "BUY" else "down"
    h4_entry = sig.get("h4_trend")
    h4_now = h4_trend(ind, len(ind["close"]) - 1) if ind else None
    flipped = h4_now in ("up", "down") and h4_now != want
    st, reasons = sig["status"], []

    if st == "loss":
        if news:
            e = news[0]
            reasons.append(f"High-impact news during the trade: {e['currency']} {e['title']} "
                           f"({my_time(from_iso(e['time']))}). News often causes sudden moves that hit stops.")
        if hours <= 2:
            reasons.append(f"Stopped out quickly (within ~{hours}h): price turned against the trade almost right away.")
        if ex["mfe_r"] >= 0.5:
            reasons.append(f"It was in profit first (+{ex['mfe_pips']} pips, {ex['mfe_r']}R) before reversing. "
                           "A 'move SL to break-even' or 'take partial profit' rule could have saved some of this.")
        else:
            reasons.append(f"It never really went into profit (best only +{ex['mfe_pips']} pips): "
                           "the expected move in the trend direction did not happen.")
        if flipped:
            reasons.append(f"The 4-hour trend has now turned {h4_now}, against this {sig['direction']}.")
        elif h4_entry not in (want,):
            reasons.append("At entry the 4-hour trend did not clearly support the trade.")
        if not ex["mid_reached_sl"]:
            reasons.append("Only hit because of the spread: the market's middle price stayed just above/below the SL.")
        if sig.get("cons"):
            reasons.append("Warning signs at entry: " + "; ".join(sig["cons"]) + ".")
        if (sig.get("score") or 0) >= 80:
            reasons.append(f"Even with confidence {sig['score']}/100 it lost: a score shows odds, not a guarantee.")
    elif st == "win":
        reasons.append(f"Reached TP in about {hours}h.")
        if ex["mae_r"] >= 0.5:
            reasons.append(f"It went against you first (-{ex['mae_pips']} pips, {ex['mae_r']}R of the way to SL) "
                           "before turning: a narrow escape.")
        else:
            reasons.append(f"It moved your way fairly smoothly (worst point only -{ex['mae_pips']} pips).")
        if h4_entry == want:
            reasons.append("The 4-hour trend supported it.")
        if news:
            reasons.append(f"High-impact news during the trade ({news[0]['currency']} {news[0]['title']}) did not stop it.")
    else:
        reasons.append(f"Neither TP nor SL was reached in {(EXPIRE_HOURS if sig.get('interval', 1) < 4 else 360) // 24} days: the market went sideways.")

    adx_v = sig.get("adx")
    return {
        "reasons": reasons[:5],
        "hours": hours, **{k: ex[k] for k in ("mfe_r", "mae_r", "mfe_pips", "mae_pips")},
        "spread_only": (st == "loss" and not ex["mid_reached_sl"]),
        "tags": {
            "news_during": bool(news),
            "quick_stop": st == "loss" and hours <= 2,
            "in_profit_first": st == "loss" and ex["mfe_r"] >= 0.5,
            "h4_agreed": h4_entry == want,
            "adx_strong": adx_v is not None and adx_v >= 25,
            "session": sig.get("session") or session_label(created.hour),
            "score_band": "70+" if (sig.get("score") or 0) >= 70 else "50-69" if (sig.get("score") or 0) >= 50 else "<50",
        },
    }


# ----------------------------------------------------------------------------
# Alerts
# ----------------------------------------------------------------------------
def telegram_chats():
    """TELEGRAM_CHAT_ID can hold several chats separated by commas
    (e.g. your own chat and a group). Each one gets every alert."""
    return [c.strip() for c in (os.getenv("TELEGRAM_CHAT_ID") or "").split(",") if c.strip()]


TELEGRAM_ISSUES = []   # problems seen this run; saved into signals.json for the check-ins


def _send_one(token, chat, text):
    for attempt in range(1, 4):          # retry: short network hiccups happen
        try:
            r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                              data={"chat_id": chat, "text": text, "parse_mode": "HTML",
                                    "disable_web_page_preview": "true"}, timeout=20)
            if r.ok:
                return True
            print(f"Telegram error for chat {chat} (attempt {attempt}):", r.text)
            try:
                new_id = (r.json().get("parameters") or {}).get("migrate_to_chat_id")
            except Exception:
                new_id = None
            if new_id:                   # group was upgraded to a "supergroup": its ID changed
                print(f"!! Group {chat} moved to new ID {new_id} - update the TELEGRAM_CHAT_ID secret.")
                TELEGRAM_ISSUES.append(f"group ID changed: {chat} -> {new_id} (update TELEGRAM_CHAT_ID)")
                chat = str(new_id)
                continue                 # deliver this alert to the new ID straight away
            if r.status_code < 500 and r.status_code != 429:
                TELEGRAM_ISSUES.append(f"chat {chat}: {r.text[:150]}")
                return False             # a real error (e.g. bot removed) - retrying won't help
        except Exception as e:
            print(f"Telegram error for chat {chat} (attempt {attempt}):", e)
        time.sleep(5 * attempt)
    TELEGRAM_ISSUES.append(f"chat {chat}: could not deliver after 3 tries")
    return False


def send_telegram(text):
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        return
    for chat in telegram_chats():        # one failing chat never stops the others
        _send_one(token, chat, text)


def find_telegram_chats():
    """Print the groups/channels the bot has been added to, so we can get their ID.
    Only group names and IDs are printed (logs of a public repo are public)."""
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    r = requests.get(f"https://api.telegram.org/bot{token}/getUpdates", timeout=20).json()
    if not r.get("ok"):
        print("Telegram said:", r)
        return
    seen = {}
    res = r.get("result", [])
    kinds = sorted({k for u in res for k in u if k != "update_id"})
    types = sorted({(u.get(k) or {}).get("chat", {}).get("type", "?") for u in res for k in u
                    if isinstance(u.get(k), dict)})
    print(f"Telegram has {len(res)} recent update(s); kinds: {kinds}; chat types: {types}")
    try:
        wh = requests.get(f"https://api.telegram.org/bot{token}/getWebhookInfo", timeout=20).json()
        print("Webhook set:", bool((wh.get("result") or {}).get("url")))
    except Exception as e:
        print("Webhook check failed:", e)
    for u in res:
        for key in ("message", "my_chat_member", "channel_post", "chat_member"):
            chat = (u.get(key) or {}).get("chat")
            if chat and chat.get("type") in ("group", "supergroup", "channel"):
                seen[chat["id"]] = (chat.get("title"), chat.get("type"))
    if not seen:
        print("No groups found yet. Add the bot to the group, send a message there, then run again.")
    for cid, (title, kind) in seen.items():
        print(f"FOUND {kind}: '{title}'  ->  chat ID {cid}")


def send_email(subject, text):
    user, pw = os.getenv("GMAIL_ADDRESS"), os.getenv("GMAIL_APP_PASSWORD")
    if not user or not pw:
        return
    to = os.getenv("EMAIL_TO") or user
    msg = MIMEText(text.replace("<b>", "").replace("</b>", ""), "plain", "utf-8")
    msg["Subject"], msg["From"], msg["To"] = subject, user, to
    for attempt in range(1, 4):          # retry: short network hiccups happen
        try:
            with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as s:
                s.login(user, pw.replace(" ", ""))
                s.sendmail(user, [x.strip() for x in to.split(",")], msg.as_string())
            return
        except smtplib.SMTPAuthenticationError as e:
            print("Email error (login refused - check GMAIL_APP_PASSWORD):", e)
            return
        except Exception as e:
            print(f"Email error (attempt {attempt}):", e)
            time.sleep(5 * attempt)


def notify(subject, text):
    site = os.getenv("SITE_URL")
    if site:
        text += f"\n\nDashboard: {site}"
    text += "\n\nRule-based suggestion, not financial advice."
    send_telegram(text)
    send_email(subject, text)


def tag(profile):
    p = PROFILES.get(profile, PROFILES["moderate"])
    return f"{p['icon']} {p['label'].upper()}"


def new_signal_message(s, upcoming=None):
    arrow = "🟢 BUY" if s["direction"] == "BUY" else "🔴 SELL"
    msg = (f"[{tag(s['profile'])}]\n"
           + (f"{ALERT_WARNINGS[s['profile']]}\n" if s["profile"] in ALERT_WARNINGS else "")
           + f"<b>{arrow} {s['pair']}</b>\n"
           f"Entry: {s['entry']}\n"
           f"Take Profit: {s['tp']}  (+{s['tp_pips']} pips)\n"
           f"Stop Loss: {s['sl']}  (-{s['sl_pips']} pips)\n"
           f"Confidence: <b>{s['score']}/100</b>\n"
           + (f"Price now: {s['price_at_alert']} (entry = close of the candle at {my_time(from_iso(s['created']))[-14:-6]})\n"
              if s.get("price_at_alert") is not None else "")
           + f"Why: {s['reason']}\n")
    if s.get("pros"):
        msg += "\n".join(f"✅ {x}" for x in s["pros"]) + "\n"
    if s.get("cons"):
        msg += "\n".join(f"⚠️ {x}" for x in s["cons"]) + "\n"
    msg += f"Time: {my_time(from_iso(s['created']))}"
    if upcoming is None:
        msg += "\n\n📰 News check unavailable (Forex Factory feed could not be read)."
    elif upcoming:
        msg += f"\n\n📰 High-impact news in next {NEWS_ALERT_HOURS}h (Forex Factory):\n"
        msg += "\n".join(news_line(e) for e in upcoming[:5])
    else:
        msg += f"\n\n📰 No high-impact news for this pair in the next {NEWS_ALERT_HOURS}h."
    return msg


def news_warning_message(sigs, e):
    lines = "\n".join(f"• [{tag(s['profile'])}] {s['direction']} {s['pair']} (entry {s['entry']})" for s in sigs)
    return (f"<b>⚠️ High-impact news soon</b>\n"
            f"{news_line(e)}\n"
            f"Forecast: {e['forecast'] or '-'} | Previous: {e['previous'] or '-'}\n\n"
            f"Open trades affected:\n{lines}\n\n"
            f"High-impact news can make price jump fast, past your SL or TP.")


def result_message(s, stats):
    icon = {"win": "✅ TP HIT", "loss": "❌ SL HIT", "expired": "⏱ EXPIRED"}[s["status"]]
    msg = (f"[{tag(s['profile'])}]\n"
           f"<b>{icon}: {s['direction']} {s['pair']}</b>\n"
           f"Entry {s['entry']} → Exit {s['exit_price']}\n"
           f"{PROFILES[s['profile']]['label']} accuracy: {stats}")
    # The trade review is saved (website + Claude check-ins) but not sent in alerts (user's choice).
    return msg


def accuracy_text(signals):
    w = sum(1 for s in signals if s["status"] == "win")
    l = sum(1 for s in signals if s["status"] == "loss")
    if w + l == 0:
        return "no closed trades yet"
    return f"{100 * w / (w + l):.1f}% ({w} wins / {l} losses)"


# ----------------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------------
def holiday_recheck(data, now):
    """One-time fix (27 Dec 2026): Christmas Day quotes were treated as real (the market was shut at brokers).
    Signals made from them are voided; trades 'closed' by them are re-opened and re-checked on real prices."""
    if data.get("holiday_fix_v1"):
        return False
    notes = []
    for s in data["signals"]:
        last_hour = from_iso(s["created"]) - timedelta(hours=1)
        if s["status"] != "void" and holiday_closed(last_hour.astimezone(NY)):
            s.update(status_before_void=s["status"], status="void",
                     void_reason="Made from Christmas Day price data while brokers were closed. Not counted.")
            s.pop("review", None)
            notes.append(f"{s['id']}: voided (created on a market holiday)")
        elif s["status"] in ("win", "loss", "expired") and s.get("closed_at") \
                and holiday_closed(from_iso(s["closed_at"]).astimezone(NY)):
            notes.append(f"{s['id']}: re-opened to re-check ({s['status']} at {s['closed_at']} was on a market holiday)")
            # no quiet_close: the real result is alerted when real prices reach TP or SL
            s.update(status_before_recheck=s["status"], status="open", closed_at=None, exit_price=None)
            s.pop("review", None)
    data["holiday_fix_v1"] = iso(now)
    data.setdefault("corrections", []).extend({"time": iso(now), "note": n} for n in notes)
    for n in notes:
        print("Holiday fix:", n)
    return True


def weekend_recheck(data, now):
    """One-time fix (30 Nov 2026): the price feed sends fake quotes while the market is
    closed, and the bot used to treat them as real. Signals made from those quotes are
    voided, and trades 'closed' by them are re-opened so they are re-checked on real prices."""
    if data.get("weekend_fix_v1"):
        return False
    notes = []
    for s in data["signals"]:
        last_hour = from_iso(s["created"]) - timedelta(hours=1)
        if s["status"] != "void" and market_closed(last_hour, s["pair"]):
            s.update(status_before_void=s["status"], status="void",
                     void_reason="Made from weekend price data while the market was closed (fake quotes). Not counted.")
            notes.append(f"{s['id']}: voided (created while market closed)")
        elif s["status"] in ("win", "loss", "expired") and s.get("closed_at") \
                and market_closed(from_iso(s["closed_at"]), s["pair"]):
            notes.append(f"{s['id']}: re-opened to re-check ({s['status']} at {s['closed_at']} was during market close)")
            s.update(status_before_recheck=s["status"], status="open", closed_at=None, exit_price=None,
                     quiet_close=True)
            s.pop("review", None)
    data["weekend_fix_v1"] = iso(now)
    data.setdefault("corrections", []).extend({"time": iso(now), "note": n} for n in notes)
    for n in notes:
        print("Weekend fix:", n)
    return True


# Telegram alerts for the two demo trackers. Paused on 10 Dec 2026 (user's choice: neither demo passed the
# 7-year test). The trackers still run and record every setup / fill / result on their dashboards and JSON files.
DEMO_ALERTS = {"orderblock": False, "fvg": False}


def send_demo_telegram(text):
    """Demo order-block alerts go ONLY to their own Telegram group (TELEGRAM_OB_CHAT_ID)."""
    token, chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_OB_CHAT_ID")
    if token and chat:
        _send_one(token, chat.strip(), text + "\n\nDemo test only - not financial advice.")


def run_demo_orderblock(h1_by_pair, now, news_log=None):
    """Update the separate demo tracker. It can never stop the main bot."""
    try:
        import orderblock
        msgs = orderblock.update(h1_by_pair, now, send=send_demo_telegram if DEMO_ALERTS["orderblock"] else None,
                                 news_log=news_log,
                                 news_rules=orderblock.NEWS_RULES)
        for m in msgs:
            print("[demo order block]", m.splitlines()[0], "|", m.splitlines()[1] if len(m.splitlines()) > 1 else "")
    except Exception as e:
        print("Demo order-block tracker error (main bot not affected):", e)


def send_fvg_telegram(text):
    """Fair value gap demo alerts go ONLY to their own Telegram group (TELEGRAM_FVG_CHAT_ID)."""
    token, chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_FVG_CHAT_ID")
    if token and chat:
        _send_one(token, chat.strip(), text + "\n\nDemo test only - not financial advice.")


def send_signal3_telegram(text):
    """Forex signals 3 (daily Stochastic, from 24 Dec 2026) -> the signal 3 Telegram group (TELEGRAM_FVG_CHAT_ID)."""
    token, chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_FVG_CHAT_ID")
    if token and chat:
        _send_one(token, chat.strip(), text)


def run_demo_fvg(h1_for_demo, now, news_log=None, fetch=None):
    """Update the separate fair value gap demo tracker. It can never stop the main bot."""
    try:
        import fvg
        h1 = {"GBP/USD": h1_for_demo["GBP/USD"]} if "GBP/USD" in h1_for_demo else {}
        h1.update(fvg.extra_prices(now, os.getenv("TWELVEDATA_API_KEY", ""), fetch=fetch))
        msgs = fvg.update(h1, now, send=send_fvg_telegram if DEMO_ALERTS["fvg"] else None, news_log=news_log)
        for m in msgs:
            print("[demo fvg]", m.splitlines()[0], "|", m.splitlines()[1] if len(m.splitlines()) > 1 else "")
    except Exception as e:
        print("Demo fair value gap tracker error (main bot not affected):", e)


def send_signal2_telegram(text):
    """Forex signals 2 (weekly COT, from 10 Dec 2026) -> the signal 2 Telegram group (TELEGRAM_OB_CHAT_ID)."""
    token, chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_OB_CHAT_ID")
    if token and chat:
        _send_one(token, chat.strip(), text)


def run_signal2_cot(data, h1_by_pair, now):
    """Weekly COT signal 2 messages. No downloads. It can never stop the main bot."""
    try:
        import cot_signal
        prices = {p: c[-1]["close"] for p, c in (h1_by_pair or {}).items()
                  if c and (now - c[-1]["time"]) <= timedelta(hours=2)}
        return cot_signal.run(now, data, send_signal2_telegram, prices)
    except Exception as e:
        print("Signal 2 (COT) error (main bot not affected):", e)
        return False


def run_signal2_addon(data, h1_by_pair, now, fetch, api_key):
    """Signal 2 add-on (dip-buys in signal 2's direction). It can never stop the main bot."""
    try:
        import cot_addon
        return cot_addon.run(now, data, send_signal2_telegram, fetch, api_key, h1_by_pair)
    except Exception as e:
        print("Signal 2 add-on error (main bot not affected):", e)
        return False


def run(fetch=fetch_candles, now=None, news_fetch=fetch_news):
    now = now or datetime.now(timezone.utc)
    api_key = os.getenv("TWELVEDATA_API_KEY", "")
    data = load_data()
    info = strategy_info()
    changed = data.get("strategy") != info
    data["strategy"] = info
    changed = weekend_recheck(data, now) or changed
    changed = holiday_recheck(data, now) or changed
    signals = data["signals"]
    warned = data.setdefault("news_warned", [])
    skipped = data.setdefault("skipped_setups", {})      # setup id -> why it was cancelled
    outbox = []          # (subject, text, profile or None)

    # Market snapshot about once an hour (keeps the number of saves low)
    last_snap = data.get("snapshot_time")
    take_snapshot = (not last_snap) or (now - from_iso(last_snap) >= timedelta(minutes=SNAPSHOT_EVERY_MIN))
    snaps = []

    # Economic calendar (Forex Factory). If it fails, the bot still runs.
    try:
        events = news_fetch()
    except Exception as e:
        print("News feed error:", e)
        events = None
    log = data.setdefault("news_log", [])
    if events is not None:
        seen = {(e["time"], e["currency"], e["title"]) for e in log}
        for e in events:
            if e["impact"] == "High" and (e["time"], e["currency"], e["title"]) not in seen:
                log.append({k: e[k] for k in ("time", "currency", "title")})
                changed = True
        cutoff = iso(now - timedelta(days=21))
        log[:] = sorted([e for e in log if e["time"] >= cutoff], key=lambda e: e["time"])
        upcoming = [e for e in events if e["impact"] in ("High", "Medium")
                    and from_iso(e["time"]) >= now - timedelta(hours=2)]
        if upcoming != data.get("news"):
            data["news"] = upcoming
            changed = True

    h1_for_demo = {}     # hourly prices shared with the demo order-block tracker (no extra downloads)
    for n, pair in enumerate(PAIRS):
        if nothing_new(pair, now):
            print(f"[{pair}] market closed: no download (saves requests)")
            continue
        if n:
            time.sleep(2)   # stay inside the free plan's per-minute limit
        try:
            candles = merge_candles(load_history(pair), fetch(pair, api_key))
        except Exception as e:
            print(f"[{pair}] could not get prices: {e}")
            continue
        candles = clean_candles(pair, candles)            # no fake weekend quotes
        closed = [c for c in candles if c["time"] + timedelta(hours=INTERVAL_HOURS) <= now]
        if INTERVAL_HOURS == 1:
            # closed hours, plus the hour still forming (marked) so the demo trackers can spot
            # fills / TP / SL every 10 minutes like the main bot (setups still use closed candles only)
            forming = [dict(c, forming=True) for c in candles if c["time"] <= now < c["time"] + timedelta(hours=1)]
            h1_for_demo[pair] = closed + forming[-1:]
        ind = indicators(closed) if len(closed) > EMA_SLOW + 15 else None
        closed4 = build_candles(closed, 4, now) if INTERVAL_HOURS == 1 else closed
        ind4 = indicators(closed4, 4) if len(closed4) > EMA_SLOW + 15 else None
        if ind and take_snapshot:
            snap = snapshot(pair, ind, candles, ind4)
            if snap:
                snaps.append(snap)

        # 1) Update open suggestions (all risk levels), and review every trade that closes
        for s in signals:
            if s["pair"] == pair and s["status"] == "open" and update_open_signal(s, candles, now):
                s["review"] = review_trade(s, candles, ind4 if s.get("interval", 1) == 4 else ind, log)
                changed = True
                if s.pop("quiet_close", False):            # re-check after the weekend fix: no new alert
                    s["rechecked"] = "weekend price fix (30 Nov 2026)"
                    print(f"[{pair}] re-checked {s['id']}: {s.get('status_before_recheck')} -> {s['status']}")
                    continue
                same = [x for x in signals if x["profile"] == s["profile"]]
                outbox.append((f"{s['pair']} {s['status'].upper()}",
                               result_message(s, accuracy_text(same)), s["profile"]))

        # Backfill reviews for trades that closed before reviews existed
        for s in signals:
            if s["pair"] == pair and s["status"] != "open" and "review" not in s and candles \
                    and candles[0]["time"] <= from_iso(s["created"]):
                s["review"] = review_trade(s, candles, ind, log)
                changed = True

        # 2) One warning per news event, listing every open trade it affects
        open_here = [s for s in signals if s["pair"] == pair and s["status"] == "open"]
        if open_here:
            for e in news_for(pair, events, now, 0, NEWS_WARN_MIN):
                key = f"{pair}|{e['time']}|{e['title']}"
                if key not in warned:
                    warned.append(key)
                    changed = True
                    outbox.append((f"News warning: {pair}", news_warning_message(open_here, e), None))

        # 3) New setups, separately for each risk level (max one open per pair per level)
        news_6h = news_for(pair, events, now, 0, 360) if events else None
        for prof, p in PROFILES.items():
            label = f"[{pair}][{p['label']}]"
            if any(s["pair"] == pair and s["profile"] == prof and s["status"] == "open" for s in signals):
                print(f"{label} open suggestion, waiting for TP/SL")
                continue
            use_ind = ind4 if p.get("interval", INTERVAL_HOURS) == 4 and INTERVAL_HOURS == 1 else ind
            if not use_ind:
                print(f"{label} not enough data")
                continue
            sig, note = evaluate(pair, use_ind, len(use_ind["close"]) - 1, prof, True, news_6h)
            if not sig or any(s["id"] == sig["id"] for s in signals):
                print(f"{label} {note if not sig else 'no new setup'}")
                continue
            if sig["id"] in skipped:
                print(f"{label} setup was cancelled earlier ({skipped[sig['id']]}), not sending late")
                continue
            impacts = ("High", "Medium") if p["news_medium"] else ("High",)
            block = news_for(pair, events, now, -p["news_after"], p["news_before"], impacts)
            if block:
                # Cancel it for good: sending it after the news would use an out-of-date entry price
                skipped[sig["id"]] = f"news: {block[0]['currency']} {block[0]['title']}"
                changed = True
                print(f"{label} setup CANCELLED because of news: {block[0]['currency']} {block[0]['title']}")
                continue
            age_min = (now - from_iso(sig["created"])).total_seconds() / 60
            if age_min > MAX_ALERT_DELAY_MIN:
                skipped[sig["id"]] = f"too late ({age_min:.0f} min after the candle closed)"
                changed = True
                print(f"{label} setup CANCELLED: found {age_min:.0f} min after its candle closed")
                continue
            price_now = candles[-1]["close"]
            drift_r = abs(price_now - sig["entry"]) / (abs(sig["entry"] - sig["sl"]) or 1e-9)
            if drift_r > MAX_PRICE_DRIFT_R:
                skipped[sig["id"]] = f"price already moved {drift_r:.2f}R from entry"
                changed = True
                print(f"{label} setup CANCELLED: price already {drift_r:.2f}R away from the entry")
                continue
            sig["price_at_alert"] = round(price_now, decimals(pair))
            sig["alerted_at"] = iso(now)
            upcoming = None if events is None else news_for(pair, events, now, 0, NEWS_ALERT_HOURS * 60)
            sig["news_note"] = ("feed unavailable" if upcoming is None else
                                "; ".join(f"{e['currency']} {e['title']}" for e in upcoming[:5]) or "none in next 24h")
            signals.append(sig)
            changed = True
            outbox.append((f"Forex signal [{p['label']}]: {sig['direction']} {pair}",
                           new_signal_message(sig, upcoming), prof))
            print(f"{label} NEW {sig['direction']} at {sig['entry']} (confidence {sig['score']})")

    del warned[:-200]   # keep the list short
    for k in sorted(skipped)[:-300]:
        skipped.pop(k, None)

    if take_snapshot and snaps:
        data["snapshot"] = snaps
        data["snapshot_time"] = iso(now)
        changed = True

    for subject, text, prof in outbox:
        if prof is None or prof in ALERT_PROFILES:
            notify(subject, text)
    run_demo_orderblock(h1_for_demo, now, data.get("news_log"))
    run_demo_fvg(h1_for_demo, now, data.get("news_log"), fetch=None if fetch is fetch_candles else fetch)
    if run_signal2_cot(data, h1_for_demo, now):
        changed = True
    if run_signal2_addon(data, h1_for_demo, now, fetch, api_key):
        changed = True
    try:
        import signal3_stoch
        if signal3_stoch.run_signal3(data, h1_for_demo, now, fetch, api_key, send=send_signal3_telegram):
            changed = True
    except Exception as e:
        print(f"[signal 3] skipped: {e}")
    try:
        import dshape_test                      # D-shape forward test (from 30 Dec 2026): TEST info alerts, signal 3 group
        if dshape_test.run_dshape(data, now, api_key, fetch=None if fetch is fetch_candles else (lambda *a, **k: []),
                                  send=send_signal3_telegram):
            changed = True
        if dshape_test.run_touch_watch(data, now, api_key, h1=h1_for_demo,
                                       fetch=None if fetch is fetch_candles else (lambda *a, **k: []),
                                       send=send_signal3_telegram,
                                       yahoo=None if fetch is fetch_candles else False):
            changed = True
    except Exception as e:
        print(f"[d-shape] skipped: {e}")
    try:
        import news_demo
        news_demo.run_news_demo(now, api_key, fetch=None if fetch is fetch_candles else (lambda s: []))
    except Exception as e:
        print(f"[news demo] skipped: {e}")
    try:
        import claude_desk
        claude_desk.run_claude_desk(data, h1_for_demo, now)
    except Exception as e:
        print(f"[claude desk] skipped: {e}")
    if TELEGRAM_ISSUES:
        log = data.setdefault("telegram_issues", [])
        log += [{"time": iso(now), "issue": t} for t in TELEGRAM_ISSUES]
        del log[:-20]
        changed = True

    if changed or not os.path.exists(DATA_FILE):
        data["updated"] = iso(now)
        save_data(data)
    return data


def resend_last_result():
    """Re-send the most recent TP/SL/expired result to Telegram only (if a message was lost)."""
    data = load_data()
    done = [s for s in data["signals"] if s["status"] != "open" and s.get("closed_at")]
    if not done:
        print("No closed trades to re-send.")
        return
    s = max(done, key=lambda x: x["closed_at"])
    same = [x for x in data["signals"] if x["profile"] == s["profile"]]
    text = "(re-sent)\n" + result_message(s, accuracy_text(same))
    site = os.getenv("SITE_URL")
    if site:
        text += f"\n\nDashboard: {site}"
    send_telegram(text)
    print("Re-sent to Telegram:", s["id"], s["status"])


if __name__ == "__main__":
    if "--test-fvg" in sys.argv:
        send_fvg_telegram("🧪 <b>[DEMO] Fair value gap tracker</b>\nTest message: this group will receive demo fair value gap setups (GBP/USD, USD/CAD, NZD/USD, EUR/GBP), fills and results.")
    elif "--test-demo" in sys.argv:
        send_signal2_telegram("📊 <b>Forex signals 2 (weekly COT)</b>\nFrom now on this group gets the NEW signal 2 (replaces the order-block one):\n"
                              "• Saturday: next week's plan (or 'no trades')\n• Monday 8am MYT: 'open now' with SL / TP\n"
                              "• Friday 11pm MYT: close reminder\n• Saturday: results\nFirst plan: Sat 12 Dec. Expect about 1-2 trades a week.\n\n"
                              "Not proven yet (live test). Not financial advice.")
    elif "--find-chats" in sys.argv:
        find_telegram_chats()
    elif "--resend-last" in sys.argv:
        resend_last_result()
    elif "--test-alert" in sys.argv:
        notify("Forex bot test", "<b>✅ Test alert</b>\nYour forex signal bot can reach you.")
        print("Test alert sent (check Telegram / Gmail).")
    else:
        if not os.getenv("TWELVEDATA_API_KEY"):
            sys.exit("Missing TWELVEDATA_API_KEY secret. See README step 3.")
        run()
