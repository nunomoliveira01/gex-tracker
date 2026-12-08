"""Momentum (Test 17, Nasdaq 100 CFD intraday) + gotobi USDJPY (Test 18) on ONE $10,000 account, 1% risk per trade.

Inputs (already in the repo): data/mom_backtest.json (2,653 trades, R after 0.79 pt per fill) and data/gotobi_days.csv
(Test 18 day results; gotobi days only, 12-pip stop, 0.2 pip slippage). Gotobi uses the base case of its deck: 0.7-pip
commission, risk = stop + slippage + commission (as gotobi_money.py).
Sizing: every trade risks 1% of the account value at entry (momentum: 1% x R; gotobi: 1% x (pips - 0.7) / 12.9).
"cap3x": momentum position capped at 3x the account (the momentum deck's setting), so some trades risk less than 1%.
Benchmarks (data/bench_daily.csv, fetched by the workflow): SPY and QQQ total return, 13-week T-bill.
A gotobi trade (00:55-01:30 UTC) is matched to that day's US session; a momentum trade to its New York date.
Common period: first momentum trade (8 Feb 2012) -> 27 Nov 2026. Writes results_combo.md/json and combo_*.csv."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
D = ROOT / "data"
RISK, START = 0.01, 10_000.0
G_STOP, G_SLIP, G_COMM = 12.0, 0.2, 0.7


def load():
    m = pd.DataFrame(json.load(open(D / "mom_backtest.json"))["trades"])
    m["t_in"] = pd.to_datetime(m["t_in"]).dt.tz_localize("America/New_York").dt.tz_convert("UTC")
    m["t_out"] = pd.to_datetime(m["t_out"]).dt.tz_localize("America/New_York")
    m["day"] = m["t_out"].dt.tz_localize(None).dt.normalize()
    m["lev1"] = RISK * m["entry"] / m["stop_pts"]                      # position / account at 1% risk
    g = pd.read_csv(D / "gotobi_days.csv", parse_dates=["date"])
    g = g[g["gotobi"]].copy()
    g["t_in"] = (g["date"] + pd.Timedelta(hours=0, minutes=55)).dt.tz_localize("UTC")
    g["R"] = (g["pips"] - G_COMM) / (G_STOP + G_SLIP + G_COMM)
    b = pd.read_csv(D / "bench_daily.csv", parse_dates=["date"]).set_index("date").sort_index()
    return m, g, b


def run(m, g, b, use_m=True, use_g=True, cap=None, start=None, end=None):
    """Sequential account: each trade sized on the equity at its entry. Returns daily returns on US trading days + trades."""
    ev = []
    if use_m:
        for r in m.itertuples():
            ev.append((r.t_in, "momentum", r.R, r.lev1, r.day))
    if use_g:
        days = b.index
        for r in g.itertuples():
            k = days.searchsorted(r.date)            # same US session, or the next one if d is a US holiday
            if k < len(days):
                ev.append((r.t_in, "gotobi", r.R, np.nan, days[k]))
    ev.sort(key=lambda x: x[0])
    eq, rows = START, []
    for t, s, R, lev, day in ev:
        if start is not None and day < pd.Timestamp(start): continue
        if end is not None and day > pd.Timestamp(end): continue
        scale = 1.0
        if cap and s == "momentum" and lev > cap:
            scale = cap / lev
        pnl = eq * RISK * scale * R
        rows.append({"time": t, "day": day, "strategy": s, "R": R, "risk_pct": RISK * scale * 100, "pnl": pnl, "eq_before": eq})
        eq += pnl
    tr = pd.DataFrame(rows)
    idx = b.loc[tr["day"].min():tr["day"].max()].index
    pnl_day = tr.groupby("day")["pnl"].sum().reindex(idx, fill_value=0.0)
    eq_day = START + pnl_day.cumsum()
    ret = eq_day / eq_day.shift(1).fillna(START) - 1
    return ret, eq_day, tr


def stats(ret, eq, tr, b):
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    cash = b["cash"].reindex(ret.index).fillna(0)
    ex = ret - cash
    dd = eq / eq.cummax() - 1
    out = {"start": str(eq.index[0].date()), "end": str(eq.index[-1].date()), "final": round(float(eq.iloc[-1]), 0),
           "return_yr_pct": round(((eq.iloc[-1] / START) ** (1 / yrs) - 1) * 100, 2),
           "vol_pct": round(ret.std() * np.sqrt(252) * 100, 2),
           "sharpe": round(ret.mean() / ret.std() * np.sqrt(252), 2),
           "sharpe_after_cash": round(ex.mean() / ex.std() * np.sqrt(252), 2),
           "sortino": round(ex.mean() / np.sqrt((ex[ex < 0] ** 2).sum() / len(ex)) * np.sqrt(252), 2),
           "worst_fall_pct": round(dd.min() * 100, 1), "worst_fall_date": str(dd.idxmin().date())}
    out["calmar"] = round(out["return_yr_pct"] / -out["worst_fall_pct"], 2)
    # longest time under water
    under = (dd < 0).astype(int); runs = under.groupby((under == 0).cumsum()).sum()
    out["longest_underwater_days"] = int(runs.max())
    for bn in ("SPY", "QQQ"):
        mk = b[bn].reindex(ret.index).fillna(0) - cash
        X = np.vstack([np.ones(len(ex)), mk.values]).T
        coef, *_ = np.linalg.lstsq(X, ex.values, rcond=None); res = ex.values - X @ coef
        se = np.sqrt(np.diag(res @ res / (len(ex) - 2) * np.linalg.inv(X.T @ X)))
        out[f"beta_{bn}"] = round(coef[1], 3); out[f"beta_t_{bn}"] = round(coef[1] / se[1], 1)
        out[f"alpha_yr_pct_{bn}"] = round(coef[0] * 252 * 100, 2); out[f"alpha_t_{bn}"] = round(coef[0] / se[0], 2)
        out[f"corr_{bn}"] = round(float(np.corrcoef(ret, b[bn].reindex(ret.index).fillna(0))[0, 1]), 3)
    # trades
    w, l = tr[tr["pnl"] > 0], tr[tr["pnl"] <= 0]
    out.update(trades=int(len(tr)), trades_per_yr=round(len(tr) / yrs, 1), win_pct=round(len(w) / len(tr) * 100, 1),
               avg_win_R=round(w["R"].mean(), 3), avg_loss_R=round(l["R"].mean(), 3), ev_R=round(tr["R"].mean(), 3),
               ev_pct_of_account=round((tr["pnl"] / tr["eq_before"]).mean() * 100, 4),
               ev_usd_at_10k=round((tr["pnl"] / tr["eq_before"]).mean() * START, 2),
               profit_factor=round(w["pnl"].sum() / -l["pnl"].sum(), 2), best_trade_R=round(tr["R"].max(), 2),
               worst_trade_R=round(tr["R"].min(), 2))
    s = (tr["pnl"] <= 0).astype(int).to_numpy(); best = cur = 0
    for v in s:
        cur = cur + 1 if v else 0; best = max(best, cur)
    out["longest_losing_streak"] = best
    mo = (1 + ret).groupby(ret.index.to_period("M")).prod() - 1
    out.update(months=int(len(mo)), months_positive_pct=round((mo > 0).mean() * 100, 1),
               best_month_pct=round(mo.max() * 100, 2), best_month=str(mo.idxmax()),
               worst_month_pct=round(mo.min() * 100, 2), worst_month=str(mo.idxmin()),
               avg_month_pct=round(mo.mean() * 100, 2))
    yr = (1 + ret).groupby(ret.index.year).prod() - 1
    out["years"] = {int(k): round(v * 100, 2) for k, v in yr.items()}
    out["years_positive"] = f"{int((yr > 0).sum())}/{len(yr)}"
    return out, mo


def main():
    m, g, b = load()
    first, last = m["day"].min(), m["day"].max()
    S, MONTHS, CURVES = {}, {}, {}
    cfg = {"Momentum alone": dict(use_g=False), "Gotobi alone": dict(use_m=False), "Both, one account": {},
           "Both, momentum capped at 3x": dict(cap=3.0)}
    for name, kw in cfg.items():
        ret, eq, tr = run(m, g, b, start=first, end=last, **kw)
        S[name], MONTHS[name] = stats(ret, eq, tr, b)
        CURVES[name] = eq
        if name == "Both, one account":
            tr.to_csv(ROOT / "combo_trades.csv", index=False)
            sret = {k: tr[tr.strategy == k].groupby("day")["pnl"].sum() for k in ("momentum", "gotobi")}
            S[name]["by_strategy_usd"] = {k: round(float(v.sum()), 0) for k, v in sret.items()}
    # gotobi over its whole history, for reference
    ret, eq, tr = run(m, g, b, use_m=False)
    S["Gotobi alone, 2004–26"], _ = stats(ret, eq, tr, b)
    # correlation between the two strategies' daily returns (same period)
    rm, _, _ = run(m, g, b, use_g=False, start=first, end=last)
    rg, _, _ = run(m, g, b, use_m=False, start=first, end=last)
    j = pd.concat([rm, rg], axis=1).fillna(0)
    corr = round(float(j.corr().iloc[0, 1]), 3)
    lev = {"median": round(float(m["lev1"].median()), 1), "p90": round(float(m["lev1"].quantile(0.9)), 1),
           "max": round(float(m["lev1"].max()), 1), "share_over_3x_pct": round(float((m["lev1"] > 3).mean() * 100), 1),
           "share_over_20x_pct": round(float((m["lev1"] > 20).mean() * 100), 2),
           "share_loss_beyond_1R_pct": round(float((m["R"] < -1.0).mean() * 100), 1)}
    bench = {}
    for bn in ("SPY", "QQQ"):
        r = b[bn].loc[first:last]; e = START * (1 + r).cumprod()
        yrs = (e.index[-1] - e.index[0]).days / 365.25; ex = r - b["cash"].loc[first:last]
        bench[bn] = {"final": round(float(e.iloc[-1]), 0), "return_yr_pct": round(((e.iloc[-1] / START) ** (1 / yrs) - 1) * 100, 2),
                     "vol_pct": round(r.std() * np.sqrt(252) * 100, 2), "sharpe": round(r.mean() / r.std() * np.sqrt(252), 2),
                     "sharpe_after_cash": round(ex.mean() / ex.std() * np.sqrt(252), 2), "worst_fall_pct": round(((e / e.cummax()) - 1).min() * 100, 1)}
        CURVES[bn] = e
    out = {"stats": S, "corr_momentum_gotobi_daily": corr, "momentum_leverage_at_1pct": lev, "bench": bench}
    (ROOT / "results_combo.json").write_text(json.dumps(out, indent=1, default=str))
    pd.DataFrame({k: v for k, v in MONTHS.items()}).to_csv(ROOT / "combo_monthly.csv")
    pd.DataFrame(CURVES).to_csv(ROOT / "combo_curves.csv")
    keys = ["final", "return_yr_pct", "vol_pct", "sharpe", "sharpe_after_cash", "sortino", "worst_fall_pct", "calmar",
            "longest_underwater_days", "beta_SPY", "alpha_yr_pct_SPY", "alpha_t_SPY", "beta_QQQ", "alpha_t_QQQ", "corr_SPY",
            "trades", "trades_per_yr", "win_pct", "avg_win_R", "avg_loss_R", "ev_R", "ev_pct_of_account", "profit_factor",
            "longest_losing_streak", "months_positive_pct", "best_month_pct", "worst_month_pct", "years_positive"]
    L = ["# Momentum + gotobi on one $10,000 account, 1% risk per trade", "",
         f"Correlation of daily returns, momentum vs gotobi: {corr}. Momentum leverage at 1% risk: {lev}.", "",
         "| | " + " | ".join(S) + " |", "|---|" + "---|" * len(S)]
    for k in keys:
        L.append(f"| {k} | " + " | ".join(str(S[n].get(k)) for n in S) + " |")
    L += ["", "Benchmarks (same period): " + json.dumps(bench)]
    (ROOT / "results_combo.md").write_text("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()
