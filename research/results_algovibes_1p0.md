# Test 17 - Algovibes viewer strategy, Nasdaq 100 CFD (Dukascopy mid, 5-min), 2012-01-18 -> 2026-11-27, cost 1.0 pt per fill

Median bid/ask spread: 2.11 pts. Bars: 1175840.

| Period | Exit | Trades | Total R | Avg R | Median R | Win | PF | Max DD (R) | Lose streak | Without best 5% | Long / short R | Years + | Random dir. median / best / p | % at 0.5% risk |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pre-2020 (out of sample) | full rules (trailing) | 1395 | -43.7 | -0.031 | -0.83 | 34.1% | 0.96 | -118.1 | 14 | -478.0 | 59.3 / -102.9 | 4/8 | -256.9 / -107.3 / 0.0 | -21.8% |
| 2020-2026 (replication) | full rules (trailing) | 1258 | 207.6 | 0.165 | -0.51 | 37.7% | 1.31 | -21.6 | 13 | -104.7 | 145.9 / 61.7 | 7/7 | 19.3 / 169.2 / 0.0 | 103.8% |
| pre-2020 (out of sample) | simple exit (stop + 15:55) | 1353 | -92.5 | -0.068 | -1.14 | 30.8% | 0.92 | -179.2 | 21 | -588.4 | 34.9 / -127.5 | 3/8 |  | -46.3% |
| 2020-2026 (replication) | simple exit (stop + 15:55) | 1211 | 306.0 | 0.253 | -1.02 | 38.8% | 1.41 | -15.2 | 14 | -46.1 | 203.4 / 102.6 | 7/7 |  | 153.0% |

## R by year (full rules)

- pre-2020 (out of sample): 2012: -72.4, 2013: -30.9, 2014: -9.1, 2015: 21.6, 2016: 16.1, 2017: -17.4, 2018: 37.7, 2019: 10.7
- 2020-2026 (replication): 2020: 9.5, 2021: 27.9, 2022: 33.5, 2023: 22.9, 2024: 51.6, 2025: 16.3, 2026: 45.9

## Verdict (pre-registered, out of sample before 2020): FAIL