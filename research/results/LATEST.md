# Weekly research - 2026-12-17

Same rules as the live bots, re-tested on the research library with the newest week added. Fair counting shown (cautious in the JSON). Results are in R (1R = the risk of one trade). Not financial advice.

## Price library

- EUR/USD: 42561 candles 2020-01-30 -> 2026-12-17 06:00:00+00:00 (+81 new)
- GBP/USD: 42605 candles 2020-01-30 -> 2026-12-17 06:00:00+00:00 (+81 new)
- USD/JPY: 42556 candles 2020-01-29 -> 2026-12-17 06:00:00+00:00 (+81 new)
- XAU/USD: 40643 candles 2020-01-24 -> 2026-12-17 06:00:00+00:00 (+77 new)
- AUD/USD: 42573 candles 2020-01-29 -> 2026-12-17 06:00:00+00:00 (+81 new)
- NZD/USD: 42591 candles 2020-01-29 -> 2026-12-17 06:00:00+00:00 (+81 new)
- USD/CAD: 42593 candles 2020-01-29 -> 2026-12-17 06:00:00+00:00 (+81 new)
- USD/CHF: 42573 candles 2020-01-29 -> 2026-12-17 06:00:00+00:00 (+81 new)
- EUR/JPY: 37733 candles 2020-11-10 -> 2026-12-17 06:00:00+00:00 (+81 new)
- GBP/JPY: 22936 candles 2023-03-31 -> 2026-12-17 06:00:00+00:00 (+81 new)
- EUR/GBP: 42605 candles 2020-01-30 -> 2026-12-17 06:00:00+00:00 (+81 new)

## Forex signals (main bot) - its own weekly backtest

Period 2023-06-23 -> 2026-12-11

| Level | Trades | Win % | Total |
|---|---|---|---|
| low | 157 | 50.3 | +1.0R |
| moderate | 372 | 38.5 | -12.89R |
| high | 761 | 32.6 | -17.0R |
| focused | 93 | 42.4 | +6.11R |

## Forex signals 2 - order block

| Pairs | Whole period | Last 52 weeks | Last 13 weeks | Beats random | Pairs + |
|---|---|---|---|---|---|
| Its own pairs | +43.9R / 452 trades | +32.5R / 55 trades | +9.6R / 13 trades | 92.8% | 2/3 |
| Other pairs (check) | -35.4R / 782 trades | +28.7R / 113 trades | +3.3R / 22 trades | 23.5% | 2/7 |

Per pair (whole period, fair): EUR/USD -7.3R, GBP/USD +24.6R, USD/JPY +26.7R

Live demo so far: 1 finished, 1 wins (100.0%), total +1.98R, pending 1, open 0

## Forex signals 3 - fair value gap

| Pairs | Whole period | Last 52 weeks | Last 13 weeks | Beats random | Pairs + |
|---|---|---|---|---|---|
| Its own pairs | +75.0R / 1822 trades | +40.7R / 246 trades | +3.5R / 65 trades | 98.2% | 4/4 |
| Other pairs (check) | +21.6R / 2589 trades | -26.3R / 388 trades | -2.5R / 95 trades | 85.5% | 5/6 |

Per pair (whole period, fair): GBP/USD +9.0R, USD/CAD +6.1R, NZD/USD +41.1R, EUR/GBP +18.7R

Live demo so far: 8 finished, 2 wins (25.0%), total -3.94R, pending 2, open 0
