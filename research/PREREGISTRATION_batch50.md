# Batch 50 - "Box Theory" reel (@the.rumers.trading, sent 30 Dec 2026) - written BEFORE running
Rules as shown: box = previous day's high/low. On 5-minute bars: near the TOP of the box, wait for one red candle -> SELL,
stop above the previous candle's high, target = bottom of the box. Near the BOTTOM, one green candle -> BUY, stop below the
previous candle's low, target = top of the box. Nothing in the middle.
Exact test version:
 - Day = 17:00-17:00 New York (= 6am-6am MYT in winter). Box = previous day's high (H) and low (L), range R = H - L.
 - "Near top": the candle's high >= H - 0.10 R and its close <= H (still inside the box). SELL trigger = first such RED
   5-min candle (close < open). Entry = its close. SL = max(this candle's high, previous candle's high). TP = L.
   Mirror at the bottom: GREEN candle with low <= L + 0.10 R and close >= L; entry its close; SL = min(lows); TP = H.
 - One trade at a time per market; SL checked before TP on each later 5-min bar; exit at the day's last close otherwise.
   After a trade closes, the next trigger that day may be taken (max 3 per day).
 - Costs: normal spreads (EUR 0.7, GBP 0.8, JPY 0.8, gold 1.8 pips...). Because real spreads are 3-9x wider in the first
   hour after the 6am MYT rollover (measured on the user's JustMarkets account), the MAIN test only takes entries from
   1 hour after the day starts; a second line shows all-hours entries (for information; its costs are understated).
 - 10 markets, 5-min data (MetaQuotes-Demo history) 2014-2026. Find 2014-2019, confirm 2020-2026, R = result / risk.
Pass: 2020-26 pooled t >= 2, positive on >= 6 of 10 markets, and positive 2014-19. Random-direction control: same entries
with a coin-flip side and the same SL/TP distances, 200 runs - the real result must beat 95% of them.

## Results (30 Dec 2026) - FAILS badly
Main (entries from 1h after the day starts, normal spreads): 2014-19 35,756 trades -10,067.5R (avg -0.28R, t -12.6, 13% wins);
2020-26 43,283 trades -13,565.1R (avg -0.31R, t -14.9, 12% wins); 0 of 10 markets positive.
All hours: about the same (-10,912.6R / -14,089.9R). Random-direction control: only 1 of 200 runs finished before the time
limit (-24,143R for 2014-2026 vs real -23,633R) - the direction adds nothing.
Zero-cost check: +1,483R (t 1.86) / +1,362R (t 1.51) - a tiny, not-significant edge before costs. The stop (one 5-min
candle) is only a few pips, so even a normal spread costs ~0.3R per trade and turns it into a large loss.
