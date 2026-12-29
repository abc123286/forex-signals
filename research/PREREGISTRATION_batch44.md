# Batch 44 - je-suis-tm/quant-trading strategies + currency value (Big Mac Index) (written 29 Dec 2026, BEFORE running)
A) github.com/je-suis-tm/quant-trading (commit as cloned 29 Dec 2026). Rules copied from the scripts, default
   settings, on the usual 10 markets, daily bars (17:00 NY) 2004-2026 unless stated; spread per round trip;
   score R = signed move / ATR(14) at entry; trades enter/exit at closes.
   A1 MACD oscillator 12/26 (script asks the user; 12/26 is the standard MACD): long while 12-MA >= 26-MA, else flat.
   A2 Awesome oscillator: long while 5-MA of (high+low)/2 > 34-MA of it, else flat (the rule that dominates the script).
   A3 Heikin-Ashi: BUY on a strong bearish HA candle (open = high, body bigger than the previous bearish one), SELL
      when a bullish HA candle with open = low follows a bullish one (as written; one unit here, not up to 3).
   A4 Parabolic SAR (0.02 / 0.2): long while SAR < close, else flat.
   A5 Shooting star (lower_bound 0.2, body 0.5, 5% stop, 7-day hold): SELL. The script's conditions 7-8 use the NEXT
      day's high/close (it looks one day ahead), so here the trade is entered at the close of that next day.
   A6 RSI 14 (the script's basic rule): long while RSI < 30, short while RSI > 70, flat between.
   A7 Dual Thrust (rg 5, param 0.5), hourly, UTC: at 03:00 set upper = open + 0.5 x range, lower = open - 0.5 x range
      (range = max(HH-LC, HC-LL) of the previous 5 days); first break -> trade that way (flip once on the opposite
      break); close everything at 12:00.
   Long-only ones (A1, A2, A4, as written for stocks) are also run mirrored long/short (A1s, A2s, A4s).
   Not run: Bollinger W-bottom and RSI head-and-shoulders (thresholds hard-coded in price units for one GBP/USD
   minute file - not portable); London breakout and pair trading (already tested in earlier batches); Oil/Ore money
   (need Brent / iron ore data).
   Pass (each): 2015-2026 pooled t >= 2.0 and positive on >= 6 of 10 markets, AND positive in 2004-2014.
   10 variants are tested, so one lucky pass is possible.
B) Currency value - The Economist Big Mac Index (github.com/TheEconomist/big-mac-data, raw index vs USD), 2000-2026.
   Markets: EUR, GBP, JPY, AUD, NZD, CAD, CHF vs USD. Each new index (Jan/Jul; used from the 1st trading day of the
   following month so it was public) ranks the 7 currencies: BUY the 2 most undervalued vs USD and SELL the 2 most
   overvalued, held until the next index (~6 months). Score: R per position = signed % move / (ATR(14)% at entry
   x 10) as a 6-month unit; plus plain % returns. Cost: spread per round trip.
   Price data starts 2004, so the test runs 2004-2026. Pass: positive average in both 2004-2013 and 2014-2026 AND
   whole-period t >= 2.0 on the per-position returns.
