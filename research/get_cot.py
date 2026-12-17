#!/usr/bin/env python3
"""Download the free CFTC Commitments of Traders (Legacy, futures only) yearly files and keep the
currency + gold markets. Saves research/data/cot_legacy.csv.gz with weekly rows:
date (Tuesday 'as of' date), ccy, nc_long, nc_short (large speculators), nr_long, nr_short
(small traders = 'non-reportable', our stand-in for retail), oi (open interest).
Used by research/batch6_test.py. Costs no Twelve Data credits."""
import csv
import gzip
import io
import os
import zipfile

import requests

YEARS = range(2018, 2027)
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "cot_legacy.csv.gz")
# market-name start -> currency code (futures are quoted as the currency vs USD)
MARKETS = [("EURO FX -", "EUR"), ("BRITISH POUND", "GBP"), ("JAPANESE YEN", "JPY"),
           ("AUSTRALIAN DOLLAR", "AUD"), ("NZ DOLLAR", "NZD"), ("NEW ZEALAND DOLLAR", "NZD"),
           ("CANADIAN DOLLAR", "CAD"), ("SWISS FRANC", "CHF"), ("GOLD - COMMODITY EXCHANGE", "XAU")]


def col(header, *words):
    for i, h in enumerate(header):
        hl = h.lower()
        if all(w.lower() in hl for w in words):
            return i
    raise KeyError(words)


def main():
    rows = {}
    for y in YEARS:
        url = f"https://www.cftc.gov/files/dea/history/deacot{y}.zip"
        r = requests.get(url, timeout=120, headers={"User-Agent": "Mozilla/5.0 research"})
        print(y, r.status_code, len(r.content))
        if not r.ok:
            continue
        z = zipfile.ZipFile(io.BytesIO(r.content))
        name = z.namelist()[0]
        text = z.read(name).decode("latin-1")
        rd = csv.reader(io.StringIO(text))
        h = next(rd)
        i_name = col(h, "market and exchange")
        i_date = col(h, "yyyy-mm-dd")
        i_ncl = col(h, "noncommercial positions-long (all)")
        i_ncs = col(h, "noncommercial positions-short (all)")
        i_nrl = col(h, "nonreportable positions-long (all)")
        i_nrs = col(h, "nonreportable positions-short (all)")
        i_oi = col(h, "open interest (all)")
        for row in rd:
            nm = row[i_name].strip().upper()
            if "MICRO" in nm or "E-MINI" in nm or "MINI" in nm:
                continue
            ccy = next((c for p, c in MARKETS if nm.startswith(p)), None)
            if not ccy:
                continue
            if ccy != "XAU" and "CHICAGO MERCANTILE" not in nm:
                continue
            d = row[i_date].strip()
            rows[(d, ccy)] = [d, ccy] + [int(float(row[i].strip() or 0)) for i in (i_ncl, i_ncs, i_nrl, i_nrs, i_oi)]
    try:                                      # keep older years already saved (added once by get_old_data.py)
        with gzip.open(OUT, "rt") as f:
            for r in csv.DictReader(f):
                if r["date"] < "2018-01-01":
                    rows.setdefault((r["date"], r["ccy"]), [r["date"], r["ccy"]] + [int(r[k]) for k in ("nc_long", "nc_short", "nr_long", "nr_short", "oi")])
    except Exception:
        pass
    out = sorted(rows.values())
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with gzip.open(OUT, "wt", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date", "ccy", "nc_long", "nc_short", "nr_long", "nr_short", "oi"])
        w.writerows(out)
    from collections import Counter
    print("saved", len(out), "rows", Counter(r[1] for r in out), out[0][0] if out else "", out[-1][0] if out else "")
    if len(out) < 8 * 300:
        raise SystemExit("too few rows - check market names")


if __name__ == "__main__":
    main()
