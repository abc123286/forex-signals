# Batch 35 - GitHub huseinzol05/Stock-Prediction-Models trading agents (written 28 Dec 2026, BEFORE running)
Source: github.com/huseinzol05/Stock-Prediction-Models (commit 3326673), folder agent/. The notebooks use one year
of daily stock prices; their window sizes are set as a share of that year, so they are fixed here at the values they
give on ~252 days. Rules copied from the notebooks, long-only as written (one unit at a time):
 1 Turtle agent: window 25 days; BUY when close < lowest close of the previous 25 days, SELL when close > highest
   (as written - it buys breakdowns, i.e. it is contrarian despite the name).
 2 Moving-average agent: 6-day vs 12-day average; BUY when the 6 crosses above the 12, SELL when it crosses below.
 3 Signal-rolling agent: delay 5; after 5 more falling days BUY, after 5 more rising days SELL (as written).
 6 Evolution-strategy agent (the repo's main "realtime" agent): 30 daily price changes in, 500 hidden units,
   3 actions (hold/buy/sell), population 15, sigma 0.1, learning rate 0.03, 500 iterations. The notebook trains and
   scores on the SAME data (that hides overfitting); here it is trained on 2004-2014 only and scored on 2015-2026,
   per market, 3 seeds.
 Not run: 23 ABCD agent - its buy/sell points use prices AFTER the signal day (it looks into the future).
   The 15 Q-learning / actor-critic agents (old TensorFlow 1) - the same family as the FinRL PPO agent already
   tested in batch 32 with a modern library; not re-run.
Markets: the usual 10, daily bars (17:00 New York), 2004-2026. Cost: batch-16 spread per round trip.
Score per trade in R = (exit - entry - cost) / ATR(14) at entry.
Pass (rule agents): positive with pooled t >= 2.0 in 2015-2026 AND positive in 2004-2014, and positive on >= 6 of
10 markets in 2015-2026. ES agent: positive on >= 6 of 10 markets for >= 2 of 3 seeds and pooled t >= 2.0.

## Addendum (added 28 Dec 2026 AFTER the first ES results, before any other result was seen)
The ES agent, as written, keeps buying extra units and sells the oldest one later (FIFO), so round trips last months
and overlap; in a rising market (gold 2015-2026) that alone produces huge totals and a meaningless t-stat.
Fair control added: shuffle the agent's own test-period actions in time 200 times (same number of buys, sells and
holds, random timing). The agent only counts on a market if it beats >= 95% of these random-timing agents.
Pass: that on >= 6 of 10 markets, for >= 2 of 3 seeds. (The pooled t rule is dropped for this agent because its
trades overlap.)

## Stricter check (written 28 Dec 2026 23:59, BEFORE running)
The shuffle control can be too easy: the agent's actions come in runs (its inputs change slowly), and shuffling
breaks those runs, which by itself changes how long positions are held. Two tougher controls, per market:
 (a) TIME-SHIFTED agent: the agent's own action sequence slid in time (circular shift by 60..len-60 days,
     200 shifts) - keeps its exact pattern of runs and holding times, only the timing vs prices is wrong.
 (b) UNTRAINED agents: 50 networks of the same shape with random (untrained) weights, same rules.
The agent counts on a market only if it beats >= 95% of BOTH controls. Pass: >= 6 of 10 markets, >= 2 of 3 seeds.
Same training (2004-2014), same test (2015-2026), same seeds 0/1/2 as before.
