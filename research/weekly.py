#!/usr/bin/env python3
"""
WEEKLY RESEARCH (runs every Saturday on GitHub, also by hand).

1. Adds the newest hourly prices to the research library (research/data, 11 markets).
   Only the latest ~7 months are downloaded (1 request per market) and merged in, so the library
   keeps growing without re-downloading everything (~11 requests a week).
2. Re-tests all three signal systems on the updated library, with the SAME rules as the live bots:
   - Forex signals (main bot): its own weekly backtest (docs/data/backtest_4h.json) is summarised.
   - Forex signals 2 (order block): its 3 pairs + the 7 other pairs as a check.
   - Forex signals 3 (fair value gap): its 4 pairs + the 6 other pairs as a check.
   Each shows: whole period, last 52 weeks, last 13 weeks, and the "coin-flip" random check.
3. Adds how the live demo trackers have done so far.
Writes research/results/weekly/<date>.json and research/results/LATEST.md. Never changes any signal.
"""
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "research"))
import signals as S
import save_history as SH
import smc_batch_test as B
import orderblock as OB
import fvg as F

OUT_DIR = os.path.join(ROOT, "research", "results")
ALL_FX = B.PAIRS                                       # 10 currency pairs
SPREADS = dict(B.SPREADS)


# ------------------------------------------------------------------------------ 1. data
def update_library(key, fetch=None):
    """Merge the newest ~5,000 hourly candles into each saved file (1 request per market)."""
    import csv
    import gzip
    fetch = fetch or (lambda p: S.clean_candles(p, _fetch_1h(p, key)))
    info = {}
    for n, p in enumerate(SH.PAIRS):
        if n and key:
            time.sleep(9)                              # free plan: max 8 requests a minute
        try:
            old = SH.load(p)
        except FileNotFoundError:
            old = []
        new, err = None, None
        for attempt in range(3):                       # another bot may share the same minute: wait and retry
            try:
                new = fetch(p)
                break
            except Exception as e:
                err = e
                if key and "credits" in str(e).lower() and "minute" in str(e).lower():
                    time.sleep(65)
                else:
                    break
        if new is None:
            info[p] = f"download failed: {err}"
            print(f"[{p}] {info[p]}")
            continue
        merged = S.clean_candles(p, S.merge_candles(old, new))
        path = os.path.join(SH.OUT, p.replace("/", "") + "_1h.csv.gz")
        with gzip.open(path, "wt", newline="") as f:
            w = csv.writer(f)
            w.writerow(["time", "open", "high", "low", "close"])
            for c in merged:
                w.writerow([S.iso(c["time"]), c["open"], c["high"], c["low"], c["close"]])
        info[p] = f"{len(merged)} candles {merged[0]['time'].date()} -> {merged[-1]['time']} (+{len(merged) - len(old)} new)"
        print(f"[{p}] {info[p]}")
    return info


def _demo_line(st):
    st = st or {}
    if not st.get("closed"):
        return f"Live demo so far: no finished trades yet (pending {st.get('pending', 0)}, open {st.get('open', 0)})"
    return (f"Live demo so far: {st['closed']} finished, {st['wins']} wins ({st['win_rate']}%), "
            f"total {st['total_r']:+}R, pending {st.get('pending', 0)}, open {st.get('open', 0)}")


def _fetch_1h(pair, key):
    js = S.requests.get(S.API_URL, params={"symbol": pair, "interval": "1h", "outputsize": 5000,
                                           "timezone": "UTC", "apikey": key}, timeout=60).json()
    if js.get("status") != "ok":
        raise RuntimeError(js.get("message"))
    return [{"time": S.parse_time(v["datetime"]), "open": float(v["open"]), "high": float(v["high"]),
             "low": float(v["low"]), "close": float(v["close"])} for v in js["values"]]


# ------------------------------------------------------------------------------ 2. tests
def _window(trades, since):
    return B.summ([t for t in trades if t["time"] >= since])


def test_method(ctx, finder, pairs, now, spreads):
    keep_h, keep_s = B.HOLDOUT, B.SPREADS
    B.HOLDOUT = datetime(2100, 1, 1, tzinfo=timezone.utc)   # use all data
    B.SPREADS = dict(B.SPREADS, **spreads)
    try:
        out = {}
        for mode, fair in (("fair", True), ("cautious", False)):
            r = B.evaluate(ctx, finder, pairs, fair=fair)
            tr = r.pop("_dev_trades")
            out[mode] = {"all": r["dev"], "period": r["dev_period"], "last_52_weeks": _window(tr, now - timedelta(weeks=52)),
                         "last_13_weeks": _window(tr, now - timedelta(weeks=13)), "beats_random_%": r["beats_random_%"],
                         "pairs_positive": r["pairs_positive"],
                         "per_pair": {p: v["total_R"] for p, v in r["per_pair"].items()}}
        return out
    finally:
        B.HOLDOUT, B.SPREADS = keep_h, keep_s


