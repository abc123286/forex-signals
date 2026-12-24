# Batch 16 - big search: ~100 common techniques, find-then-confirm (written 24 Dec 2026, BEFORE running)

Data: 10 markets (EUR/USD, GBP/USD, USD/JPY, XAU/USD, AUD/USD, NZD/USD, USD/CAD, USD/CHF, EUR/GBP, EUR/JPY), hourly,
2004 -> Dec 2026 (MT5 MetaQuotes-Demo history to Jan 2020, our Twelve Data library after; joins checked, median
difference about 1 pip). Daily candles = days starting 21:00 UTC (Sunday evening joins Monday); 4H aligned to 01/05/09.. UTC
(= 21:00 + 4h steps). Costs: the user's spreads (EUR .7, GBP .8, JPY .8, AUD .6, others 1.0, EUR/JPY 1.2, gold $0.18).
Engine: decision at a candle's close, entry at the next open, one trade per market at a time, SL/TP from ATR(14) of that
timeframe at entry, SL first if both are touched in one candle, time exit at the close after N candles. Result in R.

## Families (each run on Daily and 4H unless said; T = trend exit, M = reversion exit, S = session)
Exits: T = SL 1.5 ATR / TP 3 ATR / 20 candles;  M = SL 1.5 ATR / TP 1.5 ATR / 10 candles.
Every entry family is ALSO run with the other exit (so ~96 variants), to avoid judging an idea by one exit only.
Trend: EMA cross (10/50, 20/100, 50/200); Donchian breakout 20 and 55; time-series momentum (sign change of the
20/60/120-candle return, daily only); MACD(12,26,9) cross with EMA200 filter; Bollinger(20,2) close-outside breakout;
Keltner(EMA20 +/- 2 ATR) breakout; ADX>25 with DI cross; Supertrend(10,3) flip; inside-bar breakout in EMA50 direction;
NR7 breakout.
Reversion: RSI(2) <5 / >95 with SMA200 filter; RSI(14) <30 / >70; Bollinger re-entry (close back inside after outside);
z-score of close vs SMA20 beyond +/-2; 3 and 4 down/up closes in a row (daily); IBS < 0.2 / > 0.8 (daily);
Stochastic(14,3) leaving 20/80; fade a candle larger than 2 ATR.
Session (hourly, SL 2 x ATR(14,1H), no TP, time exit): Asian range (00-07 UTC) breakout 07-11 UTC, held to 16 UTC;
London 07:00 candle direction held to 16 UTC; New York fade of the 07-13 UTC move at 13 UTC, held to 20 UTC;
previous-day high/low breakout (held 8h) and fade (held 8h); Monday gap fade (held to 08 UTC).

## Find (2004-2015) - a variant survives only if ALL hold
1. average R > 0 with t-statistic >= 3.0 (strict, because ~100 variants are tried),
2. >= 6 of 10 markets positive, 3. >= 2 of 3 sub-periods positive (2004-07, 2008-11, 2012-15).
The same search on fake random-walk prices must give (almost) no survivors, or the engine is wrong.

## Confirm (2016-2026, never used in the find step) - survivors only
average R > 0 with t >= 2.0, positive in BOTH 2016-2019 and 2020-2026, >= 6 of 10 markets positive.
Anything that passes is reported as "survived" - still a paper-only record first; nothing live changes without the user.

## Results (24 Dec 2026)
Engine checks: matches a plain reference loop exactly; on fake random-walk prices 0 of 90 survive (best t 1.71).
REAL: 90 variants, 40 positive in 2004-2015 before the strict bar, but **0 survive the find step** (best t 2.16 < 3.0)
-> nothing to confirm. Result: no technique passes.

Extra look (NOT part of the pass rule, just to show what the near misses did on 2016-2026):
- D1 Donchian55 (trend exit): find +91.7R t 2.16 -> 2016-26 -58.6R (both parts negative).
- D1 Stochastic 20/80 (with trend exit): find +100R t 1.84 -> 2016-26 +61.0R t 1.18 (2016-19 +55.1, 2020-26 +5.9,
  8/10 markets positive); whole 2004-2026 +161R over ~3,280 trades, avg +0.05R, t 2.14. Most consistent near miss,
  but with 90 variants tried one result around t 2 is expected by chance alone.
- H4 Keltner, H4 Bollinger breakout, D1 Keltner, D1 Donchian55 (reversion exit): all flat or negative in 2016-26.
