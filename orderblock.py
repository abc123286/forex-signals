#!/usr/bin/env python3
"""
DEMO-ONLY tracker for the SMC "order block" method on 4-hour charts.

Rules are exactly those that passed the research test (research/indicators_test.py Method 4,
re-checked with hourly prices in research/order_block_hourly.py):
  * Displacement: a 4H candle whose body is bigger than 1.5 x ATR(14) and closes beyond the highest
    high (BUY) / lowest low (SELL) of the previous 10 candles.
  * Order block: the last opposite-colour candle among those 10 (BUY: last red candle).
  * Pending LIMIT order at the order block's edge (BUY at its high, SELL at its low), valid for the
    next 20 four-hour candles. If price opens beyond it, the fill is at that open (a better price).
  * SL = far edge of the order block -/+ 0.25 ATR. TP = 2 x the risk. Close after 30 candles at most.
  * Fills and exits are checked on 1-hour candles. In the hour the order fills, a stop touch counts as
    a loss and a take-profit touch is not counted (cautious).
  * One trade at a time per pair. Pairs: EUR/USD, GBP/USD, USD/JPY (gold left out).
Costs use the user's broker spreads (no commission).

The whole record is rebuilt from price history on every run (no hidden state), and messages are
produced only for events that are new compared with the saved file.
"""
import json
import os
from datetime import datetime, timedelta, timezone

import signals as S

PAIRS = ["EUR/USD", "GBP/USD", "USD/JPY"]
SPREADS = {"EUR/USD": 0.7, "GBP/USD": 0.8, "USD/JPY": 0.8}
START = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)     # demo record starts here (4 Dec 2026, 8pm MYT)
DATA_FILE = os.path.join(S.ROOT, "docs", "data", "orderblock.json")
WAIT_CANDLES, MAX_HOLD = 20, 30
MYT = timezone(timedelta(hours=8))


# ------------------------------------------------------------------------------ helpers
def _atr(c, n=14):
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


def _fmt(pair, x):
    return f"{x:.3f}" if "JPY" in pair else f"{x:.5f}"


def _myt(t):
    return t.astimezone(MYT).strftime("%a %d %b, %I:%M %p MYT")


def candles_ahead(pair, t, n):
    """Close time of the n-th 4H market candle after time t (skips weekend hours)."""
    k = 0
    while n > 0:
        t += timedelta(hours=4)
        if not all(S.market_closed(t - timedelta(hours=4) + timedelta(hours=h), pair) for h in range(4)):
            n -= 1
        k += 1
        if k > 1000:
            break
    return t


def find_setups(c, atr):
    """All order-block setups in 4H candles c (list of dicts). Same logic as the research test."""
    out = []
    for i in range(10, len(c)):
        a = atr[i]
        if a is None:
            continue
        x = c[i]
        if abs(x["close"] - x["open"]) <= 1.5 * a:
            continue
        hi10 = max(y["high"] for y in c[i - 10:i])
        lo10 = min(y["low"] for y in c[i - 10:i])
        if x["close"] > x["open"] and x["close"] > hi10:
            d = "BUY"
            ob = next((j for j in range(i - 1, i - 11, -1) if c[j]["close"] < c[j]["open"]), None)
        elif x["close"] < x["open"] and x["close"] < lo10:
            d = "SELL"
            ob = next((j for j in range(i - 1, i - 11, -1) if c[j]["close"] > c[j]["open"]), None)
        else:
            continue
        if ob is None:
            continue
        obh, obl = c[ob]["high"], c[ob]["low"]
        if d == "BUY":
            entry, sl = obh, obl - 0.25 * a
        else:
            entry, sl = obl, obh + 0.25 * a
        risk = abs(entry - sl)
        if risk <= 0:
            continue
        out.append({"i": i, "dir": d, "entry": entry, "sl": sl, "risk": risk})
    return out


# ------------------------------------------------------------------------------ news safety rules
# Tested on 5 years (Feb 2020 - Mar 2025, research/news_filter_test.py --long):
#   "skip": an order that would FILL in an hour starting from 1h before to 2h after red news for its pair is cancelled.
#   "close": an open trade is closed at the start of the first hour that begins within 2h before red news.
H1 = timedelta(hours=1)


