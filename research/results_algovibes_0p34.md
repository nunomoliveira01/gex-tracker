# Test 17 - Algovibes viewer strategy, Nasdaq 100 CFD (Dukascopy mid, 5-min), 2012-01-18 -> 2026-11-27, cost 0.34 pt per fill

Median bid/ask spread: 2.11 pts. Bars: 1175840.

| Period | Exit | Trades | Total R | Avg R | Median R | Win | PF | Max DD (R) | Lose streak | Without best 5% | Long / short R | Years + | Random dir. median / best / p | % at 0.5% risk |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pre-2020 (out of sample) | full rules (trailing) | 1395 | 246.4 | 0.177 | -0.67 | 36.8% | 1.3 | -32.2 | 13 | -205.9 | 225.3 / 21.1 | 8/8 | 13.4 / 161.7 / 0.0 | 123.2% |
| 2020-2026 (replication) | full rules (trailing) | 1258 | 246.0 | 0.196 | -0.48 | 38.1% | 1.39 | -18.9 | 13 | -68.5 | 168.5 / 77.5 | 7/7 | 69.4 / 214.3 / 0.0 | 123.0% |
| pre-2020 (out of sample) | simple exit (stop + 15:55) | 1353 | 190.5 | 0.141 | -1.05 | 31.7% | 1.19 | -52.9 | 21 | -322.6 | 197.7 / -7.2 | 7/8 |  | 95.2% |
| 2020-2026 (replication) | simple exit (stop + 15:55) | 1211 | 342.9 | 0.283 | -1.01 | 38.9% | 1.48 | -14.0 | 14 | -11.3 | 225.3 / 117.6 | 7/7 |  | 171.4% |

## R by year (full rules)

- pre-2020 (out of sample): 2012: 19.4, 2013: 30.8, 2014: 23.2, 2015: 41.9, 2016: 41.1, 2017: 13.9, 2018: 51.1, 2019: 24.9
- 2020-2026 (replication): 2020: 16.7, 2021: 35.3, 2022: 38.5, 2023: 29.7, 2024: 57.1, 2025: 20.2, 2026: 48.6

## Verdict (pre-registered, out of sample before 2020): PASS