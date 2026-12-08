# Test 17 - Algovibes viewer strategy, Nasdaq 100 CFD (Dukascopy mid, 5-min), 2012-01-19 -> 2026-12-08, cost 1.0 pt per fill

Median bid/ask spread: 1.5 pts. Bars: 990616.

| Period | Exit | Trades | Total R | Avg R | Median R | Win | PF | Max DD (R) | Lose streak | Without best 5% | Long / short R | Years + | Random dir. median / best / p | % at 0.5% risk |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pre-2020 (out of sample) | full rules (trailing) | 1340 | -45.3 | -0.034 | -0.84 | 34.3% | 0.95 | -119.9 | 14 | -460.7 | 56.2 / -101.4 | 4/8 | -261.2 / -145.3 / 0.0 | -22.6% |
| 2020-2026 (replication) | full rules (trailing) | 1113 | 201.8 | 0.181 | -0.51 | 38.5% | 1.35 | -24.3 | 12 | -78.3 | 144.6 / 57.3 | 6/7 | 41.5 / 109.4 / 0.0 | 100.9% |
| pre-2020 (out of sample) | simple exit (stop + 15:55) | 1301 | -99.6 | -0.077 | -1.15 | 30.9% | 0.91 | -189.8 | 21 | -580.5 | 25.4 / -125.0 | 3/8 |  | -49.8% |
| 2020-2026 (replication) | simple exit (stop + 15:55) | 1069 | 293.5 | 0.275 | -1.02 | 39.3% | 1.45 | -16.3 | 12 | -23.2 | 200.8 / 92.7 | 7/7 |  | 146.8% |

## R by year (full rules)

- pre-2020 (out of sample): 2012: -72.4, 2013: -32.7, 2014: -8.5, 2015: 19.2, 2016: 16.1, 2017: -17.4, 2018: 47.5, 2019: 2.9
- 2020-2026 (replication): 2020: -2.8, 2021: 27.1, 2022: 40.6, 2023: 19.6, 2024: 56.9, 2025: 25.9, 2026: 34.6

## Verdict (pre-registered, out of sample before 2020): FAIL