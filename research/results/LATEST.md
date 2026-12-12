# Weekly research - 2026-12-12

Same rules as the live bots, re-tested on the research library with the newest week added. Fair counting shown (cautious in the JSON). Results are in R (1R = the risk of one trade). Not financial advice.

## Price library

- EUR/USD: 42480 candles 2020-01-30 -> 2026-12-11 21:00:00+00:00 (+37 new)
- GBP/USD: 42524 candles 2020-01-30 -> 2026-12-11 21:00:00+00:00 (+37 new)
- USD/JPY: 42475 candles 2020-01-29 -> 2026-12-11 21:00:00+00:00 (+37 new)
- XAU/USD: 40566 candles 2020-01-24 -> 2026-12-11 21:00:00+00:00 (+36 new)
- AUD/USD: 42492 candles 2020-01-29 -> 2026-12-11 21:00:00+00:00 (+37 new)
- NZD/USD: 42510 candles 2020-01-29 -> 2026-12-11 21:00:00+00:00 (+37 new)
- USD/CAD: 42512 candles 2020-01-29 -> 2026-12-11 21:00:00+00:00 (+37 new)
- USD/CHF: 42492 candles 2020-01-29 -> 2026-12-11 21:00:00+00:00 (+37 new)
- EUR/JPY: 37652 candles 2020-11-10 -> 2026-12-11 21:00:00+00:00 (+37 new)
- GBP/JPY: 22855 candles 2023-03-31 -> 2026-12-11 21:00:00+00:00 (+37 new)
- EUR/GBP: 42524 candles 2020-01-30 -> 2026-12-11 21:00:00+00:00 (+37 new)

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
| Its own pairs | +42.0R / 451 trades | +28.4R / 56 trades | +9.6R / 13 trades | 92.7% | 2/3 |
| Other pairs (check) | -40.3R / 778 trades | +27.6R / 114 trades | +2.3R / 20 trades | 20.8% | 2/7 |

Per pair (whole period, fair): EUR/USD -7.3R, GBP/USD +24.6R, USD/JPY +24.7R

Live demo so far: no finished trades yet (pending 2, open 1)

## Forex signals 3 - fair value gap

| Pairs | Whole period | Last 52 weeks | Last 13 weeks | Beats random | Pairs + |
|---|---|---|---|---|---|
| Its own pairs | +75.1R / 1819 trades | +36.6R / 247 trades | +12.3R / 68 trades | 98.0% | 4/4 |
| Other pairs (check) | +17.6R / 2587 trades | -32.6R / 394 trades | -1.0R / 99 trades | 83.9% | 5/6 |

Per pair (whole period, fair): GBP/USD +6.0R, USD/CAD +8.2R, NZD/USD +42.1R, EUR/GBP +18.7R

Live demo so far: 5 finished, 1 wins (20.0%), total -2.25R, pending 1, open 2
