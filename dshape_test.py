"""
D-SHAPE TEST (from 30 Dec 2026) - forward test of the "D-shape volume profile" rule (research batch 48).
Info alerts go to the signal 3 Telegram group, clearly marked TEST. Not a proven edge:
  backtest 2014-2019 -57R, 2020-2026 +135R (volume version); it FAILED the both-periods rule. User asked to forward-test it.

Rule (same as research/batch48_vp_shapes.py):
  Forex day = 17:00 New York to 17:00 New York (6am MYT in winter, 5am MYT in summer). Days with < 100 five-minute bars skipped.
  Profile of the day that just ended from 5-minute bars, bins of 2 pips (gold $0.50).
    LIVE VERSION = PRICE ONLY: Twelve Data has no forex volume, so every 5-minute bar counts 1 ("time at price").
    POC = busiest price; value area = 70% around it (VAH top, VAL bottom).
  Shape: POC in the top 30% of the day's range = P, bottom 30% = b, in between = D. Only D trades.
  The new day must open inside the value area. Then:
    SELL limit at VAH, SL = VAH + 0.5 x yesterday's range, TP = POC
    BUY  limit at VAL, SL = VAL - 0.5 x yesterday's range, TP = POC
  Whichever is touched first is the trade (the other is cancelled). SL checked before TP. Exit at the day's close.
  Score in R after spread. All 10 markets scored; nothing is "record only" (all are test info).
The volume version is scored separately from MT5 history (research/dshape_mt5_score.py).

Cost: 1 request (1500 five-minute bars) per market per day (if the data is not ready: retry every 30 min, max 3 tries a day),
at most 5 markets per run, 10 s apart. Gold is fetched from 70 min after the day starts (it opens about an hour later).
Telegram: one message for the 9 currency pairs (~10-20 min after the day starts) and one for gold (~70 min after);
if data is late, whatever is ready is sent 100 min after the day starts.
Never raises: errors are printed and the main bot goes on.
"""
from datetime import datetime, timedelta, timezone
import time

import requests

import signals as S

PAIRS = ["EUR/USD", "GBP/USD", "USD/JPY", "XAU/USD", "AUD/USD", "NZD/USD", "USD/CAD", "USD/CHF", "EUR/GBP", "EUR/JPY"]
SPREAD = {"EUR/USD": .7, "GBP/USD": .8, "USD/JPY": .8, "XAU/USD": 1.8, "AUD/USD": .6, "NZD/USD": 1.0,
          "USD/CAD": 1.0, "USD/CHF": 1.0, "EUR/GBP": 1.0, "EUR/JPY": 1.2}
PER_RUN = 5
START = "2026-12-30"          # first trade day of the forward test
MYT = timezone(timedelta(hours=8))
HEAD = "🧪 <b>TEST · D-shape volume profile</b> (not a signal)"
FOOT = ("\n\nTEST ONLY. This rule failed our test (lost 2014-2019, won 2020-2026). Price-only version "
        "(no forex volume on the free data). Being forward-tested from 30 Dec 2026. Not financial advice.")


def pip(pair):
    return 0.01 if "JPY" in pair else 0.1 if "XAU" in pair else 0.0001


def day_of(t):
    """trade-day date of a UTC time: 17:00 New York starts the next day (Sunday evening joins Monday)"""
    return (t.astimezone(S.NY) + timedelta(hours=7)).date()


def day_start(d):
    """UTC start of trade day d = 17:00 New York on the calendar day before"""
    prev = datetime(d.year, d.month, d.day, 17, tzinfo=S.NY) - timedelta(days=1)
    return prev.astimezone(timezone.utc)


def profile(H, L, binw, V=None):
    """profile: each 5-minute bar adds its volume V (price-only: 1), spread evenly over the bins it covers (same as batch 28/48)"""
    lo, hi = min(L), max(H)
    nb = max(int((hi - lo) / binw) + 1, 1)
    vol = [0.0] * nb
    for k, (a, b) in enumerate(zip(L, H)):
        i0, i1 = int((a - lo) / binw), int((b - lo) / binw)
        w = (1.0 if V is None else V[k]) / (i1 - i0 + 1)
        for i in range(i0, i1 + 1):
            vol[i] += w
    p = max(range(nb), key=lambda i: vol[i]); tot = sum(vol); lo_i = hi_i = p; acc = vol[p]
    while acc < 0.7 * tot and (lo_i > 0 or hi_i < nb - 1):
        up = vol[hi_i + 1] if hi_i < nb - 1 else -1
        dn = vol[lo_i - 1] if lo_i > 0 else -1
        if up >= dn:
            hi_i += 1; acc += up
        else:
            lo_i -= 1; acc += dn
    c = lambda i: lo + (i + 0.5) * binw
    return c(p), c(hi_i) + binw / 2, c(lo_i) - binw / 2


