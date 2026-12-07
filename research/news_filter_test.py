#!/usr/bin/env python3
"""News-filter test for Forex signals 2 (order block) and 3 (fair value gap).
Rules fixed in advance: research/PREREGISTRATION_news_filter.md. Uses no API credits.
Writes research/results/news_filter_<date>.json and prints a summary."""
import json
import os
import random
import sys
from bisect import bisect_left
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "research"))
import signals as S
import save_history as SH
import smc_batch_test as B
import orderblock as OB
import fvg as F
import news_calendar as NC

H = timedelta(hours=1)
START = datetime(2023, 6, 1, tzinfo=timezone.utc)
if "--long" in sys.argv:                      # 7-year library: whole calendar archive from Feb 2020
    START = datetime(2020, 2, 1, tzinfo=timezone.utc)
# realistic news costs (added 2026-12-07, see PREREGISTRATION_news_filter.md "Second run"):
# a fill, or a stop-loss exit, within 1 hour of red news pays NEWS_X extra spreads (wider spread / slippage)
NEWS_X = 3.0 if "--news-cost" in sys.argv else 0.0
RUNS = 1000


def sim(c, hours, s, pip, spread, fair, news, mode, rng=None):
    """Same trade logic as smc_batch_test.one() for limit setups, plus the news rules.
    mode: None | "A" | "B" | "C" | "D" | "Brand" (close at a random hour instead of before news)."""
    i, sgn = s["i"], (1 if s["dir"] == "BUY" else -1)
    entry, k, fh = s["entry"], None, None
    for kk in range(i + 1, min(i + 1 + B.WAIT, len(c))):
        for n, h in enumerate(hours.get(c[kk]["time"], [])):
            if (sgn == 1 and h["low"] <= entry) or (sgn == -1 and h["high"] >= entry):
                if (sgn == 1 and h["open"] < entry) or (sgn == -1 and h["open"] > entry):
                    entry = h["open"]
                k, fh = kk, n
                break
        if k is not None:
            break
    if k is None:
        return None
    fill_t = hours[c[k]["time"]][fh]["time"]
    made = c[i]["time"] + 4 * H
    if mode in ("A", "C") and _any(news, fill_t - 2 * H, fill_t + H):        # fill hour overlaps news -1h..+1h
        return "cancelled"
    if mode == "D" and _any(news, made, fill_t):                            # news while the order was pending
        return "cancelled"
    sl = s["sl"]
    risk = sgn * (entry - sl)
    if risk <= 0:
        return None
    tp = entry + sgn * 2 * risk
    # path of hours after the fill (fill candle rest, then up to MAX_HOLD candles)
    path = [(k, n, h) for n, h in enumerate(hours.get(c[k]["time"], [])) if n >= fh]
    for kk in range(k + 1, min(k + 1 + B.MAX_HOLD, len(c))):
        path += [(kk, n, h) for n, h in enumerate(hours.get(c[kk]["time"], []))]
    rand_cut = None
    if mode == "Brand" and rng is not None:
        rand_cut = rng.randrange(1, max(2, len(path)))
    res = px = end = None
    exit_t = None
    for j, (kk, n, h) in enumerate(path):
        first = kk == k and n == fh
        if j > 0 and ((mode in ("B", "C") and _any(news, h["time"], h["time"] + 2 * H - timedelta(seconds=1)))
                      or (rand_cut is not None and j == rand_cut)):
            res, px, end, exit_t = "closed", h["open"], kk, h["time"]
            break
        if first and fair:
            continue
        if (sgn == 1 and h["low"] <= sl) or (sgn == -1 and h["high"] >= sl):
            res, px, end, exit_t = "loss", sl, kk, h["time"]
            break
        if not first and ((sgn == 1 and h["high"] >= tp) or (sgn == -1 and h["low"] <= tp)):
            res, px, end, exit_t = "win", tp, kk, h["time"]
            break
    if res is None:
        if k + B.MAX_HOLD > len(c) - 1:
            return None
        end = k + B.MAX_HOLD
        res, px = "time", c[end]["close"]
    net = sgn * (px - entry) / pip - spread
    nl = NEWS_BY_C.get(id(c))
    if NEWS_X and nl:
        if _any(nl, fill_t - H, fill_t + H):
            net -= NEWS_X * spread
        if res == "loss" and exit_t is not None and _any(nl, exit_t - H, exit_t + H):
            net -= NEWS_X * spread
    return {"k": k, "end": end, "fill_h": fh, "time": c[i]["time"], "res": res, "r": net / (risk / pip),
            "win": net > 0, "fill_t": fill_t}


