"""Load the historical high-impact news calendar (research/data/ff_calendar_high.csv.gz) with real UTC times.

The archive keeps Forex Factory's Tehran wall-clock time (UTC+3:30). Real time = wall - 3:30.
Events stored at 00:00 have no time in the archive: they get the standard release time below, in the
issuing country's own time zone (so daylight saving is handled). Events not in the table are dropped.
"""
import csv
import gzip
import os
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "ff_calendar_high.csv.gz")
ZONE = {"USD": "America/New_York", "CAD": "America/Toronto", "EUR": "Europe/Berlin", "GBP": "Europe/London",
        "CHF": "Europe/Zurich", "JPY": "Asia/Tokyo", "AUD": "Australia/Sydney", "NZD": "Pacific/Auckland"}
# (currency, words in event name) -> local "HH:MM"; first match wins
TABLE = [
    ("USD", "Powell Testifies", "10:00"),
    ("JPY", "BOJ Press Conference", "15:30"), ("CAD", "BOC Press Conference", "10:30"),
    ("CHF", "SNB Press Conference", "10:00"), ("NZD", "RBNZ Press Conference", "15:00"),
    ("EUR", "Spanish Flash CPI", "09:00"), ("EUR", "CPI Flash", "11:00"),
    ("USD", "ADP", "08:15"), ("USD", "JOLTS", "10:00"), ("USD", "ISM", "10:00"), ("USD", "UoM", "10:00"),
    ("USD", "CB Consumer", "10:00"), ("USD", "Pending Home", "10:00"), ("USD", "New Home", "10:00"),
    ("USD", "FOMC Press", "14:30"), ("USD", "FOMC", "14:00"), ("USD", "Federal Funds", "14:00"),
    ("USD", "Flash", "09:45"), ("USD", "Crude", "10:30"),
    ("USD", "Bond Auction", "13:00"),
    ("USD", "Claims", "08:30"), ("USD", "Non-Farm", "08:30"), ("USD", "Unemployment Rate", "08:30"),
    ("USD", "Average Hourly", "08:30"), ("USD", "CPI", "08:30"), ("USD", "PPI", "08:30"), ("USD", "Retail", "08:30"),
    ("USD", "PCE", "08:30"), ("USD", "GDP", "08:30"), ("USD", "Empire", "08:30"), ("USD", "Employment Cost", "08:30"),
    ("USD", "Durable", "08:30"), ("USD", "Philly", "08:30"),
    ("EUR", "French Flash", "09:15"), ("EUR", "German Flash", "09:30"), ("EUR", "Flash", "10:00"),
    ("EUR", "ifo", "10:00"), ("EUR", "ZEW", "11:00"), ("EUR", "Press Conference", "14:45"), ("EUR", "Monetary Policy Statement", "14:15"),
    ("EUR", "Main Refinancing", "14:15"),
    ("GBP", "Flash", "09:30"), ("GBP", "Official Bank Rate", "12:00"), ("GBP", "MPC", "12:00"),
    ("GBP", "Monetary Policy Summary", "12:00"), ("GBP", "Claimant", "07:00"), ("GBP", "GDP", "07:00"),
    ("GBP", "Retail", "07:00"), ("GBP", "CPI", "07:00"), ("GBP", "Average Earnings", "07:00"),
    ("CAD", "Overnight Rate", "09:45"), ("CAD", "BOC", "09:45"), ("CAD", "Employment", "08:30"),
    ("CAD", "Unemployment", "08:30"), ("CAD", "CPI", "08:30"), ("CAD", "Retail", "08:30"), ("CAD", "GDP", "08:30"),
    ("AUD", "RBA Rate", "14:30"), ("AUD", "Cash Rate", "14:30"), ("AUD", "RBA Monetary Policy", "14:30"),
    ("AUD", "Unemployment", "11:30"), ("AUD", "Employment", "11:30"), ("AUD", "CPI", "11:30"),
    ("NZD", "RBNZ", "14:00"), ("NZD", "Official Cash", "14:00"), ("NZD", "Unemployment", "10:45"),
    ("NZD", "Employment", "10:45"), ("NZD", "GDP", "10:45"), ("NZD", "CPI", "10:45"),
    ("JPY", "BOJ", "12:00"), ("JPY", "Monetary Policy Statement", "12:00"),
    ("CHF", "SNB", "09:30"),
]


def table_time(ccy, event):
    if any(w in event for w in ("Speaks", "Testifies", "Hearings", "Auction")) and "Powell Testifies" not in event:
        return None                                             # speeches/auctions: no fixed time
    for c, word, hm in TABLE:
        if c == ccy and word.lower() in event.lower():
            return hm
    return None


def _local_to_utc(day, hm, ccy):
    h, m = map(int, hm.split(":"))
    t = datetime(day.year, day.month, day.day, h, m, tzinfo=ZoneInfo(ZONE[ccy]))
    return t.astimezone(timezone.utc)


def load(path=PATH, check=None):
    """Returns list of (utc_time, currency, event). If check is a dict, fills it with the self-check numbers."""
    out, guessed, dropped, agree, compared = [], 0, 0, 0, 0
    for row in csv.DictReader(gzip.open(path, "rt")):
        wall = datetime.fromisoformat(row["wall_tehran"])
        ccy, ev = row["currency"], row["event"]
        if ccy not in ZONE:
            continue
        if wall.hour == 0 and wall.minute == 0:                 # no time in the archive
            hm = table_time(ccy, ev)
            if hm is None:
                dropped += 1
                continue
            # 00:00 Tehran is still the same calendar day in Europe/Americas; for Asia-Pacific too (their morning)
            t = _local_to_utc(wall.date(), hm, ccy)
            guessed += 1
        else:
            t = (wall - timedelta(hours=3, minutes=30)).replace(tzinfo=timezone.utc)
            hm = table_time(ccy, ev)
            if hm is not None and wall.year >= 2023:            # self-check of the table against real rows
                loc = t.astimezone(ZoneInfo(ZONE[ccy]))
                compared += 1
                exp = _local_to_utc(loc.date(), hm, ccy)
                agree += abs((exp - t).total_seconds()) <= 15 * 60
        out.append((t, ccy, ev))
    out.sort()
    if check is not None:
        check.update(events=len(out), time_filled_from_table=guessed, dropped_no_time=dropped,
                     table_checked_rows=compared, table_agrees_pct=round(100 * agree / max(compared, 1), 1))
    return out