def red_news(pair, news_history):
    """Sorted (time, title) of high-impact news for either currency of the pair."""
    cur = set(pair.split("/"))
    out = []
    for e in news_history or []:
        if e.get("currency") in cur:
            try:
                out.append((S.from_iso(e["time"]), f"{e['currency']} {e['title']}"))
            except Exception:
                pass
    return sorted(set(out))


def _news_near(news, a, b):
    """First (time, title) with a <= time <= b, else None."""
    for t, title in news:
        if a <= t <= b:
            return t, title
        if t > b:
            break
    return None


def _ceil_hour(t):
    f = t.replace(minute=0, second=0, microsecond=0)
    return f if f == t else f + H1


def news_windows(news, kind):
    """Merged windows around red news (bar start times, UTC), used for the alerts:
    kind "pause": pending orders must not fill - bars starting from 1h before to 2h after the news;
    kind "close": open trades are closed at the start of the first hour beginning within 2h before the news.
    Returns [(start, end, [titles], first_news_time)]."""
    out = []
    for t, title in news:
        if kind == "pause":
            a, b = _ceil_hour(t - H1), (t + 2 * H1).replace(minute=0, second=0, microsecond=0) + H1
        else:
            a, b = _ceil_hour(t - 2 * H1), _ceil_hour(t - 2 * H1) + H1
        if out and a <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], b), out[-1][2] + [title], out[-1][3])
        else:
            out.append((a, b, [title], t))
    return out