_CACHE = {}


def setups(finder, X, p):
    key = (id(finder), p)
    if key not in _CACHE:
        _CACHE[key] = {s["i"]: s for s in finder(X["c"], X["atr"], X)}
    return _CACHE[key]


def _any(news, a, b):
    """Is there a news time in [a, b]?"""
    j = bisect_left(news, a)
    return j < len(news) and news[j] <= b


NEWS_BY_C = {}                       # id(candle list) -> that pair's red-news times (for NEWS_X costs)


def run_method(ctx, finder, pairs, spreads, news_by_ccy, end_t, fair, mode, rng=None):
    allt = []
    for p in pairs:
        X = ctx[p]
        news = sorted(set(news_by_ccy.get(p[:3], []) + news_by_ccy.get(p[4:], [])))
        pip = S.pip_size(p)
        ts = []
        for s in setups(finder, X, p).values():
            if s.get("kind") != "limit" or not (START <= X["c"][s["i"]]["time"] < end_t):
                continue
            t = sim(X["c"], X["hours"], s, pip, spreads[p], fair, news, mode, rng)
            if isinstance(t, dict):
                t["pair"] = p
                ts.append(t)
        allt += B.sequence(ts)
    return allt


def summ(ts):
    return {"trades": len(ts), "win_%": round(100 * sum(t["win"] for t in ts) / max(len(ts), 1), 1),
            "total_R": round(sum(t["r"] for t in ts), 1)}


def random_removal(ctx, finder, pairs, spreads, news_by_ccy, end_t, fair, n_cancel, target, seed=7):
    """Remove the same number of fills at random (before sequencing) -> how often does the filter do better?"""
    base = {}
    for p in pairs:
        X = ctx[p]
        pip = S.pip_size(p)
        base[p] = [t for t in (sim(X["c"], X["hours"], s, pip, spreads[p], fair, [], None)
                               for s in setups(finder, X, p).values()
                               if s.get("kind") == "limit" and START <= X["c"][s["i"]]["time"] < end_t)
                   if isinstance(t, dict)]
    pool = [(p, j) for p in pairs for j in range(len(base[p]))]
    rng, better = random.Random(seed), 0
    for _ in range(RUNS):
        drop = set(rng.sample(pool, min(n_cancel, len(pool))))
        tot = sum(t["r"] for p in pairs for t in B.sequence([x for j, x in enumerate(base[p]) if (p, j) not in drop]))
        better += target > tot
    return round(100 * better / RUNS, 1)


