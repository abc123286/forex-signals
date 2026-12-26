# Batch 21 - Dorsey Inertia indicator (written 26 Dec 2026, BEFORE running)
Indicator (Dorsey 1995, refined RVI): for highs and for lows separately, u = std(10) of the price on up days else 0,
d = std(10) on down days else 0, each smoothed with Wilder(14); RVI_x = 100*u/(u+d); RVI = (RVI_high + RVI_low)/2;
Inertia = 20-period linear-regression value of RVI.
Rule: BUY when Inertia crosses above 50, SELL when it crosses below 50 (decided at the close, entry next open).
Run on Daily and 4H, 10 markets, 2004-2026, batch 16 engine and costs, with the trend exit (SL 1.5 ATR / TP 3 ATR /
20 candles) and the reversion exit (SL 1.5 / TP 1.5 / 10 candles) = 4 variants.
Bars = batch 16: find 2004-2015 t >= 3.0, >= 6/10 markets, >= 2/3 sub-periods; confirm 2016-2026 t >= 2.0, both parts
positive, >= 6/10 markets. Also reported for information only: the last 3 years (2024-2026).

## Results (26 Dec 2026) - all 4 FAIL
| Variant | 2004-15 | 2016-26 | last 3 years (2024-26) | whole 2004-26 |
|---|---|---|---|---|
| 4H, trend exit | +140.8R (t 1.34) | -190.3R | -75.5R (36% wins) | -49.6R |
| 4H, reversion exit | +99.0R (t 1.27) | -50.8R | -10.8R (51% wins) | +48.1R |
| Daily, trend exit | -66.1R | -10.3R | +16.6R (39% wins) | -76.4R |
| Daily, reversion exit | -49.5R | -5.7R | +2.8R (52% wins) | -55.2R |
None survives the find step (best t 1.34 < 3.0).
