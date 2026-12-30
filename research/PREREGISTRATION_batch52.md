# Batch 52 — GitHub robots: EA31337 strategies, geraked/metatrader5, FvgGold (written 2026-12-30, before any run)

Three open-source robot collections the user asked to test.

## A. EA31337-strategies (core entry rule of each strategy, default inputs)
- 24 strategies: RSI, CCI, Stochastic, WPR, DeMarker, Bands, Envelopes, MACD, ADX, SAR, Alligator, Ichimoku,
  Momentum, Awesome, Force, OsMA, RVI, MA, DEMA, Fractals, BearsPower, BullsPower, Chaikin(skipped if no volume), AC.
- Port: the buy/sell condition in each `Stg_X.mqh` `SignalOpen` with the INPUT default indicator settings and levels,
  including the framework's `IsIncreasing` / `IsIncByPct` helpers as written in EA31337-classes. Parts that cannot be
  ported (the `_signals.CheckSignals(method)` bit-mask filters, METHOD bit filters, `PriceStopMethod` indicator stops)
  are left out — so this is the **core idea** of each strategy, not the full EA.
- Exit: opposite signal at bar close, or 30 bars (OrderCloseTime = -30), or a 2×ATR(14) stop.
- Timeframes H1 and H4, 10 markets, combined 1h data 2004–2026, find 2004–14 / confirm 2015–26. Scored in R = move / ATR(14) at entry.
- 48 tests → about 1 false pass expected by luck; any pass must also beat a random-timing control.

## B. geraked/metatrader5 Expert Advisors
- BBRSI, 3MAF, 2MACDSTO, CEZLSMA, LRCUTB, ported line by line from `Experts/*.mq5` with default inputs
  (SL/TP coefficients, swing SL with SLLookback/SLDev points, trailing at 50%, close rules, close-only-on-profit).
- (1) **Plain mode**: the robot's own SL and TP used, grid off. Scored in R = profit / first stop distance.
  Run on the author's own timeframe (BBRSI M5, 3MAF M15, CEZLSMA M15, LRCUTB M15 on 5-min data 2014–2026, split 2020;
  2MACDSTO H3 on 1h data 2004–2026, split 2015) on all 10 markets, plus the author's own market reported separately.
- (2) **As shipped** (IgnoreSL = IgnoreTP = true, Grid on, ×1.1 lots, up to 20 levels, basket take-profit) on the author's own
  market: report total R, win rate and the **largest floating loss** in R of the first trade (1R = 1% risk → −100R = account gone).
- Pass rule for plain mode: same as always (t ≥ 2 confirm, ≥ 6/10 markets positive, find period positive).
  Grid mode is judged on worst floating loss, not on win rate.

## C. FvgGold (foeed/FvgGold-EA) — gold only
- Port of FvgGold.mq5 v2 defaults: M15 FVG ≥ 25 points, age 2–20 bars, quality score ≥ 50 (gap/ATR, displacement,
  H1 EMA50/200 bias, freshness, premium/discount, +20 order-block bonus), buy/sell limit at gap edge ±$1.5, SL $3 beyond edge,
  TP 1.5R, break-even at 0.5 ATR, killzone 07–10 and 12–21 GMT, one order/position at a time, pending orders GTC (never cancelled, as coded).
- Daily loss limit left out (scored in R). 5-min data 2014–2026 resampled to M15, split 2014–19 / 2020–26.
  Same-bar SL and TP → counted as SL (cautious). Cost = 1.8 pip gold spread, plus a 3-pip check.
- Pass: confirm t ≥ 2 and find period positive.

## Costs
Spreads from batch16_search.SPREAD (one spread per trade). Anything that passes is re-run at 2× spread.

## Results (run 2026-12-30) — nothing passes

### A. EA31337 (21 strategies ported; Chaikin, Force, AC, Pivot, HeikenAshi skipped — need volume or unportable)
- 0 of 42 pass. Best confirm-period results: BearsPower H1 +527R (t 1.46, 4/10), SAR H4 +268R (t 1.24, 6/10),
  RVI H4 +235R (t 1.02), Alligator H1 +172R (t 1.20, 6/10). Worst: Momentum H1 −7,126R, Fractals H1 −5,713R.
- Most H1 versions lose heavily (spread eats the small 30-bar moves).
- MACD/OsMA first gave 0 trades because talib's EMA signal line makes the rule impossible; re-run with MT5's SMA signal
  line: MACD H1 −1,003R, H4 −353R; OsMA H1 −1,046R, H4 −213R.

### B. geraked (plain mode, own SL/TP, grid off)
| EA | 10 markets confirm | author's market confirm |
|---|---|---|
| BBRSI M5 | −276R (t −3.75) | XAU −22R |
| 3MAF M15 | −1,023R (t −8.66) | USDCAD −112R |
| 2MACDSTO H3 | −432R (t −6.45) | NZDUSD −67R |
| CEZLSMA M15 | −431R (t −5.07), 79% wins | AUDUSD −17R, 84% wins |
| LRCUTB M15 | −2,192R (t −14.1) | AUDUSD −274R |
High win rates (55–84%) but losers are bigger than winners.

### B2. As shipped (grid on, no stop loss) — author's market, whole data
| EA | baskets | win % | worst floating loss | times below −100R | 20-level hits |
|---|---|---|---|---|---|
| BBRSI XAU M5 | 380 | 96% | −24,504R | 5 | 2 |
| 3MAF USDCAD M15 | 1,887 | 95% | −922R | 8 | 3 |
| 2MACDSTO NZDUSD H3 | 940 | 96% | −909R | 4 | 2 |
| CEZLSMA AUDUSD M15 | 510 | 99% | −504R | 3 | 1 |
| LRCUTB AUDUSD M15 | 191 | 97% | −5,260R | 1 | 1 |
At 1% risk per first trade, −100R floating = account gone; every one would have wiped an account at least once.

### C. FvgGold (gold M15)
- As coded: 267 trades, then **no trades after Nov 2018** — a GTC pending order far from price is never cancelled and
  MaxTrades = 1 blocks everything after it. 2014–18: −2.5R.
- Variant that cancels the order when its gap expires: 2014–19 −111R; 2020–26 +137R (t 2.09, 42% wins) → fails (earlier period negative).
  With a 3-pip spread: 2020–26 −52R. Not robust.
