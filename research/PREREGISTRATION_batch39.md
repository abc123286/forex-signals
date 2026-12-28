# Batch 39 - TiRex, Moirai 2.0, Time-MoE (written 29 Dec 2026, BEFORE running)
Models (zero-shot; files fetched through the user's browser, SHA-256 checked against Hugging Face):
 - NX-AI TiRex (xLSTM), median forecast, 400-point context (torch backend, CPU)
 - Salesforce Moirai 2.0-R-small, median (0.5 quantile), 400-point context
 - Time-MoE 50M (Time-MoE/Time-MoE), direct multi-horizon head, 400-point context, inputs scaled per window
   (as its own generate() does); called directly because its generate() does not work with today's transformers.
EXACTLY the batch 31/33 design and pass rule (daily: XAU/USD, EUR/USD, GBP/USD, USD/JPY; 1-hour every 8 h,
+4 h: XAU/USD, EUR/USD; 2024-01..2025-06 and 2025-07..2026-12; R after spread).
Follow-up rule: any model x market with t >= 2 in 2025-07..2026-12 is re-run on 2014-2023 on all 10 markets and
must again be positive with t >= 2 there, and beat always-buy where relevant.
