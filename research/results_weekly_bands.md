# Test 25 - weekly option-implied bands: fade at 1 sd, stop at 2 sd (R = 1 sd)

## How prices behave around the bands (implied sd from ATM options)

| Market | Weeks | Week closes beyond 1 sd % (normal: 31.7) | Touched 1 sd % | Of touches, went to 2 sd % |
|---|---|---|---|---|
| AAPL | 570 | 30.4 | 57.0 | 19.7 |
| AMZN | 571 | 31.7 | 57.1 | 17.5 |
| GLD | 569 | 28.1 | 53.1 | 17.2 |
| GOOGL | 571 | 33.3 | 60.9 | 17.8 |
| META | 571 | 32.2 | 60.2 | 20.9 |
| MSFT | 571 | 27.8 | 57.6 | 15.2 |
| NVDA | 570 | 33.9 | 60.5 | 20.6 |
| QQQ | 570 | 30.5 | 56.1 | 14.1 |
| SPY | 569 | 32.0 | 58.2 | 12.1 |
| TSLA | 569 | 33.4 | 60.6 | 22.9 |
| USO | 570 | 28.9 | 53.7 | 15.0 |

## Version main

| Group / set | n | Avg R | t | Win % | Worst | Avg without best 5% |
|---|---|---|---|---|---|---|
| ETFs (SPY QQQ GLD USO) all | 1256 | -0.0248 | -1.39 | 46.7 | -2.177 | -0.0892 |
| ETFs (SPY QQQ GLD USO) 2016-20 | 559 | -0.0557 | -2.16 | 43.6 | -1.75 | -0.1158 |
| ETFs (SPY QQQ GLD USO) 2021-26 | 697 | -0.0 | -0.0 | 49.2 | -2.177 | -0.0677 |
| ETFs (SPY QQQ GLD USO) long | 594 | 0.0377 | 1.32 | 54.0 | -1.887 | -0.0272 |
| ETFs (SPY QQQ GLD USO) short | 662 | -0.0808 | -3.71 | 40.2 | -2.177 | -0.1464 |
| ETFs (SPY QQQ GLD USO) account | beta 0.048 | alpha -1.99%/yr | alpha t -1.06 | Sharpe -0.22 | exits {'week end': 939, 'stop': 174, 'target': 143} | **FAIL** |
| Mag 7 all | 2352 | -0.0227 | -1.62 | 47.5 | -2.18 | -0.0847 |
| Mag 7 2016-20 | 1049 | -0.0447 | -2.14 | 46.8 | -1.612 | -0.1069 |
| Mag 7 2021-26 | 1303 | -0.005 | -0.27 | 48.0 | -2.18 | -0.0677 |
| Mag 7 long | 1022 | 0.0287 | 1.31 | 51.5 | -2.18 | -0.0313 |
| Mag 7 short | 1330 | -0.0622 | -3.44 | 44.4 | -1.568 | -0.1266 |
| Mag 7 account | beta 0.025 | alpha -1.38%/yr | alpha t -0.52 | Sharpe -0.12 | exits {'week end': 1550, 'stop': 436, 'target': 366} | **FAIL** |

| Market | n | Avg R | t | Win % |
|---|---|---|---|---|
| AAPL | 323 | -0.0555 | -1.53 | 46.4 |
| AMZN | 325 | -0.0028 | -0.07 | 48.0 |
| GLD | 301 | -0.0183 | -0.49 | 50.8 |
| GOOGL | 348 | 0.0 | 0.0 | 48.0 |
| META | 341 | 0.005 | 0.13 | 49.9 |
| MSFT | 329 | 0.0147 | 0.41 | 50.5 |
| NVDA | 342 | -0.0337 | -0.9 | 45.9 |
| QQQ | 320 | -0.0447 | -1.26 | 44.1 |
| SPY | 331 | -0.0 | -0.0 | 45.6 |
| TSLA | 344 | -0.086 | -2.36 | 43.9 |
| USO | 304 | -0.0371 | -1.04 | 46.7 |

SPY by dealer gamma at entry: {'gamma<0': {'n': 134, 'avg': 0.0646, 'median': -0.0439, 't': 1.11, 'win_pct': 46.3, 'worst': -1.041, 'best': 1.791, 'avg_without_best5pct': -0.0045}, 'gamma>=0': {'n': 113, 'avg': -0.0651, 'median': -0.0945, 't': -1.19, 'win_pct': 39.8, 'worst': -1.322, 'best': 1.425, 'avg_without_best5pct': -0.1298}}

## Version B

| Group / set | n | Avg R | t | Win % | Worst | Avg without best 5% |
|---|---|---|---|---|---|---|
| ETFs (SPY QQQ GLD USO) all | 1120 | -0.0279 | -1.46 | 45.9 | -2.231 | -0.0961 |
| ETFs (SPY QQQ GLD USO) 2016-20 | 465 | -0.0479 | -1.62 | 45.6 | -1.672 | -0.1106 |
| ETFs (SPY QQQ GLD USO) 2021-26 | 655 | -0.0137 | -0.54 | 46.1 | -2.231 | -0.0872 |
| ETFs (SPY QQQ GLD USO) long | 528 | 0.0212 | 0.71 | 51.1 | -1.599 | -0.0475 |
| ETFs (SPY QQQ GLD USO) short | 592 | -0.0717 | -2.91 | 41.2 | -2.231 | -0.1411 |
| ETFs (SPY QQQ GLD USO) account | beta 0.019 | alpha -1.64%/yr | alpha t -0.8 | Sharpe -0.21 | exits {'week end': 835, 'stop': 159, 'target': 126} | **FAIL** |
| Mag 7 all | 2077 | -0.0143 | -0.96 | 47.7 | -2.17 | -0.0799 |
| Mag 7 2016-20 | 884 | -0.031 | -1.37 | 46.3 | -1.821 | -0.0955 |
| Mag 7 2021-26 | 1193 | -0.0019 | -0.1 | 48.7 | -2.17 | -0.0693 |
| Mag 7 long | 900 | 0.0264 | 1.12 | 51.4 | -2.17 | -0.0387 |
| Mag 7 short | 1177 | -0.0455 | -2.39 | 44.8 | -1.466 | -0.1113 |
| Mag 7 account | beta 0.001 | alpha -0.2%/yr | alpha t -0.07 | Sharpe -0.02 | exits {'week end': 1402, 'stop': 365, 'target': 310} | **FAIL** |

