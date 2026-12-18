# Test 27 - pullback-timing overlay on the Nasdaq momentum robot (cost 0.79 pt per fill)

| Version | Period | Trades | Avg R | Total R | PF | Win % | Worst R | Sharpe (daily R) | Bars waited | Entry gain (pts) |
|---|---|---|---|---|---|---|---|---|---|---|
| base | 2012-19 | 1340 | 0.0332 | 44.4 | 1.049 | 35.1 | -3.33 | 0.216 | 0.0 | 0.0 |
| base | 2020-26 | 1121 | 0.1898 | 212.8 | 1.368 | 38.6 | -1.13 | 1.461 | 0.0 | 0.0 |
| base | all | 2461 | 0.1045 | 257.3 | 1.173 | 36.7 | -3.33 | 0.726 | 0.0 | 0.0 |
| base | live_cost_filter_all | 1353 | 0.1739 | 235.3 | 1.334 | 38.5 | -1.1 | 1.021 | 0.0 | 0.0 |
| base | live_cost_filter_2020-26 | 1112 | 0.1862 | 207.0 | 1.36 | 38.4 | -1.1 | 1.424 | 0.0 | 0.0 |
| base | signals skipped | 0 | | | | | | | | |
| O1 entry only | 2012-19 | 1286 | 0.0175 | 22.5 | 1.026 | 34.4 | -3.26 | 0.111 | 1.9 | 0.082 |
| O1 entry only | 2020-26 | 1097 | 0.1652 | 181.2 | 1.316 | 39.9 | -1.13 | 1.276 | 1.97 | -0.241 |
| O1 entry only | all | 2383 | 0.0855 | 203.8 | 1.14 | 36.9 | -3.26 | 0.585 | 1.93 | -0.067 |
| O1 entry only | live_cost_filter_all | 1318 | 0.1685 | 222.0 | 1.325 | 40.1 | -1.1 | 0.984 | 1.95 | -0.059 |
| O1 entry only | live_cost_filter_2020-26 | 1089 | 0.1622 | 176.6 | 1.31 | 39.8 | -1.1 | 1.246 | 1.98 | -0.262 |
| O1 entry only | signals skipped | 0 | | | | | | | | |
| O2 stop exit only | 2012-19 | 1327 | 0.0054 | 7.1 | 1.007 | 37.5 | -10.02 | 0.032 | 0.0 | 0.0 |
| O2 stop exit only | 2020-26 | 1120 | 0.1948 | 218.1 | 1.363 | 41.4 | -5.31 | 1.402 | 0.0 | 0.0 |
| O2 stop exit only | all | 2447 | 0.0921 | 225.3 | 1.144 | 39.3 | -10.02 | 0.589 | 0.0 | 0.0 |
| O2 stop exit only | live_cost_filter_all | 1348 | 0.1764 | 237.9 | 1.327 | 41.3 | -5.31 | 0.968 | 0.0 | 0.0 |
| O2 stop exit only | live_cost_filter_2020-26 | 1111 | 0.1901 | 211.2 | 1.353 | 41.2 | -5.31 | 1.361 | 0.0 | 0.0 |
| O2 stop exit only | signals skipped | 0 | | | | | | | | |
| O3 entry + exit (paper) | 2012-19 | 1280 | -0.0027 | -3.5 | 0.996 | 36.2 | -17.17 | -0.016 | 1.89 | 0.058 |
| O3 entry + exit (paper) | 2020-26 | 1094 | 0.1807 | 197.7 | 1.336 | 41.4 | -8.35 | 1.29 | 1.98 | -0.311 |
| O3 entry + exit (paper) | all | 2374 | 0.0818 | 194.2 | 1.128 | 38.6 | -17.17 | 0.509 | 1.93 | -0.112 |
| O3 entry + exit (paper) | live_cost_filter_all | 1313 | 0.1755 | 230.4 | 1.327 | 41.3 | -8.35 | 0.952 | 1.96 | -0.137 |
| O3 entry + exit (paper) | live_cost_filter_2020-26 | 1086 | 0.1776 | 192.9 | 1.33 | 41.3 | -8.35 | 1.261 | 1.98 | -0.332 |
| O3 entry + exit (paper) | signals skipped | 0 | | | | | | | | |

Paired daily R difference vs base: {"O1 entry only": {"2012-19": {"avg_daily_R_diff": -0.01075, "t": -0.51}, "2020-26": {"avg_daily_R_diff": -0.01745, "t": -1.15}, "all": {"avg_daily_R_diff": -0.0139, "t": -1.05}}, "O2 stop exit only": {"2012-19": {"avg_daily_R_diff": -0.01831, "t": -1.19}, "2020-26": {"avg_daily_R_diff": 0.00294, "t": 0.28}, "all": {"avg_daily_R_diff": -0.00832, "t": -0.88}}, "O3 entry + exit (paper)": {"2012-19": {"avg_daily_R_diff": -0.02352, "t": -0.9}, "2020-26": {"avg_daily_R_diff": -0.00835, "t": -0.46}, "all": {"avg_daily_R_diff": -0.01639, "t": -1.01}}}

**Verdict (O3): FAIL**
