# Test 17 - Algovibes viewer strategy, Nasdaq 100 CFD (Dukascopy mid, 5-min), 2012-01-18 -> 2026-11-27, cost 0.79 pt per fill

Median bid/ask spread: 2.11 pts. Bars: 1175840.

| Period | Exit | Trades | Total R | Avg R | Median R | Win | PF | Max DD (R) | Lose streak | Without best 5% | Long / short R | Years + | Random dir. median / best / p | % at 0.5% risk |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pre-2020 (out of sample) | full rules (trailing) | 1395 | 48.6 | 0.035 | -0.79 | 35.0% | 1.05 | -72.4 | 13 | -391.4 | 112.1 / -63.5 | 5/8 | -179.5 / -30.5 / 0.0 | 24.3% |
| 2020-2026 (replication) | full rules (trailing) | 1258 | 219.8 | 0.175 | -0.5 | 37.8% | 1.34 | -20.7 | 13 | -93.2 | 153.1 / 66.8 | 7/7 | 43.7 / 188.6 / 0.0 | 109.9% |
| pre-2020 (out of sample) | simple exit (stop + 15:55) | 1353 | -2.5 | -0.002 | -1.11 | 31.3% | 1.0 | -103.9 | 21 | -503.8 | 86.7 / -89.2 | 4/8 |  | -1.2% |
| 2020-2026 (replication) | simple exit (stop + 15:55) | 1211 | 317.7 | 0.262 | -1.02 | 38.9% | 1.43 | -14.8 | 14 | -35.0 | 210.3 / 107.4 | 7/7 |  | 158.9% |

## R by year (full rules)

- pre-2020 (out of sample): 2012: -43.2, 2013: -11.3, 2014: 1.1, 2015: 28.1, 2016: 24.1, 2017: -7.4, 2018: 42.0, 2019: 15.3
- 2020-2026 (replication): 2020: 11.8, 2021: 30.3, 2022: 35.1, 2023: 25.1, 2024: 53.3, 2025: 17.5, 2026: 46.8

## Verdict (pre-registered, out of sample before 2020): FAIL