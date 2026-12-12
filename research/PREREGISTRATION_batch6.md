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

## Batch 6b — C3 with stop loss / take profit (rules fixed BEFORE running, 2026-12-10, user asked for SL/TP)
Same C3 signal and same Monday 00:00 UTC entry. Stop = k × daily ATR(20) from entry; R = that distance.
Hourly prices decide the path: the stop fills at its level (or at the hour's open if price opened beyond it);
the TP fills at its level; if one hour touches both, count it as a STOP (cautious). Any trade still open at
the next Monday 00:00 UTC open is closed there. Spread is paid on every trade (in R).
- **K1:** SL 1.5 ATR, TP 3 ATR (2R)      - **K2:** SL 1.5 ATR, no TP (close Monday)
- **K3:** SL 2 ATR, TP 4 ATR (2R)        - **K4:** SL 2 ATR, no TP (close Monday)
Pass (all required): beats ≥ 99.5% of BOTH random benchmarks — (a) coin-flip direction per trade, with the
opposite trade properly simulated with its own SL/TP; (b) the same signals shifted in time by one random offset
shared by all markets (keeps the USD link) — positive in both halves, positive in ≥ 5 of 8 markets.
Also run on fake random-walk prices. Nothing live changes unless one passes and the user approves.

### 6b result (2026-12-10)
K1 (SL 1.5 ATR, TP 2R) PASSED the written bar: +59.8R / 636 trades, 50.9% wins, coin 99.8%, time-shift 99.7%,
6/8 markets, halves +1.7 / +58.2. K2–K4 failed. Fake prices: all four ≈ 0, none passed.
Extra check after the run (not in the rule): a week-long hold pays overnight swap, which the test left out.
Adding 3 / 5 / 8 extra pips per trade (gold 1.5 / 2.5 / 4 $) → +38.1 / +23.7 / +2.0R, and the 2021–Apr 2023
half turns NEGATIVE (−4.8 / −9.2 / −15.7). So after realistic holding costs K1 no longer passes.
Verdict: not proven; forward-track only if the user wants.

## Batch 6d — signal 2 (weekly COT) with a news rule — rules fixed BEFORE running (2026-12-12, user asked)
Base = live signal 2: C3 signal, 7 pairs (no gold), entry Monday 00:00 UTC, SL 1.5 ATR, TP 2R, close Friday 15:00 UTC.
News = research/ff_calendar_high.csv.gz (high impact), which only runs to early Apr 2025, so the window is all
signal-2 trades starting Feb 2021 → 24 Mar 2025. Halves split at 1 Apr 2023.
- **N1:** close the trade at the open of the hour that starts 1 hour before ANY red news for either currency of
  the pair (e.g. USD or CHF for USD/CHF), if that comes before SL/TP/Friday.
- **N2:** same, but only for central-bank rate decisions (Fed, ECB, BoE, BoJ, SNB, RBA, RBNZ, BoC).
Compared trade-by-trade with the base on the same trades. Pass (all): total R higher than base; paired bootstrap
(5,000 resamples of the per-trade differences) shows an improvement in ≥ 99%; the improvement is positive in both halves.
### 6d result (2026-12-12): both FAIL — news rules made signal 2 worse
391 trades (Jan 2021 → Mar 2025), base +42.8R (51.9% wins). N1 (any red news): −4.9R (−47.7R vs base, 350 of 391
trades cut short, worse in both halves). N2 (central-bank decisions): +29.7R (−13.1R vs base, worse in both halves).
Fake prices: no systematic effect. Decision: no change to signal 2.
