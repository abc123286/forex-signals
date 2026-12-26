# Batch 18 - four untested forex ideas (written 26 Dec 2026, BEFORE running)

Data: batch 16's 10 markets, hourly 2004 -> Dec 2026 (MT5 history + our library), turned into daily candles
(21:00 UTC days). Find = 2004-2015, confirm = 2016-2026 (never used for any choice). Costs = user's spreads.
Fake random-walk prices must give (almost) no survivors.

## 1. Currency strength ranking (cross-sectional momentum)  - 4 variants
8 currencies (USD, EUR, GBP, JPY, AUD, NZD, CAD, CHF), each priced in USD from the USD pairs.
At each month's last daily close, rank by return over the past 1, 3, 6 or 12 months (= 4 variants);
hold for the next month: long the top 2, short the bottom 2 (equal weight). Monthly return after a cost of
0.02% a month (full turnover of both sides).
Find: average monthly return > 0 with t >= 3.0 and >= 2 of 3 sub-periods (2004-07, 2008-11, 2012-15) positive.
Confirm: t >= 2.0 and both 2016-19 and 2020-26 positive.

## 2. Pairs trading (mean reversion of a spread)  - 6 variants
Pairs: AUD/USD vs NZD/USD; EUR/USD vs GBP/USD; EUR/USD vs USD/CHF (CHF priced in USD).
Spread = log(A) - b*log(B), b = 120-day rolling regression (known at the time). z = (spread - 60-day mean)/60-day sd.
Enter when |z| > 2.0 or > 2.5 (2 variants per pair): sell the rich leg, buy the cheap leg, equal notional.
Exit when |z| < 0.5, or |z| > 4 (stop), or after 20 days. Result per trade in % (both legs' spreads paid).
Find: average trade > 0 with t >= 3.0 and >= 2 of 3 sub-periods positive. Confirm: t >= 2.0 and both confirm parts positive.

## 3. Calendar patterns  - day-of-week (10 markets x 5 days) and month-of-year (10 x 12)
In the find years, a (market, weekday) or (market, month) cell is "selected" if its average return has t >= 3.5
(strict because 170 cells are scanned). Selected cells are traded in the confirm years in the found direction
(weekday: that day's open -> close; month: that month's first open -> last close), paying the spread.
Pass: all selected cells together positive in confirm with t >= 2.0 and both confirm parts positive.
If no cell is selected, the idea fails.

## 4. Machine learning (gradient boosting, one pooled model for the 10 markets)  - 2 variants
Features per market-day (all known at that day's close): returns over 1, 5, 20, 60 days and distance from the
50/200-day average (each divided by 20-day volatility), 20-day volatility vs its 1-year average, RSI(14),
day of week, month. Target: sign of the next 1-day (variant a) or next 5-day (variant b) return.
Model: sklearn HistGradientBoostingClassifier, fixed settings (max_depth 3, 200 iterations, learning rate 0.05),
no tuning. Trade: long if P(up) > 0.55, short if < 0.45, hold 1 day (a) or 5 days (b, non-overlapping per market).
Find: train on 2004-2010, trade 2011-2015: average trade > 0 with t >= 3.0 and >= 6 of 10 markets positive.
Confirm: walk-forward - for each year 2016..2026 retrain on all years before it, trade that year:
t >= 2.0, both 2016-19 and 2020-26 positive, >= 6 of 10 markets positive.

Nothing live changes without the user.

## Results (26 Dec 2026) - all FAIL
Engine check: fake random-walk prices -> nothing passes (1 calendar cell selected by chance, failed confirm).
1. Currency strength ranking: no variant survives find (best 3m: +31.7% over 2004-15, t 0.83). All 4 LOST in 2016-26
   (-18% to -43% total; both confirm parts negative for every variant).
2. Pairs trading: none survives find. Closest: AUD vs NZD z>2.0 - 2004-15 +49.5% over 60 trades, t 2.90 (bar 3.0),
   all 3 sub-periods positive; 2016-26 +8.7% over 51 trades, t 0.80 (2016-19 +8.9, 2020-26 -0.2). All 6 variants were
   slightly positive in 2016-26 (+3.5% to +11.2%, t 0.5-1.4) - small and not reliable; about 5 trades a year.
3. Calendar: 170 cells scanned, none reached t 3.5 in 2004-15 -> nothing to trade.
4. Machine learning: 1-day model 2011-15 +12.3% (t 0.71) -> walk-forward 2016-26 -10.9%; 5-day model +57.3% (t 0.93)
   -> 2016-26 -4.7%. No signal beyond chance.
