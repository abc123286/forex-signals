# Batch 23 - "Caveman trading strategy" reel (fxtradewithpat) (written 27 Dec 2026, BEFORE running)
Video rules (NAS100): mark the 9:30-9:45 New York 15-minute candle's high and low (the range). On the 5-minute
chart wait for a candle to CLOSE outside the range (above = look for buys, below = sells). Wait for price to come
back to the broken edge (range high becomes support), enter there, stop loss below the zone, take profit.
NAS100 5-minute data is not available in this session (the user's PC with MT5 is offline; data sites blocked), so
this tests the SAME rules on the 5-minute data we have: 10 markets (9 FX + gold), 2014-2026. The 9:30 NY stock open
moves gold and USD pairs, but this is a proxy, not a NAS100 test.
Exact rules: range = high/low of 09:30-09:45 NY bars. Breakout = first 5m bar from 09:45 to 11:30 NY that closes
outside the range (only the first one counts; one trade per day). Entry = limit at the broken edge, first touch after
the breakout bar, before 12:00 NY (gap through = fill at open). Stop: (a) other side of the range, or (b) middle of
the range. Target 2R or 3R. If the stop is touched in the entry bar = loss. Exit at 16:00 NY if neither hit.
Cost = batch 16 spread per market. 4 variants.
Bars (scaled for 13 years): find 2014-2019 t >= 3.0, >= 6/10 markets positive; confirm 2020-2026 t >= 2.0,
>= 6/10 markets positive, both 2020-22 and 2023-26 positive. Fake random-walk check must show nothing.

## Part B - QQQ / SPY (added 27 Dec 2026, BEFORE running Part B)
MT5 demo has no NAS100 index, but it has QQQ (Nasdaq-100 ETF, moves with NAS100) and SPY (S&P 500 ETF), 5-minute
bars 2025-01-02 to 2026-12-23 (server time = New York + 7h). Same rules and 4 variants as Part A.
Cost per trade: $0.03 per share (about a typical NAS100/US500 CFD spread in % terms); also reported at zero cost.
Only 2 years exist, so the bar is: 2025 and 2026 both positive, t >= 2.0 overall, on both QQQ and SPY.
