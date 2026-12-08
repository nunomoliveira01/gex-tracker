# Test 17 - Algovibes viewer strategy, Nasdaq 100 CFD (Dukascopy mid, 5-min), 2012-01-19 -> 2026-12-08, cost 0.5 pt per fill

Median bid/ask spread: 1.5 pts. Bars: 990616.

| Period | Exit | Trades | Total R | Avg R | Median R | Win | PF | Max DD (R) | Lose streak | Without best 5% | Long / short R | Years + | Random dir. median / best / p | % at 0.5% risk |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pre-2020 (out of sample) | full rules (trailing) | 1340 | 168.3 | 0.126 | -0.72 | 36.6% | 1.2 | -41.1 | 13 | -260.2 | 178.4 / -10.0 | 7/8 | -53.1 / 62.7 / 0.0 | 84.2% |
| 2020-2026 (replication) | full rules (trailing) | 1113 | 227.4 | 0.204 | -0.49 | 38.8% | 1.4 | -22.5 | 12 | -54.3 | 159.7 / 67.7 | 7/7 | 66.5 / 134.4 / 0.0 | 113.7% |
| pre-2020 (out of sample) | simple exit (stop + 15:55) | 1301 | 109.0 | 0.084 | -1.07 | 31.7% | 1.11 | -70.6 | 21 | -384.4 | 145.5 / -36.5 | 6/8 |  | 54.5% |
| 2020-2026 (replication) | simple exit (stop + 15:55) | 1069 | 318.0 | 0.297 | -1.01 | 39.5% | 1.5 | -15.1 | 12 | -0.2 | 215.4 / 102.6 | 7/7 |  | 159.0% |

## R by year (full rules)

- pre-2020 (out of sample): 2012: -2.9, 2013: 12.6, 2014: 14.1, 2015: 34.0, 2016: 35.0, 2017: 6.3, 2018: 56.5, 2019: 12.7
- 2020-2026 (replication): 2020: 2.1, 2021: 32.1, 2022: 43.8, 2023: 24.1, 2024: 60.5, 2025: 28.4, 2026: 36.4

## Verdict (pre-registered, out of sample before 2020): PASS