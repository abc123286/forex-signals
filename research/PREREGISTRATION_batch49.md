# Batch 49 - BIGGER time-series AI models (written 30 Dec 2026 MYT, BEFORE running)
User asked (29 Dec) to test the bigger versions once Chrome downloads were possible. Models (zero-shot, files fetched via the
user's Chrome in parts and checked against Hugging Face's SHA-256):
 - amazon/chronos-bolt-base (205M; small version tested in batch 31)
 - Salesforce/moirai-1.1-R-large (311M; small version tested in batch 31)
 - amazon/chronos-3-base and amazon/chronos-3-large (NEW, released 30 Nov 2026; Chronos-2 tested in batch 36)
 - Sundial: no bigger model exists (thuml only has sundial-base-128m, tested in batch 39) - nothing to run.
Design and pass rule: EXACTLY batch 31 (script batch49_bigger.py is batch31_tsfm.py with only the output name changed):
 A) daily: last 400 daily closes -> next-day direction, 1-day trade; XAU/USD, EUR/USD, GBP/USD, USD/JPY.
 B) 1-hour: every 8 h, last 400 hourly closes -> +4 h direction, 4-h trade; XAU/USD, EUR/USD.
 Period 2024-01..2025-06 / 2025-07..2026-12. R = move / ATR(14) after spread.
 Pass (per model): hit > 50% and pooled t >= 2.0 in 2025-07..2026-12 on daily AND positive 2024-01..2025-06; for 1-hour the
 same on both markets. 8 model x timeframe tests, so one lucky "pass" is possible; any pass is re-checked on 2014-2023 first
 (like the TTM check in batch 31) before it means anything.

## Bug found and fixed during the run (30 Dec, before any Chronos-3 result was used)
Chronos-3 first gave 87-94% hit rates on all 4 markets - impossible. Cause: Chronos-3's `cross_learning` option is ON by
default, so the 32 overlapping windows in one batch are forecast jointly and each can see the next window, which contains
the answer (look-ahead leak). Rerun with cross_learning=False (each window forecast alone). Leaked results deleted.
(Chronos-Bolt and Moirai have no such option. Chronos-2's cross_learning defaults to OFF, so batch 36 was not affected - its hit rates were a normal 44-51%.)
Chronos-3-large cannot load at full precision in this 7 GB machine (killed for memory). It is run in bfloat16 (half
precision, peak ~5 GB). Check on Chronos-3-base: bfloat16 and float32 give the same up/down call 95% of the time (64 tests).

## Results (30 Dec 2026) - none pass
Unseen period 2025-07..2026-12, total R over the markets (daily: 4 markets; 1-hour: gold + EUR/USD):
| Model | Daily total | Best daily market | 1-hour total |
|---|---|---|---|
| Chronos-Bolt-base | +13.7R | gold +22R (t 1.61, 61% buys) | -33.5R |
| Moirai-1.1-R-large | +15.7R (2024-25H1: -104R) | USD/JPY +20R (but -17R before) | -59.3R |
| Chronos-3-base | +6.1R | gold +20R (t 1.44, 90% buys) | -9.2R |
| Chronos-3-large (bf16) | -5.1R | gold +16R (t 1.16, 92% buys) | -56.1R |
No pooled t near 2; the gold "wins" come with 60-92% buy calls (gold's uptrend, as in batches 31/36/39/43).
Bigger models are not better than the small ones. AI forecaster count: 20 tested, all fail.
