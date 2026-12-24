# Batch 15 - signal 2 add-on on NEW markets (cross pairs), 2005-2019 (written 24 Dec 2026, BEFORE the data is seen)

Markets never used for the add-on: EUR/JPY, GBP/JPY, EUR/GBP, AUD/JPY, EUR/AUD, GBP/CHF (MT5 MetaQuotes-Demo hourly,
server time -> UTC as in batch 14).
Direction: each week, signal 2 (COT C3) gives every currency X a value sX = +1 (buy X vs USD), -1 (sell) or 0, exactly as
for the USD pairs (USD itself = 0). For a cross BASE/QUOTE the add-on direction = sign(sBASE - sQUOTE); no trade if 0.
Everything else identical to research/addon_demo.py scan() (4H RSI(2) dip vs SMA200, 2-ATR stop, SMA5 bounce / 20 candles,
news dips skipped from 2007).
Spreads (estimates, user's broker unknown for crosses): EUR/JPY 1.2, GBP/JPY 1.8, EUR/GBP 1.0, AUD/JPY 1.4, EUR/AUD 1.8, GBP/CHF 2.0 pips.
Pass: total R positive in both halves, >= 4 of 6 pairs positive, mean R > 0 in >= 95% of 2,000 bootstrap resamples.

## Result (24 Dec 2026): FAIL
693 trades, 60.6% wins, -23.8R (-0.034R a trade), halves -9.5 / -14.3, only 2 of 6 pairs positive (EUR/AUD +2.3, GBP/CHF +8.1),
bootstrap mean > 0 in 7.1%. The add-on idea does not carry over to new markets.

## Cost check (no new test needed, from earlier numbers)
- MT5 scalper (2026, real ticks): -$51.53 over 1,503 trades = -0.34 pip a trade at 0.01 lot after the demo spread.
  A raw-spread account costs about the same all-in on EUR/USD (small spread + about 0.6-0.7 pip of commission), so it
  would not reliably turn positive.
- Home hours (batch 13): +0.31 pip a trade before costs; any retail account costs more than that per round trip -> no.
