# Batch 19 - gold: simple long-only trend rules vs buy-and-hold (written 26 Dec 2026, BEFORE running)
Data: XAU/USD daily candles (21:00 UTC days) from batch 16's 2004-2026 hourly series. Cost $0.18 per switch.
Rules (decided at each day's close, applied from the next open; out of the market = cash, 0% return):
- G1: hold gold when the close is above its 200-day average.
- G2: hold when the month-end close is above its 10-month average (checked monthly).
- G3: hold when the 12-month return is positive (checked monthly).
- G4: also allow SELL (short) when below the 200-day average (long/short version of G1).
Benchmark: buy-and-hold gold. Measures per period: yearly return, volatility, Sharpe (return/volatility), max drawdown.
Pass (each rule): Sharpe higher than buy-and-hold in BOTH 2004-2015 and 2016-2026, AND max drawdown smaller in both.

## Results (26 Dec 2026) - no rule passes
| | 2004-15 yearly / Sharpe / max drop | 2016-26 yearly / Sharpe / max drop |
|---|---|---|
| Buy & hold | 10.0% / 0.52 / -44.7% | 12.3% / 0.76 / -34.7% |
| G1 200-day | 8.5% / 0.57 / -33.3% | 9.9% / 0.71 / -28.2% |
| G2 10-month | 8.8% / 0.58 / -36.1% | 7.5% / 0.53 / -35.4% |
| G3 12m momentum | 10.9% / 0.66 / -33.2% | 8.1% / 0.56 / -29.5% |
| G4 200-day long/short | 7.2% / 0.38 / -41.0% | 7.5% / 0.46 / -41.8% |
G1 cut the worst drop in both periods but its risk-adjusted return (Sharpe) was below buy-and-hold in 2016-26 -> FAIL.
The interest-rate and stock-index parts were not run (rates data host is blocked in this session; see chat).
