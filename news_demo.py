"""
NEWS DEMO (paper only, from 26 Dec 2026): Claude reads the news each weekday morning (New York time) and may
suggest 0-2 short-term stock trades with SL/TP. Nothing is sent to Telegram and no money is involved - this module
only records and scores the suggestions so the idea can be judged on a real, forward record (no hindsight).

  1. A Claude scheduled task (weekdays 12:42 UTC, before the US open) reads docs/data/news_demo.json (prices/levels
     below), researches news, and appends requests to docs/data/news_demo_requests.json:
     {id, time, symbol, side, sl_pct, tp_pct, why}.
  2. Once a day after the US close (21:20-21:55 UTC, weekdays) this module downloads hourly candles for the 10 stocks
     (10 requests a day), opens each new request at the first regular-session candle after it was made (its open),
     follows it hour by hour (SL first if both in one candle), closes after 5 trading days, and writes the record
     and fresh levels to docs/data/news_demo.json.
Cost: 0.05% of price per round trip (typical stock CFD spread). Never raises.
"""
import json
import os
import time
from datetime import datetime, timedelta, timezone

import requests

import signals as S

STOCKS = ["AAPL", "MSFT", "NVDA", "AMZN", "TSLA", "META", "GOOGL", "NFLX", "AMD", "JPM"]
DEMO_FILE = os.path.join(S.ROOT, "docs", "data", "news_demo.json")
REQ_FILE = os.path.join(S.ROOT, "docs", "data", "news_demo_requests.json")
COST_PCT = 0.05
HOLD_DAYS = 5


