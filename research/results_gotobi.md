# Test 18 - gotobi USDJPY short, Dukascopy 1-min, 2004-01-01 -> 2026-12-04

Median spread at 00:55 UTC: 0.5 pips. Slippage 0.2 pip/trade.

| Period | Trades | Avg pips | t | Win | Stopped | After 0.7 comm | Other days avg | Random median / best / p | Shift -2/-1/+1/+2 | Years + | %/yr at 0.5% risk (after comm) | Max DD |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2004-15 (out of sample) | 861 | 1.3 | 3.9 | 54.1% | 16.0% | 0.6 | -0.08 | 0.33 / 1.4 / 0.0007 | -0.48 / 0.57 / 0.05 / -0.11 | 9/12 | 3.84 (1.64) | -8.35% |
| 2016-26 (video period) | 783 | 2.39 | 5.75 | 57.9% | 17.8% | 1.69 | 0.13 | 0.8 / 1.94 / 0.0 | 0.47 / 0.24 / 0.43 / 0.38 | 11/11 | 7.2 (4.74) | -5.57% |
| 2004-26 (all) | 1644 | 1.82 | 6.89 | 55.9% | 16.8% | 1.12 | 0.02 | 0.55 / 1.42 / 0.0 | -0.03 / 0.41 / 0.23 / 0.12 | 20/23 | 5.43 (3.1) | -8.35% |

## Avg pips by year

- 2004: 1.02 (71 trades)
- 2005: 2.95 (72 trades)
- 2006: 2.62 (72 trades)
- 2007: 0.5 (72 trades)
- 2008: 2.02 (72 trades)
- 2009: 2.86 (72 trades)
- 2010: 1.46 (71 trades)
- 2011: 1.85 (72 trades)
- 2012: -0.63 (72 trades)
- 2013: 1.41 (72 trades)
- 2014: -0.35 (71 trades)
- 2015: -0.12 (72 trades)
- 2016: 2.97 (72 trades)
- 2017: 2.07 (72 trades)
- 2018: 0.9 (72 trades)
- 2019: 2.07 (71 trades)
- 2020: 2.13 (71 trades)
- 2021: 0.71 (71 trades)
- 2022: 4.47 (72 trades)
- 2023: 2.48 (72 trades)
- 2024: 3.2 (72 trades)
- 2025: 4.07 (71 trades)
- 2026: 1.15 (67 trades)

## Verdict (2004-15): PASS

- avg>0 and t>=2: True
- random p<0.05: True
- beats other days: True
- >=8 of 12 years positive: True
