# AI (machine-learning) strategy test — rules fixed BEFORE running (2026-12-07)

## The exam
- Markets: 9 with history from Jan 2020: EUR/USD, GBP/USD, USD/JPY, XAU/USD, AUD/USD, NZD/USD, USD/CAD,
  USD/CHF, EUR/GBP. 4-hour candles built from the hourly library.
- LEARNING period: Feb 2020 → 31 Mar 2023 (the last 30 candles before the split are dropped so no answer
  "leaks" from the exam period). The last 25% of the learning period is used only to pick the confidence level.
- EXAM period: 1 Apr 2023 → Dec 2026. The model is frozen before it sees any exam data.

## What the AI sees (only the past, at the close of each 4H candle)
Price changes over the last 1, 2, 3, 6, 12, 24 and 42 candles (in ATR units); RSI(14); ADX(14); ATR compared
with its 100-candle median; distance from EMA 20/50/200 (ATR units); daily-trend side; Bollinger %b;
candle body and wick sizes; distance to the 48-candle high and low; hour of the day; day of the week.

## What it predicts
For each candle: the chance that a BUY would win and the chance that a SELL would win, where a trade is
entered at the next candle's open, stop 1.5 × ATR, TP 2 × the risk, closed after 30 candles at most
(same trade engine and spreads as all other tests).

## How it trades
At each candle it picks the side with the higher chance, only if that chance is above a confidence level.
The confidence level is chosen on the last 25% of the learning period (the level with the best total R among
those giving at least 100 trades), then frozen. One trade per market at a time.

## Models
- Main (decides pass/fail): gradient-boosted trees (scikit-learn HistGradientBoosting, default settings,
  max_iter 200, learning_rate 0.05, fixed random seed).
- Shown for information only: logistic regression (a simple AI).

## Pass (all needed, on the EXAM period)
Positive total R in both counting methods; positive in both halves of the exam period; beats the
coin-flip-direction version of the same trades in ≥ 99.5% of 2,000 tries; ≥ 6 of 9 markets positive.
The same full procedure is also run on fake random-walk prices: if it "passes" there, the test is flawed.
Nothing live changes.
