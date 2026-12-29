# Batch 45 - three checks on the Heikin-Ashi strategy (batch 44 A3) (written 29 Dec 2026, BEFORE running)
Strategy unchanged (no settings tuned): BUY on a strong bearish Heikin-Ashi candle (HA open >= high, body bigger
than the previous bearish HA body, previous HA candle bearish); SELL when a bullish HA candle with HA open <= low
follows a bullish one. One unit, entries/exits at daily closes, spread per round trip, R = move / ATR(14) at entry.
It must pass ALL THREE:
 1) Random-buy comparison, 10 markets, 2004-2026: keep its exact trade count and holding lengths per market, but
    put each entry on a random day (long, same market). 1,000 random versions. Pass: its total R beats >= 95% of them.
 2) Mirror (sell side): SELL on a strong bullish HA candle (HA open <= low, body bigger than the previous bullish
    body, previous bullish); BUY back when a bearish HA candle with HA open >= high follows a bearish one.
    Pass: total R positive in BOTH 2004-2014 and 2015-2026 on the 10 markets.
 3) New markets it was never judged on: SPY, QQQ, DIA, USO, SLV, BTC/USD (Twelve Data daily, 2004-2026 where
    available; costs as batch 40). Pass: pooled average R positive AND positive on >= 4 of 6 markets.
