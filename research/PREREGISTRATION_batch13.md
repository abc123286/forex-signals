# Batch 13 - calendar/time patterns never tested before (written 24 Dec 2026, BEFORE running)
Data: research library, hourly, Feb 2020 -> Dec 2026. Results in pips after spread. Holidays ignored.

## J. Gotobi days (Japanese companies buy USD for the Tokyo 9:55am fix on the 5th/10th/15th/20th/25th/last day)
On each gotobi day (if it falls on Sat/Sun -> the Friday before): BUY USD/JPY at the 22:00 UTC open the evening
before (7am Tokyo), close at the 01:00 UTC open (10am Tokyo, just after the fix). Spread 1.2 pips (Asian morning).
Pass: average beats >= 99.5% of 2,000 random sets of the same number of ordinary weekdays (same hours, same BUY),
total positive in both halves.

## I. Intraday "home hours" pattern (Breedon & Ranaldo: currencies tend to fall during their own working hours)
EUR/USD and GBP/USD every weekday: SELL at 07:00 UTC open, close at 12:00 UTC open (European hours);
BUY at 13:00 UTC open, close at 20:00 UTC open (US hours). Spreads 0.7 / 0.8 pips.
Pass: beats >= 99.5% of 400 coin-flip-direction runs, positive in both halves, both pairs positive.

## G. Gold overnight drift (gold tends to rise in Asian hours and fall around the London fix)
BUY gold at 23:00 UTC open (Sun-Thu nights), close at 07:00 UTC open next day. Spread $0.30 (3 pips, wider at night).
Pass: beats >= 99.5% of 400 coin-flip runs, positive in both halves.

Anything that passes becomes a quiet paper record first; nothing live changes without the user's approval.

## Results (24 Dec 2026) - all FAIL
- J gotobi: 476 trades, -645 pips (avg -1.36 vs ordinary days -0.81), halves +281 / -926, beats random 25.9% -> FAIL
- I home hours: 7,031 trades, +2,165 pips before spread but -3,109 after; halves -521 / -2,588, beats coin flip 76.8% -> FAIL
- G gold overnight: 1,772 trades, +11,387 pips (about +$1,139 at 0.01 lot), but first half -10 pips, second half +11,396;
  beats coin flip 98.0% (needs 99.5%) -> FAIL (near miss). Most of it is gold's big 2024-26 rise, which an always-BUY rule
  catches at any hour; the older half (2020-mid 2023) made nothing.
