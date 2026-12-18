# Batch 11 — five more day-trading ideas — rules fixed BEFORE running (2026-12-18)
Data: research library hourly, Feb 2020 → Dec 2026, 10 FX pairs (no gold) unless stated. Halves split 10 Apr 2023.
Every trade has a stop. Results in R after library spreads. Also run on fake random-walk prices.
5 rules → pass: beats coin flip ≥ 99.5% (opposite trade with its own mirrored SL/TP), both halves positive,
positive in more than half of the markets. "Daily ATR" = ATR(20) of daily candles up to the previous day.

- **N. New York open breakout.** Range = the 13:00-13:59 UTC hourly candle. From 14:00 to 17:59 UTC, the first hourly
  close beyond the range → enter at the next hour's open; SL = other side of the range; TP 1.5R; close at 20:00 UTC.
  Skip if the range is wider than 0.6 × daily ATR or the entry is more than half a range past the level.
- **RN. Round-number rejection.** Levels every 100 pips (1.0900, 1.1000…; 150.00, 151.00… for JPY pairs). An hourly
  candle whose high reaches a level from below and closes back below it (previous close at least 20 pips below) → SELL
  at the next open; SL = that candle's high + 0.1 × daily ATR; TP 1.5R; close after 24 hours. Mirrored for BUY at a level
  touched from above. One trade per pair at a time.
- **TS. Previous-day high/low sweep ("turtle soup").** During a UTC day, after price trades above the previous day's
  high, the first hourly close back below that high (within 3 hours of the poke) → SELL at the next open; SL = highest
  high since the poke + 0.1 × daily ATR; TP 2R; close at 21:00 UTC. Mirrored at the previous day's low. One per side per day.
- **PV. Pivot-point bounce.** Classic floor pivots from the previous day: P = (H+L+C)/3, S1 = 2P − H, R1 = 2P − L.
  First hourly candle of the day with low ≤ S1 and close > S1 → BUY at the next open; SL = S1 − 0.5 × (P − S1); TP = P;
  close at 21:00 UTC. Mirrored at R1 (SELL, TP = P). One per side per day.
- **CB. Correlation break (mean reversion of the cross).** Markets: EUR/GBP (EUR/USD vs GBP/USD), EUR/JPY, GBP/JPY, and
  AUD/NZD built from AUD/USD ÷ NZD/USD (cost = both spreads). Daily z-score = (close − 20-day average) / 20-day standard
  deviation. z > 2 → SELL the cross at the next daily open (z < −2 → BUY); exit at the next open after z crosses back
  through 0, or after 10 days; SL 2.5 × daily ATR. Pass needs ≥ 3 of 4 markets positive.

Nothing live changes unless something passes and the user approves.

## Result (2026-12-18): 4 FAIL, CB near miss
N −425.5R (8,049 trades); RN −133.4R; TS −764.6R; PV −1,621.4R — all clear fails. CB correlation break: 298 trades,
57.7% wins, +23.5R, halves +10.1 / +13.3, 3/4 markets, beats coin flip 98.5% → FAIL (bar 99.5%).
Fake prices: nothing passed (the N fake run has a few near-zero ranges giving absurd R; real ranges are not affected).

## Batch 11b — CB on 2005-2019 (confirmatory, rules fixed BEFORE running)
Same CB rule on crosses rebuilt from the old daily USD pairs (2004+): EUR/GBP = EUR/USD ÷ GBP/USD, EUR/JPY = EUR/USD ×
USD/JPY, GBP/JPY = GBP/USD × USD/JPY, AUD/NZD = AUD/USD ÷ NZD/USD. Cost = the two legs' library spreads (as a fraction of
price) + 0.5 pip each. Window: signals 3 Jan 2005 → 31 Dec 2019. Pass: total > 0; beats coin flip ≥ 95%; positive in
both 2005-2012 and 2013-2019; ≥ 3 of 4 markets positive.
### 11b result: FAIL. 2005-2019: 710 trades, 52.3% wins, −20.7R, beats coin flip 8%, both halves negative, 1/4 markets.
The 2020-2026 near miss did not hold up on 15 earlier years.
