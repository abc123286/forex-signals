#!/usr/bin/env python3
"""One-time download of DAILY candles for extra markets used by research batch 8 (Twelve Data, ~6 credits).
SPY = S&P 500 ETF, QQQ = Nasdaq 100 ETF, USO = oil ETF, TLT = US 20y+ bond ETF, XAG/USD = silver, BTC/USD = bitcoin.
Saves research/data/extra_daily.csv.gz (symbol, date, open, high, low, close)."""
import csv, gzip, os, time
import requests
KEY = os.environ["TWELVEDATA_API_KEY"]
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "extra_daily.csv.gz")
SYMS = ["SPY", "QQQ", "USO", "TLT", "XAG/USD", "BTC/USD"]
rows = []
for s in SYMS:
    for attempt in range(3):
        r = requests.get("https://api.twelvedata.com/time_series", timeout=60, params={
            "symbol": s, "interval": "1day", "start_date": "2019-06-01", "outputsize": 5000, "apikey": KEY})
        js = r.json()
        if js.get("status") == "ok":
            break
        print(s, "retry:", js.get("message")); time.sleep(65)
    else:
        print(s, "FAILED"); continue
    vals = js["values"]
    print(s, len(vals), vals[-1]["datetime"], "->", vals[0]["datetime"])
    for v in vals:
        rows.append([s, v["datetime"][:10], v["open"], v["high"], v["low"], v["close"]])
    time.sleep(9)
rows.sort()
with gzip.open(OUT, "wt", newline="") as f:
    w = csv.writer(f); w.writerow(["symbol", "date", "open", "high", "low", "close"]); w.writerows(rows)
print("saved", len(rows))
