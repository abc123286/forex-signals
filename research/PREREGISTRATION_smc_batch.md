# Pre-registration: "smart money" batch test (written 4 Dec 2026, before any data was looked at)

These rules are fixed **before** the price data is downloaded. They will not be changed after
seeing results. Anything changed later must be written in a "Changes" section with the reason.

## Data and markets
- Hourly prices (Twelve Data), fake weekend quotes removed, turned into 4-hour candles (same way as the live bot).
- 10 currency pairs: EUR/USD, GBP/USD, USD/JPY, AUD/USD, NZD/USD, USD/CAD, USD/CHF, EUR/JPY, GBP/JPY, EUR/GBP. Gold is not included.
- Spreads: the user's broker figures where known (EUR/USD 0.7, GBP/USD 0.8, USD/JPY 0.8, AUD/USD 0.6 pips), typical low-spread estimates for the rest (NZD/USD, USD/CAD, USD/CHF, EUR/GBP 1.0; EUR/JPY 1.2; GBP/JPY 1.8). No commission.
- **Hidden final-exam period:** the last 6 months (from 4 Jun 2026). It is NOT used to judge the ideas. Only ideas that pass on the earlier data get one final check on it.

## Common trade handling
- ATR = 14-candle Average True Range on 4H candles.
- Limit entries: the order is valid for the next 20 four-hour candles; fills are checked on hourly candles inside the 4H candle. If price opens past the order, the fill is at that open.
- Exits: SL / TP checked on hourly candles after the fill. Two versions are reported: "cautious" (a stop touch in the fill hour counts as a loss) and "fair" (no exit counted in the fill hour, for the real method and the random comparison alike). The fair version is used for the pass/fail bar, the cautious one is shown next to it.
- Max holding time 30 four-hour candles, then close at that candle's close. One trade at a time per pair and idea.
- TP = 2 x the risk for every idea.

## The five ideas
1. **Fair value gap (FVG)** - three candles where candle 2's body is bigger than 1 ATR and candle 1's high is below candle 3's low (bullish gap; bearish: mirror). The gap must be at least 0.3 ATR. BUY limit at the top of the gap (candle 3's low); SL = bottom of the gap (candle 1's high) - 0.25 ATR.
2. **Liquidity sweep** - a candle whose high goes above the highest high of the previous 20 candles but closes back below that level -> SELL at the next candle's open (BUY: mirror at the 20-candle low). SL = that candle's high + 0.1 ATR.
3. **Break-of-structure retest** - a candle closes above the highest high of the previous 20 candles -> BUY limit at that broken level (the retest). SL = level - 1 ATR. (SELL: mirror at the 20-candle low.)
4. **Supply/demand zone** - a "base" of 1 to 3 small candles (each body below 0.5 ATR) followed by a candle with a body above 1.5 ATR. Demand zone = high-to-low range of the base. BUY limit at the top of the zone, SL = bottom of the zone - 0.25 ATR. (Supply: mirror.)
5. **Order block + daily trend** - exactly the live demo order-block rules, but only BUY setups when the previous completed day's close is above the daily 50-day EMA, and only SELL setups when below.

## Pass bar (all on the data BEFORE the hidden 6 months)
1. Profit after costs in both the older and the newer half of the trades.
2. Beats at least 99.5% of 1,000 random tests (same entry times and SL/TP sizes, coin-flip direction).
3. Profitable on at least 6 of the 10 pairs.
Then the final exam: still profitable on the hidden last 6 months.

## Also checked for the existing order block (health checks, not new ideas)
- TP 1.5R and 2.5R instead of 2R; wait 10 and 30 candles instead of 20; stop buffer 0 and 0.5 ATR instead of 0.25.
- Spreads 1.5x and 2x.
- Worst losing streak and worst drop in a 1,000-run reshuffle of its trades.
A real edge should stay positive in most of these variations.

## Changes (written 5 Dec 2026, after building the test, before final reporting)
- Random comparison changed to the standard "same trades, coin-flip direction" version. The first
  version let random traders take a different number of trades (more spreads), which flattered
  ideas with many back-to-back setups. Applied to all ideas equally.
- Fake-data check found that idea 3 (break-of-structure retest) also "beats random" on pure random
  prices, every time. Its results are therefore NOT trusted and it is excluded from the verdict.
- (5 Dec 2026, later) Overlapping pending orders on the same pair are now handled in the order they
  FILL (whichever order fills first is the trade), not the order the setups appeared. The first
  version could count a trade that, in a real account, would have been blocked by an earlier fill.
  With this realistic rule the fair value gap NO LONGER PASSES (fair +48R over 2,128 trades, beats
  random 86%, 5/10 pairs). The same fix is used in the live demo tracker.
