"""
CLAUDE DESK - experiment (from 24 Dec 2026): trade ideas chosen by Claude's own judgement, not by fixed rules.

How it works (no extra price downloads, no secrets outside GitHub):
  1. Every bot run (every 10 min) this module writes docs/data/claude_desk.json with the latest hourly candles
     of the bot's pairs (EUR/USD, GBP/USD, USD/JPY, XAU/USD), the upcoming news and the desk's open/closed trades.
  2. A Claude scheduled task reads that file every 15-30 min and, when it sees a setup it likes, appends a request
     to docs/data/claude_requests.json: {id, time, pair, side, sl_pips, tp_pips, why}.
  3. On its next run (within 10 min) the bot turns each NEW request into a Telegram alert in the main chat,
     using the live price as the entry, then follows the trade: TP / SL / 24-hour limit / Friday 20:00 UTC close.
Checks done here, whatever the request says: request under 30 min old, known pair, BUY/SELL, SL 3-500 pips,
TP at least 1 x SL, one open trade per pair, at most 2 open in total, no new trades Fri after 18:00 UTC.
If SL and TP are both inside the same hourly candle, it counts as SL (cautious).
Never raises: errors are printed and the main bot goes on.
"""
from datetime import timedelta, timezone
import json
import os

import signals as S

DESK_FILE = os.path.join(S.ROOT, "docs", "data", "claude_desk.json")
REQ_FILE = os.path.join(S.ROOT, "docs", "data", "claude_requests.json")
HEAD = "🤖 <b>Claude's market read</b> · experiment"
FOOT = "\n\nClaude's own judgement, not a tested strategy. Live experiment. Not financial advice."
MAX_AGE = timedelta(minutes=30)
MAX_HOURS = 24
MAX_OPEN = 2
KEEP_CANDLES = 120
MYT = timezone(timedelta(hours=8))


def pip_value_001(pair, price):
    """US$ per pip for 0.01 lot."""
    if pair.startswith("XAU"):
        return 0.10                       # 1 oz, pip = $0.10
    pip = S.pip_size(pair)
    return 1000 * pip if pair.endswith("/USD") else 1000 * pip / price


def fmt(pair, x):
    return f"{x:.{S.decimals(pair)}f}"


