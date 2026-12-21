"""
FOREX SIGNALS 2 - ADD-ON (dip-buys in signal 2's direction), Telegram alerts to the signal 2 group. From 17 Dec 2026.

Same rules as research batch 8 "E1" (stop-loss version) with news-driven dips skipped (user's choice):
  In a week when signal 2 has a trade on a pair (BUY or SELL), check that pair's 4-hour candles as each one closes:
    signal 2 BUY : candle closes ABOVE its 200-candle average and RSI(2) < 10  -> "BUY now"
    signal 2 SELL: candle closes BELOW its 200-candle average and RSI(2) > 90  -> "SELL now"
  Skip the dip if a high-impact news event for either currency happened during that 4H candle or the one before.
  Stop loss = 2 x ATR(14) of the 4H candles. No fixed take profit. Exit ("close now") at the first 4H close back above
  (BUY) / below (SELL) the 5-candle average, or after 20 candles (~3.3 days); or the stop is hit.
  One add-on trade per pair at a time. It does NOT follow signal 2's Friday 11pm close.

Downloads: pairs already fetched by the main bot are reused. Other pairs cost 1 request per 4-hour candle, only in
weeks when signal 2 trades them (about 6 a day per pair), done 10-45 min after the candle closes (away from the
minute-0 burst, to respect the 8-requests-a-minute limit). Never raises: errors are printed and the main bot goes on.
"""
from datetime import datetime, timedelta, timezone
import json
import os

import signals as S

PLAN_FILE = os.path.join(S.ROOT, "docs", "data", "cot_demo.json")
HEAD = "📊 <b>Forex signals 2 · add-on</b>"
FOOT = "\n\nAdd-on = extra short trade in signal 2's direction. Live test, not proven. Not financial advice."
STOP_ATR = 2.0
MYT = timezone(timedelta(hours=8))


# ---- indicators (identical to the research code: improvement_test._rsi, orderblock._atr, batch5 sma)
def rsi(closes, n=2):
    out = [None] * len(closes)
    if len(closes) <= n:
        return out
    g = sum(max(closes[i] - closes[i - 1], 0) for i in range(1, n + 1)) / n
    l = sum(max(closes[i - 1] - closes[i], 0) for i in range(1, n + 1)) / n
    for i in range(n, len(closes)):
        if i > n:
            d = closes[i] - closes[i - 1]
            g = (g * (n - 1) + max(d, 0)) / n
            l = (l * (n - 1) + max(-d, 0)) / n
        out[i] = 100.0 if l == 0 else 100 - 100 / (1 + g / l)
    return out


def atr(c, n=14):
    tr = [c[0]["high"] - c[0]["low"]] + [max(c[i]["high"], c[i - 1]["close"]) - min(c[i]["low"], c[i - 1]["close"])
                                         for i in range(1, len(c))]
    out, a = [], None
    for i, x in enumerate(tr):
        if i < n - 1:
            out.append(None)
            continue
        a = sum(tr[i - n + 1:i + 1]) / n if a is None else (a * (n - 1) + x) / n
        out.append(a)
    return out


def sma(x, n, i):
    return sum(x[i - n + 1:i + 1]) / n


