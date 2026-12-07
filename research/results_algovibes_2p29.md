# Test 17 - Algovibes viewer strategy, Nasdaq 100 CFD (Dukascopy mid, 5-min), 2012-01-18 -> 2026-11-27, cost 2.29 pt per fill

Median bid/ask spread: 2.11 pts. Bars: 1175840.

| Period | Exit | Trades | Total R | Avg R | Median R | Win | PF | Max DD (R) | Lose streak | Without best 5% | Long / short R | Years + | Random dir. median / best / p | % at 0.5% risk |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pre-2020 (out of sample) | full rules (trailing) | 1395 | -610.7 | -0.438 | -1.14 | 29.2% | 0.57 | -621.5 | 24 | -1011.5 | -265.3 / -345.4 | 1/8 | -822.7 / -671.0 / 0.0 | -305.3% |
| 2020-2026 (replication) | full rules (trailing) | 1258 | 132.5 | 0.105 | -0.57 | 37.0% | 1.19 | -28.5 | 13 | -175.6 | 101.6 / 30.9 | 6/7 | -42.0 / 102.9 / 0.0 | 66.3% |
| pre-2020 (out of sample) | simple exit (stop + 15:55) | 1353 | -645.6 | -0.477 | -1.33 | 28.5% | 0.6 | -660.3 | 21 | -1108.8 | -283.1 / -362.5 | 1/8 |  | -322.8% |
| 2020-2026 (replication) | simple exit (stop + 15:55) | 1211 | 233.8 | 0.193 | -1.05 | 38.3% | 1.3 | -19.8 | 14 | -114.3 | 160.5 / 73.3 | 7/7 |  | 116.9% |

## R by year (full rules)

- pre-2020 (out of sample): 2012: -251.9, 2013: -151.6, 2014: -72.2, 2015: -18.1, 2016: -32.7, 2017: -78.5, 2018: 11.5, 2019: -17.0
- 2020-2026 (replication): 2020: -4.7, 2021: 13.5, 2022: 23.8, 2023: 9.8, 2024: 40.8, 2025: 8.7, 2026: 40.7

## Verdict (pre-registered, out of sample before 2020): FAIL