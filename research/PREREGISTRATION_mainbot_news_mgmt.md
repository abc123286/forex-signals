# Forex signals 1 (main bot): news-close and trade-management test — rules fixed BEFORE running (2026-12-10)

Why: in the live record, 5 of 7 Low/Moderate/Focused losses had red news while the trade was open, and
6 of 7 were in profit first. These ideas target exactly that. Only 15 live trades, so history decides.

Signals: the main bot's own rules (signals.evaluate, 4H candles, daily trend), levels Low, Moderate, Focused,
pairs EUR/USD, GBP/USD, USD/JPY, XAU/USD. Like the live bot, no new signal within the news pause
(Low: 2h before to 1h after red news; Moderate/Focused: 1h before to 30 min after; the archive has red news
only, so Low's medium-news pause is left out). Red news = high impact for the pair's currencies (gold: USD).
Exits checked hour by hour with the live bot's spread handling (half spread on each side); one trade at a time
per pair and level; trades end after 360 hours at the last price if neither TP nor SL was reached.

Ideas (each compared with "no change"):
- N  Close before news: an open trade is closed at the start of the first hour that begins within 2 hours
     before red news (same rule as Forex signals 3).
- BE Breakeven: once price reaches +1R, the stop moves to the entry price (from the next hour; if that hour
     opens beyond the entry, it closes at the open).
- HALF Half profit: close half at +1R, the rest gets a breakeven stop, TP unchanged.

Windows: N on Feb 2020 → Mar 2025 (news archive). BE and HALF on Feb 2020 → Dec 2026 (7 years).
Pass (all needed, per level): total R higher; better in both halves of the window; and
- N: beats closing the same number of trades at a random hour instead (1,000 tries) in ≥ 99%;
- BE/HALF: per-trade improvement positive in ≥ 99% of 1,000 bootstrap resamples.
9 tests at once → 99% bar. Everything is also run on fake random-walk prices (same news times);
anything that passes there means the test is flawed. Nothing live changes unless something passes and the
user approves.