def make_plan(pair, prev_bars, first_open, use_volume=False):
    H = [b["high"] for b in prev_bars]; L = [b["low"] for b in prev_bars]
    hi, lo = max(H), min(L); rng = hi - lo
    binw = 0.5 if pair == "XAU/USD" else 2 * pip(pair)
    poc, vah, val = profile(H, L, binw, [b["volume"] for b in prev_bars] if use_volume else None)
    pos = (poc - lo) / rng if rng > 0 else 0.5
    shape = "P" if pos >= 0.7 else "b" if pos <= 0.3 else "D"
    plan = {"shape": shape, "poc": poc, "vah": vah, "val": val, "range": rng, "open": first_open, "trade": False}
    if shape != "D":
        plan["why"] = f"{shape}-shape (no trade)"
    elif not (val < first_open < vah):
        plan["why"] = "D-shape but opened outside the value area (no trade)"
    else:
        plan.update(trade=True, sell_sl=vah + 0.5 * rng, buy_sl=val - 0.5 * rng)
    return plan


def score(pair, plan, bars):
    """tested rule: first level touched is the trade, then SL before TP per bar, else exit at the day's last close"""
    cost = SPREAD[pair] * pip(pair)
    first = None
    for j, b in enumerate(bars):
        up, dn = b["high"] >= plan["vah"], b["low"] <= plan["val"]
        if up and dn:
            return {"result": "none", "R": 0.0, "note": "both levels touched in the same 5-min bar (not counted, same as backtest)"}
        if up or dn:
            first = (j, -1 if up else 1); break
    if first is None:
        return {"result": "none", "R": 0.0, "note": "no level touched - no trade"}
    j0, side = first
    e = plan["vah"] if side < 0 else plan["val"]
    st = plan["sell_sl"] if side < 0 else plan["buy_sl"]
    tg = plan["poc"]; risk = abs(e - st)
    out = {"side": "SELL" if side < 0 else "BUY", "entry": e, "filled": S.iso(bars[j0]["time"])}
    for b in bars[j0:]:
        if (b["low"] <= st) if side > 0 else (b["high"] >= st):
            return {**out, "result": "SL", "R": round((-risk - cost) / risk, 3), "exit": st}
        if (b["high"] >= tg) if side > 0 else (b["low"] <= tg):
            return {**out, "result": "TP", "R": round((abs(tg - e) - cost) / risk, 3), "exit": tg}
    px = bars[-1]["close"]
    return {**out, "result": "day close", "R": round((side * (px - e) - cost) / risk, 3), "exit": px}


def fetch_5m(pair, api_key, size=1500):
    r = requests.get(S.API_URL, params={"symbol": pair, "interval": "5min", "outputsize": size,
                                        "timezone": "UTC", "apikey": api_key}, timeout=60)
    r.raise_for_status()
    js = r.json()
    if js.get("status") != "ok" or "values" not in js:
        raise RuntimeError(js.get("message", "unknown error from Twelve Data"))
    out = [{"time": S.parse_time(v["datetime"]), "open": float(v["open"]), "high": float(v["high"]),
            "low": float(v["low"]), "close": float(v["close"])} for v in js["values"]]
    return sorted(out, key=lambda b: b["time"])


def fmt(pair, x):
    return f"{x:.{S.decimals(pair)}f}"


def pip_value_001(pair, price):
    if pair.startswith("XAU"):
        return 0.10
    p = pip(pair)
    return 1000 * p if pair.endswith("/USD") else 1000 * p / price


