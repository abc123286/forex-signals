# Batch 36 - Amazon Chronos-2 and TabPFN-TS (written 28 Dec 2026, BEFORE running)
Chronos-2 (amazon/chronos-2, file checked against Hugging Face's SHA-256): run zero-shot with EXACTLY the batch 31
design and pass rule (daily: XAU/USD, EUR/USD, GBP/USD, USD/JPY; 1-hour: XAU/USD, EUR/USD; 2024-01..2025-06 and
2025-07..2026-12; median forecast; R after spread). Same follow-up rule as batch 33: any model x market with t >= 2 in
2025-07..2026-12 is re-run on 2014-2023 on all 10 markets and must again be positive with t >= 2.
TabPFN-TS (Prior Labs, v3.5-fast checkpoint, SHA-256 checked): NOT run - on this 2-core CPU machine without a
graphics card one forecast takes ~40 s while sharing the CPU (16 forecasts > 10 min), and a fair test needs
~3,000-7,000 forecasts. A cut-down sample would not be a fair test, so none is reported.
