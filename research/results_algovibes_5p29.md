# Test 17 - Algovibes viewer strategy, Nasdaq 100 CFD (Dukascopy mid, 5-min), 2012-01-18 -> 2026-11-27, cost 5.29 pt per fill

Median bid/ask spread: 2.11 pts. Bars: 1175840.

| Period | Exit | Trades | Total R | Avg R | Median R | Win | PF | Max DD (R) | Lose streak | Without best 5% | Long / short R | Years + | Random dir. median / best / p | % at 0.5% risk |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pre-2020 (out of sample) | full rules (trailing) | 1395 | -1929.2 | -1.383 | -1.62 | 21.1% | 0.22 | -1929.2 | 38 | -2261.3 | -1020.0 / -909.2 | 0/8 | -2108.9 / -1952.1 / 0.0 | -964.6% |
| 2020-2026 (replication) | full rules (trailing) | 1258 | -42.1 | -0.033 | -0.72 | 35.2% | 0.95 | -110.8 | 13 | -340.8 | -1.2 / -40.9 | 3/7 | -213.5 / -68.4 / 0.0 | -21.1% |
| pre-2020 (out of sample) | simple exit (stop + 15:55) | 1353 | -1932.0 | -1.428 | -1.82 | 22.5% | 0.27 | -1933.9 | 32 | -2328.1 | -1022.8 / -909.1 | 0/8 |  | -966.0% |
| 2020-2026 (replication) | simple exit (stop + 15:55) | 1211 | 66.1 | 0.055 | -1.13 | 37.3% | 1.07 | -47.5 | 14 | -272.8 | 60.8 / 5.2 | 5/7 |  | 33.0% |

## R by year (full rules)

- pre-2020 (out of sample): 2012: -669.2, 2013: -432.4, 2014: -219.0, 2015: -110.5, 2016: -146.3, 2017: -220.8, 2018: -49.6, 2019: -81.5
- 2020-2026 (replication): 2020: -37.7, 2021: -20.2, 2022: 1.3, 2023: -20.8, 2024: 15.7, 2025: -9.0, 2026: 28.5

## Verdict (pre-registered, out of sample before 2020): FAIL