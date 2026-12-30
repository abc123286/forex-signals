# Batch 48 - "14 price action patterns" image, triple-top reel, volume-profile shapes reel (written 29 Dec 2026, BEFORE running)
Markets: the usual 10; timeframes: daily (17:00 NY, 2004-2026) and 1-hour (2004-2026). Spread per round trip.
Score: R = result / initial risk (entry to stop). Find 2004-2014, confirm 2015-2026.
Pass (each pattern x timeframe): 2015-2026 pooled t >= 2.0 and positive on >= 6 of 10 markets AND positive in
2004-2014. ~26 pattern x timeframe tests, so 1-2 lucky passes are expected; anything passing is re-checked before trusting.

A) Candlesticks (TA-Lib standard definitions) with the usual "context" rule: bullish ones only after a fall (close below
   its 10-bar average: the bar just before the pattern closes below its 10-bar SMA), bearish ones only
   after a rise. Entry at the pattern bar's close; stop beyond the pattern's extreme low (bullish) / high (bearish) of
   its bars (minimum 0.2 ATR); target 2 x risk; exit at close after 20 bars otherwise.
   Hammer (CDLHAMMER), Bullish / Bearish Engulfing (CDLENGULFING), Morning Star / Evening Star (CDLMORNINGSTAR /
   CDLEVENINGSTAR), Shooting Star (CDLSHOOTINGSTAR).
B) Chart patterns from swing points (a swing high/low = highest/lowest of 5 bars each side, known only 5 bars later).
   "Equal" = within 0.5 ATR(14). Entry when a bar CLOSES beyond the neckline (within 30 bars of the last swing);
   stop beyond the pattern extreme; target = pattern height projected from the neckline; 60-bar time exit.
   Double Bottom / Double Top (two equal swing lows/highs, neckline = swing high/low between).
   Triple Top / Triple Bottom (three equal swing highs/lows; neckline = lowest/highest point between them) - video 2.
   Head & Shoulders / Inverse (3 swing highs, middle at least 0.5 ATR above both equal shoulders; neckline = the lower of
   the two lows between, flat-line version).
   Descending Triangle (3 swing lows equal, 2+ swing highs falling between; break below the flat lows).
   Bullish / Bearish Flag: pole = move of >= 4 ATR within <= 10 bars; then 5-15 bars of consolidation whose range is
   <= 50% of the pole; entry on a close beyond the consolidation in the pole's direction; stop = other side of the
   consolidation; target = pole length.
   Not run: Wolfe Wave (5-point pattern drawn by eye - no standard exact rule).
C) Volume-profile shapes (video 1), 1-day profiles from 5-minute bars with tick volume (2014-2026, 10 markets;
   5-min data starts 2014, so find = 2014-2019, confirm = 2020-2026):
   POC = price level with most tick volume; value area = 70% of volume around the POC (VAH / VAL).
   Shape: P = POC in the top 30% of the day's range; b = POC in the bottom 30%; D = in between.
   Next day: P -> buy when price touches the prior POC ("buy the pullback to the fat part"), stop below prior VAL,
   target prior day high. b -> mirror (sell the rally into the POC, stop above VAH, target prior low).
   D -> sell at prior VAH / buy at prior VAL (fade the edges), stop 0.5 x prior day range beyond, target prior POC.
   One trade per day, exit at the day's close if neither hit. Double-distribution and "thin" shapes give no trade rule.
   (Plain POC/VAH/VAL fades and POC pullbacks already failed in batches 28-29; this tests the shape-filtered version.)

## Results (added after running, 29 Dec 2026)
- 15 patterns x daily/1-hour = 30 tests: none pass. Best: Bullish Engulfing daily (2015-26 +74R, t 1.77, 7/10 markets),
  Hammer daily (+38R, t 1.55, but -9R in 2004-14). On 1-hour charts every candlestick loses heavily (-88R to -3,127R).
  Chart patterns often "work" (win rate 55-67%) but still lose overall; triple top daily: only 49 trades in 22 years, +2R/-3R.
