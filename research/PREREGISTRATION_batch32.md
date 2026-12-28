# Batch 32 - Microsoft Qlib benchmark model and FinRL-style RL agent (written 28 Dec 2026, BEFORE running)
A) Qlib: its standard benchmark = Alpha158 price/volume features + LightGBM with the published benchmark settings
   (mse loss, lr 0.2, max_depth 8, num_leaves 210, colsample 0.8879, subsample 0.8789, L1 205.7, L2 581.0), label =
   next day's return. Adapted to our 10 markets, daily (17:00 NY days), 2004-2026 (no volume -> Alpha158 price
   features only, windows 5/10/20/30/60). Walk-forward: each year predicted by a model trained only on earlier years
   (first test year 2010). Two ways to trade the predictions, both Qlib-style:
   (1) per market: trade the sign of the prediction next day; (2) cross-section "TopK": each day long the 2 markets
   with the highest prediction, short the 2 lowest (Qlib's TopK idea). Cost: batch 16 spreads. Scored in R (daily ATR).
   Pass: 2010-2017 and 2018-2026 both positive with t >= 2 (pooled), >= 6/10 markets positive for (1).
B) FinRL-style: PPO agent (stable-baselines3, FinRL's default algorithm) per market; observation = last 30 daily
   returns (scaled) + Alpha158-style features; action = long / flat / short for the next day; reward = next-day R
   minus cost on position changes. Train on 2004-2017, test once on 2018-2026 (unseen). 3 random seeds; report each.
   Pass: test period positive on >= 6/10 markets for >= 2 of 3 seeds, pooled t >= 2.
