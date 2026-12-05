#!/usr/bin/env python3
"""Download a public archive of the Forex Factory calendar (Hugging Face dataset, 2007 -> Apr 2025)
and keep only HIGH-impact events for the 8 currencies we trade. Saves research/data/ff_calendar_high.csv.gz
(time in UTC). Used by research/news_filter_test.py. Costs no Twelve Data credits."""
import csv
import gzip
import io
import os
from datetime import datetime, timezone

import requests

REPOS = ["Ehsanrs2/Forex_Factory_Calendar", "Tropstan/Forex_Factory_Calendar", "oprizzle/Forex_Factory_Calendar"]
CCY = {"USD", "EUR", "GBP", "JPY", "AUD", "NZD", "CAD", "CHF"}
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "ff_calendar_high.csv.gz")


def parse(s):
    s = s.strip()
    if len(s) >= 5 and s[-5] in "+-" and s[-3] != ":":
        s = s[:-2] + ":" + s[-2:]                     # +0330 -> +03:30
    t = datetime.fromisoformat(s)
    if t.tzinfo is None:
        return None
    return t.astimezone(timezone.utc)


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
        rows.append((t.strftime("%Y-%m-%dT%H:%M:%SZ"), row["Currency"].strip(), (row.get("Event") or "").strip()))
    rows.sort()
    with gzip.open(OUT, "wt", newline="") as f:
        w = csv.writer(f)
        w.writerow(["time_utc", "currency", "event"])
        w.writerows(rows)
    print(f"saved {len(rows)} high-impact events {rows[0][0]} -> {rows[-1][0]} (skipped {bad} without a time)")


if __name__ == "__main__":
    main()
