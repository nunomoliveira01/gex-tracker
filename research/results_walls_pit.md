# Test 13 — point-in-time walls, placebo walls, disaster stops (SPY terms, daily, no costs)

## 1. Point-in-time walls vs current walls

| Strategy | Walls | Period | Trades | EV/trade | Won | Worst | Sharpe | Alpha t | Worst fall |
|---|---|---|---|---|---|---|---|---|---|
| Put wall long | current | oos | 251 | 0.518% | 73% | -6.89% | 1.94 | 4.44 | -15.2% |
| Put wall long | current | is | 202 | 0.557% | 79% | -5.98% | 3.83 | 6.68 | -10.7% |
| Put wall long | current | all | 472 | 0.528% | 75% | -6.89% | 2.46 | 7.37 | -15.2% |
| Put wall long | point-in-time | 2016–18 (never seen) | 150 | 0.104% | 64% | -5.36% | 0.62 | -0.19 | -8.6% |
| Put wall long | point-in-time | oos | 305 | 0.159% | 60% | -7.55% | 0.72 | 0.89 | -17.9% |
| Put wall long | point-in-time | is | 223 | 0.097% | 62% | -8.12% | 0.77 | 0.09 | -14.3% |
| Put wall long | point-in-time | all | 547 | 0.125% | 61% | -8.12% | 0.69 | 0.7 | -17.9% |
| Call wall short | current | oos | 247 | 0.296% | 62% | -5.04% | 1.33 | 4.45 | -15.1% |
| Call wall short | current | is | 229 | 0.258% | 62% | -2.67% | 2.5 | 5.68 | -4.4% |
| Call wall short | current | all | 501 | 0.278% | 62% | -5.04% | 1.7 | 7.0 | -15.1% |
| Call wall short | point-in-time | 2016–18 (never seen) | 125 | -0.074% | 50% | -3.18% | -0.53 | -0.08 | -16.1% |
| Call wall short | point-in-time | oos | 303 | -0.091% | 48% | -5.98% | -0.49 | -0.3 | -34.6% |
| Call wall short | point-in-time | is | 246 | -0.144% | 44% | -6.43% | -1.15 | -0.89 | -32.1% |
| Call wall short | point-in-time | all | 574 | -0.117% | 46% | -6.43% | -0.74 | -1.0 | -57.0% |

- Same entry days: put wall 302, call wall 332. Days the wall strike changed: put 29%, call 28%.

## 2. Placebo walls (point-in-time data, whole period)

| Strategy | Walls | Trades | EV/trade | Sharpe | Alpha t |
|---|---|---|---|---|---|
| Put wall long | Real | 697 | 0.12% | 0.67 | 0.63 |
| Put wall long | Moved -1.0% | 219 | 0.203% | 0.44 | 0.01 |
| Put wall long | Moved -0.5% | 389 | 0.115% | 0.4 | -0.44 |
| Put wall long | Moved +0.5% | 956 | 0.105% | 0.75 | 0.92 |
| Put wall long | Moved +1.0% | 1057 | 0.095% | 0.72 | 0.71 |
| Put wall long | Random distance (median) | 687.0 | 0.1% | 0.54 | -0.02 |
| Put wall long | Random distance (best 5%) | 705.0 | 0.13% | 0.72 | 0.8 |
| Put wall long | share of random runs ≥ real Sharpe | | | 0.140 | |
| Call wall short | Real | 699 | -0.109% | -0.69 | -0.9 |
| Call wall short | Moved -1.0% | 968 | -0.043% | -0.33 | 0.94 |
| Call wall short | Moved -0.5% | 871 | -0.072% | -0.51 | -0.01 |
| Call wall short | Moved +0.5% | 407 | -0.134% | -0.59 | -0.71 |
| Call wall short | Moved +1.0% | 186 | -0.108% | -0.27 | 0.27 |
| Call wall short | Random distance (median) | 731.0 | -0.08% | -0.51 | -0.1 |
| Call wall short | Random distance (best 5%) | 746.0 | -0.04% | -0.26 | 0.95 |
| Call wall short | share of random runs ≥ real Sharpe | | | 0.910 | |

