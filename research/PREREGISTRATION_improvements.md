# Improvement ideas batch — rules fixed BEFORE running (2026-12-07)

Data: research price library (hourly, 2023-04 → 2026-12), 4-hour candles built from it.
Systems improved: Forex signals 2 (order block: EUR/USD, GBP/USD, USD/JPY) and Forex signals 3
(fair value gap: GBP/USD, USD/CAD, NZD/USD, EUR/GBP), exact live rules and spreads, one trade per pair in fill order.
Every result in both counting methods (cautious = live tracker; fair = fill hour not used).
Because ~12 things are tested at once, the bar is 99% (not 95%) to limit lucky passes.

## A. Filters (remove some setups; the rest are traded exactly as now)
1a. FVG inside an order block: keep a fair-value-gap setup only if an order-block setup in the same direction
    was found in the previous 20 four-hour candles (or the same candle) and the FVG entry price is inside that
    order block candle's range.
1b. Order block with a gap: keep an order-block setup only if a fair-value-gap setup in the same direction
    appears within 2 candles of it.
3.  Volatility: keep a setup only if ATR(14) at the setup is between 0.7× and 1.5× its median over the previous
    100 four-hour candles.
4.  Session: keep a setup only if its 4H candle closes at 00, 04 or 08 UTC (8am / 12pm / 4pm Malaysia time).
5.  Daily trend: keep a setup only if the previous day's close is on the trade's side of the daily EMA(50)
    (tested for the fair value gap; order block repeated for reference).
Pass (all needed): (i) the filter beats removing the same number of setups at random in ≥ 99% of 1,000 tries,
in BOTH counting methods; (ii) it beats the random median in BOTH halves of the period; (iii) the same filter
does NOT pass on fake random-walk prices (otherwise the test itself is biased).

## B. Trade management (same entries, different exits)
2a. Breakeven: once price reaches +1R, the stop moves to the entry price (exit there costs only the spread).
2b. Half profit: close half at +1R, move the stop on the other half to entry, TP stays at 2R.
Within one hourly candle the worse outcome is assumed (stop before target). Changes start from the next hour.
Pass: total R higher in both counting methods; the per-trade improvement is positive in ≥ 99% of 1,000
bootstrap resamples; better in both halves; and not "passing" on fake random-walk prices.

## C. New indicators (stand-alone strategies, 10 FX pairs, 4H candles, TP = 2R, entry at the next candle's open)
6a. RSI divergence: two swing lows (each the lowest low of 3 candles either side) 5–30 candles apart, the second
    lower in price but with higher RSI(14), second RSI < 40 → BUY after the swing is confirmed (3 candles later);
    stop 0.25 ATR below the second low. Mirror for SELL (swing highs, RSI > 60).
6b. Bollinger bounce: Bollinger Bands (20, 2) on closes, ADX(14) < 20 (quiet market); previous candle closed
    outside the lower band and this candle closes back inside → BUY; stop 0.25 ATR below the lower of the two
    candles' lows. Mirror for SELL.
Pass: same bar as earlier batches — profitable in both halves before the hidden period (from 4 Jun 2026),
beats coin-flip direction on the same trades ≥ 99.5%, ≥ 6 of 10 pairs positive; hidden period shown after.
And it must not pass on fake random-walk prices.

## Fake-price check
Fake hourly prices: same timestamps and the same hour-by-hour volatility as the real data, but random direction
(each hour built from 12 random sub-steps, so highs/lows come from a real path). No method can have a real edge
there, so anything that "passes" on fake data means the test is flawed and the real result is not trusted.

Nothing live changes unless something passes and the user approves.