def build_record(pair, h1, now, finder=None, start=None, spreads=None, news=None, skip_near_news=False,
                 close_before_news=False):
    """Rebuild every setup and trade for one pair from hourly candles. Setups use closed candles only;
    an hour still forming (marked "forming") is only used to spot fills / TP / SL / news closes early."""
    forming = [h for h in h1 if h.get("forming")]
    h1 = [h for h in h1 if not h.get("forming")]
    c = S.build_candles(h1, 4, now)
    if len(c) < 30:
        return []
    atr = _atr(c)
    pip, spread = S.pip_size(pair), (spreads or SPREADS)[pair]
    hours = {}
    for h in h1 + forming[-1:]:
        b = h["time"].replace(hour=h["time"].hour - h["time"].hour % 4, minute=0, second=0, microsecond=0)
        hours.setdefault(b, []).append(h)
    idx_of = {x["time"]: n for n, x in enumerate(c)}
    # the 4H candle that is still forming: its finished hours are checked for fills / TP / SL / news closes
    # straight away (setups, expiry and the 30-candle limit still use closed 4H candles only)
    cs = list(c)
    lh = (h1 + forming[-1:])[-1] if h1 else None
    if lh:
        last_b = lh["time"].replace(hour=lh["time"].hour - lh["time"].hour % 4, minute=0, second=0, microsecond=0)
        if last_b > c[-1]["time"] and hours.get(last_b):
            cs.append({"time": last_b, "close": hours[last_b][-1]["close"], "partial": True})
    rec, filled = [], []
    for s in (finder or find_setups)(c, atr):
        i = s["i"]
        made = c[i]["time"] + timedelta(hours=4)          # setup candle has closed
        if made < (start or START):
            continue
        sgn = 1 if s["dir"] == "BUY" else -1
        entry, sl = s["entry"], s["sl"]
        tp = entry + sgn * 2 * s["risk"]
        r = {"id": f"{pair.replace('/', '')}-{c[i]['time'].strftime('%Y%m%d%H')}", "pair": pair, "dir": s["dir"],
             "created": S.iso(made), "entry": round(entry, 6), "sl": round(sl, 6), "tp": round(tp, 6),
             "sl_pips": round(s["risk"] / pip, 1), "tp_pips": round(2 * s["risk"] / pip, 1),
             "valid_until": S.iso(c[i + WAIT_CANDLES]["time"] + timedelta(hours=4) if i + WAIT_CANDLES < len(c)
                                  else candles_ahead(pair, c[-1]["time"] + timedelta(hours=4), i + WAIT_CANDLES - (len(c) - 1))),
             "status": "pending"}
        rec.append(r)
        # --- wait for the fill (next 20 four-hour candles)
        fill_k = fill_h = None
        for k in range(i + 1, min(i + 1 + WAIT_CANDLES, len(cs))):
            for n, h in enumerate(hours.get(cs[k]["time"], [])):
                if (sgn == 1 and h["low"] <= entry) or (sgn == -1 and h["high"] >= entry):
                    fill_k, fill_h = k, n
                    if (sgn == 1 and h["open"] < entry) or (sgn == -1 and h["open"] > entry):
                        entry = h["open"]             # price opened past the order: filled at the open
                    break
            if fill_k is not None:
                break
        if fill_k is None:
            if i + WAIT_CANDLES <= len(c) - 1:
                r.update(status="expired", closed_at=S.iso(c[i + WAIT_CANDLES]["time"] + timedelta(hours=4)))
            continue
        if sgn * (entry - sl) <= 0:                       # price jumped past the stop before the fill
            r.update(status="skipped", note="price jumped past the stop loss before the order could fill")
            continue
        if skip_near_news and news:
            ft = hours[cs[fill_k]["time"]][fill_h]["time"]
            hit = _news_near(news, ft - 2 * H1, ft + H1)      # as tested: fill hour from 1h before to 2h after news
            if hit:
                r.update(status="skipped", news_skip=True,
                         note=f"it would have filled close to red news ({hit[1]}, {_myt(hit[0])}), "
                              "so it is cancelled for safety (news rule)")
                continue
        filled.append((fill_k, fill_h, i, r, sgn, entry, sl))
    # --- trades are taken in the order they FILL; one trade at a time per pair
    busy_until = None
    for fill_k, fill_h, i, r, sgn, entry, sl in sorted(filled, key=lambda x: (x[0], x[1], x[2])):
        if busy_until is not None and fill_k <= busy_until:
            r.update(status="skipped", note="another trade on this pair was still open (rule: one trade per pair)")
            continue
        hrs = hours[cs[fill_k]["time"]]
        r.update(status="open", filled_at=S.iso(hrs[fill_h]["time"]), fill_price=round(entry, 6))
        sl_d = abs(entry - sl)
        tp = entry + sgn * 2 * sl_d                       # TP = 2 x the actual risk (as tested)
        r.update(tp=round(tp, 6), sl_pips=round(sl_d / pip, 1), tp_pips=round(2 * sl_d / pip, 1))
        res = px = end_k = None
        note = None

        def news_close(h):
            if not (close_before_news and news):
                return None
            return _news_near(news, h["time"], h["time"] + 2 * H1 - timedelta(seconds=1))
        for n in range(fill_h, len(hrs)):                 # rest of the fill candle, hour by hour
            h = hrs[n]
            hit = news_close(h) if n > fill_h else None
            if hit:
                res, px, end_t, end_k, note = "news", h["open"], h["time"], fill_k, hit
                break
            if (sgn == 1 and h["low"] <= sl) or (sgn == -1 and h["high"] >= sl):
                res, px, end_t, end_k = "loss", sl, h["time"], fill_k
                break
            if n > fill_h and ((sgn == 1 and h["high"] >= tp) or (sgn == -1 and h["low"] <= tp)):
                res, px, end_t, end_k = "win", tp, h["time"], fill_k
                break
        if res is None:
            for k in range(fill_k + 1, min(fill_k + 1 + MAX_HOLD, len(cs))):
                for h in hours.get(cs[k]["time"], []):
                    hit = news_close(h)
                    if hit:
                        res, px, end_t, end_k, note = "news", h["open"], h["time"], k, hit
                        break
                    if (sgn == 1 and h["low"] <= sl) or (sgn == -1 and h["high"] >= sl):
                        res, px, end_t, end_k = "loss", sl, h["time"], k
                        break
                    if (sgn == 1 and h["high"] >= tp) or (sgn == -1 and h["low"] <= tp):
                        res, px, end_t, end_k = "win", tp, h["time"], k
                        break
                if res:
                    break
            if res is None and fill_k + MAX_HOLD <= len(c) - 1:
                k = fill_k + MAX_HOLD
                res, px, end_t, end_k = "time", c[k]["close"], c[k]["time"] + timedelta(hours=4), k
        if res is None:
            busy_until = len(c) + 10 ** 6                 # still open: block later fills
            continue
        net = sgn * (px - entry) / pip - spread
        r.update(status=res, closed_at=S.iso(end_t), exit_price=round(px, 6),
                 net_pips=round(net, 1), r=round(net / (sl_d / pip), 2))
        if note:
            r["note"] = f"closed before red news ({note[1]}, {_myt(note[0])}) - news rule"
        busy_until = end_k
    return rec


