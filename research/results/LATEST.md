# Weekly research - 2026-12-10

Same rules as the live bots, re-tested on the research library with the newest week added. Fair counting shown (cautious in the JSON). Results are in R (1R = the risk of one trade). Not financial advice.

## Price library

- EUR/USD: 42443 candles 2020-01-30 -> 2026-12-10 08:00:00+00:00 (+83 new)
- GBP/USD: 42487 candles 2020-01-30 -> 2026-12-10 08:00:00+00:00 (+83 new)
- USD/JPY: 42438 candles 2020-01-29 -> 2026-12-10 08:00:00+00:00 (+83 new)
- XAU/USD: 40530 candles 2020-01-24 -> 2026-12-10 08:00:00+00:00 (+79 new)
- AUD/USD: 42455 candles 2020-01-29 -> 2026-12-10 08:00:00+00:00 (+83 new)
- NZD/USD: 42473 candles 2020-01-29 -> 2026-12-10 08:00:00+00:00 (+83 new)
- USD/CAD: 42475 candles 2020-01-29 -> 2026-12-10 08:00:00+00:00 (+83 new)
- USD/CHF: 42455 candles 2020-01-29 -> 2026-12-10 08:00:00+00:00 (+83 new)
- EUR/JPY: 37615 candles 2020-11-10 -> 2026-12-10 08:00:00+00:00 (+83 new)
- GBP/JPY: 22818 candles 2023-03-31 -> 2026-12-10 08:00:00+00:00 (+83 new)
- EUR/GBP: 42487 candles 2020-01-30 -> 2026-12-10 08:00:00+00:00 (+83 new)

## Forex signals (main bot) - its own weekly backtest

Period 2023-06-14 -> 2026-12-04

| Level | Trades | Win % | Total |
|---|---|---|---|
| low | 156 | 50.0 | +0.0R |
| moderate | 373 | 37.9 | -18.89R |
| high | 760 | 32.5 | -19.0R |
| focused | 91 | 42.2 | +5.61R |

## Forex signals 2 - order block

| Pairs | Whole period | Last 52 weeks | Last 13 weeks | Beats random | Pairs + |
|---|---|---|---|---|---|
| Its own pairs | +42.0R / 451 trades | +27.6R / 58 trades | +9.6R / 13 trades | 92.7% | 2/3 |
| Other pairs (check) | -40.3R / 778 trades | +26.5R / 115 trades | +2.3R / 20 trades | 20.8% | 2/7 |

Per pair (whole period, fair): EUR/USD -7.3R, GBP/USD +24.6R, USD/JPY +24.7R

Live demo so far: no finished trades yet (pending 0, open 0)

## Forex signals 3 - fair value gap

| Pairs | Whole period | Last 52 weeks | Last 13 weeks | Beats random | Pairs + |
|---|---|---|---|---|---|
| Its own pairs | +79.2R / 1815 trades | +41.5R / 245 trades | +16.3R / 67 trades | 98.7% | 4/4 |
| Other pairs (check) | +22.8R / 2582 trades | -27.6R / 392 trades | +6.1R / 95 trades | 82.6% | 5/6 |

Per pair (whole period, fair): GBP/USD +8.1R, USD/CAD +9.2R, NZD/USD +43.1R, EUR/GBP +18.7R

Live demo so far: 2 finished, 1 wins (50.0%), total +0.84R, pending 1, open 0
