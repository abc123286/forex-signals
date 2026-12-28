# Batch 31 - big-lab time-series AI models (written 28 Dec 2026, BEFORE running)
Models (+ IBM Tiny Time Mixers r2, 512-point context, added 28 Dec before running) (zero-shot; TimesFM file fetched in 19 parts and verified against Google's SHA-256, univariate on closing prices, as their authors intend; the median forecast is used):
 - Amazon Chronos-Bolt-small (amazon-science/chronos-forecasting)
 - Google TimesFM 2.5 200M (google-research/timesfm)
 - Salesforce Moirai 1.1-R small (SalesforceAIResearch/uni2ts)
Exactly the same design as batch 30 (Kronos), so results are comparable:
 A) daily (17:00 New York days): last 400 daily closes -> forecast next day; trade that direction for 1 day;
    XAU/USD, EUR/USD, GBP/USD, USD/JPY.  B) 1-hour: every 8 hours, last 400 hourly closes -> forecast +4 hours;
    trade 4 hours; XAU/USD, EUR/USD. Period 2024-01-01..2026-12-24, split 2024-01..2025-06 / 2025-07..2026-12.
Scored in R (1R = ATR(14) known before the forecast; x2 for the 4-hour trades), after batch 16 spreads.
Pass (per model): hit rate > 50% and pooled t >= 2.0 in 2025-07..2026-12 on the daily test AND positive in
2024-01..2025-06 as well; for 1-hour the same on both markets.

## Follow-up check (added 28 Dec, after seeing TTM gold daily t=3.17 in 2025-07..2026-12)
One strong result among ~22 model x market tests needs an independent check before it means anything:
run the same TTM daily test on 2014-2023 (years not used so far) on all 10 markets. It only counts if gold is
again positive with t >= 2 over 2014-2023 and most years positive.
