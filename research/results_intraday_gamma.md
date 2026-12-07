# Test 18 - SPY intraday momentum (Zarattini/Aziz/Barbon) split by dealer gamma (2018-11-20 -> 2026-11-17, 1990 days, after costs)

Short-gamma days: 51.9% of the sample.

| Test | Result | Verdict |
|---|---|---|
| H1 short minus long gamma, 1x | 2.71 bp/day, p = 0.077 | fail |
| H2 same, controlling for volatility and gap | 5.1 bp/day, t = 2.53 | PASS |
| H3 gap in every period | {'2018-21': 1.2, '2022-23': 5.91, '2024-26': 1.74} | PASS |

**Gamma as a filter: not supported.**

## By gamma quintile (1 = most negative vs the past year)

| Quintile | Days | Traded | Avg/day | Win (traded days) | Sharpe |
|---|---|---|---|---|---|
| 1 | 406 | 76.8% | -1.85 bp | 44.2% | -0.47 |
| 2 | 346 | 66.5% | 6.91 bp | 51.7% | 2.31 |
| 3 | 336 | 57.4% | 5.83 bp | 50.3% | 2.23 |
| 4 | 310 | 50.3% | 2.89 bp | 46.2% | 1.53 |
| 5 | 396 | 48.7% | -0.57 bp | 40.4% | -0.39 |

## Accounts

| Version | Return/yr | Sharpe | Worst fall |
|---|---|---|---|
| always 1x | 6.32% | 0.92 | -11.78% |
| short gamma only 1x | 4.94% | 0.82 | -12.11% |
| always paper sizing | 18.2% | 1.23 | -22.39% |
| short gamma only paper sizing | 12.72% | 1.13 | -16.71% |
| spy buy and hold | 13.65% | 0.75 | -34.23% |
