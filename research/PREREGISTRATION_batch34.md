# Batch 34 - GitHub "freqtrade-strategies" collection (written 28 Dec 2026, BEFORE running)
Source: github.com/freqtrade/freqtrade-strategies (commit 0e5cccc). Every strategy is run UNCHANGED with freqtrade's
own backtesting engine (freqtrade 2026.11, run offline on our MT5 data), so its own ROI table, stoploss, trailing stop
and custom exits apply exactly as written. Crypto-sized targets are left as written (that is what the repo publishes).
Markets: the 10 usual (XAU/USD + 9 FX), MT5 5-minute data resampled to each strategy's timeframe (17:00 NY days).
Cost: half the batch-16 spread charged on each side as a fee. One trade at a time per market, fixed stake.
Spot strategies are long-only (as written); the futures/ folder strategies are run long+short in futures mode,
swap-free (no funding).
Excluded (cannot be run fairly): 1-minute strategies (no 1-minute data): BinHV45, CCIStrategy, Low_BB,
ReinforcedSmoothScalp, Scalp, SmoothScalp; demos: DoesNothingStrategy, Freqtrade_backtest_validation_freqtrade1,
TWAPStrategy, AlmgrenChrissStrategy; InformativeSample (needs BTC); lookahead_bias/ folder (the repo itself says these
cheat by looking into the future). Anything that crashes on this data is listed as "could not run".
Two stages:
 1) FIND 2018-01-01..2021-12-31 on all 10 markets. Goes forward only if the pooled per-trade return is positive with
    t >= 1.0 AND positive on >= 6 of 10 markets.
 2) CONFIRM 2022-01-01..2026-12-24 (unseen). Passes only if pooled t >= 2.0 AND positive on >= 6 of 10 markets.
 With ~50 strategies, 2-3 lucky stage-1 results are expected by chance; stage 2 is what counts.
