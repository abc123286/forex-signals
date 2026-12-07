#!/usr/bin/env python3
"""Extend the research price library (research/data/*_1h.csv.gz) further back in time, as far as the data
plan allows (target: Jan 2015). Safe for the live bots:
  - checks today's usage (free check) and only spends what is left after the bots' expected use for the rest
    of the day plus a safety margin; stops when that budget is used, so it can simply be run again another day;
  - at most 2 requests a minute, and never in the first 4 minutes of each 10 (when the bots download);
  - markets used by the live systems first.
Does not touch the live bots or dashboards. Prints what it added."""
import csv
import gzip
import os
import sys
import time
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "research"))
import requests
import signals as S
import save_history as SH

ORDER = ["XAU/USD", "GBP/USD", "EUR/USD", "USD/JPY", "USD/CAD", "NZD/USD", "EUR/GBP",
         "AUD/USD", "USD/CHF", "EUR/JPY", "GBP/JPY"]
TARGET = datetime(2015, 1, 1, tzinfo=timezone.utc)
LIMIT, MARGIN, BOT_PER_HOUR = 800, 60, 28          # bots: 4 main + 3 extra (hourly) ≈ 27/h while the market is open


def usage(key):
    r = requests.get("https://api.twelvedata.com/api_usage", params={"apikey": key}, timeout=30).json()
    return int(r.get("daily_usage") or r.get("current_usage") or 0), int(r.get("plan_daily_limit") or LIMIT)


def bots_still_need(now):
    """Requests the live bots will still use until the daily reset (00:00 UTC)."""
    t, n = now, 0
    end = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    while t < end:
        if not S.nothing_new("EUR/USD", t):
            n += BOT_PER_HOUR
        t += timedelta(hours=1)
    return n


def save(pair, rows):
    path = os.path.join(SH.OUT, pair.replace("/", "") + "_1h.csv.gz")
    with gzip.open(path, "wt", newline="") as f:
        w = csv.writer(f)
        w.writerow(["time", "open", "high", "low", "close"])
        for c in rows:
            w.writerow([S.iso(c["time"]), c["open"], c["high"], c["low"], c["close"]])


def wait_slot():
    while datetime.now(timezone.utc).minute % 10 < 4:
        time.sleep(15)


def main():
    key = os.getenv("TWELVEDATA_API_KEY")
    if not key:
        sys.exit("Missing TWELVEDATA_API_KEY")
    now = datetime.now(timezone.utc)
    used, limit = usage(key)
    need = bots_still_need(now)
    budget = limit - used - need - MARGIN
    print(f"today used {used}/{limit}; bots still need ~{need}; safety margin {MARGIN} -> budget {budget} requests")
    spent = 0
    for p in ORDER:
        rows = SH.load(p)
        first = rows[0]["time"]
        added, done = 0, False
        while first > TARGET and spent < budget:
            wait_slot()
            params = {"symbol": p, "interval": "1h", "outputsize": 5000, "timezone": "UTC", "apikey": key,
                      "end_date": (first - timedelta(hours=1)).strftime("%Y-%m-%d %H:%M:%S")}
            js = requests.get(S.API_URL, params=params, timeout=60).json()
            spent += 1
            if js.get("status") != "ok" or not js.get("values"):
                msg = str(js.get("message", ""))
                if "minute" in msg.lower():
                    time.sleep(65)
                    continue
                print(f"[{p}] no older data ({msg[:80] or 'empty'}) - history starts {first:%Y-%m-%d}")
                done = True
                break
            part = [{"time": S.parse_time(v["datetime"]), "open": float(v["open"]), "high": float(v["high"]),
                     "low": float(v["low"]), "close": float(v["close"])} for v in js["values"]]
            part = S.clean_candles(p, [c for c in part if c["time"] < first])
            if not part:
                done = True
                break
            rows = S.merge_candles(rows, part)
            added += len(part)
            first = rows[0]["time"]
            save(p, rows)                                  # save after every step: nothing lost if stopped
            print(f"[{p}] +{len(part)} candles, now from {first:%Y-%m-%d} ({spent}/{budget} requests)")
            time.sleep(30)
        print(f"[{p}] total +{added}; library {rows[0]['time']:%Y-%m-%d} -> {rows[-1]['time']:%Y-%m-%d}"
              f"{' (complete)' if done or first <= TARGET else ''}")
        if spent >= budget:
            print("budget used - stopping; run again another day (Saturday is best) to continue")
            break
    used2, _ = usage(key)
    print(f"done: spent {spent}; today's usage now {used2}/{limit}")


if __name__ == "__main__":
    main()
