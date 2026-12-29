# Batch 47 - vn.py built-in CTA strategies (written 29 Dec 2026, BEFORE running)
Source: github.com/vnpy/vnpy_ctastrategy (commit da83e29), vnpy_ctastrategy/strategies; indicators as vn.py's
ArrayManager (TA-Lib SMA / ATR / RSI / CCI / STDDEV / MAX / MIN). Default parameters, unchanged.
The strategies were written for 1-minute Chinese futures bars; we have 5-minute MT5 bars (2014-2026), so 5-minute bars
stand in for 1-minute ones; 5- and 15-minute bars are used where the strategy itself builds them.
Execution: decisions at a bar's close; market-type orders fill at the next bar's open; stop orders fill during the next
bar at the stop (or the open if it gaps through). Spread charged on every unit traded (half per side).
 S1 AtrRsi (atr 22, atr_ma 10, rsi 5, entry 16, trailing 0.8%): enter when ATR > its 10-bar mean and RSI > 66 (long) /
    < 34 (short); trailing stop 0.8% from the best price.
 S2 BollChannel (15-min; boll 18 x 3.4, cci 10, atr 30, stop 5.2 ATR): flat -> CCI > 0: buy stop at upper band,
    CCI < 0: short stop at lower band; exit with a stop 5.2 ATR from the best price.
 S3 DoubleMa (10 / 20 SMA): always in the market, reverse on each cross, at the close.
 S4 KingKeltner (5-min; Keltner 11 x 1.6, trailing 0.8%): flat -> buy stop at the upper band and short stop at the
    lower band (one cancels the other); trailing stop 0.8%.
 S5 MultiSignal (RSI 14 +/-20, CCI 30 +/-10, MA 5/20): position = sum of the three signals (-3..+3 units).
 S6 MultiTimeframe (15-min SMA 5/20 trend; 5-min RSI 14 +/-20): enter with the trend when RSI >= 70 / <= 30;
    exit when the trend flips or RSI crosses back through 50.
 S7 TurtleSignal (Donchian 20 entry / 10 exit, ATR 20, 2-ATR stop, up to 4 units added every 0.5 ATR).
Score: daily profit of the strategy in R (1 unit; R = previous day's daily ATR(14)). Markets: the usual 10.
Pass (each): 2020-2026 daily-P&L t >= 2.0 and positive on >= 6 of 10 markets, AND positive in 2014-2019.
7 strategies are tested, so one lucky pass is possible.
