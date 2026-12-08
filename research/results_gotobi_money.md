# Test 18 - gotobi USDJPY account at 0.5% risk per trade: Sharpe, beta, alpha vs SPY

Daily returns, compounding. Sharpe = annualised, no cash rate; 'after cash' subtracts the 13-week T-bill. Beta/alpha: OLS of daily strategy return on SPY total return.

| Period | Costs | Return/yr | Vol | Sharpe | Sharpe after cash | Worst fall | Beta (t) | Alpha/yr (t) | Corr | SPY Sharpe |
|---|---|---|---|---|---|---|---|---|---|---|
| 2004-15 | no commission | 3.84% | 3.42% | 1.12 | 0.75 | -4.68% | -0.0026 (-0.81) | 3.85% (3.9) | -0.015 | 0.46 |
| 2016-26 | no commission | 7.21% | 4.11% | 1.72 | 1.16 | -4.49% | -0.0022 (-0.5) | 7.07% (5.68) | -0.009 | 0.83 |
| 2004-26 | no commission | 5.43% | 3.76% | 1.42 | 0.96 | -4.68% | -0.0024 (-0.89) | 5.39% (6.85) | -0.012 | 0.63 |
| 2004-15 | 0.7 pip commission | 1.63% | 3.22% | 0.52 | 0.12 | -8.35% | -0.0022 (-0.72) | 1.69% (1.82) | -0.013 | 0.46 |
| 2016-26 | 0.7 pip commission | 4.75% | 3.85% | 1.22 | 0.63 | -5.57% | -0.0021 (-0.52) | 4.74% (4.06) | -0.01 | 0.83 |
| 2004-26 | 0.7 pip commission | 3.11% | 3.54% | 0.88 | 0.38 | -8.35% | -0.0021 (-0.84) | 3.15% (4.25) | -0.011 | 0.63 |
