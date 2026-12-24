# Batch 14 - confirm on OLD years using MT5's long history (written 24 Dec 2026, BEFORE any old data is seen)

Data: hourly candles exported from MetaTrader 5 (MetaQuotes-Demo server) for EUR/USD, GBP/USD, USD/JPY, XAU/USD,
AUD/USD, NZD/USD, USD/CAD, USD/CHF, 2004 -> mid-2021. Server time converted to UTC; the conversion is checked
against our own 2020-2021 library before any test is run (closes must match at the same UTC hour).
Test window = everything before 2020-01-01 that the data covers (none of these years was used to design anything).
Spreads: the same as the 2020-2026 tests (user's broker). News: Forex Factory high-impact archive (2007+).
These are CONFIRMATORY tests of rules already fixed - nothing is tuned.

## G. Gold overnight (batch 13 near miss)
Same rule: BUY gold at 23:00 UTC open (Sun-Thu nights), close 07:00 UTC open; spread $0.30.
Pass: positive in both halves of the old window AND beats >= 95% of 400 coin-flip runs.

## A. Signal 2 add-on (live since 17 Dec 2026)
Same code as research/addon_demo.py scan(): signal 2 (COT C3) weekly direction, 4H RSI(2) dip above/below SMA200,
2-ATR stop, SMA5 bounce exit / 20 candles, news dips skipped (from 2007; before 2007 no news filter).
Pass: total R positive in both halves, >= 4 of 7 pairs positive, and mean R > 0 in >= 95% of 2,000 bootstrap resamples.

## M. Main bot (signal 1, live) - all levels
Same engine as research/long_history_check.py (backtest.simulate on cleaned 1H -> 4H, filters on), 4 pairs.
Pass per level: total R positive in both halves of the old window.

Nothing live changes; results are reported to the user.

## Results (24 Dec 2026) - all FAIL
Server time = GMT+2 / GMT+3 with US daylight saving (matched our 2020-21 library on ~92% of hours; weekly opens fall on
Sun 21-22:00 UTC in every year). Old window = 2004 -> 2019.
- G gold overnight: 3,903 trades, -1,648 pips (-$165 at 0.01 lot) although gold itself rose ~11,300 pips; halves -168 / -1,480 -> FAIL.
  (The coin-flip comparison reads 100% only because random trades pay the $0.30 spread 3,903 times; the rule still lost.)
- A signal 2 add-on: 423 trades, 63.6% wins, +12.3R (+0.03R a trade), halves +11.4 / +0.9, 4/7 pairs positive,
  bootstrap mean > 0 only 82.8% (needs 95%) -> FAIL (small positive, not reliable).
- M main bot: Low -17.0R, Moderate -7.8R, High -5.0R, Focused -60.5R; every level lost in 2012-2019 -> FAIL.
MT5 data files are kept out of the repo (research/data/mt5_old is git-ignored).
