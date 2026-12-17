# Batch 8 — stocks→yen, oil→CAD, multi-market trend, combined near-misses — rules fixed BEFORE running (2026-12-17)
Data: research library (hourly FX + gold, Feb 2020 → 11 Dec 2026) + daily SPY, QQQ, USO, TLT, BTC/USD from
Twelve Data (research/data/extra_daily.csv.gz; silver was not available on the free plan). Halves split at
10 Apr 2023. Every test also runs on fake random-walk prices. 5 rules, so the pass bar is beating random ≥ 99.5%.
Every trade has a stop loss (user preference). Results in R.

## S. Stocks → yen (USD/JPY, EUR/JPY, GBP/JPY)
If SPY's daily return (close vs previous close) is ≤ −1.5% → SELL the yen pairs (yen up) at the next FX daily open
(00:00 UTC on the next weekday after the US close); ≥ +1.5% → BUY them. SL 1.5 × daily ATR(20), TP 2R, close at that
day's 21:00 UTC if neither is hit (hourly path; SL first if one hour touches both). Pass: beats coin flip ≥ 99.5%,
both halves > 0, ≥ 2 of 3 pairs positive.
## O. Oil → Canadian dollar (USD/CAD)
USO daily return ≥ +2% → SELL USD/CAD (CAD up); ≤ −2% → BUY. Same mechanics as S. Pass: ≥ 99.5%, both halves > 0.
## T. Trend following across many markets (daily)
16 markets: 10 FX pairs, gold, SPY, QQQ, USO, TLT, BTC. Close above the highest high of the previous 50 days →
BUY at the next daily open (below the 50-day low → SELL). Exit at the next open after a close beyond the opposite
25-day channel, or at the stop 3 × ATR(20) from entry. One trade per market at a time. Costs: FX/gold = library
spreads; SPY/QQQ/TLT 0.02% of price, USO 0.05%, BTC 0.10% per trade. Pass: beats coin flip ≥ 99.5%, both halves > 0,
≥ 9 of 16 markets positive.
## E1. RSI(2) dips only in the direction of the week's COT signal
Batch 5's RSI(2) rule (4-hour candles, SMA 200 filter, exit on SMA 5, max 20 candles) on the 7 COT pairs, but a
trade is taken only when signal 2 (COT crowded-fade) points the same way for that pair that week (Monday 00:00 UTC
to the next Monday). Result in ATR units like batch 5. Pass: beats coin flip ≥ 99.5%, both halves > 0.
## E2. Signal 2 only when the 50-day trend agrees
Live signal 2 (COT, 7 pairs, SL 1.5 ATR, TP 2R, close Friday 15:00 UTC), kept only when the pair's last daily close
before entry is on the same side of its 50-day average as the trade (above for BUY, below for SELL).
Pass: the filtered trades beat the removed ones, i.e. total R of kept trades higher than signal 2's average per trade
× kept count, paired check ≥ 99.5% (5,000 random removals of the same number of trades), and both halves better.

Nothing live changes unless something passes and the user approves.

## Result (2026-12-17)
S stocks→yen +15.3R / 540 trades, beats coin flip 88.8%, unseen half −3.8 → FAIL.  O oil→CAD −6.6R → FAIL.
T multi-market trend +20.6R / 462, beats 58.8%, 2023-26 half −34.8, only 5/16 markets positive (BTC +67, gold +18.5) → FAIL.
E2 signal 2 + 50-day trend: kept trades beat random removal only 91.8% → FAIL (no change to signal 2).
**E1 RSI(2) dips only in the COT direction PASSED:** 366 trades, 66.9% wins, +65.3 ATR, beats coin flip 99.9%,
halves +10.1 / +55.2, 6/7 pairs positive. Fake prices: −16.0, no pass.
Extra checks after the run (results/batch8_E1_extra_checks_2026-12-17.txt): the same RSI(2) dips AGAINST the COT
direction lose in every setting (−14.6 / −50.2 / −74.7 …), agree-trades stay positive for RSI thresholds 5/95 to 20/80
(the 20/80 unseen half −10.2), with +1 pip extra cost (+50.9), and with a stop loss: 2 ATR → 382 trades, 65.4% wins,
+28.4R (+3.8 / +24.6), 3 ATR → +21.3R. Caveats: RSI(2) and COT were both picked after seeing earlier results;
the 2021-23 part is small; average only about +0.07R a trade with a 2-ATR stop. Verdict: promising, not proven.