def alert_text(day, plans, now):
    """Morning heads-up (30 Dec 2026 change, user request): no two-sided levels. Markets to watch are listed; the one-direction
    signal (entry, SL, TP) is sent when price touches a level. A setup already touched before this message is shown as that
    single direction, marked late."""
    end_myt = (day_start(day) + timedelta(days=1)).astimezone(MYT)
    lines = [HEAD, f"Trade day {day} (ends {end_myt:%a %-I:%M%p} MYT)."]
    trades = [(p, pl) for p, pl in plans if pl["trade"]]
    watch = [p for p, pl in trades if not pl.get("touched_before_alert")]
    late = [(p, pl) for p, pl in trades if pl.get("touched_before_alert")]
    if not trades:
        lines.append(f"No D-shape setup today ({', '.join(p for p, _ in plans)}).")
    if watch:
        lines.append(f"👀 Watching today: <b>{', '.join(watch)}</b>.\n"
                     "A one-direction signal (BUY or SELL, with SL and TP) is sent when price reaches a level.")
    for pair, pl in late:
        side = "SELL" if pl["touched_before_alert"] == "VAH" else "BUY"
        lines.append("\n" + signal_lines(pair, side, pl) + "\n⚠️ Already triggered BEFORE this message - late, entering now is not the tested trade.")
    return "\n".join(lines) + FOOT


def signal_lines(pair, side, pl):
    e = pl["vah"] if side == "SELL" else pl["val"]
    sl = pl["sell_sl"] if side == "SELL" else pl["buy_sl"]
    pp = pip(pair); risk = abs(e - sl) / pp; reward = abs(pl["poc"] - e) / pp
    usd = risk * pip_value_001(pair, pl["poc"])
    return (f"<b>{pair}</b> {'🔴 SELL' if side == 'SELL' else '🟢 BUY'} at {fmt(pair, e)}\n"
            f"SL {fmt(pair, sl)} ({risk:.0f} pips ≈ ${usd:.2f} at 0.01) · TP {fmt(pair, pl['poc'])} ({reward:.0f} pips)\n"
            f"Closes at the day's end if neither is hit.")


def run_dshape(data, now, api_key, fetch=None, send=None, sleep=time.sleep):
    """Returns True if data changed."""
    try:
        fetch = fetch or fetch_5m
        st = data.setdefault("dshape", {"days": {}, "done": [], "alerted": []})
        today = day_of(now)
        if today.weekday() >= 5 or str(today) < START or now < day_start(today) + timedelta(minutes=10):
            return False
        key = str(today)
        plans = st["days"].setdefault(key, {})
        changed = False
        tried = st.setdefault("tried", {})
        if tried.get("day") != key:
            tried.clear(); tried["day"] = key
        for p in PAIRS:                                                # holiday / no data: max 3 tries a day
            if p not in plans and len(tried.get(p, [])) >= 3 and tried[p][-1] < S.iso(now - timedelta(minutes=25)):
                plans[p] = {"trade": False, "why": "no prices today (market holiday?)"}
        todo = [p for p in PAIRS if p not in plans
                and now >= day_start(today) + timedelta(minutes=70 if p == "XAU/USD" else 10)   # gold opens ~1 h later
                and not (tried.get(p) and tried[p][-1] > S.iso(now - timedelta(minutes=25)))]    # retry at most every 30 min
        for n, pair in enumerate(todo[:PER_RUN]):
            tried.setdefault(pair, []).append(S.iso(now))
            sleep(10)                                                 # free plan: 8 requests a minute
            try:
                bars = [b for b in fetch(pair, api_key) if b["time"] + timedelta(minutes=5) <= now]
            except Exception as e:
                print(f"[d-shape] {pair}: no prices ({e}) - will retry")
                continue
            by = {}
            for b in bars:
                by.setdefault(day_of(b["time"]), []).append(b)
            # 1) score earlier plans for this pair whose day is complete
            for dk, dp in st["days"].items():
                pl = dp.get(pair)
                if pl and pl.get("trade") and "score" not in pl and dk < key:
                    d = datetime.strptime(dk, "%Y-%m-%d").date()
                    if d in by:
                        pl["score"] = score(pair, pl, by[d])
                        st["done"].append({"day": dk, "pair": pair, **pl["score"]})
                        print(f"[d-shape] {pair} {dk}: {pl['score']['result']} {pl['score']['R']:+.2f}R")
                    elif dk < str(today - timedelta(days=4)):
                        pl["score"] = {"result": "none", "R": 0.0, "note": "no prices for that day"}
            # 2) plan today from the last complete day
            prev = [d for d in by if d < today]
            if today not in by:
                print(f"[d-shape] {pair}: today's first bar not in the data yet - will retry (try {len(tried[pair])} of 3)")
                continue
            if not prev or len(by[max(prev)]) < 100:
                plans[pair] = {"trade": False, "why": "previous day too short (holiday?)"}
            else:
                plans[pair] = make_plan(pair, by[max(prev)], by[today][0]["open"])
                plans[pair]["from_day"] = str(max(prev))
                if plans[pair]["trade"]:
                    t = [("VAH" if b["high"] >= plans[pair]["vah"] else "VAL") for b in by[today]
                         if b["high"] >= plans[pair]["vah"] or b["low"] <= plans[pair]["val"]]
                    if t:
                        plans[pair]["touched_before_alert"] = t[0]
            changed = True
            print(f"[d-shape] {pair}: {plans[pair].get('shape', '?')} {'TRADE' if plans[pair]['trade'] else plans[pair].get('why')}")
        late = now > day_start(today) + timedelta(minutes=100)
        for tag, group in (("fx", [p for p in PAIRS if p != "XAU/USD"]), ("gold", ["XAU/USD"])):
            k = f"{key}:{tag}"
            ready = [p for p in group if p in plans]
            if k not in st["alerted"] and ready and (len(ready) == len(group) or late):
                if send and (tag == "fx" or any(plans[p]["trade"] for p in ready)):      # no daily "no gold setup" message
                    send(alert_text(today, [(p, plans[p]) for p in ready], now))
                st["alerted"].append(k)
                changed = True
        for dk in sorted(st["days"])[:-40]:
            del st["days"][dk]
        del st["alerted"][:-80]
        R = [x["R"] for x in st["done"] if x["result"] != "none"]
        st["summary"] = {"trades": len(R), "wins": sum(1 for r in R if r > 0), "total_R": round(sum(R), 2),
                         "since": START, "updated": S.iso(now)}
        return changed
    except Exception as e:
        print(f"[d-shape] error (main bot not affected): {e}")
        return False


