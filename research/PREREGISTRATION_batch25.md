# Batch 25 - GitHub topic "scalping-strategy" (written 27 Dec 2026, BEFORE running)
Testable repos on the page:
A) damianpitt/capital41-indicators (PineScript): "Core Strategy v3" (EMA50 trend + RSI14 turn from <35/>65 +
   Williams %R14 turn from <-80/>-20; exit on EMA failure or opposite setup; TP/SL = 2.0 ATR stop, 1.5R target) and
   "Fusion Core Strategy v4" (same + ATR(14) > 1.1 x its 20-bar average + tick volume > 50-bar average; exit when the
   3-bar smoothed fusion score crosses 50 or EMA fails; stop 1.8 ATR, 1.5R target). Both as written, default inputs,
   on 30-minute bars (the author's recommended timeframe). Signal on bar close, entry next bar open, opposite signal
   reverses, signal exits at next open, stop checked before target. Costs: batch 16 spreads (FX/gold), $0.03/share QQQ/SPY.
   Data: 10 markets 5m with tick volume 2014-2026 -> 30m; QQQ/SPY 2025-2026.
   Bars: find 2014-2019 t >= 3.0 and >= 6/10 markets; confirm 2020-2026 t >= 2.0, >= 6/10, 2020-22 and 2023-26 both > 0.
B) yanstd888/institutional-smc-scalper-mt5 (MQL5 gold EA): run the author's own EA and presets (G27B champion,
   L5 scalping) unchanged in the MT5 Strategy Tester on XAUUSD M3, 1-minute OHLC model: 2016-2019 (before the
   author's 2020-2026 tuning window = honest out-of-sample) and 2020-2026 (author's window, for comparison).
   Pass = profit factor > 1.15 in 2016-2019 as well.
Not testable / not strategies: NulvexN (C# "bot" whose code is a simulation plus copied hacking tools - do not run),
jeffersonmwatati (no code published), KORStockScan (Korean stocks), Betfair bot, risk-calculator EA, toolkits,
0-star generic repos.