def main(now=None):
    now = now or datetime.now(timezone.utc)
    check = {}
    events = NC.load(check=check)
    news_by_ccy = {}
    for t, ccy, ev in events:
        news_by_ccy.setdefault(ccy, []).append(t)
    end_t = events[-1][0] - timedelta(days=10)
    print("calendar:", check, "| test window", START.date(), "->", end_t.date())
    if check["table_agrees_pct"] < 90:
        raise SystemExit("news time table failed its self-check")
    h1s = {p: SH.load(p) for p in B.PAIRS}
    if "--fake" in sys.argv:
        import improvement_test as I
        h1s = {p: I.fake_h1(h, 900 + n) for n, (p, h) in enumerate(h1s.items())}
    ctx = B.prepare(h1s, now)
    for p in B.PAIRS:
        NEWS_BY_C[id(ctx[p]["c"])] = sorted(set(news_by_ccy.get(p[:3], []) + news_by_ccy.get(p[4:], [])))
    # self-check: with no filter (and no news costs), sim() must reproduce the research engine exactly
    global NEWS_X
    keep_x, NEWS_X = NEWS_X, 0.0
    X, p = ctx["GBP/USD"], "GBP/USD"
    for s in B.ideas_fvg(X["c"], X["atr"], X)[:400]:
        a = sim(X["c"], X["hours"], s, S.pip_size(p), 0.8, False, [], None)
        b = B.one(X["c"], X["hours"], s, s["dir"], S.pip_size(p), 0.8, 2.0, B.WAIT, False)
        if isinstance(a, dict) != isinstance(b, dict) or (b and abs(a["r"] - b["r"]) > 1e-9):
            raise SystemExit(f"self-check failed at setup {s['i']}")
    NEWS_X = keep_x
    print("self-check ok: no-filter results identical to the research engine")
    ob = lambda c, a, x: B.ideas_order_block(c, a, x)
    systems = {"Forex signals 2 (order block)": (ob, OB.PAIRS, OB.SPREADS),
               "Forex signals 3 (fair value gap)": (B.ideas_fvg, F.PAIRS, F.SPREADS)}
    out = {"generated": S.iso(now), "calendar": check, "window": [str(START.date()), str(end_t.date())], "systems": {}}
    for name, (finder, pairs, sp) in systems.items():
        others = [q for q in B.PAIRS if q not in pairs]
        res = {}
        for count, fair in (("cautious", False), ("fair", True)):
            spreads = dict(B.SPREADS, **sp)
            row = {}
            base = run_method(ctx, finder, pairs, spreads, news_by_ccy, end_t, fair, None)
            row["none"] = summ(base)
            base_o = run_method(ctx, finder, others, spreads, news_by_ccy, end_t, fair, None)
            row["none"]["other_pairs_R"] = summ(base_o)["total_R"]
            n_fills = None
            for mode in ("A", "B", "C", "D"):
                ts = run_method(ctx, finder, pairs, spreads, news_by_ccy, end_t, fair, mode)
                r = summ(ts)
                r["change_R"] = round(r["total_R"] - row["none"]["total_R"], 1)
                r["other_pairs_change_R"] = round(summ(run_method(ctx, finder, others, spreads, news_by_ccy, end_t,
                                                                  fair, mode))["total_R"] - row["none"]["other_pairs_R"], 1)
                if mode in ("A", "D"):
                    n_cancel = 0
                    for q in pairs:                  # how many fills the rule cancelled (before sequencing)
                        Y = ctx[q]
                        nws = sorted(set(news_by_ccy.get(q[:3], []) + news_by_ccy.get(q[4:], [])))
                        n_cancel += sum(sim(Y["c"], Y["hours"], s, S.pip_size(q), spreads[q], fair, nws, mode) == "cancelled"
                                        for s in setups(finder, Y, q).values()
                                        if s.get("kind") == "limit" and START <= Y["c"][s["i"]]["time"] < end_t)
                    r["orders_cancelled"] = n_cancel
                    r["beats_random_%"] = random_removal(ctx, finder, pairs, spreads, news_by_ccy, end_t, fair,
                                                         n_cancel, r["total_R"])
                if mode in ("B", "C"):
                    closed = [t for t in ts if t["res"] == "closed"]
                    r["trades_closed_early"] = len(closed)
                    # random check: close the same trades at a random hour instead
                    rng, better = random.Random(11), 0
                    keep = {(t["pair"], t["k"], t["fill_h"]) for t in closed}
                    if keep:
                        for _ in range(1000):
                            tot = 0.0
                            for q in pairs:
                                Y = ctx[q]
                                for t in [t for t in ts if t["pair"] == q]:
                                    if (q, t["k"], t["fill_h"]) in keep:
                                        s = setups(finder, Y, q)[_setup_i(Y, t)]
                                        x = sim(Y["c"], Y["hours"], s, S.pip_size(q), spreads[q], fair, [], "Brand", rng)
                                        tot += x["r"] if isinstance(x, dict) else 0
                                    else:
                                        tot += t["r"]
                            better += r["total_R"] > tot
                        r["beats_random_close_%"] = round(100 * better / 1000, 1)
                row[mode] = r
            res[count] = row
            print(name, count, json.dumps(row))
        out["systems"][name] = res
    os.makedirs(os.path.join(ROOT, "research", "results"), exist_ok=True)
    tag = ("_long" if "--long" in sys.argv else "") + ("_newscost" if NEWS_X else "") + ("_FAKE" if "--fake" in sys.argv else "")
    out["news_cost_extra_spreads"] = NEWS_X
    path = os.path.join(ROOT, "research", "results", f"news_filter_{now.strftime('%Y-%m-%d')}{tag}.json")
    json.dump(out, open(path, "w"), indent=1, default=str)
    print("saved", path)
    return out


def _setup_i(Y, t):
    if "_idx" not in Y:
        Y["_idx"] = {x["time"]: n for n, x in enumerate(Y["c"])}
    return Y["_idx"][t["time"]]


if __name__ == "__main__":
    main()
