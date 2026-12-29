#!/usr/bin/env python3
"""One-time download of LONG daily history for extra markets (research batch 40, Twelve Data, ~16 credits).
SPY = S&P 500 ETF, QQQ = Nasdaq 100 ETF, DIA = Dow 30 ETF, USO = oil ETF, SLV = silver ETF, GLD = gold ETF,
BTC/USD = bitcoin, XAG/USD = silver spot (may not be on the free plan). Two date windows per symbol because one
request returns at most 5000 bars. Saves research/data/long_daily.csv.gz (symbol, date, open, high, low, close)."""
import csv, gzip, os, time
import requests
KEY = os.environ["TWELVEDATA_API_KEY"]
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "long_daily.csv.gz")
SYMS = ["SPY", "QQQ", "DIA", "USO", "SLV", "GLD", "BTC/USD", "XAG/USD"]
WINDOWS = [("2004-01-01", "2013-12-31"), ("2014-01-01", None)]
rows = {}
for s in SYMS:
    for start, end in WINDOWS:
        p = {"symbol": s, "interval": "1day", "start_date": start, "outputsize": 5000, "apikey": KEY}
        if end: p["end_date"] = end
        for attempt in range(3):
            js = requests.get("https://api.twelvedata.com/time_series", timeout=60, params=p).json()
            if js.get("status") == "ok" or "No data" in str(js.get("message", "")): break
            print(s, start, "retry:", js.get("message")); time.sleep(65)
        if js.get("status") != "ok":
            print(s, start, "no data:", js.get("message")); time.sleep(9); continue
        v = js["values"]; print(s, start, len(v), v[-1]["datetime"], "->", v[0]["datetime"])
        for x in v: rows[(s, x["datetime"][:10])] = [x["open"], x["high"], x["low"], x["close"]]
        time.sleep(9)
with gzip.open(OUT, "wt", newline="") as f:
    w = csv.writer(f); w.writerow(["symbol", "date", "open", "high", "low", "close"])
    for (s, d) in sorted(rows): w.writerow([s, d] + rows[(s, d)])
print("saved", len(rows))
