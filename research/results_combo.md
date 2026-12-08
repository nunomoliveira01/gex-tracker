# Momentum + gotobi on one $10,000 account, 1% risk per trade

Correlation of daily returns, momentum vs gotobi: 0.004. Momentum leverage at 1% risk: {'median': 4.3, 'p90': 8.3, 'max': 42.3, 'share_over_3x_pct': 76.6, 'share_over_20x_pct': 0.53, 'share_loss_beyond_1R_pct': 41.1}.

| | Momentum alone | Gotobi alone | Both, one account | Both, momentum capped at 3x | Gotobi alone, 2004–26 |
|---|---|---|---|---|---|
| final | 96797.0 | 23765.0 | 229429.0 | 130204.0 | 39432.0 |
| return_yr_pct | 16.58 | 6.03 | 23.58 | 18.94 | 6.17 |
| vol_pct | 24.06 | 7.23 | 25.14 | 17.2 | 7.07 |
| sharpe | 0.76 | 0.85 | 0.97 | 1.1 | 0.88 |
| sharpe_after_cash | 0.69 | 0.61 | 0.9 | 1.0 | 0.63 |
| sortino | 1.39 | 1.11 | 1.79 | 1.9 | 1.12 |
| worst_fall_pct | -55.7 | -15.7 | -58.2 | -36.7 | -16.2 |
| calmar | 0.3 | 0.38 | 0.41 | 0.52 | 0.38 |
| longest_underwater_days | 1708 | 1102 | 1556 | 1401 | 1146 |
| beta_SPY | 0.04 | -0.003 | 0.037 | 0.001 | -0.004 |
| alpha_yr_pct_SPY | 15.98 | 4.46 | 22.14 | 17.14 | 4.52 |
| alpha_t_SPY | 2.55 | 2.37 | 3.38 | 3.82 | 3.06 |
| beta_QQQ | 0.026 | -0.004 | 0.021 | -0.01 | -0.006 |
| alpha_t_QQQ | 2.56 | 2.39 | 3.4 | 3.86 | 3.08 |
| corr_SPY | 0.028 | -0.006 | 0.025 | 0.001 | -0.011 |
| trades | 2653 | 1061 | 3714 | 3714 | 1644 |
| trades_per_yr | 179.3 | 71.7 | 251.0 | 251.0 | 71.7 |
| win_pct | 36.3 | 52.0 | 40.8 | 40.8 | 53.0 |
| avg_win_R | 1.938 | 0.678 | 1.479 | 1.479 | 0.666 |
| avg_loss_R | -0.945 | -0.558 | -0.856 | -0.856 | -0.568 |
| ev_R | 0.101 | 0.085 | 0.097 | 0.097 | 0.087 |
| ev_pct_of_account | 0.1012 | 0.0852 | 0.0966 | 0.0748 | 0.0869 |
| profit_factor | 1.3 | 1.36 | 1.39 | 1.33 | 1.35 |
| longest_losing_streak | 13 | 9 | 15 | 15 | 9 |
| months_positive_pct | 56.7 | 55.1 | 59.0 | 62.4 | 56.5 |
| best_month_pct | 20.65 | 7.06 | 22.1 | 15.94 | 7.7 |
| worst_month_pct | -14.52 | -5.22 | -15.31 | -10.02 | -5.22 |
| years_positive | 11/15 | 11/15 | 11/15 | 12/15 | 18/23 |

Benchmarks (same period): {"SPY": {"final": 68609.0, "return_yr_pct": 13.9, "vol_pct": 16.64, "sharpe": 0.87, "sharpe_after_cash": 0.77, "worst_fall_pct": -33.7}, "QQQ": {"final": 115639.0, "return_yr_pct": 17.99, "vol_pct": 20.8, "sharpe": 0.9, "sharpe_after_cash": 0.82, "worst_fall_pct": -35.1}}