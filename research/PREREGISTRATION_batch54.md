# Batch 54 — central bank days, Larry Williams breakout, interest-rate gap, combining the live signals
(written 1 Jan 2027 MYT, BEFORE running; user: "test all")

Data: combined 1h 2004–2026 (10 markets), daily bars on the 5pm New York day. Find 2004–14 / confirm 2015–26 unless said.
Costs: batch16_search.SPREAD, one spread per trade. Pass: confirm t ≥ 2, ≥ 6/10 markets positive (or the stated share),
find period positive. Any pass gets a random-timing control and a 2× spread check.

## 1. Central bank decision days (Forex Factory high-impact calendar 2007–2026, so find = 2007–14)
Decisions: Fed (FOMC Statement / Federal Funds Rate), ECB (Main Refinancing Rate), BoE (Official Bank Rate),
BoJ (BOJ Policy Rate / Overnight Call Rate / Monetary Policy Statement), RBA (Cash Rate), RBNZ (Official Cash Rate),
BoC (Overnight Rate), SNB (Libor Rate / SNB Policy Rate); one per bank per day. Market = that currency vs USD;
Fed = all 7 USD pairs + gold. R = profit / daily ATR(14). Stop 1 daily ATR.
- CB1 pre-Fed drift: sell USD (buy gold) from 24 h before the FOMC decision until 15 min before. Pass = 5/8 markets.
- CB2 follow-through: if the move from 5 min before to 60 min after the decision is > 0.3 daily ATR, trade in that
  direction from +60 min, close +24 h. All banks pooled.
- CB3 fade: the opposite of CB2.
CB2/CB3 pass = confirm t ≥ 2, find positive, ≥ 5 of 8 currencies positive.

## 2. Larry Williams volatility breakout (daily, 10 markets)
Each New York day: buy stop at open + 0.6 × yesterday's range, sell stop at open − 0.6 × range; first one hit on the
hourly bars (both in the same hour → counted as a loss). Stop at the day's open. Close at the day's close. R = per stop distance.

## 3. Interest-rate gap (9 currency pairs, no gold; OECD/FRED monthly short rates 2003–2026, data/policy_rates_monthly.csv)
Weekly: enter Monday 00:00 UTC, SL 1.5 daily ATR, TP 3 ATR, close Friday 21:00 UTC. Rate used = previous month's value.
- RG1 level: trade toward the higher-rate currency when the gap ≥ 0.5 percentage points.
- RG2 change: trade toward the currency whose rate gap widened over the last 6 months (change ≥ 0.25 pp).
Pass = 6/9 markets positive.

## 4. Combining the live signals (no new rule — does mixing make the ride smoother?)
Signal 3 (daily Stochastic, 10 markets), month-end S&P rule (batch 53 D3, 8 markets), Signal 2 (weekly COT, 7 pairs, 2020+).
Each trade 1R risk. Report for each alone and combined: total R, t-stat, worst drawdown, longest stretch below a previous high
(months), % of months positive, and monthly correlation. Period 2004–2026 for Signal 3 + month-end; 2020–2026 for all three.
"Better" = combined worst drawdown as a share of total profit smaller than every single strategy's.

## Results (run 1 Jan 2027)
### 1. Central bank days — CB1 and CB2 pass
- **CB1 pre-Fed drift (sell USD 24 h before FOMC): PASS.** 2007–14 +48R, 2015–26 +95R (t 5.97 per trade; t 2.79 counting
  each meeting once), 8/8 markets positive (USD/JPY flat), 15/20 years positive, 2× spread still passes (+86R),
  random same-weekday/same-hour windows: real +143R vs random median −17R, max +100R (beats 100/100).
  **Weak lately:** 2021 −10, 2022 +3, 2023 +17, 2024 +23, 2025 −12, 2026 −11 → 2021–26 +10R (meeting-level t 0.47).
- **CB2 follow the first hour after any central bank decision (move > 0.3 ATR, hold 24 h): PASS.** 2007–14 +35R,
  2015–26 +50R (t 2.52, 51% wins), 7/8 currencies positive, 15/20 years positive, 2× spread still passes (t 2.20),
  random control (20 runs, same weekday/hour other weeks): median −7R, max +9R vs real +85R. 2021–26 +36R (2026 +21R).
  Small edge: about +0.1R per trade, ~40 trades a year.
- CB3 fade: −32R / −53R (the mirror of CB2, as expected).
### 2. Larry Williams breakout — fails badly: −1,742R / −1,888R, 0/10 markets.
### 3. Interest-rate gap — fails: level −29R / +12R (t 0.24); change −30R / +15R (t 0.32); 5/9 markets.
### 4. Combining — smoother, but not "better" by the pre-set rule
- 2004–26: Signal 3 +151R (worst drawdown 65R, 112 months below a previous high); month-end +244R (35R, 50 months);
  together +395R (69R, 36 months; t 4.78). Monthly correlation 0.02. Drawdown share 0.17 vs month-end alone 0.14 → rule says not better.
- 2020–26: Signal 3 +10R (t 0.24), month-end +26R, Signal 2 COT +62R (t 2.36); all three +98R, worst drawdown 69R, longest stretch 26 months.
- Note: in this rebuild Signal 3 is roughly flat since 2020.