# ------------------------------------------------------------------------------ messages
def _lines(r, pair):
    f = lambda x: _fmt(pair, x)
    return (f"Entry (limit): {f(r.get('fill_price', r['entry']))}\n"
            f"Stop Loss: {f(r['sl'])} (-{r['sl_pips']} pips)\n"
            f"Take Profit: {f(r['tp'])} (+{r['tp_pips']} pips)")


def message_for(r, event, head=None):
    p = r["pair"]
    head = head or "🧪 <b>[DEMO] Order block</b>"
    if event == "new":
        kind = "BUY LIMIT" if r["dir"] == "BUY" else "SELL LIMIT"
        return (f"{head} - new setup\n<b>{kind} {p}</b>\n{_lines(r, p)}\n"
                f"Order valid until: {_myt(S.from_iso(r['valid_until']))} - cancel it if not filled by then.\n"
                f"Setup from candle closed {_myt(S.from_iso(r['created']))}.")
    if event == "filled":
        return f"{head} - order FILLED\n<b>{r['dir']} {p}</b> at {_fmt(p, r['fill_price'])} ({_myt(S.from_iso(r['filled_at']))})\nSL {_fmt(p, r['sl'])} / TP {_fmt(p, r['tp'])}"
    if event == "expired":
        return f"{head} - order EXPIRED (never filled)\n{r['dir']} {p} limit {_fmt(p, r['entry'])}: please cancel it."
    if event == "skipped":
        why = r.get("note") or f"another {p} trade was still open (rule: one trade per pair)"
        return f"{head} - setup skipped\n{r['dir']} {p}: {why}. Please cancel this pending order."
    icon = {"win": "✅ TP hit", "loss": "❌ SL hit", "time": "⏱ time limit reached (30 candles)",
            "news": "🛑 closed before red news"}[r["status"]]
    msg = (f"{head} - {icon}\n<b>{r['dir']} {p}</b> {_fmt(p, r['fill_price'])} -> {_fmt(p, r['exit_price'])}\n"
           f"Result: {r['net_pips']:+} pips ({r['r']:+}R) - {_myt(S.from_iso(r['closed_at']))}")
    if r["status"] == "time":
        msg += "\n👉 If you are following this trade, please CLOSE it now (TP/SL were not reached)."
    if r["status"] == "news":
        msg += f"\n{r.get('note', '')}"
    return msg


def stats(rec):
    done = [r for r in rec if r["status"] in ("win", "loss", "time", "news")]
    w = sum(1 for r in done if r.get("r", 0) > 0)
    tot = sum(r.get("r", 0) for r in done)
    return {"closed": len(done), "wins": w, "win_rate": round(100 * w / len(done), 1) if done else None,
            "total_r": round(tot, 2), "avg_r": round(tot / len(done), 3) if done else None,
            "pending": sum(1 for r in rec if r["status"] == "pending"),
            "open": sum(1 for r in rec if r["status"] == "open")}


NEWS_WINDOW = timedelta(minutes=60)