## 3. Disaster stops (point-in-time trades)

| Strategy | Stop | Period | Trades stopped | EV/trade | Worst | Sharpe | Worst fall |
|---|---|---|---|---|---|---|---|
| Put wall long | none | 2016–18 (never seen) | 0 | 0.104% | -5.36% | 0.62 | -8.6% |
| Put wall long | none | oos | 0 | 0.159% | -7.55% | 0.72 | -17.9% |
| Put wall long | none | is | 0 | 0.097% | -8.12% | 0.77 | -14.3% |
| Put wall long | 1% | 2016–18 (never seen) | 31 | 0.064% | -1.52% | 0.64 | -6.3% |
| Put wall long | 1% | oos | 107 | 0.063% | -6.09% | 0.43 | -16.5% |
| Put wall long | 1% | is | 65 | -0.01% | -2.01% | -0.1 | -12.4% |
| Put wall long | 1.5% | 2016–18 (never seen) | 19 | 0.072% | -1.56% | 0.65 | -6.4% |
| Put wall long | 1.5% | oos | 74 | 0.088% | -6.09% | 0.54 | -13.5% |
| Put wall long | 1.5% | is | 33 | 0.055% | -2.15% | 0.51 | -15.4% |
| Put wall long | 2% | 2016–18 (never seen) | 14 | 0.053% | -2.34% | 0.43 | -7.4% |
| Put wall long | 2% | oos | 54 | 0.11% | -6.09% | 0.62 | -10.6% |
| Put wall long | 2% | is | 23 | 0.047% | -2.68% | 0.42 | -17.2% |
| Put wall long | 3% | 2016–18 (never seen) | 6 | 0.1% | -3.0% | 0.77 | -9.0% |
| Put wall long | 3% | oos | 31 | 0.13% | -6.09% | 0.71 | -13.3% |
| Put wall long | 3% | is | 10 | 0.089% | -3.0% | 0.74 | -14.1% |
| Call wall short | none | 2016–18 (never seen) | 0 | -0.074% | -3.18% | -0.53 | -16.1% |
| Call wall short | none | oos | 0 | -0.091% | -5.98% | -0.49 | -34.6% |
| Call wall short | none | is | 0 | -0.144% | -6.43% | -1.15 | -32.1% |
| Call wall short | 1% | 2016–18 (never seen) | 34 | -0.063% | -1.67% | -0.52 | -14.8% |
| Call wall short | 1% | oos | 104 | -0.084% | -2.38% | -0.66 | -32.0% |
| Call wall short | 1% | is | 57 | -0.105% | -1.49% | -1.11 | -24.2% |
| Call wall short | 1.5% | 2016–18 (never seen) | 15 | -0.075% | -1.67% | -0.58 | -16.3% |
| Call wall short | 1.5% | oos | 70 | -0.136% | -3.44% | -0.93 | -38.6% |
| Call wall short | 1.5% | is | 21 | -0.103% | -2.65% | -1.04 | -23.9% |
| Call wall short | 2% | 2016–18 (never seen) | 8 | -0.071% | -2.16% | -0.53 | -15.1% |
| Call wall short | 2% | oos | 46 | -0.15% | -3.44% | -0.97 | -40.7% |
| Call wall short | 2% | is | 10 | -0.114% | -3.9% | -1.12 | -26.2% |
| Call wall short | 3% | 2016–18 (never seen) | 4 | -0.089% | -3.05% | -0.65 | -17.3% |
| Call wall short | 3% | oos | 18 | -0.142% | -3.81% | -0.84 | -38.4% |
| Call wall short | 3% | is | 4 | -0.126% | -3.9% | -1.19 | -28.4% |

## 4. By year (point-in-time trades)

| Strategy | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Put wall long EV/trade | +0.12% | +0.19% | -0.03% | +0.19% | +0.37% | +0.18% | -0.12% | +0.13% | +0.18% | +0.09% | +0.05% |
| Call wall short EV/trade | -0.10% | -0.10% | +0.05% | -0.08% | -0.30% | -0.19% | +0.12% | -0.18% | -0.09% | -0.22% | -0.08% |