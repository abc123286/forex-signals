# Batch 26 - GitHub topic "forex-prediction" (written 27 Dec 2026, BEFORE running)
A) hayatoy/ml-forex-prediction (306 stars): GradientBoostingClassifier on the last 60 daily returns, predicts if
   tomorrow closes up (1) or down (0); trade every day in the predicted direction close-to-close.
   Original: EUR/USD 2008-2016, one 95%/5% split. Here: same features/model (learning_rate 0.01, 300 trees instead of
   10000 for speed), walk-forward: each 2-year block predicted by a model trained only on the years before it (from 2004),
   10 markets, 2008-2026, batch 16 spread per trade. Pass: hit rate and profit after costs positive in both
   2008-2016 and 2017-2026 with t >= 2.0, >= 6/10 markets.
B) tanvird3/TradingRobot "SuperMao" (MQL4, 44 stars; README claims >90% success): Bollinger(50) bands at 1, 2 and 6
   std, MACD(24,52,18). Long if price between lower 2-std band and upper 1-std band and MACD > signal; TP = upper
   1-std band, SL = lower 6-std band (shorts mirrored). One position per market; levels fixed at entry.
   Run on 1-hour and 4-hour bars, 10 markets 2004-2026, signal at bar close, entry next open, SL before TP in a bar.
   Same find/confirm bars as batch 16 (find 2004-2015 t>=3, >=6/10; confirm 2016-2026 t>=2, >=6/10).
C) noootown/Forex-DQN (deep reinforcement learning on two weeks of 2017 EUR/USD candles) and the other ML notebooks:
   no fixed rules to re-run fairly; machine-learning prediction was already tested in batch 18 (failed).
