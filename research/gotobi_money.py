"""Test 18 - gotobi USDJPY: account Sharpe, beta and alpha vs the S&P 500 (SPY total return).
Input: results_gotobi_days.csv (from gotobi_test.py). Risk 0.5% of equity per trade (risk = 12-pip stop + costs).
A trade on Tokyo date d (00:55-01:30 UTC) is matched to SPY's close(d-1) -> close(d) return (next US trading day if d is a US holiday)."""
import json

import numpy as np
import pandas as pd
import yfinance as yf

RISK, STOP, SLIP, COMM = 0.005, 12.0, 0.2, 0.7
d = pd.read_csv("results_gotobi_days.csv", parse_dates=["date"])
g = d[d.gotobi].set_index("date").pips
def hist(tk):
    for _ in range(4):
        v = yf.Ticker(tk).history(start="2003-12-01", end="2026-12-08", interval="1d", auto_adjust=True)["Close"]
        if len(v):
            v.index = pd.to_datetime(v.index).tz_localize(None).normalize()
            return v
        __import__("time").sleep(10)
    raise SystemExit(f"no data for {tk}")


spy = hist("SPY")
spy_r = spy.pct_change().dropna()
irx = hist("^IRX") / 100
cash = (irx.reindex(spy_r.index).ffill() / 252).fillna(0)

PERIODS = {"2004-15": ("2004-01-01", "2015-12-31"), "2016-26": ("2016-01-01", "2026-12-31"), "2004-26": ("2004-01-01", "2026-12-31")}


def daily(comm):
    r = RISK * (g - comm) / (STOP + SLIP + comm)
    pos = spy_r.index.searchsorted(r.index)  # same day, or next US trading day
    ok = pos < len(spy_r)
    v = np.zeros(len(spy_r))
    np.add.at(v, pos[ok], r.values[ok])
    return pd.Series(v, index=spy_r.index)


def row(s, m, c):
    n = len(s)
    eq = (1 + s).cumprod()
    yrs = n / 252
    X = np.column_stack([np.ones(n), m.values])
    b, *_ = np.linalg.lstsq(X, s.values, rcond=None)
    res = s.values - X @ b
    se = np.sqrt(res.var(ddof=2) * np.linalg.inv(X.T @ X).diagonal())
    up, dn = m > 0, m < 0
    return {"return_per_year_pct": round(100 * (eq.iloc[-1] ** (1 / yrs) - 1), 2),
            "vol_pct": round(100 * s.std() * np.sqrt(252), 2),
            "sharpe": round(s.mean() / s.std() * np.sqrt(252), 2),
            "sharpe_after_cash": round((s - c).mean() / s.std() * np.sqrt(252), 2),
            "max_dd_pct": round(100 * (eq / eq.cummax() - 1).min(), 2),
            "beta": round(b[1], 4), "beta_t": round(b[1] / se[1], 2),
            "alpha_per_year_pct": round(100 * b[0] * 252, 2), "alpha_t": round(b[0] / se[0], 2),
            "correlation": round(float(np.corrcoef(s, m)[0, 1]), 3),
            "avg_on_spy_down_days_bp": round(1e4 * s[dn][s[dn] != 0].mean(), 2),
            "avg_on_spy_up_days_bp": round(1e4 * s[up][s[up] != 0].mean(), 2),
            "spy_sharpe": round(m.mean() / m.std() * np.sqrt(252), 2)}


out = {}
for cname, comm in (("no commission", 0.0), ("0.7 pip commission", COMM)):
    s_all = daily(comm)
    for p, (a, b) in PERIODS.items():
        idx = (s_all.index >= a) & (s_all.index <= b)
        out[f"{p}|{cname}"] = row(s_all[idx], spy_r[idx], cash[idx])
json.dump(out, open("results_gotobi_money.json", "w"), indent=1)
L = ["# Test 18 - gotobi USDJPY account at 0.5% risk per trade: Sharpe, beta, alpha vs SPY", "",
     "Daily returns, compounding. Sharpe = annualised, no cash rate; 'after cash' subtracts the 13-week T-bill. Beta/alpha: OLS of daily strategy return on SPY total return.", "",
     "| Period | Costs | Return/yr | Vol | Sharpe | Sharpe after cash | Worst fall | Beta (t) | Alpha/yr (t) | Corr | SPY Sharpe |",
     "|---|---|---|---|---|---|---|---|---|---|---|"]
for k, r in out.items():
    p, c = k.split("|")
    L.append(f"| {p} | {c} | {r['return_per_year_pct']}% | {r['vol_pct']}% | {r['sharpe']} | {r['sharpe_after_cash']} | {r['max_dd_pct']}% | "
             f"{r['beta']} ({r['beta_t']}) | {r['alpha_per_year_pct']}% ({r['alpha_t']}) | {r['correlation']} | {r['spy_sharpe']} |")
open("results_gotobi_money.md", "w").write("\n".join(L) + "\n")
print("\n".join(L))
