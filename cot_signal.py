"""
FOREX SIGNALS 2 (from 10 Dec 2026): COT crowded-fade, weekly. Replaces the order-block demo as "signal 2"
(the order-block tracker keeps recording quietly in the background, no alerts).

Plan for each week comes from docs/data/cot_demo.json, built every Saturday by research/cot_demo.py
(CFTC report published Friday). This module only sends Telegram messages to the signal 2 group
(TELEGRAM_OB_CHAT_ID) at the right times. It downloads nothing and uses NO Twelve Data credits.

Messages (Malaysia time):
  - Saturday/Sunday : next week's plan (or "no trades next week")
  - Monday 8am      : "open now" for each trade, with SL / TP in pips and the risk at 0.01 lot
  - Friday 11pm     : "close now if still open" (time limit)
  - Saturday        : last week's results and the running record
Rules: SL = 1.5 x average daily move (ATR 20), TP = 2 x SL, close Friday 11pm MYT if neither is hit.
"""
import json
import os
from datetime import datetime, timedelta, timezone

import signals as S

PLAN_FILE = os.path.join(S.ROOT, "docs", "data", "cot_demo.json")
VERSION = "friday"                      # user's choice: close Friday 11pm MYT
SITE = "https://abc123286.github.io/forex-signals/cot.html"
HEAD = "📊 <b>Forex signals 2 (weekly COT)</b>"
FOOT = "\n\nNot proven yet (live test). Not financial advice."
MYT = timezone(timedelta(hours=8))


def _monday(now):
    """Monday 00:00 UTC of the trading week 'now' belongs to (Sat/Sun -> the coming Monday)."""
    d = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if now.weekday() >= 5:
        return d + timedelta(days=7 - now.weekday())
    return d - timedelta(days=now.weekday())


def _pip_value_001(pair, price):
    """US$ per pip for 0.01 lot (1,000 units)."""
    pip = S.pip_size(pair)
    if pair.endswith("/USD"):
        return 1000 * pip
    return 1000 * pip / price if price else None


def _gen_time(plan):
    try:
        return datetime.fromisoformat(plan["generated"].replace("Z", "+00:00"))
    except Exception:
        return None


def _stats_line(plan):
    st = plan.get("versions", {}).get(VERSION, {}).get("stats", {})
    if not st.get("closed"):
        return "Live record: no finished trades yet."
    return (f"Live record: {st['closed']} trades · {st['win_%']}% wins · "
            f"{'+' if st['total_R'] >= 0 else ''}{st['total_R']}R (TP {st['hit_TP']} / SL {st['hit_SL']} / time {st['time_close']})")


