# Batch 46 - Timer-XL, FlowState, Kairos (written 29 Dec 2026, BEFORE running)
Models (zero-shot; files fetched through the user's browser, SHA-256 checked against Hugging Face):
 - thuml timer-base-84m (Timer-XL): direct next-patch head, context 384 (a multiple of its 96-point patch), inputs
   scaled per window; generate() does not run with available transformers versions, so the forward pass is used.
 - IBM granite-timeseries-flowstate-r1: median quantile, context 400, scale_factor from its own get_fixed_factor
   ("D" -> 24/365 for daily, "H" -> 1.0 for hourly).
 - mldi-lab Kairos_50m (NeurIPS 2026): median of its quantiles, context 400, average_with_flipped_input=True (as in its
   quick start); run with transformers 4.49 in a separate folder.
 - YingLong (Alibaba): NOT run - its code requires graphics-card-only libraries (flash_attn, xformers, fused layer
   norm, rotary kernel); a CPU rewrite would not be a fair test of the published model.
Design and pass rule EXACTLY as batches 31/33/39: daily (XAU/USD, EUR/USD, GBP/USD, USD/JPY), 2024-01..2025-06 and
2025-07..2026-12; R after spread. Pass = daily pooled t >= 2 in 2025-07..2026-12 with hit > 50% (and the 1-hour test
is then run). Follow-up rule as batch 39: any model x market with t >= 2 in 2025-07..2026-12 is re-run on 2014-2023
on all 10 markets and must again be positive with t >= 2 and beat always-buy where relevant.
