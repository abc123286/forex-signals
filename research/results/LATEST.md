# Weekly research - 2026-12-05

Same rules as the live bots, re-tested on the research library with the newest week added. Fair counting shown (cautious in the JSON). Results are in R (1R = the risk of one trade). Not financial advice.

## Price library

- EUR/USD: 22703 candles 2023-04-03 -> 2026-12-04 21:00:00+00:00 (+0 new)
- GBP/USD: download failed: You have run out of API credits for the current minute. 9 API credits were used, with the current limit being 8. Wait for the next minute or consider switching to a higher tier plan at https://twelvedata.com/pricing
- USD/JPY: 22738 candles 2023-03-31 -> 2026-12-04 21:00:00+00:00 (+0 new)
- XAU/USD: 21584 candles 2023-04-14 -> 2026-12-04 21:00:00+00:00 (+0 new)
- AUD/USD: 22687 candles 2023-04-04 -> 2026-12-04 21:00:00+00:00 (+0 new)
- NZD/USD: 22676 candles 2023-04-05 -> 2026-12-04 21:00:00+00:00 (+0 new)
- USD/CAD: 22713 candles 2023-04-03 -> 2026-12-04 21:00:00+00:00 (+0 new)
- USD/CHF: 22735 candles 2023-03-31 -> 2026-12-04 21:00:00+00:00 (+0 new)
- EUR/JPY: 22735 candles 2023-03-31 -> 2026-12-04 21:00:00+00:00 (+0 new)
- GBP/JPY: 22735 candles 2023-03-31 -> 2026-12-04 21:00:00+00:00 (+0 new)
- EUR/GBP: 22735 candles 2023-03-31 -> 2026-12-04 21:00:00+00:00 (+0 new)

## Forex signals (main bot) - its own weekly backtest

Period 2023-06-07 -> 2026-11-30

| Level | Trades | Win % | Total |
|---|---|---|---|
| low | 156 | 49.4 | -2.0R |
| moderate | 372 | 38.0 | -17.89R |
| high | 760 | 32.4 | -22.0R |
| focused | 89 | 43.2 | +7.61R |

## Forex signals 2 - order block

| Pairs | Whole period | Last 52 weeks | Last 13 weeks | Beats random | Pairs + |
|---|---|---|---|---|---|
| Its own pairs | +69.2R / 247 trades | +24.6R / 58 trades | +7.6R / 12 trades | 99.7% | 3/3 |
| Other pairs (check) | -9.1R / 474 trades | +24.4R / 117 trades | +3.4R / 19 trades | 38.8% | 3/7 |

Per pair (whole period, fair): EUR/USD +3.9R, GBP/USD +30.8R, USD/JPY +34.5R

Live demo so far: {'closed': 0, 'wins': 0, 'win_rate': None, 'total_r': 0, 'avg_r': None, 'pending': 0, 'open': 0}

## Forex signals 3 - fair value gap

| Pairs | Whole period | Last 52 weeks | Last 13 weeks | Beats random | Pairs + |
|---|---|---|---|---|---|
| Its own pairs | +121.9R / 950 trades | +46.5R / 246 trades | +23.3R / 66 trades | 100.0% | 4/4 |
| Other pairs (check) | -44.2R / 1511 trades | -30.8R / 398 trades | +4.3R / 91 trades | 37.4% | 1/6 |

Per pair (whole period, fair): GBP/USD +27.1R, USD/CAD +40.5R, NZD/USD +29.5R, EUR/GBP +24.8R

Live demo so far: {'closed': 0, 'wins': 0, 'win_rate': None, 'total_r': 0, 'avg_r': None, 'pending': 0, 'open': 0}
