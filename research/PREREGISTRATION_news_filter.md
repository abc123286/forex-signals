# News-filter test for Forex signals 2 (order block) and 3 (fair value gap) — rules fixed BEFORE running

Written 2026-12-05, before any result was seen.

## Data
- Prices: research library (hourly, 11 markets), same as the weekly research.
- News: public archive of the Forex Factory calendar (Hugging Face dataset Ehsanrs2/Forex_Factory_Calendar),
  HIGH-impact (red folder) events only, for the 2 currencies of each pair.
  - The archive stores Forex Factory's Tehran wall-clock time (UTC+3:30); summer rows are mislabelled +04:30.
    Real time = wall time − 3:30.
  - Events stored at exactly 00:00 have no time in the archive. They get the official standard release time
    in the issuing country's own time zone (table in research/news_calendar.py); unknown ones (e.g. speeches) are dropped.
  - Check before use: for event names that have both kinds of rows, the table time must match the archive's
    real time (within 15 minutes) for at least 90% of timed rows.
- Test window: setups from 2023-06-01 until 10 days before the archive ends (archive ends early April 2025),
  so roughly 22 months. Trades after the archive ends cannot be tested.

## Strategies (unchanged)
Exactly the live rules: limit order, valid 20 four-hour candles, max hold 30 candles, TP = 2 × actual risk,
SL as defined, one trade per pair taken in fill order, spreads as in the live trackers.
Results shown with cautious counting (as the live tracker) and fair counting.

## Filters tested (decided in advance)
- A. Skip fills near news: if the order would fill in an hour that overlaps 1 hour before to 1 hour after a
  red event for either currency, the order is cancelled (not traded).
- B. Close before news: a trade that is open is closed at the start of the first hour that begins within
  2 hours before a red event (so it is closed 1–2 hours before the news), at that hour's opening price minus spread.
- C. A + B together.
- D. Cancel pending orders that would sit across news: if a red event happens after the setup and before the fill,
  the order is cancelled.

## How a filter "passes"
1. It must improve total R on the strategy's own pairs in BOTH counting methods.
2. It must beat chance:
   - A and D: compared with removing the same number of trades at random (1,000 tries); the filter must beat
     at least 95% of random removals.
   - B (and the B part of C): compared with closing the same trades at a random hour during the trade instead
     (1,000 tries); must beat at least 95%.
3. It must not make the other-pairs check clearly worse (shown for information).
If no filter passes, the live trackers stay as they are (news trades keep the 📰 mark only).
Only one window of ~22 months is available, so even a pass is weaker evidence than the 3.5-year strategy test.

## Second run (2026-12-07 evening, user asked again) — fixed before running
- Window: the whole calendar archive on the 7-year library (Feb 2020 → Mar 2025, `--long`).
- Also with realistic news costs (`--news-cost`): an order that fills within 1 hour of red news for its pair,
  or a stop-loss hit within 1 hour of red news, pays 3 extra spreads (wider spreads / slippage). Take-profit
  exits are limit orders and pay nothing extra. The same filters A–D and the same pass rules apply.