def week_monday(t):
    return (t - timedelta(days=t.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)


def week_dirs(plan, wk):
    """{pair: +1/-1} for signal 2's trades in the week starting 'wk' (YYYY-MM-DD)."""
    out = {}
    rows = list(plan.get("upcoming", [])) + list(plan.get("versions", {}).get("friday", {}).get("trades", []))
    for t in rows:
        if t.get("week_of") == wk:
            out[t["pair"]] = 1 if t["dir"] == "BUY" else -1
    return out


def news_near(t, pair, data):
    cur = set(pair.split("/"))
    lo, hi = t - timedelta(hours=4), t + timedelta(hours=4)
    for e in (data.get("news_log") or []) + (data.get("news") or []):
        try:
            et = datetime.fromisoformat(str(e.get("time")).replace("Z", "+00:00"))
        except Exception:
            continue
        imp = str(e.get("impact", "High")).lower()
        if e.get("currency") in cur and imp.startswith("high") and lo <= et < hi:
            return e.get("title") or "high-impact news"
    return None


def pip_value_001(pair, price):
    pip = S.pip_size(pair)
    return 1000 * pip if pair.endswith("/USD") else 1000 * pip / price


def fmt(pair, x):
    return f"{x:.{S.decimals(pair)}f}"


def check_pair(pair, want, c, now, data, st, send):
    """c = closed 4H candles. Handles an open add-on trade, then a possible new one. Returns True if state changed."""
    changed = False
    cl = [x["close"] for x in c]
    a = atr(c)
    r2 = rsi(cl, 2)
    i = len(c) - 1                                   # the candle that just closed
    open_t = st["open"].get(pair)
    if open_t:
        d = open_t["d"]
        k0 = next((k for k, x in enumerate(c) if x["time"] >= datetime.fromisoformat(open_t["entry_candle"])), None)
        if k0 is None:
            return changed
        n = i - k0 + 1                               # candles since entry (entry candle = 1)
        sl = open_t["sl"]
        how = None
        for k in range(k0, i + 1):                   # stop touched in any candle since entry?
            if (d == 1 and c[k]["low"] <= sl) or (d == -1 and c[k]["high"] >= sl):
                how = "SL"
                break
        if not how:
            back = (d == 1 and cl[i] > sma(cl, 5, i)) or (d == -1 and cl[i] < sma(cl, 5, i))
            how = "bounce" if back else ("time" if n >= 20 else None)
        if how:
            txt = {"SL": f"❌ <b>{open_t['dir']} {pair}: stop loss hit</b> (around {fmt(pair, sl)}). MT5 closes it automatically.",
                   "bounce": f"↩️ <b>{open_t['dir']} {pair}: CLOSE now</b> - price has bounced back (exit rule). Now {fmt(pair, cl[i])}.",
                   "time": f"⏱ <b>{open_t['dir']} {pair}: CLOSE now</b> - 20 candles (about 3 days) have passed. Now {fmt(pair, cl[i])}."}[how]
            send(f"{HEAD}\n{txt}" + FOOT)
            st["done"].append(dict(open_t, closed=S.iso(now), how=how))
            del st["open"][pair]
            # same pause as the research: after a stop the next signal can come from the next candle,
            # after a bounce/time exit (closed at the next open) from the candle after that
            st["cooldown"][pair] = S.iso(c[i]["time"] + timedelta(hours=4 if how == "SL" else 8))
            return True
        return changed
    cd = st["cooldown"].get(pair)
    if cd and c[i]["time"] < datetime.fromisoformat(cd):
        return changed
    if not want or a[i] is None or r2[i] is None or i < 200:
        return changed
    s200 = sma(cl, 200, i)
    st["checks"][pair] = {"candle": S.iso(c[i]["time"]), "close": cl[i], "rsi2": round(r2[i], 2),
                          "sma200": round(s200, 5), "want": "BUY" if want == 1 else "SELL", "checked": S.iso(now)}
    d = 1 if (cl[i] > s200 and r2[i] < 10) else -1 if (cl[i] < s200 and r2[i] > 90) else 0
    if d != want:
        return changed
    t_sig = c[i]["time"]
    nz = news_near(t_sig, pair, data)
    if nz:
        st["skipped"].append({"pair": pair, "dir": "BUY" if d == 1 else "SELL", "candle": S.iso(t_sig), "news": nz})
        print(f"[signal 2 add-on] {pair} dip skipped (news: {nz})")
        return True
    e = cl[i]                                        # entry ~ next candle open ~ this close
    risk = STOP_ATR * a[i]
    sl = e - d * risk
    pv = pip_value_001(pair, e)
    sl_pips = risk / S.pip_size(pair)
    side = "BUY" if d == 1 else "SELL"
    send(f"{HEAD}\n🟢 <b>{side} {pair} now</b> (market order)\n"
         f"Why: a sharp 4-hour dip against this week's signal 2 {side} (RSI(2) {r2[i]:.0f}).\n"
         f"SL: {sl_pips:.0f} pips (≈ {fmt(pair, sl)} if you enter near {fmt(pair, e)}; ≈ ${sl_pips * pv:.2f} risk at 0.01 lot)\n"
         f"TP: none - I'll message you when to close (when price bounces back, or after about 3 days).\n"
         f"Note: this one does NOT close at Friday 11pm." + FOOT)
    st["open"][pair] = {"pair": pair, "dir": side, "d": d, "ref_entry": e, "sl": sl, "sl_pips": round(sl_pips, 1),
                        "signal_candle": S.iso(t_sig), "entry_candle": S.iso(t_sig + timedelta(hours=4)),
                        "alerted": S.iso(now)}
    return True


def run(now, data, send, fetch, api_key, h1_by_pair):
    """Called by signals.run() every 10 minutes. Returns True if data changed."""
    st = data.setdefault("cot_addon", {})
    for k in ("open", "done", "skipped", "last_bar", "cooldown", "checks"):
        st.setdefault(k, {} if k in ("open", "last_bar", "cooldown", "checks") else [])
    if S.market_closed(now - timedelta(hours=1), "EUR/USD"):
        return False
    bar = now.replace(minute=0, second=0, microsecond=0)
    bar -= timedelta(hours=bar.hour % 4)             # time the last 4H candle CLOSED
    if not (timedelta(minutes=10) <= now - bar < timedelta(minutes=45)):
        return False
    try:
        plan = json.load(open(PLAN_FILE))
    except Exception:
        plan = {}
    changed = False
    sig_week = week_monday(bar - timedelta(hours=4))  # week of the candle that just closed (its start time)
    dirs = week_dirs(plan, str(sig_week.date()))
    pairs = sorted(set(dirs) | set(st["open"]))
    for pair in pairs:
        if st["last_bar"].get(pair) == S.iso(bar):
            continue
        h1 = [x for x in (h1_by_pair or {}).get(pair, []) if not x.get("forming")]
        if len(h1) < 900:
            try:
                h1 = fetch(pair, api_key, 1000)
            except TypeError:
                h1 = fetch(pair, api_key)
            except Exception as e:
                print(f"[signal 2 add-on] could not download {pair}: {e}")
                continue
        closed_h = [x for x in h1 if x["time"] + timedelta(hours=1) <= now]
        if not closed_h:
            continue
        if closed_h[-1]["time"] < bar - timedelta(hours=1) and now - bar < timedelta(minutes=35):
            print(f"[signal 2 add-on] {pair}: last hour of the 4H candle not in the data yet - will retry")
            continue      # fix 21 Dec 2026: wait for the full 4H candle; after 35 min accept it (hour genuinely missing)
        c = S.build_candles(closed_h, 4, now)
        if not c or c[-1]["time"] != bar - timedelta(hours=4):
            continue                                 # the candle that just closed is not in the data yet: retry
        changed |= check_pair(pair, dirs.get(pair), c, now, data, st, send)
        st["last_bar"][pair] = S.iso(bar)
        changed = True
    del st["done"][:-200]
    del st["skipped"][:-200]
    return changed
