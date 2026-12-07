# Test 17 - Algovibes viewer strategy, Nasdaq 100 CFD (Dukascopy mid, 5-min), 2012-01-18 -> 2026-11-27, cost 1.29 pt per fill

Median bid/ask spread: 2.11 pts. Bars: 1175840.

| Period | Exit | Trades | Total R | Avg R | Median R | Win | PF | Max DD (R) | Lose streak | Without best 5% | Long / short R | Years + | Random dir. median / best / p | % at 0.5% risk |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pre-2020 (out of sample) | full rules (trailing) | 1395 | -171.1 | -0.123 | -0.93 | 33.2% | 0.84 | -217.9 | 22 | -597.6 | -13.7 / -157.4 | 4/8 | -393.9 / -244.0 / 0.0 | -85.6% |
| 2020-2026 (replication) | full rules (trailing) | 1258 | 190.7 | 0.152 | -0.53 | 37.6% | 1.28 | -22.8 | 13 | -120.7 | 135.9 / 54.8 | 7/7 | 15.1 / 160.0 / 0.0 | 95.4% |
| pre-2020 (out of sample) | simple exit (stop + 15:55) | 1353 | -216.9 | -0.16 | -1.19 | 30.5% | 0.83 | -284.9 | 21 | -705.3 | -36.6 / -180.3 | 1/8 |  | -108.4% |
| 2020-2026 (replication) | simple exit (stop + 15:55) | 1211 | 289.8 | 0.239 | -1.03 | 38.8% | 1.39 | -15.9 | 14 | -61.5 | 193.7 / 96.0 | 7/7 |  | 144.9% |

## R by year (full rules)

- pre-2020 (out of sample): 2012: -112.8, 2013: -58.1, 2014: -23.3, 2015: 12.7, 2016: 5.1, 2017: -31.1, 2018: 31.8, 2019: 4.5
- 2020-2026 (replication): 2020: 6.3, 2021: 24.7, 2022: 31.3, 2023: 20.0, 2024: 49.1, 2025: 14.6, 2026: 44.7

## Verdict (pre-registered, out of sample before 2020): FAIL