| Market | n | Avg R | t | Win % |
|---|---|---|---|---|
| AAPL | 275 | -0.0472 | -1.18 | 46.2 |
| AMZN | 286 | 0.0231 | 0.56 | 48.6 |
| GLD | 291 | -0.0324 | -0.85 | 50.5 |
| GOOGL | 303 | -0.0363 | -0.94 | 44.6 |
| META | 287 | 0.0005 | 0.01 | 46.7 |
| MSFT | 305 | 0.0445 | 1.11 | 55.1 |
| NVDA | 309 | -0.0292 | -0.75 | 47.9 |
| QQQ | 280 | -0.0517 | -1.34 | 41.1 |
| SPY | 267 | 0.0028 | 0.07 | 43.8 |
| TSLA | 312 | -0.0547 | -1.53 | 44.6 |
| USO | 282 | -0.0287 | -0.77 | 47.9 |

SPY by dealer gamma at entry: {'gamma<0': {'n': 133, 'avg': 0.0558, 'median': -0.0614, 't': 0.89, 'win_pct': 44.4, 'worst': -1.423, 'best': 1.831, 'avg_without_best5pct': -0.0263}, 'gamma>=0': {'n': 72, 'avg': -0.0427, 'median': -0.1358, 't': -0.74, 'win_pct': 37.5, 'worst': -1.029, 'best': 1.033, 'avg_without_best5pct': -0.1041}}

## Version C

| Group / set | n | Avg R | t | Win % | Worst | Avg without best 5% |
|---|---|---|---|---|---|---|
| ETFs (SPY QQQ GLD USO) all | 1256 | -0.0264 | -1.42 | 46.4 | -2.177 | -0.1108 |
| ETFs (SPY QQQ GLD USO) 2016-20 | 559 | -0.0535 | -2.0 | 43.6 | -1.75 | -0.1313 |
| ETFs (SPY QQQ GLD USO) 2021-26 | 697 | -0.0046 | -0.18 | 48.6 | -2.177 | -0.093 |
| ETFs (SPY QQQ GLD USO) long | 594 | 0.0237 | 0.82 | 53.5 | -1.887 | -0.057 |
| ETFs (SPY QQQ GLD USO) short | 662 | -0.0713 | -2.98 | 40.0 | -2.177 | -0.158 |
| ETFs (SPY QQQ GLD USO) account | beta 0.044 | alpha -2.28%/yr | alpha t -1.21 | Sharpe -0.27 | exits {'week end': 1081, 'stop': 175} | **FAIL** |
| Mag 7 all | 2352 | -0.0205 | -1.38 | 46.7 | -2.18 | -0.1107 |
| Mag 7 2016-20 | 1049 | -0.0396 | -1.79 | 46.4 | -1.612 | -0.1293 |
| Mag 7 2021-26 | 1303 | -0.0051 | -0.25 | 47.0 | -2.18 | -0.0966 |
| Mag 7 long | 1022 | 0.0336 | 1.42 | 50.5 | -2.18 | -0.0598 |
| Mag 7 short | 1330 | -0.062 | -3.28 | 43.8 | -1.568 | -0.1504 |
| Mag 7 account | beta 0.021 | alpha -1.53%/yr | alpha t -0.51 | Sharpe -0.13 | exits {'week end': 1914, 'stop': 438} | **FAIL** |

| Market | n | Avg R | t | Win % |
|---|---|---|---|---|
| AAPL | 323 | -0.0483 | -1.26 | 45.8 |
| AMZN | 325 | -0.0122 | -0.31 | 46.8 |
| GLD | 301 | -0.0159 | -0.4 | 50.5 |
| GOOGL | 348 | 0.0429 | 1.0 | 48.0 |
| META | 341 | -0.0179 | -0.45 | 48.1 |
| MSFT | 329 | 0.0117 | 0.31 | 50.2 |
| NVDA | 342 | -0.0441 | -1.14 | 44.7 |
| QQQ | 320 | -0.0502 | -1.38 | 43.8 |
| SPY | 331 | -0.0043 | -0.12 | 45.0 |
| TSLA | 344 | -0.0761 | -2.0 | 43.6 |
| USO | 304 | -0.0357 | -0.95 | 46.7 |

SPY by dealer gamma at entry: {'gamma<0': {'n': 134, 'avg': 0.069, 'median': -0.0439, 't': 1.13, 'win_pct': 46.3, 'worst': -1.041, 'best': 2.137, 'avg_without_best5pct': -0.0213}, 'gamma>=0': {'n': 113, 'avg': -0.084, 'median': -0.1255, 't': -1.48, 'win_pct': 38.1, 'worst': -1.322, 'best': 2.166, 'avg_without_best5pct': -0.1748}}