# ---------------------------------------------------------------------------------------------------------------------
# "TOUCHED" MESSAGE (added 30 Dec 2026, user request). Message only: scoring above is NOT affected.
# When price first reaches one of today's two levels, send which side happened and remind to cancel the other order.
#  - EUR/USD, GBP/USD, USD/JPY, XAU/USD: checked every run (10 min) from the main bot's own hourly candles (free).
#    If both levels show inside the same check, one 5-min download decides which came first.
#  - The other 6 markets: Yahoo Finance 5-min bars every run (free); if Yahoo fails, Twelve Data 5-min bars at most
#    every 30 min. Only on days they have a setup.
# Setups already touched before the morning message are skipped (the morning message already said so).
WATCH_EVERY_MIN = 30
WATCH_PER_RUN = 2
# Yahoo Finance (free, unofficial, no key) checks the 6 markets the main bot does not download, every run (10 min).
# If Yahoo fails, the Twelve Data 30-min check above is used instead. Message only - never used for scoring.
YAHOO = {"AUD/USD": "AUDUSD=X", "NZD/USD": "NZDUSD=X", "USD/CAD": "CAD=X", "USD/CHF": "CHF=X",
         "EUR/GBP": "EURGBP=X", "EUR/JPY": "EURJPY=X"}


def yahoo_5m(pair):
    r = requests.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{YAHOO[pair]}",
                     params={"interval": "5m", "range": "2d"}, headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
    r.raise_for_status()
    res = r.json()["chart"]["result"][0]; q = res["indicators"]["quote"][0]
    out = []
    for k, ts in enumerate(res.get("timestamp") or []):
        if None in (q["open"][k], q["high"][k], q["low"][k], q["close"][k]):
            continue
        out.append({"time": datetime.fromtimestamp(ts, timezone.utc), "open": q["open"][k], "high": q["high"][k],
                    "low": q["low"][k], "close": q["close"][k]})
    if not out:
        raise RuntimeError("no Yahoo prices")
    return out