def main_bot_summary():
    try:
        bt = json.load(open(os.path.join(ROOT, "docs", "data", "backtest_4h.json")))
        rng = list(bt.get("ranges", {}).values())[0]
        return {"generated": bt.get("generated"), "period": f"{rng.get('from', '?')[:10]} -> {rng.get('to', '?')[:10]}",
                "levels": {p: {"trades": e["filtered"]["trades"], "win_%": e["filtered"]["win_rate"],
                               "total_R": e["filtered"]["net_r"]} for p, e in bt["profiles"].items()}}
    except Exception as e:
        return {"error": str(e)}


def live_demo(path):
    try:
        d = json.load(open(path))
        return {"started": d["started"], "stats": d["stats"], "news_check": d.get("news_check")}
    except Exception as e:
        return {"error": str(e)}


def run(now=None, key=None, fetch=None):
    now = now or datetime.now(timezone.utc)
    report = {"date": now.strftime("%Y-%m-%d"), "generated": S.iso(now)}
    report["library"] = update_library(key, fetch) if (key or fetch) else "not updated (no API key)"
    h1s = {p: SH.load(p) for p in ALL_FX}
    ctx = B.prepare(h1s, now)
    ob_pairs, fvg_pairs = OB.PAIRS, F.PAIRS
    ob_finder = lambda c, a, x: B.ideas_order_block(c, a, x)
    report["forex_signals_main"] = main_bot_summary()
    report["forex_signals_2_order_block"] = {
        "its_pairs": test_method(ctx, ob_finder, ob_pairs, now, OB.SPREADS),
        "other_pairs_check": test_method(ctx, ob_finder, [p for p in ALL_FX if p not in ob_pairs], now, {}),
        "live_demo": live_demo(os.path.join(ROOT, "docs", "data", "orderblock.json"))}
    report["forex_signals_3_fair_value_gap"] = {
        "its_pairs": test_method(ctx, B.ideas_fvg, fvg_pairs, now, F.SPREADS),
        "other_pairs_check": test_method(ctx, B.ideas_fvg, [p for p in ALL_FX if p not in fvg_pairs], now, {}),
        "live_demo": live_demo(os.path.join(ROOT, "docs", "data", "fvg.json"))}
    os.makedirs(os.path.join(OUT_DIR, "weekly"), exist_ok=True)
    with open(os.path.join(OUT_DIR, "weekly", report["date"] + ".json"), "w") as f:
        json.dump(report, f, indent=1, default=str)
    with open(os.path.join(OUT_DIR, "LATEST.md"), "w") as f:
        f.write(markdown(report))
    print(markdown(report))
    return report


def _line(name, x):
    a, y, q = x["all"], x["last_52_weeks"], x["last_13_weeks"]
    fmt = lambda s: f"{s['total_R']:+.1f}R / {s['trades']} trades" if s["trades"] else "no trades"
    return (f"| {name} | {fmt(a)} | {fmt(y)} | {fmt(q)} | {x['beats_random_%']}% | {x['pairs_positive']} |")


def markdown(r):
    L = [f"# Weekly research - {r['date']}", "",
         "Same rules as the live bots, re-tested on the research library with the newest week added. "
         "Fair counting shown (cautious in the JSON). Results are in R (1R = the risk of one trade). Not financial advice.", ""]
    lib = r["library"]
    if isinstance(lib, dict):
        L += ["## Price library", ""] + [f"- {p}: {v}" for p, v in lib.items()] + [""]
    m = r["forex_signals_main"]
    L += ["## Forex signals (main bot) - its own weekly backtest", ""]
    if "levels" in m:
        L += [f"Period {m['period']}", "", "| Level | Trades | Win % | Total |", "|---|---|---|---|"]
        L += [f"| {k} | {v['trades']} | {v['win_%']} | {v['total_R']:+}R |" for k, v in m["levels"].items()]
    else:
        L += [f"(not available: {m.get('error')})"]
    for key, title in (("forex_signals_2_order_block", "Forex signals 2 - order block"),
                       ("forex_signals_3_fair_value_gap", "Forex signals 3 - fair value gap")):
        x = r[key]
        L += ["", f"## {title}", "", "| Pairs | Whole period | Last 52 weeks | Last 13 weeks | Beats random | Pairs + |",
              "|---|---|---|---|---|---|", _line("Its own pairs", x["its_pairs"]["fair"]),
              _line("Other pairs (check)", x["other_pairs_check"]["fair"]), "",
              "Per pair (whole period, fair): " + ", ".join(f"{p} {v:+.1f}R" for p, v in x["its_pairs"]["fair"]["per_pair"].items()),
              "", _demo_line(x['live_demo'].get('stats'))]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    run(key=os.getenv("TWELVEDATA_API_KEY"))
