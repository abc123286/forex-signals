# Batch 6 — retail sentiment, COT positioning, Turtle breakout — rules fixed BEFORE running (2026-12-10)

Prices: research library, hourly, Feb 2020 → Dec 2026, built into daily candles (00:00 UTC days).
Halves: before / after 10 Apr 2023 (the before-half is the "unseen years" the strategies were never tuned on).
Every test is also run on fake random-walk prices (240 steps an hour); a "pass" there means the test is flawed.
7 rules are tested, so the pass bar is the strict one: beat random ≥ 99.5%.

## Positioning data (free, CFTC Commitments of Traders, Legacy futures-only, weekly)
Large speculators = "non-commercial"; small traders = "non-reportable" (our stand-in for retail traders,
since free history of broker sentiment does not exist). Net % = (long − short) / open interest.
Data is "as of" Tuesday but published Friday afternoon US time, so a trade can only start at the
**Monday 00:00 UTC open after the release** (Tuesday + 6 days) and is held one week to the next Monday open.
Markets: EUR/USD, GBP/USD, AUD/USD, NZD/USD (follow the currency), USD/JPY, USD/CAD, USD/CHF (reversed),
gold (XAU). Result per week in daily-ATR(20) units, after the spread (my broker's: EUR/USD 0.7, GBP/USD 0.8,
USD/JPY 0.8, AUD/USD 0.6, others as in the research library).

- **S1 retail contrarian (level):** trade AGAINST the small traders' net position (they are net long → sell).
- **S2 retail contrarian (change):** trade against the 4-week change of the small traders' net %.
- **C1 big-trader follow (level):** trade WITH the large speculators' net position.
- **C2 big-trader follow (change):** trade with the 4-week change of large speculators' net %.
- **C3 crowded-fade (the popular rule):** only when large speculators' net % is in the top or bottom 10% of
  its previous 156 weeks (3 years), trade AGAINST them; otherwise no trade.

Random benchmark: the same weeks and markets, direction set by a fair coin, 5,000 times.
Pass: beats ≥ 99.5% of coin runs, positive in both halves, positive in ≥ 5 of 8 markets.

## Turtle / Donchian breakout (daily candles, 10 FX pairs + gold)
- **T1 (System 1):** close above the highest high of the previous 20 days → BUY at the next day's open
  (close below the 20-day low → SELL). Exit at the next open after a close beyond the opposite 10-day channel,
  or the initial stop of 2 × ATR(20) from entry (stop filled at the stop level, or at the open if the day
  opens beyond it). One trade per market at a time.
- **T2 (System 2):** same with a 55-day entry channel and 20-day exit channel.
Result in R (risk = 2 × ATR) after the spread. Random benchmark: coin-flip direction on the same entry/exit
times (the opposite trade, approximated as the mirrored price path), 5,000 times.
Pass: beats ≥ 99.5%, positive in both halves, positive in ≥ 6 of 11 markets.

Nothing live changes unless something passes and the user approves.

## Extra checks added AFTER the run (not part of the pass rule; recorded for honesty)
C3 met the pass bar exactly (99.5%). Because the 8 markets share the US dollar, a per-trade coin flip can be
too easy, so two stricter benchmarks were added: (a) the same C3 signals shifted in time by one random offset
for all markets (keeps streaks and cross-market links): beats 98.8%; (b) one coin per week shared by all markets:
beats 98.9%. Both just BELOW 99.5%. All 12 nearby settings (extreme 5–20%, look-back 2–5 years) stayed positive;
2-week hold +190.9, starting one day later +94.4. C3 needs 3 years of history, so its "unseen" part only covers
2021 → Apr 2023 (+16.2; 2022 was −7.1). Verdict: borderline / promising, NOT proven → forward-track only.
