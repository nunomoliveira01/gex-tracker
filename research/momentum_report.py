"""Momentum strategy on a $10,000 CFD account - full statistics for the deck.

Trades: momentum_backtest.trades() (Test 17 rules, Dukascopy Nasdaq 100 CFD 5-minute, 2012-2026) at Nuno's costs.
Account: starts $10,000, risk 0.5% of the account at the stop, max 3x, lots in 0.01 steps (rounded down),
contract size 10 ($10 per point per lot), profits reinvested. P&L booked on the day the trade closes.
Benchmark: Nasdaq 100 (same CFD), daily close-to-close at 15:55 New York, buy and hold.
Risk-free rate taken as 0 for Sharpe, Sortino and alpha (kept simple).
Output: research/data/mom_report.json
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

import algovibes_test as av
import momentum_backtest as mb

ROOT = Path(__file__).resolve().parent
E0 = 10_000.0


def account_trades(T, cost):
    vpp, step = mb.CFG.get("contract_size", 10), 0.01
    risk, maxlev = mb.CFG.get("risk_pct", 0.5) / 100, mb.CFG.get("max_leverage", 3.0)
    E, rows = E0, []
    for t in T:
        lots = min(E * risk / (t["stop_pts"] * vpp), maxlev * E / (t["entry"] * vpp))
        lots = np.floor(lots / step + 1e-9) * step
        if lots < step:
            continue
        pnl = lots * vpp * (t["dir"] * (t["exit"] - t["entry"]) - 2 * cost)
        rows.append({**t, "lots": round(lots, 2), "pnl": pnl, "equity_before": E})
        E += pnl
    return pd.DataFrame(rows)


def stats(r, periods=252):
    """r: daily returns."""
    r = r.dropna()
    if len(r) < 20:
        return {}
    eq = (1 + r).cumprod()
    yrs = len(r) / periods
    cagr = eq.iloc[-1] ** (1 / yrs) - 1
    vol = r.std() * np.sqrt(periods)
    down = np.sqrt((np.minimum(r, 0) ** 2).mean()) * np.sqrt(periods)
    dd = eq / eq.cummax() - 1
    under, longest, cur = dd < 0, 0, 0
    for u in under:
        cur = cur + 1 if u else 0
        longest = max(longest, cur)
    return {"cagr_pct": cagr * 100, "total_pct": (eq.iloc[-1] - 1) * 100, "vol_pct": vol * 100,
            "sharpe": r.mean() * periods / vol if vol else None, "sortino": r.mean() * periods / down if down else None,
            "max_dd_pct": dd.min() * 100, "calmar": cagr / abs(dd.min()) if dd.min() < 0 else None,
            "longest_underwater_days": int(longest), "worst_day_pct": r.min() * 100, "best_day_pct": r.max() * 100,
            "var95_day_pct": np.percentile(r, 5) * 100}


def main():
    cost = round(mb.cost_per_fill(), 3)
    T = mb.trades(cost)
    A = account_trades(T, cost)
    A["day"] = pd.to_datetime(A["t_out"]).dt.normalize()
    A["t_in_dt"] = pd.to_datetime(A["t_in"])

    # benchmark: Nasdaq 100 daily close at the 15:55 bar (New York)
    m = av.load()
    rth = m[(m.index.hour * 60 + m.index.minute) == 955]
    close = rth["close"].groupby(rth.index.normalize()).last()
    close = close[(close.index >= A["day"].min() - pd.Timedelta(days=5)) & (close.index <= A["day"].max())]
    days = close.index

    pnl = A.groupby("day")["pnl"].sum().reindex(days, fill_value=0.0)
    eq = E0 + pnl.cumsum()
    r = pnl / eq.shift(1).fillna(E0)
    b = close.pct_change().fillna(0.0)

    # beta / alpha (daily OLS, annualised alpha), correlation
    x, y = b.iloc[1:].to_numpy(), r.iloc[1:].to_numpy()
    beta, a = np.polyfit(x, y, 1)
    corr = float(np.corrcoef(x, y)[0, 1])
    # up / down market capture
    up, dn = x > 0, x < 0

    S, B = stats(r), stats(b)
    # trade statistics
    w, l = A[A.pnl > 0], A[A.pnl <= 0]
    streak = cur = 0
    for p in A.pnl:
        cur = cur + 1 if p <= 0 else 0
        streak = max(streak, cur)
    hold = (pd.to_datetime(A.t_out) - A.t_in_dt).dt.total_seconds() / 60
    R = A["R"]
    trade = {"trades": len(A), "per_year": len(A) / (len(days) / 252), "win_pct": len(w) / len(A) * 100,
             "avg_win_usd": w.pnl.mean(), "avg_loss_usd": l.pnl.mean(), "payoff": w.pnl.mean() / abs(l.pnl.mean()),
             "ev_usd": A.pnl.mean(), "ev_R": R.mean(), "ev_pct_account": (A.pnl / A.equity_before).mean() * 100,
             "profit_factor": w.pnl.sum() / abs(l.pnl.sum()), "best_trade_usd": A.pnl.max(), "worst_trade_usd": A.pnl.min(),
             "longest_losing_streak": int(streak), "avg_hold_min": hold.mean(),
             "long_trades": int((A.dir > 0).sum()), "long_R": float(R[A.dir > 0].sum()),
             "short_trades": int((A.dir < 0).sum()), "short_R": float(R[A.dir < 0].sum()),
             "days_with_trade_pct": float((pnl.iloc[1:] != 0).mean() * 100),
             "costs_usd": float((A.lots * mb.CFG.get("contract_size", 10) * 2 * cost).sum())}
    # monthly returns
    me = eq.resample("ME").last()
    me0 = pd.concat([pd.Series([E0], index=[me.index[0] - pd.offsets.MonthEnd(1)]), me])
    mr = me0.pct_change().dropna() * 100
    bm = close.resample("ME").last().pct_change().dropna() * 100
    table = {}
    for d, v in mr.items():
        table.setdefault(str(d.year), {})[d.month] = round(float(v), 2)
    years = {str(y): round(float(((1 + mr[mr.index.year == y] / 100).prod() - 1) * 100), 1) for y in sorted(set(mr.index.year))}
    byear = {str(y): round(float(((1 + bm[bm.index.year == y] / 100).prod() - 1) * 100), 1) for y in sorted(set(bm.index.year))}
    dd = eq / eq.cummax() - 1
    per = {}
    for name, a0, z in [("2012-19", "2012", "2019-12-31"), ("2020-26", "2020", "2026-12-31")]:
        rr, bb = r.loc[a0:z], b.loc[a0:z]
        if len(rr) < 60:
            continue
        bt, at = np.polyfit(bb.to_numpy(), rr.to_numpy(), 1)
        sub = A[(A.day >= a0) & (A.day <= z)]
        per[name] = {**{k: v for k, v in stats(rr).items() if k in ("cagr_pct", "sharpe", "sortino", "max_dd_pct")},
                     "beta": bt, "alpha_pct": at * 252 * 100, "profit_factor": sub[sub.pnl > 0].pnl.sum() / abs(sub[sub.pnl <= 0].pnl.sum()),
                     "nasdaq_cagr_pct": stats(bb)["cagr_pct"]}
    out = {"cost_per_fill_pts": cost, "start": str(days[0].date()), "end": str(days[-1].date()), "start_equity": E0,
           "end_equity": float(eq.iloc[-1]), "strategy": S, "nasdaq": B,
           "beta": float(beta), "alpha_pct_yr": float(a * 252 * 100), "correlation": corr,
           "up_capture_pct": float(y[up].mean() / x[up].mean() * 100), "down_capture_pct": float(y[dn].mean() / x[dn].mean() * 100),
           "trade": trade, "monthly": table, "years": years, "nasdaq_years": byear,
           "months_positive_pct": float((mr > 0).mean() * 100), "best_month_pct": float(mr.max()), "worst_month_pct": float(mr.min()),
           "best_month": str(mr.idxmax().date())[:7], "worst_month": str(mr.idxmin().date())[:7],
           "periods": per,
           "equity_monthly": [[str(d.date())[:7], round(float(v), 2)] for d, v in me.items()],
           "nasdaq_monthly": [[str(d.date())[:7], round(float(v / close.iloc[0] * E0), 2)] for d, v in close.resample("ME").last().items()],
           "dd_monthly": [[str(d.date())[:7], round(float(v) * 100, 2)] for d, v in dd.resample("ME").min().items()]}
    (ROOT / "data" / "mom_report.json").write_text(json.dumps(out, indent=1, default=float))
    print(json.dumps({k: v for k, v in out.items() if k not in ("monthly", "equity_monthly", "nasdaq_monthly", "dd_monthly")}, indent=1, default=float))


if __name__ == "__main__":
    main()
