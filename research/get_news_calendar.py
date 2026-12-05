#!/usr/bin/env python3
"""Download a public archive of the Forex Factory calendar (Hugging Face dataset, 2007 -> Apr 2025)
and keep only HIGH-impact events for the 8 currencies we trade. Saves research/data/ff_calendar_high.csv.gz
(raw Forex Factory wall-clock time as shown in Tehran time, UTC+3:30; the archive mislabels
summer rows as +04:30 and gives "no time" events 00:00 - research/news_calendar.py fixes both). Used by research/news_filter_test.py. Costs no Twelve Data credits."""
import csv
import gzip
import io
import os
from datetime import datetime

import requests

REPOS = ["Ehsanrs2/Forex_Factory_Calendar", "Tropstan/Forex_Factory_Calendar", "oprizzle/Forex_Factory_Calendar"]
CCY = {"USD", "EUR", "GBP", "JPY", "AUD", "NZD", "CAD", "CHF"}
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "ff_calendar_high.csv.gz")


def parse(s):
    """Keep the wall-clock part and the offset text exactly as stored."""
    s = s.strip()
    wall, off = s[:19], s[19:].strip()
    datetime.fromisoformat(wall)
    return wall, off


def main():
    text = None
    for repo in REPOS:
        try:
            info = requests.get(f"https://huggingface.co/api/datasets/{repo}", timeout=60).json()
            files = [x["rfilename"] for x in info.get("siblings", []) if x["rfilename"].lower().endswith(".csv")]
            print(repo, files)
            for fn in files:
                r = requests.get(f"https://huggingface.co/datasets/{repo}/resolve/main/{fn}", timeout=300)
                if r.ok and "Impact" in r.text[:500]:
                    text = r.text
                    break
        except Exception as e:
            print(repo, "failed:", e)
        if text:
            break
    if not text:
        raise SystemExit("could not download the calendar")
    rows, bad = [], 0
    for row in csv.DictReader(io.StringIO(text)):
        if "High" not in (row.get("Impact") or "") or (row.get("Currency") or "").strip() not in CCY:
            continue
        try:
            t = parse(row["DateTime"])
        except Exception:
            t = None
        if t is None:
            bad += 1
            continue
        rows.append((t[0], t[1], row["Currency"].strip(), (row.get("Event") or "").strip()))
    rows.sort()
    with gzip.open(OUT, "wt", newline="") as f:
        w = csv.writer(f)
        w.writerow(["wall_tehran", "offset", "currency", "event"])
        w.writerows(rows)
    print(f"saved {len(rows)} high-impact events {rows[0][0]} -> {rows[-1][0]} (skipped {bad} without a time)")


if __name__ == "__main__":
    main()
