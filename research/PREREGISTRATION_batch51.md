# Batch 51 - six untested ideas (user: "test all of them"), written 30 Dec 2026 BEFORE running
Markets: the usual 10. Bars from research/data/combined 1h (2004-2026): 1h, 4h (resampled), daily (17:00 New York).
Find 2004-2014, confirm 2015-2026. Entry at the signal bar's close, spread charged per trade, scored in R = profit / ATR(14)
at entry. "Stop-and-reverse" = always in the market, flip on the opposite signal.
Pass (per idea x timeframe): 2015-26 pooled t >= 2, positive on >= 6 of 10 markets, positive 2004-14; then a random-timing
control (same number of trades, random entry bars, same holding rule, 200 runs) must be beaten by 95%.
~15 tests, so one lucky pass is possible.

1. UT Bot Alerts (TradingView, defaults key 1, ATR 10): ATR trailing stop
   if close>stop[1] and close[1]>stop[1]: stop=max(stop[1], close-1*ATR); elif close<stop[1] and close[1]<stop[1]:
   stop=min(stop[1], close+1*ATR); elif close>stop[1]: stop=close-ATR else stop=close+ATR. BUY when close crosses above
   the stop, SELL when it crosses below. Stop-and-reverse. 1h, 4h, daily.
2. Range Filter (DonovanWall, defaults period 100, multiplier 3): smooth range = EMA(EMA(|close-close[1]|,100),199)*3;
   filter = close>filt[1] ? max(filt[1], close-r) : min(filt[1], close+r); BUY when close>filter while the filter is
   rising (first bar of that state), SELL mirror. Stop-and-reverse. 1h, 4h, daily.
3. Jesse example strategies (github jesse-ai/example-strategies, untested ones, own default settings and timeframes).
   Forex has no built-in upward drift, so each is judged on a BOTH-SIDES version (the long rules plus their mirror for
   shorts); the long-only original is reported too.
   a KDJ (daily): long when J > K and J > D [the code's "(K and D)" evaluates to D]; stop 2 ATR; exit when in profit and
      J falls, or when J < D.
   b MACD_EMA (1h): long when close > EMA100 and MACD > signal (12/26/9); exit when MACD < signal and close < EMA100.
   c MAGen (4h; no timeframe given): fast/slow linear-regression MAs 5/20 (Jesse ma type 11, assumed linear regression)
      cross with ADX(8) > 13; SL 2 ATR(32), TP 5 ATR(32); exit when the MAs are crossed back and ADX(8) < 15.
   d IFR2 (1h): RSI(2) < 10 while close above Ichimoku cloud (20/30/120/60) and HT trend mode = 1; exit when close >
      the high of the previous 2 candles.
   e TradingView RSI (1h): RSI(5) crosses above 35 -> long; exit when RSI(5) crosses below 75 or below 10; the original
      5% stop / 10% target is a crypto setting, so forex version uses SL 1.5 ATR / TP 3 ATR.
4. Hurst regime switch (daily): Hurst exponent of log close over the last 100 days (slope of log std of lagged
   differences, lags 2-20). H > 0.55 -> trend mode: side = sign(close - close 20 days ago); H < 0.45 -> bounce mode:
   side = -sign(close - close 5 days ago); in between no trade. Hold 5 days, one trade at a time.
5. Kalman filter trend (4h, daily): local level + slope on log close; measurement noise R = variance of 1-bar log
   returns over the first 500 bars, Q = diag(R*1e-2, R*1e-4). Side = sign(slope); stop-and-reverse on a sign change.
6. New York open range breakout (5-min data 2014-2026, find 2014-2019 / confirm 2020-2026): range = 9:30-9:45 New York;
   after 9:45 the first 5-min close above the range high -> BUY (below the low -> SELL); SL = other side of the range;
   TP 2R; exit 16:00 New York. One trade per day. Scored in R = profit / risk.

## Results (30 Dec 2026)
All fail except one: UT Bot 1h -8,044R / 4h -569R / daily -86R; Range Filter 1h -1,501R / 4h -202R / daily -233R;
Hurst switch -73R; Kalman 4h -255R / daily -171R; NY open range breakout -1,136R (2020-26, 0/10 markets);
Jesse: KDJ both +91R (t 0.94), MACD_EMA both -1,210R, MAGen both +252R (t 1.03), TV RSI both -4,650R.
PASS (formal rule): Jesse IFR2 both sides, 1h: 2004-14 +1,023R, 2015-26 +566R (t 2.66, 66% wins, 8/10 markets).
 Checks: random-timing control +1,589R vs random median -722R (beats 100% of 200) - passes.
         skipping entries 16:00-18:00 New York (rollover): still passes (+970R / +441R, t 2.13).
         DOUBLE spread: 2015-26 -211R (t -0.99) - fails; the edge is about the size of one spread.
         Year by year: strong 2005-2018; 2019-2026 total about -12R (8 years flat). Long-only version: 2015-26 +93R (t 0.59).
 Verdict: formally passes, but thin (gone at 2x costs) and flat since 2019 - not good enough for a live signal.
 Candidate for a quiet record-only forward test at most.
