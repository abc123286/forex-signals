# Batch 17 - ICT (Inner Circle Trader) setups as fixed rules (written 25 Dec 2026, BEFORE running)

All session times in New York local time (UTC-5 winter / UTC-4 summer, US daylight-saving rules). Costs = user's spreads
(as batch 16). One trade per market per day. Same find-then-confirm bars as batch 16.

## Part A - full ICT combination on 1-hour candles, 10 markets, 2004-2026 (batch 16 data)
Kill zone (KZ): London 02:00-05:00 NY or New York 07:00-10:00 NY (hourly candles starting in that window).
Liquidity reference: Asian range (20:00-24:00 NY the evening before) or previous NY day high/low (PDH/PDL).
1. Sweep: a KZ candle trades above the reference high (-> look for SELL) or below the reference low (-> BUY).
   The sweep extreme = the furthest price reached after the sweep (updated until the shift).
2. Market structure shift: within 4 candles after the sweep candle, a candle closes beyond the lowest low (SELL) /
   highest high (BUY) of the 5 candles before the sweep candle.
3. Entry: FVG = most recent 3-candle fair value gap formed between the sweep and the shift (SELL: high[k] < low[k-2]);
   limit order at the gap's middle. OTE variant = limit at 70.5% retracement of the leg from the sweep extreme to the
   shift extreme. Order cancelled if not filled within 6 candles, if the stop is touched first, or after 15:00 NY.
4. Stop = sweep extreme + 0.1 ATR(14, 1H) beyond it; skipped if the stop is less than 3 spreads away.
   Take profit: 2R, or the opposite side of the reference range ("draw on liquidity") if that is at least 1R away.
5. Exit at TP / SL or at the close of the 15:00 NY candle (16:00 NY). In the fill candle a touched stop counts as a loss,
   a target only counts from the next candle (cautious).
Variants: 2 KZ x 2 references x 2 entries x 2 targets = 16.

## Part B - ICT Silver Bullet on 5-minute candles, 10 markets, 2014-2026 (exported from MT5 MetaQuotes-Demo)
Windows: London 03:00-04:00, AM 10:00-11:00, PM 14:00-15:00 NY. Liquidity = high/low of the 2 hours before the window.
Inside the window: sweep of that high/low -> shift within 6 candles (close beyond the low/high of the 6 candles before
the sweep candle) -> most recent 5-min FVG in that move -> limit at its middle, must fill before the window ends.
Stop = sweep extreme + 0.1 ATR(14, 5-min), skipped if < 3 spreads. Target 2R, or the opposite side of the 2-hour range
if at least 1R away. Exit at TP/SL or 16:00 NY. Variants: 3 windows x 2 targets = 6.
Find = 2014-2019 (sub-periods 2014-15, 2016-17, 2018-19); confirm = 2020-2026 (2020-22 and 2023-26 both positive).

## Bars (both parts)
Find: average R > 0 with t >= 3.0, >= 6 of 10 markets positive, >= 2 of 3 sub-periods positive.
Confirm (survivors only): average R > 0 with t >= 2.0, both confirm sub-periods positive, >= 6 of 10 markets positive.
Fake random-walk prices must give (almost) no survivors. Nothing live changes without the user.

## Results (25 Dec 2026) - all FAIL
Engine checks: fake random-walk prices -> 0 survivors in both parts.
Part A (1H, 2004-2026, 16 variants): 0 survive the find step (best t 1.05). Every one of the 16 variants LOST in 2016-2026
(from -24R to -517R). OTE entries were the worst (up to -853R over the whole period).
Part B (M5 Silver Bullet, 2014-2026 from MT5, 6 variants): 0 survive; all 6 lost in both 2014-19 and 2020-26
(e.g. AM 10-11 window: -92R then -145R; win rates 28-37%).
Cost check (spread set to zero): the AM and PM Silver Bullet still lose (AM -49R / -93R); only the London 3-4 2R window
is about flat (+2R / +11R). Part A with zero cost: 3 of 16 variants slightly positive in both periods (+8 to +12R in
2016-26), the rest negative. So the ICT rules lose mostly because the setups themselves don't predict direction,
not only because of costs.
MT5 5-minute data kept out of the repo (research/data/mt5_m5 is git-ignored).
