# Weekly research - 2027-01-02

Same rules as the live bots, re-tested on the research library with the newest week added. Fair counting shown (cautious in the JSON). Results are in R (1R = the risk of one trade). Not financial advice.

## Price library

- EUR/USD: 42728 candles 2020-01-30 -> 2026-12-31 21:00:00+00:00 (+8 new)
- GBP/USD: 42757 candles 2020-01-30 -> 2026-12-31 21:00:00+00:00 (+-7 new)
- USD/JPY: 42727 candles 2020-01-29 -> 2026-12-31 21:00:00+00:00 (+12 new)
- XAU/USD: 40819 candles 2020-01-24 -> 2026-12-31 21:00:00+00:00 (+23 new)
- AUD/USD: 42727 candles 2020-01-29 -> 2026-12-31 21:00:00+00:00 (+-5 new)
- NZD/USD: 42740 candles 2020-01-29 -> 2026-12-31 21:00:00+00:00 (+-10 new)
- USD/CAD: 42737 candles 2020-01-29 -> 2026-12-31 21:00:00+00:00 (+-15 new)
- USD/CHF: 42739 candles 2020-01-29 -> 2026-12-31 21:00:00+00:00 (+7 new)
- EUR/JPY: 37882 candles 2020-11-10 -> 2026-12-31 21:00:00+00:00 (+-10 new)
- GBP/JPY: 23124 candles 2023-03-31 -> 2026-12-31 21:00:00+00:00 (+29 new)
- EUR/GBP: 42748 candles 2020-01-30 -> 2026-12-31 21:00:00+00:00 (+-16 new)

## Forex signals (main bot) - its own weekly backtest

Period 2023-07-24 -> 2026-12-31

| Level | Trades | Win % | Total |
|---|---|---|---|
| low | 154 | 50.0 | +0.0R |
| moderate | 366 | 38.6 | -11.89R |
| high | 749 | 33.2 | -2.0R |
| focused | 90 | 41.6 | +4.11R |

## Forex signals 2 - order block

| Pairs | Whole period | Last 52 weeks | Last 13 weeks | Beats random | Pairs + |
|---|---|---|---|---|---|
| Its own pairs | +42.6R / 452 trades | +31.5R / 53 trades | +8.6R / 11 trades | 92.8% | 2/3 |
| Other pairs (check) | -30.3R / 780 trades | +29.8R / 112 trades | +3.2R / 22 trades | 25.1% | 2/7 |

Per pair (whole period, fair): EUR/USD -8.6R, GBP/USD +24.6R, USD/JPY +26.7R

Live demo so far: 1 finished, 1 wins (100.0%), total +1.98R, pending 2, open 0

## Forex signals 3 - fair value gap

| Pairs | Whole period | Last 52 weeks | Last 13 weeks | Beats random | Pairs + |
|---|---|---|---|---|---|
| Its own pairs | +69.3R / 1827 trades | +31.6R / 246 trades | -8.3R / 62 trades | 98.0% | 4/4 |
| Other pairs (check) | +27.1R / 2606 trades | -31.3R / 395 trades | -8.8R / 98 trades | 88.7% | 5/6 |

Per pair (whole period, fair): GBP/USD +11.0R, USD/CAD +4.0R, NZD/USD +39.7R, EUR/GBP +14.6R

Live demo so far: 14 finished, 3 wins (21.4%), total -7.35R, pending 2, open 0
