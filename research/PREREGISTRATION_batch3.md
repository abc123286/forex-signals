# Batch 3 — 8 more ideas, rules fixed BEFORE running (2026-12-07)

Data: research price library (hourly, Apr 2023 → Dec 2026). Same engine and spreads as before
(gold spread $0.18 = 1.8 pips). Results in both counting methods; "fair" decides pass for new stand-alone
strategies (as in earlier batches) and cautious must also be positive. Hidden period from 4 Jun 2026 is shown
separately for stand-alone strategies. Everything is also run on fake random-walk prices; anything that passes
there means the test is flawed.

1. OB and FVG on gold (XAU/USD, 4H, live rules). Pass: both halves before the hidden period > 0 and beats
   coin-flip direction on the same trades ≥ 99.5%.
2. OB and FVG on other charts: 1-hour and daily candles, 10 FX pairs, same rules counted in candles
   (order valid 20 candles, max hold 30 candles). Pass: earlier batch bar (both halves > 0, beats coin flip
   ≥ 99.5%, ≥ 6 of 10 pairs positive).
3. TP size: 1.5R and 3R instead of 2R, on OB's 3 pairs and FVG's 4 pairs. Pass: higher total R in both counting
   methods, higher in both halves, and per-trade improvement positive in ≥ 99% of 1,000 bootstrap resamples.
4. Shorter order expiry: 6 four-hour candles (1 day) instead of 20. Pass: beats removing the same number of
   filled trades at random in ≥ 99% of 1,000 tries (both counting methods) and above the random median in both halves.
5. AUD/USD vs NZD/USD "move together" trade (4H closes): gap = ln(AUD/USD) − ln(NZD/USD); z-score against the
   previous 120 candles. |z| ≥ 2 → buy the cheap one and sell the expensive one (equal size) at the next candle;
   exit when z crosses 0, stop if |z| ≥ 3.5, or after 30 candles. Costs: both pairs' spreads. One trade at a time.
   Result in % of the trade size. Pass: both halves > 0 and beats the opposite-direction version ≥ 99.5%.
6. Tokyo breakout on USD/JPY, EUR/JPY, GBP/JPY: range = high/low of 00:00–03:00 UTC (8–11am MYT) on weekdays.
   From 03:00 to 12:00 UTC the first break of the range is traded (skip the day if one hour breaks both sides);
   stop at the other side of the range, TP 2R, close at 20:00 UTC if still open. Pass: both halves > 0, beats coin
   flip ≥ 99.5%, ≥ 2 of 3 pairs positive.
7. Day of week (OB and FVG): skip setups made on Monday; skip setups made on Friday (UTC). Pass: same bar as the
   other filters (beats random removal ≥ 99% both counting methods, both halves above the random median).
8. All 3 systems together (main bot Focused + OB + FVG, cautious counting): worst losing stretch, longest losing
   streak (actual and 1,000 shuffled orders), and what that means for a $300 account at 0.5% / 1% / 2% risk per
   trade, plus the dollar risk of the smallest lot (0.01) at typical stop sizes. Information only, no pass/fail.

Nothing live changes unless something passes and the user approves.

## Change made during testing (recorded honestly)
- The first fake-price check used 12 random steps per hour. On those fake prices the Tokyo breakout "passed"
  (+124R, beats 100%), which is impossible on random prices. Cause: with only 12 steps the fake price jumps over
  the breakout level, but the test fills the stop order exactly at the level, a free advantage. With 60 or 240
  steps per hour the advantage disappears (−99R / −102R). The fake check now uses 60 steps for all tests
  (both batches re-run). On real prices the same effect exists as slippage on breakout orders, so a real
  breakout result is slightly optimistic.
- The Tokyo breakout test also filled stop orders exactly at the range edge. On fake prices that still gave a
  false "pass" at 60 steps (+29R, beats 99.9%), so the breakout is now entered at the NEXT hour's open (a market
  order after the break is seen); with that, the fake-price result is −105R / −113R (no pass). Real prices are
  reported with this corrected rule (the original rule is shown for information only).
- A moved stop (breakeven) that is already behind price at an hour's open now fills at that open, not at the
  stop level. With 60 steps, breakeven still looked better on fake prices for the order block; at 240 steps the
  difference disappears (+3.7R, noise), so the fake check uses 240 steps per hour from now on.
