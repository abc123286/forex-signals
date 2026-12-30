# Batch 53 — TradingView indicators, harmonic patterns, seasonality, month-end dollar flows, Signal 3 volatility sizing
(written 31 Dec 2026 MYT, BEFORE running; user: "test all")

Data: combined 1h 2004–2026 for 10 markets (H4 and daily bars built on the 5pm New York day). Find 2004–14 / confirm 2015–26.
Costs: batch16_search.SPREAD, one spread per trade. Pass: confirm t ≥ 2, ≥ 6/10 markets positive in confirm, find period positive.
Anything that passes gets a random-timing control and a 2× spread check.

## A. Five TradingView indicators (H1, H4, D1 → 15 tests)
Same exit for all (Signal 3 style, which the user prefers): entry at signal-bar close, SL 1.5 ATR(14), TP 3 ATR, exit after 20 bars. R = profit / SL distance.
1. QQE MOD: primary QQE(RSI 6, smooth 5, factor 3) line crossing its trailing band, only when the secondary QQE(6,5,1.61)
   agrees (RSI-MA − 50 beyond ±3 and outside its Bollinger(50, 0.35)). Enter when both turn the same colour.
2. WaveTrend (LazyBear 10/21): wt1 crosses wt2 while wt1 < −53 (buy) / > +53 (sell).
3. SSL Channel (10): trade the flip of the channel (close above SMA(high) → buy, below SMA(low) → sell).
4. Hull MA (55): slope turns up (HMA > HMA two bars ago, previous bar not) → buy, mirror → sell.
5. RSI(14) regular divergence: pivots 5 bars left/right, price lower low + RSI higher low (RSI low < 40) → buy at the bar the
   pivot is confirmed; mirror for sells (RSI high > 60).

## B. Harmonic patterns (H1, H4, D1)
- Zigzag pivots (reversal ≥ 2.5 ATR). With X, A, B, C confirmed, a limit order is placed at the pattern's D level:
  Gartley (AB 0.57–0.67 XA, D 0.786 XA, CD 1.27–1.618 BC), Bat (AB 0.382–0.5, D 0.886, CD 1.618–2.618),
  Butterfly (AB 0.75–0.82, D 1.27, CD 1.618–2.24), Crab (AB 0.382–0.618, D 1.618, CD 2.24–3.618); BC 0.382–0.886 AB for all.
- Cancelled if price goes beyond C first, or after 100 bars. SL 0.13 XA beyond D, TP = 0.618 retracement of AD.
- All four patterns pooled per timeframe (3 tests).

## C. Seasonality (calendar months)
- For each market and month, average monthly return in 2004–14. In 2015–26 hold that direction for the whole month
  (enter first day, exit last day, SL 3 daily ATR). R = profit / (3 daily ATR).
- C1 all months; C2 only months whose 2004–14 t-stat |t| ≥ 1.5. The find period is in-sample here, so only the confirm period counts.

## D. Month-end dollar flows (8 USD markets: XAU, EUR, GBP, AUD, NZD, CAD, CHF, JPY; pass = 5/8)
- Enter 08:00 London on the second-last trading day, exit at the 16:00 London fix on the last trading day. SL 1 daily ATR. R = profit / 1 ATR.
- D1 fade the month-to-date USD move; D2 the same on quarter-ends only; D3 S&P 500 (SPY) up month-to-date → sell USD, down → buy USD.

## E. Signal 3 with volatility sizing (daily, 10 markets)
- Exact Signal 3 rule. Weight each trade by median(ATR% over last 250 days) / ATR% today, clipped 0.5–2.
- Better only if the weighted version has a higher t-stat in BOTH periods AND a smaller worst drawdown than equal sizing.

## Results (run 31 Dec 2026)
### A. TradingView indicators — 0 of 15 pass
Best confirm results: WaveTrend D1 +52R (t 1.54, 8/10), QQE MOD H4 +83R (t 0.64, 7/10). All H1 versions lose heavily
(QQE MOD H1 −2,142R, SSL H1 −1,857R, WaveTrend H1 −1,202R, Hull H1 −1,070R, RSI divergence H1 −321R).
### B. Harmonic patterns — 0 of 3 pass
H1 −134R (t −1.86), H4 −20R, D1 +19.5R (t 1.2, only 38 trades). Win rate 17–26%.
### C. Seasonality — fails
C1 all months +24R (t 0.71, 6/10); C2 strong months only +7R (t 0.55).
### D. Month-end dollar flows
- D1 fade the month's USD move: 2004–14 −122R (t −5.0), 2015–26 −18R → fails.
- D2 quarter-ends only: −23R / −21R → fails.
- **D3 S&P 500 up this month → sell USD into the month-end fix: PASSES.** 2004–14 +123R (t 5.16), 2015–26 +122R (t 4.73),
  7/8 markets positive (USD/JPY the only loser), 55–57% wins, avg +0.11R per trade.
  - 2× spread: still passes (2015–26 +109R, t 4.24).
  - Random-day control (same rule on random 2-day windows mid-month, 100 runs): real +244R vs random median +7R, max +108R → beats 100%.
  - **But it has faded:** by year 2021 −1R, 2022 −19R, 2023 −11R, 2024 +25R, 2025 −0R, 2026 −1R → 2021–2026 about −7R.
    15/23 years positive overall; the strong years were 2006–2020.
  - Verdict: real and well-known effect, but no profit in the last 6 years → record-only forward test at most, not live.
### E. Signal 3 volatility sizing — not better
t-stat 1.58 → 1.55 (2004–14) and 1.27 → 1.42 (2015–26); worst drawdown smaller early (−31 → −26R) but bigger late (−66 → −72R). Keep equal sizing.
