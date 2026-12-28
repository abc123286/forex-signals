# Batch 38 - QuantConnect Lean "Alpha" modules (written 29 Dec 2026, BEFORE running)
Source: github.com/QuantConnect/Lean, Algorithm.Framework/Alphas (the reusable strategy modules). The repo's forex
example algorithms (BasicTemplateForex, G10CurrencySelection) are demos that always buy - not tested.
Default settings as written (daily resolution); each signal ("insight") is held for its insight period unless a new
signal replaces it (a flat MACD signal closes the trade):
 EmaCross 12/26: fast EMA crosses above slow -> long for 12 days; crosses below -> short for 12 days.
 Macd 12/26/9: signal line / price > +1% -> long, < -1% -> short, in between -> flat; held up to 12 days.
 Rsi 14: RSI enters < 30 -> long 14 days; enters > 70 -> short 14 days (reset at 35 / 65 as written).
 HistoricalReturns (lookback 1): direction of yesterday's return, held 1 day.
 Not re-run: PearsonCorrelationPairsTrading - pairs trading was already tested (batches 11/18/20).
Markets: the usual 10, daily bars (17:00 NY), 2004-2026, entry and exit at daily closes, spread per round trip.
Score in R = signed move / ATR(14) at entry. Pass: 2015-2026 pooled t >= 2.0 and positive on >= 6 of 10 markets,
AND positive in 2004-2014.