def first_touch(bars, plan):
    """first 5-min bar touching VAH or VAL -> ("SELL"/"BUY", bar) ; ("BOTH", bar) if one bar touches both"""
    for b in bars:
        up, dn = b["high"] >= plan["vah"], b["low"] <= plan["val"]
        if up and dn:
            return "BOTH", b
        if up or dn:
            return ("SELL" if up else "BUY"), b
    return None, None


def touch_text(pair, side, plan, when):
    if side == "BOTH":
        return (f"🧪 <b>TEST · D-shape</b> {pair}: price hit both levels within the same 5 minutes "
                f"(around {when.astimezone(MYT):%-I:%M%p} MYT) - no signal today.")
    return (f"🧪 <b>TEST · D-shape signal</b> (around {when.astimezone(MYT):%-I:%M%p} MYT)\n"
            + signal_lines(pair, side, plan) + "\nTEST ONLY - not financial advice.")


def run_touch_watch(data, now, api_key, h1=None, fetch=None, send=None, sleep=time.sleep, yahoo=None):
    """yahoo: None = live Yahoo, False = off (tests), or a function(pair) returning 5-min bars"""
    try:
        fetch = fetch or fetch_5m
        st = data.get("dshape")
        today = day_of(now)
        if not st or today.weekday() >= 5:
            return False
        plans = st.get("days", {}).get(str(today), {})
        start = day_start(today)
        changed = False; used = 0
        for pair in PAIRS:
            pl = plans.get(pair)
            if not pl or not pl.get("trade") or pl.get("touch"):
                continue
            if pl.get("touched_before_alert"):
                pl["touch"] = {"side": "before alert", "sent": False}; changed = True
                continue
            side = when = None
            if h1 and pair in h1:                                     # free: main bot's hourly candles (incl. forming)
                hrs = [c for c in h1[pair] if c["time"] >= start]
                for c in hrs:
                    up, dn = c["high"] >= pl["vah"], c["low"] <= pl["val"]
                    if up or dn:
                        side, when = ("BOTH" if up and dn else "SELL" if up else "BUY"), c["time"]
                        break
                if side == "BOTH":                                    # rare: decide with one 5-min download
                    if used >= WATCH_PER_RUN:
                        continue
                    sleep(10); used += 1
                    try:
                        side, b = first_touch([b for b in fetch(pair, api_key, 400) if b["time"] >= start], pl)
                        when = b["time"] if b else when
                    except Exception as e:
                        print(f"[d-shape watch] {pair}: {e}"); continue
            else:
                ybars = None
                if pair in YAHOO and yahoo is not False:              # Yahoo every run (free); failure -> Twelve Data
                    try:
                        ybars = [b for b in (yahoo or yahoo_5m)(pair) if b["time"] >= start]
                    except Exception as e:
                        print(f"[d-shape watch] {pair}: Yahoo failed ({e}) - using Twelve Data backup")
                if ybars is not None:
                    side, b = first_touch(ybars, pl)
                    when = b["time"] if b else None
                    if side:
                        pl["touch_source"] = "Yahoo"
                    if not side:
                        continue
                    pl["touch"] = {"side": side, "time": S.iso(when), "seen": S.iso(now), "sent": bool(send)}
                    if send:
                        send(touch_text(pair, side, pl, when))
                    print(f"[d-shape watch] {pair}: {side} touched first (Yahoo)")
                    changed = True
                    continue
                # backup: Twelve Data 5-min, every 30 min
                last = pl.get("watch_checked", "")
                if last > S.iso(now - timedelta(minutes=WATCH_EVERY_MIN - 2)) or used >= WATCH_PER_RUN:
                    continue
                pl["watch_checked"] = S.iso(now); changed = True
                sleep(10); used += 1
                try:
                    bars = [b for b in fetch(pair, api_key, 400) if b["time"] >= start
                            and b["time"] + timedelta(minutes=5) <= now]
                except Exception as e:
                    print(f"[d-shape watch] {pair}: {e}"); continue
                side, b = first_touch(bars, pl)
                when = b["time"] if b else None
            if side:
                pl["touch"] = {"side": side, "time": S.iso(when), "seen": S.iso(now), "sent": bool(send)}
                if send:
                    send(touch_text(pair, side, pl, when))
                print(f"[d-shape watch] {pair}: {side} touched first")
                changed = True
        return changed
    except Exception as e:
        print(f"[d-shape watch] error (main bot not affected): {e}")
        return False