def tag_news(rec, news):
    """Note (only a note - rules unchanged) whether a trade filled or closed within 1 hour of
    high-impact news for one of its currencies. Used later to see if news trades do worse."""
    for r in rec:
        if "filled_at" not in r:
            continue
        cur = set(r["pair"].split("/"))
        hits = []
        for key in ("filled_at", "closed_at"):
            if not r.get(key):
                continue
            t = S.from_iso(r[key])
            for e in news:
                if e["currency"] in cur and abs(S.from_iso(e["time"]) - t) <= NEWS_WINDOW:
                    hits.append(f"{key.split('_')[0]}: {e['currency']} {e['title']}")
        r["near_news"] = bool(hits)
        if hits:
            r["news_events"] = sorted(set(hits))


def news_stats(rec):
    """Same numbers split into trades near high-impact news vs away from it."""
    out = {}
    for name, flag in (("near_news", True), ("away_from_news", False)):
        sub = [r for r in rec if r["status"] in ("win", "loss", "time", "news") and r.get("near_news") == flag]
        w = sum(1 for r in sub if r.get("r", 0) > 0)
        out[name] = {"closed": len(sub), "win_rate": round(100 * w / len(sub), 1) if sub else None,
                     "total_r": round(sum(r.get("r", 0) for r in sub), 2)}
    return out


NEWS_RULES = {"skip": True}          # since 7 Dec 2026 (user's choice: safer); FVG also uses "close"
LEAD = timedelta(minutes=45)       # warn this long before a window starts (the bot runs every 10 minutes)


def news_heads_up(rec, news_history, now, sent, head, news_rules):
    """Telegram reminders so the user can follow the news rules in MT5:
    pending orders - delete before red news, put back afterwards; open trades (close rule) - close before red news."""
    head = head or "🧪 <b>[DEMO] Order block</b>"
    msgs = []
    for r in rec:
        news = red_news(r["pair"], news_history)
        if r["status"] == "pending" and news_rules.get("skip"):
            vu = S.from_iso(r["valid_until"])
            for a, b, titles, t0 in news_windows(news, "pause"):
                if b <= S.from_iso(r["created"]) or a >= vu:
                    continue
                kp, kr = f"{r['id']}|{S.iso(a)}|pause", f"{r['id']}|{S.iso(a)}|resume"
                if a - LEAD <= now < b and kp not in sent:
                    when = "now" if now >= a else f"before {_myt(a)}"
                    msgs.append(f"{head} - ⏸ red news coming\n<b>{r['dir']} LIMIT {r['pair']}</b> at {_fmt(r['pair'], r['entry'])}\n"
                                f"Red news: {', '.join(sorted(set(titles)))} ({_myt(t0)}).\n"
                                f"👉 Please DELETE this pending order {when}. It must not fill until {_myt(b)}.\n"
                                f"I will tell you when you can put it back (it stays valid until {_myt(vu)}).")
                    sent.append(kp)
                elif now >= b and kp in sent and kr not in sent and now < vu:
                    msgs.append(f"{head} - ▶️ red news has passed\nYou can put back the <b>{r['dir']} LIMIT {r['pair']}</b>:\n"
                                f"{_lines(r, r['pair'])}\nStill valid until {_myt(vu)}.")
                    sent.append(kr)
        if r["status"] == "open" and news_rules.get("close"):
            for a, b, titles, t0 in news_windows(news, "close"):
                kc = f"{r['id']}|{S.iso(a)}|close"
                if a - LEAD <= now < a + timedelta(minutes=50) and a > S.from_iso(r["filled_at"]) and kc not in sent:
                    when = "now" if now >= a else f"at about {_myt(a)}"
                    msgs.append(f"{head} - 🛑 red news coming\n<b>{r['dir']} {r['pair']}</b> (open, entry {_fmt(r['pair'], r['fill_price'])})\n"
                                f"Red news: {', '.join(sorted(set(titles)))} ({_myt(t0)}).\n"
                                f"👉 Please CLOSE this trade {when} (news rule: no open trades into red news).")
                    sent.append(kc)
    return msgs


