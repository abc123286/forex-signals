#!/usr/bin/env python3
"""One-time download for the older-years check (batch 10):
 1) DAILY candles (UTC days) for the 7 signal-2 pairs from 2004 (1 Twelve Data credit each) -> research/data/old_daily.csv.gz
 2) a probe: how far back 4-hour candles go on the free plan (1 credit)
 3) CFTC Legacy COT reports 2003-2017, merged into research/data/cot_legacy.csv.gz (no credits)"""
import csv, gzip, io, os, sys, time, zipfile
import requests
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
KEY = os.environ["TWELVEDATA_API_KEY"]
PAIRS = ["EUR/USD", "GBP/USD", "AUD/USD", "NZD/USD", "USD/JPY", "USD/CAD", "USD/CHF"]

def td(params):
    for _ in range(3):
        js = requests.get("https://api.twelvedata.com/time_series", timeout=90, params=dict(params, apikey=KEY)).json()
        if js.get("status") == "ok": return js
        print("retry:", js.get("message")); time.sleep(65)
    return None

rows = []
for p in PAIRS:
    js = td({"symbol": p, "interval": "1day", "start_date": "2004-01-01", "end_date": "2021-03-01", "outputsize": 5000, "timezone": "UTC"})
    if not js: print(p, "FAILED"); continue
    v = js["values"]; print(p, len(v), v[-1]["datetime"], "->", v[0]["datetime"])
    rows += [[p, x["datetime"][:10], x["open"], x["high"], x["low"], x["close"]] for x in v]
    time.sleep(9)
with gzip.open(os.path.join(HERE, "data", "old_daily.csv.gz"), "wt", newline="") as f:
    w = csv.writer(f); w.writerow(["pair", "date", "open", "high", "low", "close"]); w.writerows(sorted(rows))
js = td({"symbol": "EUR/USD", "interval": "4h", "end_date": "2019-12-31", "outputsize": 5000, "timezone": "UTC"})
print("4H PROBE:", (len(js["values"]), js["values"][-1]["datetime"], js["values"][0]["datetime"]) if js else "not available")

# --- old COT years, merged with the existing file
import get_cot
old = {}
for y in range(2003, 2018):
    url = f"https://www.cftc.gov/files/dea/history/deacot{y}.zip"
    r = requests.get(url, timeout=120, headers={"User-Agent": "Mozilla/5.0 research"}); print("COT", y, r.status_code, len(r.content))
    if not r.ok: continue
    z = zipfile.ZipFile(io.BytesIO(r.content)); text = z.read(z.namelist()[0]).decode("latin-1")
    rd = csv.reader(io.StringIO(text)); h = next(rd)
    col = lambda *w: get_cot.col(h, *w)
    i_name, i_date = col("market and exchange"), col("yyyy-mm-dd")
    idx = [col("noncommercial positions-long (all)"), col("noncommercial positions-short (all)"),
           col("nonreportable positions-long (all)"), col("nonreportable positions-short (all)"), col("open interest (all)")]
    for row in rd:
        nm = row[i_name].strip().upper()
        if "MICRO" in nm or "MINI" in nm: continue
        ccy = next((c for pre, c in get_cot.MARKETS if nm.startswith(pre)), None)
        if not ccy or (ccy != "XAU" and "CHICAGO MERCANTILE" not in nm): continue
        d = row[i_date].strip()
        old[(d, ccy)] = [d, ccy] + [int(float(row[i].strip() or 0)) for i in idx]
cur = {}
with gzip.open(get_cot.OUT, "rt") as f:
    for r in csv.DictReader(f): cur[(r["date"], r["ccy"])] = [r["date"], r["ccy"]] + [int(r[k]) for k in ("nc_long", "nc_short", "nr_long", "nr_short", "oi")]
old.update(cur)
with gzip.open(get_cot.OUT, "wt", newline="") as f:
    w = csv.writer(f); w.writerow(["date", "ccy", "nc_long", "nc_short", "nr_long", "nr_short", "oi"]); w.writerows(sorted(old.values()))
print("COT rows now", len(old), min(k[0] for k in old))
