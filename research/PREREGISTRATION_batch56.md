# Batch 56 — "Follow the first hour" after big economic data (written 2 Jan 2027 MYT, BEFORE running)
Same rule as batch 54 CB2 (which passed for central bank decisions), now for high-impact DATA releases.
- Events: Forex Factory high-impact calendar 2007–2026, 8 currencies. Excluded: central bank decisions (tested in CB2) and
  anything that is not a data number: Speaks, Testifies, Press Conference, Minutes, Statement, Votes, Summary, Report,
  Meeting, Summit, Announcement, Projections, Assessment, Budget, Auction, Eurogroup, Hearings, Asset Purchase, Reserves,
  Survey, Financial Stability, Crude Oil Inventories; and all-day items with no time. Releases of the same currency at the
  same minute count as one event.
- Market: the currency vs USD (EUR/USD, GBP/USD, USD/JPY, AUD/USD, NZD/USD, USD/CAD, USD/CHF); USD data → all 7 + gold.
- Rule: move from the hourly open before (release − 5 min) to the close of the hour ending at (release + 60 min, rounded up).
  If |move| > 0.3 daily ATR(14), trade that direction from the next hour's open, close 24 h later; stop 1 daily ATR.
  One trade per market at a time (events while a trade is open on that market are skipped). R = profit / 1 ATR, one spread.
- Split: find 2007–14 / confirm 2015–26. Pass: confirm t ≥ 2, find positive, ≥ 5/8 currencies positive in confirm.
- If it passes: random same-weekday/same-hour control (other weeks, 20 runs), 2× spread, years positive, 2021–26 result.

## Results (2 Jan 2027) — fails
7,554 releases (USD 2,258). 2007–14 −38R, 2015–26 −30R (t −0.82), 48% wins, 4/8 currencies positive, 10/20 years positive,
2021–26 −39R. Random other-week control median −42R (real −68R beats only 35%). No edge: after ordinary data releases the
first-hour move does not carry on; only central bank decisions (batch 54 CB2) showed follow-through.
