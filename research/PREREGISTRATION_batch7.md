# Batch 7 — currency momentum ranking + London open breakout — rules fixed BEFORE running (2026-12-17)
Prices: research library, hourly, Feb 2020 → 11 Dec 2026. Halves split at 10 Apr 2023 (first half = the unseen years).
Spreads: the research library's broker spreads. Every test is also run on fake random-walk prices (240 steps/hour).
4 rules are tested, so the pass bar is beating random in ≥ 99.5%.
User preference: every trade has a stop loss. Results in R (1R = the risk of one trade).

## A. Currency momentum (ranking), monthly
8 currencies: USD, EUR, GBP, JPY, AUD, NZD, CAD, CHF, each measured against USD through the 7 USD pairs
(EUR/USD, GBP/USD, AUD/USD, NZD/USD, USD/JPY, USD/CAD, USD/CHF; USD itself = 0).
On the last daily close of each month, rank the 8 currencies by their return over the look-back. BUY the top 2,
SELL the bottom 2, each against USD (a leg is skipped when the currency is USD itself). Entry at the next daily open;
stop = 2.5 × daily ATR(20) from entry; no take profit; close at the last daily close of the next month (or at the stop:
filled at the stop, or at the open if the day opens beyond it). 2 legs long + 2 short each month (fewer if USD ranks there).
- **M1:** look-back 1 month      - **M3:** look-back 3 months
Random benchmark: the 8 currencies ranked in random order each month, 5,000 times (same trade mechanics).
Pass: beats ≥ 99.5% of random runs, positive in both halves.

## B. London open breakout, daily, 10 FX pairs (no gold)
Asian range = high/low of the hourly candles 00:00–06:59 UTC (8am–3pm MYT). From 07:00 to 11:59 UTC, the first
hourly candle that CLOSES above the range high → BUY at the next hour's open (below the low → SELL). Stop = the other
side of the range. Skip the day if the range is wider than 1 × daily ATR(20) or the entry is already more than half a
range beyond the breakout level. Close at 16:00 UTC (midnight MYT) if neither SL nor TP is hit. One trade per pair per day.
Hourly path; if one hour touches SL and TP, count the stop.
- **L1:** take profit 1R      - **L2:** take profit 2R
Random benchmark: coin-flip direction on the same days and times (the opposite trade properly simulated with its own
SL/TP), 5,000 times. Pass: beats ≥ 99.5%, positive in both halves, positive in ≥ 6 of 10 pairs.

Nothing live changes unless something passes and the user approves.

## Result (2026-12-17): all 4 FAIL
M1 −7.5R (beats random 21%), M3 +10.1R over 273 trades (beats random 63%, both halves slightly positive).
L1 −187.3R and L2 −100.0R over 9,778 trades (3/10 and 4/10 pairs positive); breakout direction beat the coin flip
(~99%) but still lost after spreads — the break carries a little information, not enough to pay the costs.
Fake prices: London −577 / −463R (≈ random, as expected). Fake M3 showed +55R / 98.4%, i.e. the monthly random benchmark
is noisy with only ~80 months — another reason not to trust the real M3's small +10R.