def load(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        return default


def fetch_stock(sym, api_key, size=400):
    r = requests.get(S.API_URL, params={"symbol": sym, "interval": "1h", "outputsize": size, "timezone": "UTC",
                                        "apikey": api_key}, timeout=60)
    r.raise_for_status()
    js = r.json()
    if js.get("status") != "ok" or "values" not in js:
        raise RuntimeError(js.get("message", "unknown error"))
    c = [{"time": S.parse_time(v["datetime"]), "open": float(v["open"]), "high": float(v["high"]),
          "low": float(v["low"]), "close": float(v["close"])} for v in js["values"]]
    c.sort(key=lambda x: x["time"])
    return c


def daily(c):
    out = {}
    for x in c:
        d = x["time"].date()
        if d not in out:
            out[d] = dict(x, day=d)
        else:
            o = out[d]; o["high"] = max(o["high"], x["high"]); o["low"] = min(o["low"], x["low"]); o["close"] = x["close"]
    return [out[d] for d in sorted(out)]


def levels(c):
    d = daily(c)
    if len(d) < 21:
        return None
    tr = [max(d[i]["high"], d[i - 1]["close"]) - min(d[i]["low"], d[i - 1]["close"]) for i in range(1, len(d))]
    atr = sum(tr[-14:]) / 14
    last = d[-1]
    return {"close": round(last["close"], 2), "day": str(last["day"]), "atr14": round(atr, 2),
            "atr_pct": round(100 * atr / last["close"], 2),
            "high20": round(max(x["high"] for x in d[-20:]), 2), "low20": round(min(x["low"] for x in d[-20:]), 2),
            "change_5d_pct": round(100 * (last["close"] / d[-6]["close"] - 1), 2)}


def follow(tr, c, now):
    """open (if needed) and follow one paper trade on hourly candles. Returns True if it changed."""
    changed = False
    t_req = S.from_iso(tr["time"])
    if tr["status"] == "pending":
        first = next((x for x in c if x["time"] >= t_req), None)
        if not first:
            if now - t_req > timedelta(days=4):
                tr["status"] = "expired"; return True
            return False
        e = first["open"]; d = 1 if tr["side"] == "BUY" else -1
        tr.update(status="open", entry=round(e, 4), entry_time=S.iso(first["time"]),
                  sl=round(e * (1 - d * tr["sl_pct"] / 100), 4), tp=round(e * (1 + d * tr["tp_pct"] / 100), 4))
        changed = True
    if tr["status"] != "open":
        return changed
    buy = tr["side"] == "BUY"; et = S.from_iso(tr["entry_time"])
    days = []; prev_close = tr["entry"]
    for x in c:
        if x["time"] < et:
            continue
        if x["time"].date() not in days:
            days.append(x["time"].date())
        how = None
        if (x["low"] <= tr["sl"]) if buy else (x["high"] >= tr["sl"]):
            how, px = "sl", tr["sl"]
        elif (x["high"] >= tr["tp"]) if buy else (x["low"] <= tr["tp"]):
            how, px = "tp", tr["tp"]
        elif len(days) > HOLD_DAYS:
            how, px = "time", prev_close
        if how:
            pct = (px / tr["entry"] - 1) * 100 * (1 if buy else -1) - COST_PCT
            tr.update(status="closed", how=how, exit=round(px, 4), closed=S.iso(x["time"]), pct=round(pct, 2),
                      r=round(pct / tr["sl_pct"], 2))
            return True
        prev_close = x["close"]
    return changed


def run_news_demo(now, api_key, fetch=None):
    """Returns True if the demo file changed. Works only in the daily window after the US close."""
    try:
        if now.weekday() >= 5 or not (now.hour == 21 and 20 <= now.minute <= 55):
            return False
        demo = load(DEMO_FILE, {})
        if demo.get("last_day") == str(now.date()):
            return False
        demo.setdefault("trades", []); demo.setdefault("handled", {}); demo.setdefault("stocks", {})
        reqs = load(REQ_FILE, {"requests": []}).get("requests", [])
        for rq in reqs:
            rid = rq.get("id")
            if not rid or rid in demo["handled"]:
                continue
            ok = (rq.get("symbol") in STOCKS and rq.get("side") in ("BUY", "SELL")
                  and 0.3 <= float(rq.get("sl_pct", 0)) <= 15 and float(rq.get("tp_pct", 0)) >= float(rq.get("sl_pct", 0)))
            demo["handled"][rid] = "accepted" if ok else "rejected (symbol/side/SL-TP rules)"
            if ok:
                demo["trades"].append({"id": rid, "time": rq["time"], "symbol": rq["symbol"], "side": rq["side"],
                                       "sl_pct": float(rq["sl_pct"]), "tp_pct": float(rq["tp_pct"]),
                                       "why": str(rq.get("why", ""))[:300], "status": "pending"})
        get = fetch or (lambda s: fetch_stock(s, api_key))
        for n, sym in enumerate(STOCKS):
            try:
                time.sleep(30 if n == 0 else 10)                  # free plan: 8 requests a minute (main bot just used some)
                c = get(sym)
            except Exception as e:
                print(f"[news demo] {sym}: {e}")
                continue
            lv = levels(c)
            if lv:
                demo["stocks"][sym] = lv
            for tr in demo["trades"]:
                if tr["symbol"] == sym and tr["status"] in ("pending", "open"):
                    follow(tr, c, now)
        done = [t for t in demo["trades"] if t["status"] == "closed"]
        demo["stats"] = {"closed": len(done), "open": sum(t["status"] == "open" for t in demo["trades"]),
                         "wins": sum(t["r"] > 0 for t in done), "total_R": round(sum(t["r"] for t in done), 2),
                         "total_pct": round(sum(t["pct"] for t in done), 2)}
        demo["last_day"] = str(now.date()); demo["updated"] = S.iso(now)
        demo["note"] = "PAPER ONLY. Claude writes requests to docs/data/news_demo_requests.json, never to this file."
        with open(DEMO_FILE, "w") as f:
            json.dump(demo, f, indent=1)
        print(f"[news demo] updated: {demo['stats']}")
        return True
    except Exception as e:
        print(f"[news demo] error (main bot not affected): {e}")
        return False
