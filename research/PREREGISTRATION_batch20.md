# Batch 20 - four short-term ideas on 5-minute data (written 26 Dec 2026, BEFORE running)
Data: MT5 MetaQuotes-Demo 5-minute candles 2014 -> Dec 2026 for the 10 batch-16 markets, now WITH tick volume
(re-exported); hourly = batch 16 series. Find = 2014-2019 (sub-periods 2014-15, 2016-17, 2018-19), confirm = 2020-2026
(2020-22 and 2023-26). Costs = user's spreads; both legs for pair trades. Entry at the next candle's open; SL first if
SL and TP are touched in one candle. Trading hours for single-market rules: 07:00-16:59 UTC (London + New York).

## 1. Volume ideas (5-min)
V1-V3 VWAP reversion: VWAP from the start of the trading day (21:00 UTC), weighted by tick volume.
  dev = (close - VWAP) / ATR(14, 5-min). SELL when dev > k, BUY when dev < -k, k = 4, 6, 8.
  TP = the VWAP at entry; SL = same distance on the other side (1:1); time exit after 48 candles (4h).
V4-V5 Volume spike reversal: candle volume > m x its 50-candle average (m = 3, 4) AND the candle makes a new
  48-candle high (low) AND closes in its lower (upper) half -> SELL (BUY). SL beyond the candle's extreme + 0.1 ATR,
  TP 1.5R, time exit 24 candles.
## 2. Intraday AUD/NZD pairs trading
P1 (1-hour) / P2 (5-min): spread = log(AUD/USD) - b log(NZD/USD), b = rolling regression over 30 days;
  z = (spread - mean) / sd over the last 120 hours (P1) / 40 hours (P2). Enter at |z| > 2.5 (sell the rich leg, buy
  the cheap leg, equal notional); exit at |z| < 0.5, stop at |z| > 4.5, or after 48 hours. Result in %.
## 3. Lead-lag (5-min)
L1 EUR/USD -> GBP/USD, L2 GBP/USD -> EUR/USD, L3 XAU/USD -> AUD/USD, L4 AUD/USD -> NZD/USD.
  If the leader's last 3-candle move is > 2 x its usual 3-candle move (sd over 500 candles) and the follower moved
  less than half as much (in units of its own sd) in the same direction, trade the follower in the leader's direction.
  SL 1.5 ATR, time exit after 6 candles (30 min).
## 4. Volatility squeeze breakout
S1 (5-min), S2 (1-hour): Bollinger(20,2) width in its lowest 10% of the last 500 candles = squeeze; the first close
  outside the bands within 10 candles after a squeeze -> trade the breakout. SL 1.5 ATR, TP 3 ATR, time exit 24 candles.

Pass bars (13 variants): Find: average R (or %) > 0 with t >= 3.0, >= 2 of 3 sub-periods positive, and for
single-market rules >= 6 of 10 markets positive. Confirm: t >= 2.0, both confirm parts positive, >= 6 of 10 markets
(single-market rules). Fake random-walk prices (with random volume) must give (almost) no survivors.

## Results part 1 (26 Dec 2026) - the 8 variants that do not need volume: all FAIL
(run on the same 5-min MT5 data without the volume column; fake prices: 0 survivors)
- Squeeze breakout 5-min: 2014-19 -1,581R (t -11.8), 2020-26 -1,877R. 1-hour: -101R then -487R.
- AUD/NZD pairs: 1-hour +3.7% then -9.6%; 5-min -0.9% then -7.2%.
- Lead-lag (EUR->GBP, GBP->EUR, XAU->AUD, AUD->NZD): every one lost in every sub-period (-193R to -632R).
Volume ideas (V1-V5): waiting for the volume re-export from MT5.

## Results part 2 (26 Dec 2026) - volume ideas: all FAIL (re-exported 5-min data with tick volume)
Fake prices: 0 survivors. Real:
- VWAP reversion k=4 / 6 / 8: 2014-19 -1,809 / -599 / -157R; 2020-26 -1,814 / -787 / -251R (losses in every sub-period).
- Volume spike reversal m=3 / 4: 2014-19 -653 / -225R; 2020-26 -1,066 / -284R.
Real results are about as bad as on random prices: the rules add nothing beyond the cost of trading.
All 13 batch-20 variants FAIL.
