# Batch 4 — rules fixed BEFORE running (2026-12-07)

Data: research library, hourly, Feb 2020 → Dec 2026 (7 years). Spreads as in all earlier tests.
"Unseen years" = Feb 2020 → 9 Apr 2023 (never used to design anything). Every test is also run on fake
random-walk prices (240 steps an hour); anything that passes there means the test is flawed.

## 1. Month-end flows (USD vs 7 currencies + gold)
- M1: on the last trading day of each month, BUY USD at 08:00 London time, close at 16:00 London time (the fix).
- M2: SELL USD at 16:00 London time on the last trading day, close 24 hours later.
- Result per trade in % of price after the spread. Compared with the same time window on ordinary days:
  the month-end average must beat ≥ 99.5% of 2,000 random sets of the same number of ordinary days, be positive
  in both halves (before/after Apr 2023), and positive in ≥ 5 of 8 markets.

## 2. Slow trend following on daily charts (9 markets)
- Long when EMA(20) of daily closes is above EMA(100), short when below; each market sized to equal risk
  (1 / its last 20 days' volatility); a full spread is paid on every change of side.
- Pass: Sharpe ratio ≥ 0.5 over 7 years, positive in both halves, and better than ≥ 99.5% of 500 versions
  run on the same markets' daily returns shuffled into random order (which removes any real trend).

## 3. After big US news (8:30am New York data: jobs, CPI, retail sales, GDP…)
- Calendar archive (high impact, USD, 8:30 ET), Feb 2020 → Mar 2025.
- If the release hour moves ≥ 0.5 × ATR(14, 1-hour), trade in that direction at the next hour's open and
  close 4 hours later. Result in ATR units after the spread. Markets: EUR/USD, GBP/USD, USD/JPY, XAU/USD,
  AUD/USD, USD/CAD.
- Pass: beats coin-flip direction ≥ 99.5%, positive in both halves, ≥ 4 of 6 markets positive.

## 4. Near misses — confirmation on the UNSEEN years only (Feb 2020 → Apr 2023), same bars as when first tested
- Tokyo breakout (corrected next-hour entry): positive (both counting), beats coin flip ≥ 99.5%, ≥ 2/3 pairs.
- FVG with TP 3R vs 2R: higher total R both counting, bootstrap ≥ 99%.
- OB on daily charts (10 FX): positive both counting, beats coin flip ≥ 99.5%, ≥ 6/10 pairs.
- OB volatility filter and FVG 1-day expiry: beat random removal ≥ 99% (both counting).

Nothing live changes unless something passes and the user approves.
