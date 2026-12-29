# Claude daily direction tracker (forward test of an AI "chat" trader) - rules written 29 Dec 2026, before any call

Why forward only: chat AIs were trained on text that already describes 2004-2026 prices, so a backtest is meaningless.
What: a Claude scheduled task runs Tue-Sat at 06:23 MYT (22:23 UTC, just after the New York daily close). For each of
EUR/USD, GBP/USD, USD/JPY, XAU/USD it reads the bot's latest hourly candles (docs/data/claude_desk.json, written every
10 min by the forex bot) and may do up to 3 quick news searches, then MUST call UP or DOWN for the next 24 hours, with
confidence 1-3. It also scores the previous calls. No alerts, no trading, log only.
Files: calls.csv (one row per call, scored when the next run sees the price ~24 h later).
Scoring per call: move = price ~24 h later - reference price; win if the call's direction matches; R = (direction x
move - spread) / ATR(14) of daily ranges built from the hourly candles (spread: EUR/USD 0.7
pips, gold 1.8 pips = $0.18, GBP/USD and USD/JPY 0.8 pips, as in research/batch16_search.py).
Verdict (fixed now): after at least 3 months AND at least 240 scored calls - a pass needs a hit rate above 50% with a
one-sided binomial p < 0.05 AND total R > 0 after spread. Otherwise it fails. Calls are never edited after they are made.