def messages(now, plan, sent, prices=None):
    """Returns [(key, text)] that are due now and not yet sent. Pure function (easy to test)."""
    out = []
    if not plan:
        return out
    gen = _gen_time(plan)
    mon = _monday(now)
    wk = str(mon.date())
    fri_close = mon + timedelta(days=4, hours=15)              # Friday 15:00 UTC = 11pm MYT
    up = [t for t in plan.get("upcoming", []) if t.get("week_of") == wk]
    fresh = gen is not None and gen >= mon - timedelta(days=2, hours=12)   # built this weekend (Fri noon UTC or later)

    # 4) Saturday: last week's results (needs the fresh Saturday plan file)
    last_wk = str((mon - timedelta(days=7)).date()) if now.weekday() >= 5 else None
    if last_wk and fresh and f"result|{last_wk}" not in sent:
        done = [t for t in plan.get("versions", {}).get(VERSION, {}).get("trades", [])
                if t.get("week_of") == last_wk and t.get("status") == "closed"]
        if done:
            icon = {"TP": "✅ TP", "SL": "❌ SL", "time": "⏱ time"}
            lines = [f"{HEAD}\nResults for the week of {mon - timedelta(days=7):%d %b}:"]
            for t in done:
                lines.append(f"• {t['dir']} {t['pair']}: {icon.get(t['how'], t['how'])} "
                             f"{'+' if t['r'] > 0 else ''}{t['r']}R ({'+' if t['pips'] > 0 else ''}{t['pips']} pips)")
            lines.append(_stats_line(plan))
            lines.append(f"Details: {SITE}")
            out.append((f"result|{last_wk}", "\n".join(lines) + FOOT))
    # 1) weekend plan
    if now.weekday() >= 5 and fresh and f"plan|{wk}" not in sent:
        if up:
            lines = [f"{HEAD}\nPlan for the week of {mon:%d %b} (enter Monday 8am MYT):"]
            for t in up:
                lines.append(f"• <b>{t['dir']} {t['pair']}</b> · SL {t['sl_pips']} pips · TP {t['tp_pips']} pips")
            lines.append("You'll get the 'open now' message on Monday 8am. Close by Friday 11pm MYT if SL/TP is not hit.")
            out.append((f"plan|{wk}", "\n".join(lines) + FOOT))
        else:
            out.append((f"plan|{wk}", f"{HEAD}\nNo trades for the week of {mon:%d %b} - the big traders are not at an "
                                      f"extreme on any of the 7 pairs.\n{_stats_line(plan)}" + FOOT))

    # 2) Monday 8am MYT: open now (window 00:00-03:00 UTC)
    if now.weekday() == 0 and mon <= now < mon + timedelta(hours=3):
        for t in up:
            key = f"entry|{wk}|{t['pair']}"
            if key in sent:
                continue
            ref = (prices or {}).get(t["pair"]) or t.get("ref_price")
            pv = _pip_value_001(t["pair"], ref)
            risk = f" (≈ ${t['sl_pips'] * pv:.2f} risk at 0.01 lot)" if pv else ""
            d = 1 if t["dir"] == "BUY" else -1
            lvl = ""
            if ref:
                p = S.pip_size(t["pair"]); dec = S.decimals(t["pair"])
                lvl = (f"\nIf you enter near {ref:.{dec}f}: SL ≈ {ref - d * t['sl_pips'] * p:.{dec}f}, "
                       f"TP ≈ {ref + d * t['tp_pips'] * p:.{dec}f}")
            out.append((key, f"{HEAD}\n🟢 <b>{t['dir']} {t['pair']} now</b> (market order)\n"
                             f"SL: {t['sl_pips']} pips{risk}\nTP: {t['tp_pips']} pips (2 × SL){lvl}\n"
                             f"⏰ Close by <b>Friday {fri_close.astimezone(MYT):%d %b} 11pm MYT</b> if neither is hit."
                             + FOOT))

    # 3) Friday 11pm MYT: close reminder (window 15:00-18:00 UTC)
    trades_this_week = [t for t in plan.get("versions", {}).get(VERSION, {}).get("trades", []) if t.get("week_of") == wk]
    names = sorted({t["pair"] for t in up} | {t["pair"] for t in trades_this_week})
    if now.weekday() == 4 and fri_close <= now < fri_close + timedelta(hours=3) and names and f"close|{wk}" not in sent:
        out.append((f"close|{wk}", f"{HEAD}\n⏰ <b>Time limit reached</b> (Friday 11pm MYT)\n"
                                   f"👉 If you are following this week's trade(s) on {', '.join(names)} and they are still open "
                                   f"(SL/TP not hit), please CLOSE them now." + FOOT))

    return out


def run(now, data, send, prices=None):
    """Called by signals.run(). Never raises. Records sent keys in data['cot_alerts_sent']."""
    try:
        plan = json.load(open(PLAN_FILE))
    except Exception:
        return False
    sent = data.setdefault("cot_alerts_sent", [])
    changed = False
    for key, text in messages(now, plan, set(sent), prices):
        if send:
            send(text)
        sent.append(key)
        changed = True
        print("[signal 2 COT]", key)
    del sent[:-300]
    return changed
