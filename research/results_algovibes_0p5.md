# Test 17 - Algovibes viewer strategy, Nasdaq 100 CFD (Dukascopy mid, 5-min), 2012-01-18 -> 2026-11-27, cost 0.5 pt per fill

Median bid/ask spread: 2.11 pts. Bars: 1175840.

| Period | Exit | Trades | Total R | Avg R | Median R | Win | PF | Max DD (R) | Lose streak | Without best 5% | Long / short R | Years + | Random dir. median / best / p | % at 0.5% risk |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pre-2020 (out of sample) | full rules (trailing) | 1395 | 176.1 | 0.126 | -0.72 | 36.3% | 1.21 | -41.1 | 13 | -271.9 | 185.0 / -9.0 | 7/8 | -42.7 / 106.5 / 0.0 | 88.0% |
| 2020-2026 (replication) | full rules (trailing) | 1258 | 236.7 | 0.188 | -0.49 | 37.9% | 1.37 | -19.5 | 13 | -77.3 | 163.0 / 73.7 | 7/7 | 47.8 / 197.8 / 0.0 | 118.4% |
| pre-2020 (out of sample) | simple exit (stop + 15:55) | 1353 | 121.9 | 0.09 | -1.07 | 31.6% | 1.12 | -68.1 | 21 | -387.0 | 158.2 / -36.4 | 6/8 |  | 60.9% |
| 2020-2026 (replication) | simple exit (stop + 15:55) | 1211 | 333.9 | 0.276 | -1.01 | 38.9% | 1.46 | -14.2 | 14 | -19.7 | 220.0 / 113.9 | 7/7 |  | 167.0% |

## R by year (full rules)

- pre-2020 (out of sample): 2012: -2.9, 2013: 15.9, 2014: 15.3, 2015: 37.0, 2016: 35.0, 2017: 6.3, 2018: 47.9, 2019: 21.5
- 2020-2026 (replication): 2020: 15.0, 2021: 33.5, 2022: 37.3, 2023: 28.0, 2024: 55.7, 2025: 19.2, 2026: 48.0

## Verdict (pre-registered, out of sample before 2020): PASS