# Batch 43 - Kronos-base, last check on the Kronos lead (written 29 Dec 2026, BEFORE running)
Why: Kronos-small daily (batch 30) was positive out of sample (2025-07..2026-12) on all 4 main markets but weakly
(t 0.2-1.5), lost in 2024-01..2025-06, and by the batch-31/33 follow-up rule it is not proven. If its daily skill
were real, the larger Kronos-base (102M parameters, same tokenizer, file SHA-256 checked) should show it too.
Design: EXACTLY batch 30's daily test (17:00 New York days, last 400 daily candles OHLCV, forecast next day,
T=1.0, top_p=0.9, sample_count=1, trade that direction for 1 day, batch-16 spread), on all 10 markets.
Report 2024-01..2025-06 (may overlap Kronos training data) and 2025-07..2026-12 (out of sample) separately.
Pass (all three needed), judged on 2025-07..2026-12 only:
 1) batch 30's own rule: hit rate > 50% and t >= 2.0 on >= 3 of the 4 main markets (XAU, EUR/USD, GBP/USD, USD/JPY);
 2) pooled over all 10 markets: t >= 2.0 and positive on >= 6 of 10;
 3) on gold, better than always-buy (+15.1R in that period).
An older-years re-check is NOT meaningful for Kronos: its training data likely includes 2014-2023, so a good result
there would not count. If it fails here, the Kronos lead is closed.
