# Batch 9 — six popular retail strategies — rules fixed BEFORE running (2026-12-17)
Data: research library hourly, Feb 2020 → 11 Dec 2026, 10 FX pairs (no gold). Halves split at 10 Apr 2023.
Every trade has a stop loss. Results in R after the library spreads. Also run on fake random-walk prices.
6 pass/fail rules → pass bar: beat coin-flip direction ≥ 99.5%, both halves positive, ≥ 6 of 10 pairs positive.
Coin flip: for G/P1/P2 the opposite trade is simulated with its own mirrored SL/TP; for I/M/S (exit on an opposite
signal) the opposite trade exits at the same time and price.

- **G. Monday gap fill (hourly).** Gap = first hourly open after the weekend − Friday's last hourly close. If the gap is
  ≥ 0.25 × daily ATR(20): trade back toward Friday's close at the open of the SECOND hour after the reopen;
  TP = Friday's close; SL = same distance on the other side (1:1); close at Monday 12:00 UTC if neither hit.
  Skip if the second-hour open is already past Friday's close.
- **P1. Pin bar (daily).** Bullish: lower wick ≥ 2/3 of the candle's range, open and close in the top third, range
  ≥ 0.8 × ATR(20). Bearish mirrored. Entry next daily open; SL beyond the wick tip; TP 2R; close at the 5th daily
  close if neither hit (daily path; stop first if both on one day).
- **P2. Inside bar breakout (daily + hourly).** Day inside the previous day's range ("mother"). In the next 3 days,
  the first hourly close above the mother high → BUY at the next hour's open (below the low → SELL); SL = other side of
  the mother; TP 2R; close after 3 days. Skip if both sides break in one hour or the entry is more than half the
  mother's range beyond the level.
- **I. Ichimoku (daily, 9/26/52).** BUY when Tenkan crosses above Kijun and the close is above the cloud; SELL mirrored.
  Entry next open; exit at the next open after the opposite cross or a close back into the cloud; stop 2.5 × ATR(20).
- **M. MACD (12/26/9) with EMA 200 filter (4-hour).** BUY when MACD crosses above its signal line and the close is above
  EMA 200; SELL mirrored. Entry next open; exit at the next open after the opposite cross; stop 2 × ATR(14);
  closed after 30 candles at most.
- **S. Supertrend (10, 3) (4-hour).** Flip up → BUY at the next open, flip down → SELL; stop = the Supertrend line at
  entry (intrabar); exit at the next open after the opposite flip.
- **Y. Year-end USD (information only, not pass/fail).** Sell USD against the 7 other majors from the 15 Dec daily open
  to the 31 Dec close, 2020-2025.

Nothing live changes unless something passes and the user approves.

## Result (2026-12-17): all 6 FAIL
G gap fill −36.8R (538 trades, beats 78%); P1 pin bar −63.2R (beats 4%); P2 inside bar −91.4R; I Ichimoku −8.2R
(2023-26 −16.9); M MACD+EMA200 −39.1R (3,775 trades); S Supertrend −132.0R. Y year-end USD (info): average USD move
from 15 to 31 Dec, + = weaker: 2020 +0.97%, 2021 +1.27%, 2022 −0.25%, 2023 +1.25%, 2024 −1.59%, 2025 +0.22% — no
reliable pattern. Fake prices: nothing passed (gap fill had no trades: fake prices have no weekend gaps).
