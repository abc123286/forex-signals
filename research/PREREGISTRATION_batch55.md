# Batch 55 — "Previous-day sweep + upper-wick POI" reel (@haimajay), written 1 Jan 2027 MYT BEFORE running
Rule from the video: (1) mark the previous day's high/low; (2) if the next day trades above that high but CLOSES back
inside the range (bearish bias; mirror for the low → bullish); (3) box that day's upper wick and wait for price to come
back into a POI (breaker / order block / FVG) inside the wick, then sell; target the sell-side liquidity (previous low).
Port (daily candles on the 5pm New York day; fills on hourly candles; 10 markets; find 2004–14 / confirm 2015–26):
- Signal day S: high(S) > high(S−1) and low(S−1) < close(S) < high(S−1) → SELL setup (mirror → BUY). If both sides swept, skip.
- Orders live during the next day only (cancelled at its end if not filled). SL = high(S) + 0.1 daily ATR.
  TP = low(S−1) (the previous day's low, "sell-side liquidity"); skipped if reward < 1× risk. Max hold 3 days after fill.
- V1: sell limit at the bottom of the wick (top of S's body).
- V2: sell limit at 50% of the wick.
- V3: POI = the highest bearish hourly FVG formed on day S inside the wick (candle1 low > candle3 high); limit at the FVG bottom.
R = profit / stop distance, one spread per trade. Pass: confirm t ≥ 2, ≥ 6/10 markets positive, find positive.

## Results (1 Jan 2027) — fails
- V1 wick bottom: 2004–14 −460R, 2015–26 −414R (t −3.79), 33% wins, 0/10 markets positive.
- V2 wick middle: −447R / −381R (t −2.73), 24% wins, 0/10.
- V3 hourly FVG inside the wick: −11R / −19R (t −0.24), 34% wins, 5/10.
Note: if the stop and the fill happen in the same hour, it counts as a loss (cautious). Similar intraday sweep rules (batches 11, 17) also failed.
