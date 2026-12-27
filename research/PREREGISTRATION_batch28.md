# Batch 28 - "Gold entries with yesterday's volume profile" reel (haimajay) (written 27 Dec 2026, BEFORE running)
Video (XAUUSD, 30m): draw a Fixed Range Volume Profile over the whole previous day -> POC (price with the most
volume), VAH / VAL (top / bottom of the 70% value area). "When price comes back to these levels it reverses on
contact." Also "set the long/short bias first" (method not shown - it is behind a comment link).
Exact rules: day = 17:00-17:00 New York (broker day). Profile from the previous day's 5m bars, tick volume spread
evenly over each bar's high-low in bins of 0.05 x daily ATR(14); POC = biggest bin; value area grown from POC
until 70% of volume. Next day, first touch of each level: if price reaches it from below -> SELL at the level; from
above -> BUY at the level (limit fill; gap through = fill at open). Stop 0.25 x daily ATR beyond the level, target
1R or 2R; exit at day end. One open trade per market at a time. Bias variant: only trades in the direction of the
previous day's close vs its POC (close above POC = buys only). 4 variants: {no bias, bias} x {1R, 2R}.
Data: 5m bars with tick volume, 10 markets (gold first), 2014-2026; batch 16 spread cost.
Bars: gold alone must be positive in 2014-2019 AND 2020-2026 with t >= 2; overall find 2014-2019 t >= 3 & >= 6/10
markets, confirm 2020-2026 t >= 2 & >= 6/10 & 2020-22 and 2023-26 both positive.