def update(h1_by_pair, now, send=None, data_file=None, news_log=None, finder=None, start=None,
           head=None, rules=None, backtest=None, pairs=None, spreads=None, news_rules=None):
    """Rebuild the record, save it, and send messages for new events. Returns list of messages.
    news_rules: {"skip": bool, "close": bool} - the news safety rules (see red_news / news_windows)."""
    data_file = data_file or DATA_FILE
    news_rules = news_rules or {}
    try:
        old = json.load(open(data_file))
    except Exception:
        old = {}
    old_by_id = {r["id"]: r for r in old.get("trades", [])}
    # keep our own history of high-impact news (the main bot only keeps 3 weeks; it also lists this week's coming ones)
    news = {(e["time"], e["currency"], e["title"]): e for e in old.get("news_history", [])}
    for e in news_log or []:
        if e.get("currency") in {x for p in (pairs or PAIRS) for x in p.split("/")} and e.get("time", "") >= S.iso((start or START) - timedelta(days=1)):
            news[(e["time"], e["currency"], e["title"])] = {k: e[k] for k in ("time", "currency", "title")}
    news_history = sorted(news.values(), key=lambda e: e["time"])
    rec = []
    for pair in (pairs or PAIRS):
        if pair in h1_by_pair:
            rec += build_record(pair, h1_by_pair[pair], now, finder=finder, start=start, spreads=spreads,
                                news=red_news(pair, news_history), skip_near_news=news_rules.get("skip", False),
                                close_before_news=news_rules.get("close", False))
        else:                                             # prices missing this run: keep last known
            rec += [r for r in old.get("trades", []) if r["pair"] == pair]
    rec.sort(key=lambda r: r["created"])
    tag_news(rec, news_history)
    msgs = []
    for r in rec:
        prev = old_by_id.get(r["id"])
        st = r["status"]
        if prev is None:
            if st == "pending":
                msgs.append(message_for(r, "new", head))
            elif st in ("open", "win", "loss", "time", "news"):  # found late (bot was paused): say so once
                msgs.append(message_for(r, "new", head) + "\n(found late - the order has already filled)")
                msgs.append(message_for(r, "filled", head))
                if st != "open":
                    msgs.append(message_for(r, st, head))
            elif st == "expired":
                pass
            continue
        if prev["status"] == st:
            continue
        if prev["status"] == "pending" and st in ("open", "win", "loss", "time", "news"):
            msgs.append(message_for(r, "filled", head))
        if st in ("win", "loss", "time", "news"):
            msgs.append(message_for(r, st, head))
        elif st in ("expired", "skipped"):
            msgs.append(message_for(r, st, head))
    sent = list(old.get("news_alerts_sent", []))
    if news_rules:
        msgs += news_heads_up(rec, news_history, now, sent, head, news_rules)
    out = {"updated": S.iso(now), "started": S.iso(start or START), "pairs": pairs or PAIRS, "spreads": spreads or SPREADS,
           "news_rules": news_rules or None, "news_alerts_sent": sent[-400:],
           "rules": rules or "SMC order block, 4H, limit at the order block edge, SL beyond it + 0.25 ATR, TP 2R, "
                    "valid 20 candles, max 30 candles, one trade per pair. News rule (since 7 Dec 2026): no fills from "
                    "1h before to 2h after red news for the pair. DEMO ONLY.",
           "backtest": backtest or {"period": "May 2023 - Dec 2026", "trades": 225, "pairs": "EUR/USD, GBP/USD, USD/JPY",
                        "avg_r": "about +0.1R to +0.2R per trade", "win_rate": "about 38-42%"},
           "stats": stats(rec), "news_check": news_stats(rec), "trades": rec, "news_history": news_history}
    changed = json.dumps({k: v for k, v in out.items() if k != "updated"}, sort_keys=True, default=str) != \
        json.dumps({k: v for k, v in old.items() if k != "updated"}, sort_keys=True, default=str)
    try:
        stale = now - S.from_iso(old["updated"]) > timedelta(minutes=50)   # refresh "updated" about hourly
    except Exception:
        stale = True
    if changed or stale or not os.path.exists(data_file):
        with open(data_file, "w") as f:
            json.dump(out, f, indent=1, default=str)
    if send:
        for m in msgs:
            send(m)
    return msgs
