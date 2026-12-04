#!/usr/bin/env python3
"""
Download ~2.8 years of HOURLY prices once and save them in the repo (research/data/*.csv.gz),
so research tests can run any number of times without using the daily price-data limit.
Fake weekend quotes are removed. Does not touch the live bot or dashboard.
"""
import csv
import gzip
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "research"))
import signals as S
import order_block_hourly as O

PAIRS = ["EUR/USD", "GBP/USD", "USD/JPY", "XAU/USD", "AUD/USD", "NZD/USD", "USD/CAD", "USD/CHF",
         "EUR/JPY", "GBP/JPY", "EUR/GBP"]
OUT = os.path.join(ROOT, "research", "data")


def main():
    key = os.getenv("TWELVEDATA_API_KEY")
    if not key:
        sys.exit("Missing TWELVEDATA_API_KEY")
    os.makedirs(OUT, exist_ok=True)
    for i, p in enumerate(PAIRS):
        if i:
            time.sleep(60)          # free plan: max 8 requests a minute (5 per pair)
        h1 = O.fetch_1h(p, key)
        path = os.path.join(OUT, p.replace("/", "") + "_1h.csv.gz")
        with gzip.open(path, "wt", newline="") as f:
            w = csv.writer(f)
            w.writerow(["time", "open", "high", "low", "close"])
            for c in h1:
                w.writerow([S.iso(c["time"]), c["open"], c["high"], c["low"], c["close"]])
        print(f"[{p}] saved {len(h1)} hourly candles {h1[0]['time']} -> {h1[-1]['time']}")


def load(pair):
    """Load saved hourly candles for research tests."""
    path = os.path.join(OUT, pair.replace("/", "") + "_1h.csv.gz")
    with gzip.open(path, "rt") as f:
        r = csv.DictReader(f)
        return [{"time": S.from_iso(x["time"]), "open": float(x["open"]), "high": float(x["high"]),
                 "low": float(x["low"]), "close": float(x["close"])} for x in r]


if __name__ == "__main__":
    main()
