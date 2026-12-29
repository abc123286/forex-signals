# Batch 40 - Signal 3 on new markets + gold/silver ratio (written 29 Dec 2026, BEFORE the data arrived)
Data: Twelve Data daily bars (research/data/long_daily.csv.gz, fetched by research/get_long_daily.py), 2004-2026
where available. MT5 (JustMarkets server) only has 2025-2026 for these, too short; not used for scoring.
A) Signal 3 EXACTLY as live (signal3_stoch.py): smoothed 14-day Stochastic (%K 14, 3-day smoothing) crossing up
   through 20 -> BUY, down through 80 -> SELL; entry at that day's close; SL 1.5 x ATR(14), TP 3 x ATR(14);
   exit at the 20th day's close if neither is hit; stop checked before target on the same day; one trade at a time.
   New markets: SPY (S&P 500), QQQ (Nasdaq 100), DIA (Dow 30), USO (oil), SLV (silver), BTC/USD.
   Cost per round trip: 0.02% of price (ETFs / index CFDs), 0.05% (oil), 0.10% (bitcoin).
   Pass: average R positive in BOTH 2004-2014 and 2015-2026 (pooled over the new markets), whole-period pooled
   t >= 2.0, and positive on >= 4 of 6 markets. Reported next to the original 10 markets for comparison.
B) Gold/silver ratio: x = log(GLD) - log(SLV). z = (x - 60-day mean) / 60-day std, using data up to that day.
   z > +2 -> silver cheap: BUY silver / SELL gold (equal money); z < -2 -> the opposite. Exit when z crosses 0
   or after 20 days. Unit of risk (1R) = 14-day average absolute daily change of x at entry.
   Cost 0.04% per round trip (two legs). Pass: average R positive in both halves AND pooled t >= 2.0 in
   2015-2026. Also run on the old XAU/USD 1-hour-based daily gold vs SLV as a check of data choice (info only).