def load_json(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        return default


def myt(t):
    return t.astimezone(MYT).strftime("%a %d %b %I:%M%p").replace(" 0", " ") + " MYT"


def close_trade(tr, price, why, now, send):
    pip = S.pip_size(tr["pair"])
    pips = (price - tr["entry"]) / pip * (1 if tr["side"] == "BUY" else -1)
    tr.update(status="closed", exit=price, exit_why=why, closed_at=S.iso(now),
              pips=round(pips, 1), r=round(pips / tr["sl_pips"], 2))
    icon = {"tp": "✅ take profit hit", "sl": "❌ stop loss hit", "time": "⏱ 24 hours up - CLOSE now",
            "weekend": "⏱ weekend close - CLOSE now"}[why]
    send(f"{HEAD}\n{icon}: <b>{tr['side']} {tr['pair']}</b>\n"
         f"Entry {fmt(tr['pair'], tr['entry'])} → {fmt(tr['pair'], price)} = {pips:+.0f} pips ({tr['r']:+.2f}R)" + FOOT)


def follow(tr, h1, now, send):
    """Check an open trade against the hourly candles after the entry hour and the latest price."""
    opened = S.from_iso(tr["opened_at"])
    buy = tr["side"] == "BUY"
    for c in h1:
        if c["time"] <= opened:           # candle that started before entry: its range is partly pre-entry
            continue
        hit_sl = c["low"] <= tr["sl"] if buy else c["high"] >= tr["sl"]
        hit_tp = c["high"] >= tr["tp"] if buy else c["low"] <= tr["tp"]
        if hit_sl:
            return close_trade(tr, tr["sl"], "sl", now, send)
        if hit_tp:
            return close_trade(tr, tr["tp"], "tp", now, send)
    last = h1[-1]["close"]
    if (last <= tr["sl"]) if buy else (last >= tr["sl"]):
        return close_trade(tr, tr["sl"], "sl", now, send)
    if (last >= tr["tp"]) if buy else (last <= tr["tp"]):
        return close_trade(tr, tr["tp"], "tp", now, send)
    if now - opened >= timedelta(hours=MAX_HOURS):
        return close_trade(tr, last, "time", now, send)
    if now.weekday() == 4 and now.hour >= 20:
        return close_trade(tr, last, "weekend", now, send)


def open_trade(req, h1, desk, now, send):
    pair, side = req.get("pair"), str(req.get("side", "")).upper()
    try:
        slp, tpp = float(req["sl_pips"]), float(req["tp_pips"])
    except Exception:
        return "bad sl_pips / tp_pips"
    if side not in ("BUY", "SELL"):
        return "side must be BUY or SELL"
    if not 3 <= slp <= 500 or tpp < slp:
        return "SL must be 3-500 pips and TP at least as big as SL"
    if now - S.from_iso(req["time"]) > MAX_AGE:
        return "request older than 30 min (price may have moved)"
    if now.weekday() == 4 and now.hour >= 18 or now.weekday() >= 5:
        return "too close to the weekend"
    opens = [t for t in desk["trades"] if t["status"] == "open"]
    if any(t["pair"] == pair for t in opens):
        return "a trade on this pair is already open"
    if len(opens) >= MAX_OPEN:
        return f"already {MAX_OPEN} trades open"
    pip, d = S.pip_size(pair), 1 if side == "BUY" else -1
    e = round(h1[-1]["close"], S.decimals(pair) + 1)
    tr = {"id": req["id"], "pair": pair, "side": side, "entry": e, "sl_pips": slp, "tp_pips": tpp,
          "sl": round(e - d * slp * pip, 6), "tp": round(e + d * tpp * pip, 6),
          "why": str(req.get("why", ""))[:300], "requested_at": req["time"], "opened_at": S.iso(now),
          "status": "open"}
    pv = pip_value_001(pair, e)
    send(f"{HEAD}\n{'🟢' if d == 1 else '🔴'} <b>{side} {pair} now</b> (market order, price ≈ {fmt(pair, e)})\n"
         f"SL: {fmt(pair, tr['sl'])} ({slp:.0f} pips ≈ ${slp * pv:.2f} risk at 0.01 lot)\n"
         f"TP: {fmt(pair, tr['tp'])} ({tpp:.0f} pips ≈ ${tpp * pv:.2f} at 0.01 lot)\n"
         f"Why: {tr['why']}\n"
         f"If neither is hit, I'll say close after 24 hours (or at Saturday 4am MYT, before the weekend)." + FOOT)
    desk["trades"].append(tr)
    return None


def run_claude_desk(data, h1_by_pair, now, send=None):
    send = send or S.send_telegram
    try:
        desk = load_json(DESK_FILE, {})
        desk.setdefault("trades", [])
        desk.setdefault("handled", {})
        # follow open trades
        for tr in desk["trades"]:
            if tr["status"] == "open" and h1_by_pair.get(tr["pair"]):
                follow(tr, h1_by_pair[tr["pair"]], now, send)
        # new requests from Claude
        for req in load_json(REQ_FILE, {"requests": []}).get("requests", []):
            rid = req.get("id")
            if not rid or rid in desk["handled"]:
                continue
            if not h1_by_pair.get(req.get("pair")):
                if req.get("pair") not in S.PAIRS:
                    desk["handled"][rid] = "unknown pair"
                continue                      # market data not in this run yet - try next run
            why = open_trade(req, h1_by_pair[req["pair"]], desk, now, send)
            desk["handled"][rid] = why or "sent"
            print(f"[claude desk] request {rid}: {why or 'sent'}")
        # live market data for Claude (only pairs downloaded this run; keep the rest as they were)
        live = desk.setdefault("live", {})
        for pair, h1 in h1_by_pair.items():
            if pair in S.PAIRS and h1:
                live[pair] = {"price": h1[-1]["close"], "as_of": S.iso(now),
                              "h1": [[S.iso(c["time"]), c["open"], c["high"], c["low"], c["close"]]
                                     for c in h1[-KEEP_CANDLES:]]}
        done = [t for t in desk["trades"] if t["status"] == "closed"]
        desk["stats"] = {"closed": len(done), "open": sum(t["status"] == "open" for t in desk["trades"]),
                         "wins": sum(t["r"] > 0 for t in done), "total_R": round(sum(t["r"] for t in done), 2),
                         "total_pips": round(sum(t["pips"] for t in done), 1)}
        desk["news"] = data.get("news", [])
        desk["updated"] = S.iso(now)
        desk["note"] = ("h1 = [start time UTC, open, high, low, close]; the last candle may still be forming. "
                        "Write requests to docs/data/claude_requests.json, never to this file.")
        os.makedirs(os.path.dirname(DESK_FILE), exist_ok=True)
        with open(DESK_FILE, "w") as f:
            json.dump(desk, f, separators=(",", ":"))
    except Exception as e:
        print(f"[claude desk] error (main bot not affected): {e}")
