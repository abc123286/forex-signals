# Batch 33 - three more time-series AI models (written 28 Dec 2026, BEFORE running)
Models (zero-shot, files fetched through the user's browser and checked against Hugging Face's SHA-256):
 - Datadog Toto-Open-Base-1.0 (DataDog/toto) - mean forecast, 512-point context (a multiple of its 64-step patch)
 - Tsinghua THUML Sundial-base-128m - median of 20 generated paths, 400-point context
 - Lag-Llama (time-series-foundation-models/lag-llama) - median of 20 samples, its default 32-step context
   plus the long lag features it needs (up to 1,200 past closes are passed so the lags are filled)
Exactly the same design as batch 31 (Chronos / TimesFM / Moirai / TTM), so results are directly comparable:
 A) daily (17:00 New York days): forecast next day's close; trade that direction for 1 day;
    XAU/USD, EUR/USD, GBP/USD, USD/JPY.
 B) 1-hour: every 8 hours forecast +4 hours; trade 4 hours; XAU/USD, EUR/USD.
 Period 2024-01-01..2026-12-24, split 2024-01..2025-06 / 2025-07..2026-12.
Scored in R (1R = ATR(14) known before the forecast; x2 for the 4-hour trades), after batch 16 spreads.
Pass (per model): hit rate > 50% and pooled t >= 2.0 in 2025-07..2026-12 on the daily test AND positive in
2024-01..2025-06 as well; for 1-hour the same on both markets.
Follow-up rule (fixed now, because the TTM gold result taught us to): any single model x market with t >= 2 in
2025-07..2026-12 is re-run on 2014-2023 on all 10 markets, and only counts if it is again positive with t >= 2
there and most years are positive. Always-buy gold daily (+15.1R in 2025-07..2026-12) is the bar to beat on gold.