- Volume-profile shapes: P buy-POC +15/+21R (t 0.9), b sell-POC -28/-17R, D fade edges -57R (2014-19) / +135R (2020-26, t 2.94,
  7/10). D fails the both-periods rule: losing 2014-2018 and 2020, winning 2021-2026; gold -15R. Noted only, not adopted.
- Follow-up (29 Dec, user question): D trades last a median 4 h (wins ~2.5 h, losses ~7.5 h) - day trading, not scalping.
  Price-only "time at price" profile (live Twelve Data forex has no volume): 2014-19 -33R, 2020-26 +81R (t 1.95) - weaker.
- Follow-up (30 Dec, user question "start at 6:15 instead?"), D fade, volume version, 2020-2026:
  all trades: 5,348, +136.1R (t 2.95, 71% wins) | only trades first touched >= 15 min after the day opens: 3,710, -68.4R (t -1.73)
  | >= 30 min: 3,526, -77.7R (t -2.02). ALL of the 2020-2026 profit comes from touches in the first 15 minutes after the
  17:00 New York rollover - the minutes when real broker spreads are much wider than the fixed spreads used here.
  So the "edge" is very likely a spread artifact and not tradable. Forward test kept running for the record only.
- Real broker spreads (30 Dec): SpreadExport.mq5 (Strategy Tester, read-only) exported M1 bar spreads from the PC's MT5
  [CORRECTION 30 Dec: that MT5 is logged in to MetaQuotes-Demo, NOT JustMarkets - see note below] (the minute's
  LOWEST spread, so best case) around server midnight = 6am MYT rollover, last ~4 months (research/data/broker_spreads/).
  Best-case spread in pips, minutes 0-4 / 5-14 after 6am: EUR/USD~GBP/USD 2.9/1.1, USD/JPY 2.8/1.5, AUD/USD 5.2/1.7,
  NZD/USD 3.9/1.2, USD/CAD 3.1/1.2, USD/CHF 3.0/1.2, EUR/GBP 4.7/2.8, EUR/JPY 11.2/6.0 (backtest assumed 0.6-1.2).
  Re-scored D fade 2020-2026 with these costs at each trade's fill minute: +136.1R -> -11.4R (t -0.25).
  CONCLUSION: the D-shape edge is a spread artifact; not tradable. Forward test kept for the record only.
- CORRECTION (30 Dec): the PC MT5 terminal used for SpreadExport (and the earlier HistoryExport/HistoryExportV exports
  behind research/data/mt5_m5v and mt5_extra) is logged in to the MetaQuotes-Demo server, not the user's JustMarkets
  account (JustMarkets symbols carry a ".s" suffix on the user's account). The rollover-spread result is therefore from
  MetaQuotes-Demo. Rollover spread widening happens at every broker, but JustMarkets' exact sizes are NOT verified;
  re-run SpreadExport with the terminal logged in to JustMarkets to confirm.
- JustMarkets real spreads (30 Dec): SpreadReadLive.mq5 (read-only script, no trading functions) on the user's
  JustMarkets-Live6 account (".s" symbols) read real bid/ask TICKS for 42 trading days (research/data/broker_spreads_justmarkets/).
  Tick history came back for EUR/USD, GBP/USD, USD/JPY only. Median AVERAGE spread in pips:
    EUR/USD: 0.7 before 6am | 3.4 (min 0-4 after) | 2.1 (5-14) | 1.9 (15-59) | 0.6 normal hour
    GBP/USD: 0.8 | 7.2 | 3.1 | 2.4 | 0.8      USD/JPY: 0.8 | 6.4 | 3.1 | 2.6 | 0.8
  (normal-hour spreads match the backtest assumptions; rollover hour is 3-9x wider and stays ~2-3 pips for the first hour.)
  D fade 2020-2026 on these 3 pairs: assumed spreads +1.8R (1,634 trades) -> JustMarkets spreads -70.9R;
  start 6:15 with JustMarkets spreads -39.0R. CONFIRMED: not tradable on the user's account.
