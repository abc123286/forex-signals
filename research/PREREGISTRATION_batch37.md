# Batch 37 - GitHub thuml/Time-Series-Library models trained on our data (written 28 Dec 2026, BEFORE running)
Source: github.com/thuml/Time-Series-Library (commit 4e938a1); model code used unchanged:
PatchTST, iTransformer, TimesNet, DLinear (the simple baseline these papers compare against).
Task: next-day direction on daily bars (17:00 New York), the usual 10 markets.
Input: last 96 daily log closes minus the latest one, divided by that market's training-period std of daily log
returns. Target: next day's log return on the same scale. One model per architecture trained on all 10 markets
together (more data), MSE loss, Adam lr 1e-4, batch 32, up to 10 epochs, early stopping (patience 3) on validation.
Settings (TSL's small-data defaults): d_model 64, d_ff 128, e_layers 2, n_heads 4, dropout 0.1;
TimesNet top_k 3, num_kernels 4, d_model 32, d_ff 32.
Periods: train 2004-06..2016-12, validation 2017-01..2018-12 (early stopping only), TEST 2019-01..2026-12 (unseen).
Trade: the predicted direction for 1 day; score in R = (direction x move - spread) / ATR(14).
3 seeds per model. Pass: in TEST, pooled t >= 2.0 AND positive on >= 6 of 10 markets, for >= 2 of 3 seeds.
