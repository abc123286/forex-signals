# Batch 5 — fix-time pattern, RSI(2), NR7 breakout — rules fixed BEFORE running (2026-12-10)

Data: research library, hourly, Feb 2020 → Dec 2026. Halves: before / after 10 Apr 2023. Every test is
also run on fake random-walk prices (240 steps an hour); a "pass" there means the test is flawed.

## 1. Fix-time pattern (Krohn, Mueller & Whelan: USD rises before the big fixes, falls after)
Markets: EUR/USD, GBP/USD, USD/JPY, AUD/USD, NZD/USD, USD/CAD, USD/CHF. Weekdays only. Each trade pays the
full spread (user's broker: EUR/USD 0.7, GBP/USD 0.8, USD/JPY 0.8, AUD/USD 0.6; others 1.0–1.5 pips).
- F1 Tokyo pre-fix:  BUY USD 08:00 → 10:00 Tokyo time.
- F2 Tokyo post-fix: SELL USD 10:00 → 13:00 Tokyo time.
- F3 London pre-fix:  BUY USD 13:00 → 16:00 London time.
- F4 London post-fix: SELL USD 16:00 → 19:00 London time.
Result per trade in pips and basis points, after the spread. Compared with the same-length window started
at a random other hour of a random weekday (2,000 sets of the same size): must beat ≥ 99.5%, be positive
after spreads in both halves, and positive in ≥ 5 of 7 markets.

## 2. RSI(2) (Larry Connors) on 4-hour candles, 10 FX pairs
BUY when the close is above SMA(200) and RSI(2) < 10; exit when a close is above SMA(5).
SELL mirrored (below SMA(200), RSI(2) > 90, exit on a close below SMA(5)). Entry and exit at the next
candle's open; closed after 20 candles at most; one trade per pair at a time. Result in ATR(14) units after
the spread. Pass: beats coin-flip direction on the same trades ≥ 99.5%, positive in both halves,
≥ 6 of 10 pairs positive.

## 3. NR7 breakout on 4-hour candles, 10 FX pairs
NR7 = the candle with the smallest high-low range of the last 7. During the next 4-hour candle, the first
hour that breaks above its high (or below its low) gives the direction; if one hour breaks both, skip.
Entry at the NEXT hour's open (no perfect stop fills), stop at the other side of the NR7 candle, TP 2R,
closed after 30 candles; one trade per pair at a time. Result in R after the spread. Same pass bar as RSI(2).

Nothing live changes unless something passes and the user approves.

## Change made during testing (recorded honestly)
- NR7: the first fake-price run showed absurd results (millions of R) because a few entries were almost on
  the stop (risk ≈ 0) or already back on the wrong side of the NR7 candle. Fixed before the real run: the trade
  is skipped if the entry is not beyond the NR7 candle in the breakout direction, or if the stop is closer than
  0.25 × ATR(14).
