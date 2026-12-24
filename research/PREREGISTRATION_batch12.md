# Batch 12 - can the Claude desk checklist be improved? (written 24 Dec 2026, BEFORE running)

Base = the desk checklist as fixed rules (replay of 24 Dec): 4H EMA20/50 trend and daily close vs 20-day SMA agree,
1H and 4H ADX(14) >= 15, pullback touched 1H EMA20 in the last 6 candles, close on the trend side of EMA20 and
within 1.5 ATR, EMA20 vs EMA50 agrees, confirmation candle (body >= 30% of range, closes beyond previous candle),
no high-impact news for either currency from 30 min before to 3 h after the decision, SL = beyond 6-candle swing
+0.2 ATR clamped to 1-2.5 ATR, TP 1.5 x SL, 24 h limit, 1 per pair / 2 open / 4 per day, no Fri after 17:30 UTC.
Entry next hourly open; SL first if both hit in one candle; user's spreads (EUR 0.7, GBP 0.8, JPY 0.8 pips, gold $0.18).
Base result (7 years): 2,396 trades, -130.9R, beat random 8.5% -> FAIL.

Each variant changes ONE thing:
- V1 TP = 1.0 x SL (more wins, smaller)
- V2 strong trends only: 4H ADX >= 25
- V3 busy hours only: decisions 07:00-16:59 UTC (London + New York)
- V4 no 24 h limit: hold until SL or TP (max 5 days)
- V5 signal 2 filter: only trades in the same direction as that week's signal 2 (COT C3) trade on the pair
       (EUR/USD, GBP/USD, USD/JPY; gold has no signal 2). Data Feb 2020 onward.

Pass (all needed): beats 99.5% of 400 coin-flip runs (same entries/SL/TP, random direction),
profit in both halves, and at least 3 of 4 pairs positive (V5: 2 of 3).
Live desk changes only if a variant passes AND the user approves.

## Results (24 Dec 2026) - ALL FAIL
| Test | Trades | Win % | Total R | Halves | Beat random |
|---|---|---|---|---|---|
| BASE | 2396 | 41.3 | -130.9 | -93.3 / -37.6 | 13.0% |
| V1 TP 1R | 2590 | 48.5 | -129.4 | -89.6 / -39.8 | 15.5% |
| V2 4H ADX>=25 | 1488 | 39.9 | -127.8 | -86.1 / -41.6 | 1.0% |
| V3 07-16 UTC | 1510 | 42.1 | -68.9 | -56.3 / -12.6 | 11.8% |
| V4 no 24h limit | 2127 | 39.4 | -101.9 | -84.2 / -17.7 | 22.8% |
| V5 signal 2 filter | 309 | 41.7 | -16.8 | -1.7 / -15.1 | 58.2% |
Note: V5 accidentally also let gold use gold's COT signal (signal 2 excludes gold). Without gold: 3 pairs -10.2R, all negative - still FAIL.

## Extra check (24 Dec 2026): BASE rules on 2004-2019 MT5 history (same code, research/data/mt5_old)
5,844 trades, 40.9% wins, -409.3R, halves -318.6 / -90.7, all 4 pairs negative, beat random 0.2%; lost in 14 of 16 years
(only 2010 +11.2R and 2018 +20.2R positive) -> FAIL.
