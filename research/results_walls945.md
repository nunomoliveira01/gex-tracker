# Test 14 — walls from 09:45 option prices, entries after 09:45 (SPY terms, daily exits, no costs)

Days: 2478 (2017-01-03 → 2026-11-27). Minute feed check: SPY at 09:45 vs the open, median gap 0.11%; post-09:45 low below the day's low on 0.3% of days (should be ~0).

| Strategy | Version | Period | Trades | EV/trade | Won | Worst | Sharpe | Alpha t | Worst fall |
|---|---|---|---|---|---|---|---|---|---|
| Put wall long | A old walls, any time | 2018–23 | 249 | 0.476% | 71% | -6.89% | 1.71 | 3.84 | -17.9% |
| Put wall long | A old walls, any time | 2023–26 | 221 | 0.52% | 78% | -5.98% | 3.53 | 6.53 | -10.7% |
| Put wall long | A old walls, any time | all | 470 | 0.497% | 74% | -6.89% | 2.24 | 6.6 | -17.9% |
| Put wall long | B prev-day walls, any time | 2016–18 (never seen) | 102 | 0.098% | 66% | -5.36% | 0.59 | -0.34 | -8.6% |
| Put wall long | B prev-day walls, any time | 2018–23 | 303 | 0.153% | 60% | -7.55% | 0.69 | 0.78 | -17.9% |
| Put wall long | B prev-day walls, any time | 2023–26 | 243 | 0.096% | 62% | -8.12% | 0.68 | 0.08 | -14.3% |
| Put wall long | B prev-day walls, any time | all | 648 | 0.123% | 62% | -8.12% | 0.66 | 0.6 | -17.9% |
| Put wall long | C prev-day walls, after 09:45 | 2016–18 (never seen) | 97 | 0.077% | 65% | -5.29% | 0.45 | -0.65 | -8.6% |
| Put wall long | C prev-day walls, after 09:45 | 2018–23 | 291 | 0.098% | 61% | -7.77% | 0.44 | -0.01 | -18.5% |
| Put wall long | C prev-day walls, after 09:45 | 2023–26 | 234 | 0.08% | 60% | -8.73% | 0.55 | -0.22 | -14.4% |
| Put wall long | C prev-day walls, after 09:45 | all | 622 | 0.088% | 61% | -8.73% | 0.46 | -0.28 | -18.5% |
| Put wall long | D 09:45 walls, after 09:45 | 2016–18 (never seen) | 70 | 0.034% | 67% | -3.43% | 0.17 | -1.3 | -8.8% |
| Put wall long | D 09:45 walls, after 09:45 | 2018–23 | 204 | 0.132% | 62% | -7.77% | 0.42 | -0.09 | -18.5% |
| Put wall long | D 09:45 walls, after 09:45 | 2023–26 | 164 | 0.173% | 63% | -6.54% | 0.84 | 0.57 | -13.4% |
| Put wall long | D 09:45 walls, after 09:45 | all | 438 | 0.132% | 63% | -7.77% | 0.5 | -0.12 | -18.5% |
| Call wall short | A old walls, any time | 2018–23 | 244 | 0.295% | 61% | -5.04% | 1.3 | 4.32 | -15.0% |
| Call wall short | A old walls, any time | 2023–26 | 250 | 0.257% | 61% | -2.67% | 2.42 | 5.66 | -4.4% |
| Call wall short | A old walls, any time | all | 494 | 0.276% | 61% | -5.04% | 1.64 | 6.73 | -15.0% |
| Call wall short | B prev-day walls, any time | 2016–18 (never seen) | 81 | -0.07% | 49% | -2.41% | -0.57 | -0.22 | -9.1% |
| Call wall short | B prev-day walls, any time | 2018–23 | 301 | -0.096% | 48% | -5.98% | -0.52 | -0.36 | -34.6% |
| Call wall short | B prev-day walls, any time | 2023–26 | 272 | -0.141% | 43% | -6.43% | -1.14 | -1.22 | -37.1% |
| Call wall short | B prev-day walls, any time | all | 654 | -0.111% | 46% | -6.43% | -0.7 | -0.97 | -57.0% |
| Call wall short | C prev-day walls, after 09:45 | 2016–18 (never seen) | 80 | -0.08% | 46% | -2.41% | -0.66 | -0.35 | -9.5% |
| Call wall short | C prev-day walls, after 09:45 | 2018–23 | 294 | -0.115% | 50% | -6.04% | -0.62 | -0.64 | -36.0% |
| Call wall short | C prev-day walls, after 09:45 | 2023–26 | 265 | -0.156% | 43% | -6.43% | -1.27 | -1.51 | -38.9% |
| Call wall short | C prev-day walls, after 09:45 | all | 639 | -0.128% | 46% | -6.43% | -0.81 | -1.38 | -59.6% |
| Call wall short | D 09:45 walls, after 09:45 | 2016–18 (never seen) | 61 | -0.134% | 39% | -2.41% | -0.93 | -0.78 | -10.8% |
| Call wall short | D 09:45 walls, after 09:45 | 2018–23 | 212 | -0.117% | 50% | -5.2% | -0.49 | -0.33 | -26.0% |
| Call wall short | D 09:45 walls, after 09:45 | 2023–26 | 209 | -0.077% | 46% | -3.65% | -0.65 | -0.47 | -21.6% |
| Call wall short | D 09:45 walls, after 09:45 | all | 482 | -0.102% | 47% | -5.2% | -0.56 | -0.57 | -43.9% |

- 09:45 wall differs from the previous-day wall on 32% (put) / 28% (call) of days.

## Placebo for D (random distances from the previous close, whole period)

| Strategy | Real Sharpe | Random median | Random best 5% | Share ≥ real |
|---|---|---|---|---|
| Put wall long | 0.5 | 0.42 | 0.59 | 0.255 |
| Call wall short | -0.56 | -0.74 | -0.52 | 0.085 |

## By year, version D (average trade)

| Strategy | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|---|---|---|
| Put wall long | +0.18% | -0.14% | +0.20% | +0.05% | +0.27% | -0.20% | +0.09% | +0.40% | +0.19% | +0.12% |
| Call wall short | -0.15% | -0.10% | -0.26% | -0.10% | -0.18% | +0.09% | -0.17% | -0.06% | -0.04% | -0.13% |