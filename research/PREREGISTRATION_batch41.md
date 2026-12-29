# Batch 41 - Signal 3 combined with filters (written 29 Dec 2026, BEFORE running)
Base: Signal 3 exactly as live (checked in batch 40 against its record: 3,275 trades, +0.048R), 10 markets,
21:00-UTC daily bars from research/data/combined (2004-2026), batch-16 spreads. Run as one portfolio in time order.
Variations (fixed now):
 V1 Trend filter: BUY only if the signal day's close > its 200-day simple average; SELL only if below.
 V2 No same-currency overlap: skip a new signal if any currency in it (USD, EUR, JPY, GBP, AUD, NZD, CAD, CHF,
    XAU) is already in an open Signal 3 trade.
 V3 Break-even: once a day's high (BUY) / low (SELL) reaches entry +/- 1R (1.5 ATR), the stop moves to entry from
    the NEXT day (same-day order is unknown, so no same-day move). Target and 20-day exit unchanged.
 V4a Calm only: trade only if ATR(14) / ATR(100) < 1.0 on the signal day.
 V4b Volatile only: trade only if ATR(14) / ATR(100) >= 1.0.
Measures: average R per trade, total R, t, worst drawdown of the summed R curve, longest losing streak.
Stage 1 (FIND 2004-2014): a variation goes forward only if its average R per trade beats the base's AND its
total-R drawdown is not worse than the base's by more than 10%.
Stage 2 (CONFIRM 2015-2026): it passes only if it again beats the base's average R per trade, its drawdown is not
worse than the base's, and its own average R is positive.
5 variations are tested, so one passing by luck is possible; stage 2 is the guard.
Nothing live changes unless something passes AND the user approves.
