# Batch 30 - Kronos (shiyu-coder/Kronos, Tsinghua; NeurIPS 2025 workshop / AAAI) (written 27 Dec 2026, BEFORE running)
Kronos-small (24.7M parameters, context 512) with Kronos-Tokenizer-base, used zero-shot exactly as the repo's
example (T=1.0, top_p=0.9), averaging sample_count=3 forecasts.
A) 1-hour: every 4 hours, give it the last 400 hourly candles (open/high/low/close/volume) and forecast the next 4;
   trade the direction of (forecast close at +4h - last close) for 4 hours.
B) Daily (17:00 New York days): every day, last 400 daily candles, forecast the next day; trade that direction 1 day.
Markets: XAU/USD, EUR/USD, GBP/USD, USD/JPY (+ the other 6 if time allows). Period 2024-01-01 to 2026-12-24.
Kronos was published Aug 2025, so its training data may include 2024-mid 2025: report 2024-01..2025-06 and
2025-07..2026-12 (the honest out-of-sample part) separately. Cost: batch 16 spread per trade.
Pass: direction hit rate > 50% and profit after costs positive with t >= 2.0 in 2025-07..2026-12, on >= 3 of 4
main markets.
Change before running (CPU speed, ~2 s per 3-sample forecast): sample_count=1, and the 1-hour test forecasts every
8 hours (still a 4-hour trade) on XAU/USD and EUR/USD; the daily test runs all 4 markets. Model files verified
against Hugging Face's SHA-256 hashes.