## Batch 8b — add-on (E1 with 2-ATR stop) with a news rule — rules fixed BEFORE running (2026-12-17, user asked)
Window: trades signalled Feb 2021 → 24 Mar 2025 (news calendar coverage). News = high-impact events for either
currency of the pair. **N:** skip the dip-buy if any such event happened during the 4-hour candle that triggered it
or the 4-hour candle before (i.e. the dip may be news-driven). Pass (all): kept trades' total R higher than the
base on the same window; beats 5,000 random removals of the same number of trades ≥ 99%; better in both halves
(split 1 Apr 2023).
### 8b result: FAIL (no change). 267 add-on trades in the window, +19.7R. News-driven dips: 80 trades, +1.4R,
57.5% wins (avg +0.02R); no-news dips: 187 trades, +18.3R, 67.4% wins (avg +0.10R). News dips are weaker, as the user
suspected, but still slightly positive, so skipping them lowers the total; beats random removal only 83.5%.

## Batch 8c — the same news rule on NEW data (Apr 2025 → Nov 2026) — fixed BEFORE running (2026-12-17)
News source: public GitHub project janickfarrell/newfac (nightly Forex Factory calendar CSV, times in UTC), high-impact
rows from 2025 on saved as research/data/ff_calendar_high_2025_2026.csv.gz. Checked against the trusted archive for
Jan 2023 → Mar 2025: 95.5% of trusted events have an identical time+currency row (97.2% within 1 hour).
Window: add-on trades (2-ATR stop version) in weeks 7 Apr 2025 → 30 Nov 2026. Same rule N and same pass test as 8b
(kept total higher than base; beats 5,000 random removals ≥ 99%; better in both halves of the window, split 1 Jan 2026).
### 8c result: FAIL (no change). Apr 2025 → Nov 2026: 109 add-on trades, +6.9R, 66.1% wins. News dips: 26, +1.2R
(65.4% wins, avg +0.045R); normal dips: 83, +5.7R (66.3% wins, avg +0.069R). Beats random removal 57.5%.
Both windows together (Feb 2021 → Nov 2026): news dips 106 trades avg about +0.025R, normal dips 271 trades avg about
+0.09R — news dips are consistently a bit weaker, but the difference is not proven. The live add-on keeps the user's
"skip news dips" choice (it costs little either way).

## Batch 8d — add-on: close BEFORE red news — rules fixed BEFORE running (2026-12-17, user asked)
Base = live add-on (2-ATR stop, news-driven dips skipped), Feb 2021 → 30 Nov 2026. News = trusted archive up to
31 Mar 2025 + the newfac file from 1 Apr 2025 (high impact, either currency of the pair). Trades are re-run on
HOURLY prices for both base and variants (stop checked hourly; bounce / 20-candle exits still on 4H closes).
- **CN1:** if a red news event for either currency is due while the trade is open, close at the open of the hour
  that starts 1 hour before the news (if the trade is still open then).
- **CN2:** same, but only for central-bank rate decisions (Fed, ECB, BoE, BoJ, SNB, RBA, RBNZ, BoC).
Pass (all): total R higher than base; paired bootstrap of per-trade differences shows improvement ≥ 99%;
improvement positive in both halves (split 10 Apr 2023). Also run on fake prices.
### 8d result: both FAIL — closing before news made the add-on slightly worse. Base (live version, hourly stop check)
275 trades, +24.0R, 67.6% wins. CN1 (any red news): +19.0R (−5.0R, 86 trades cut short, worse in 2023-26).
CN2 (central-bank decisions): +22.5R (−1.5R, 8 trades changed). Fake prices: no systematic effect. No change.
