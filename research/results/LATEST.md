# Weekly research - 2026-12-26

Same rules as the live bots, re-tested on the research library with the newest week added. Fair counting shown (cautious in the JSON). Results are in R (1R = the risk of one trade). Not financial advice.

## Price library

- EUR/USD: 42720 candles 2020-01-30 -> 2026-12-25 21:00:00+00:00 (+120 new)
- GBP/USD: 42764 candles 2020-01-30 -> 2026-12-25 21:00:00+00:00 (+120 new)
- USD/JPY: 42715 candles 2020-01-29 -> 2026-12-25 21:00:00+00:00 (+120 new)
- XAU/USD: 40796 candles 2020-01-24 -> 2026-12-25 21:00:00+00:00 (+115 new)
- AUD/USD: 42732 candles 2020-01-29 -> 2026-12-25 21:00:00+00:00 (+120 new)
- NZD/USD: 42750 candles 2020-01-29 -> 2026-12-25 21:00:00+00:00 (+120 new)
- USD/CAD: 42752 candles 2020-01-29 -> 2026-12-25 21:00:00+00:00 (+120 new)
- USD/CHF: 42732 candles 2020-01-29 -> 2026-12-25 21:00:00+00:00 (+120 new)
- EUR/JPY: 37892 candles 2020-11-10 -> 2026-12-25 21:00:00+00:00 (+120 new)
- GBP/JPY: 23095 candles 2023-03-31 -> 2026-12-25 21:00:00+00:00 (+120 new)
- EUR/GBP: 42764 candles 2020-01-30 -> 2026-12-25 21:00:00+00:00 (+120 new)

## Forex signals (main bot) - its own weekly backtest

Period 2023-07-13 -> 2026-12-25

| Level | Trades | Win % | Total |
|---|---|---|---|
| low | 155 | 50.3 | +1.0R |
| moderate | 368 | 38.4 | -13.89R |
| high | 751 | 33.0 | -7.0R |
| focused | 92 | 41.8 | +4.61R |

## Forex signals 2 - order block

| Pairs | Whole period | Last 52 weeks | Last 13 weeks | Beats random | Pairs + |
|---|---|---|---|---|---|
| Its own pairs | +43.9R / 452 trades | +30.5R / 54 trades | +8.6R / 11 trades | 92.8% | 2/3 |
| Other pairs (check) | -36.5R / 783 trades | +28.7R / 113 trades | +2.2R / 23 trades | 23.9% | 2/7 |

Per pair (whole period, fair): EUR/USD -7.3R, GBP/USD +24.6R, USD/JPY +26.7R

Live demo so far: 1 finished, 1 wins (100.0%), total +1.98R, pending 0, open 0

## Forex signals 3 - fair value gap

| Pairs | Whole period | Last 52 weeks | Last 13 weeks | Beats random | Pairs + |
|---|---|---|---|---|---|
| Its own pairs | +72.6R / 1827 trades | +35.5R / 248 trades | -2.4R / 65 trades | 97.4% | 4/4 |
| Other pairs (check) | +17.1R / 2599 trades | -29.1R / 393 trades | -11.5R / 97 trades | 85.0% | 5/6 |

Per pair (whole period, fair): GBP/USD +10.0R, USD/CAD +6.1R, NZD/USD +38.9R, EUR/GBP +17.6R

Live demo so far: 13 finished, 3 wins (23.1%), total -6.24R, pending 0, open 0
