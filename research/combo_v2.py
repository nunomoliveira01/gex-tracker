"""Momentum + gotobi on one $10,000 account, NEW main case (after the external review, 9 Dec 2026):
momentum 0.5% risk per trade, position capped at 20x the account, and skipped when the round-trip cost (2 x 0.79 pt)
is more than 10% of the stop distance; gotobi 1.75% risk per trade. Same trade lists, costs and timing as
combo_mom_gotobi.py. Writes results_combo_v2.json/.md and combo_v2_{curves,monthly,trades}.csv."""
import json
from pathlib import Path
import numpy as np, pandas as pd
import combo_mom_gotobi as C

ROOT = Path(__file__).resolve().parent
COST, FILT, CAP = 2 * 0.79, 0.10, 20.0
m, g, b = C.load()
m["cost_R"] = COST / m["stop_pts"]


def run(rm, rg, cap=None, filt=None, start=None, end=None):
    ev = []
    if rm > 0:
        for r in m.itertuples():
            if filt is not None and r.cost_R > filt: continue
            ev.append((r.t_in, "momentum", r.R, r.lev1 * rm / 0.01, r.day))
    if rg > 0:
        for r in g.itertuples():
            k = b.index.searchsorted(r.date)
            if k < len(b.index): ev.append((r.t_in, "gotobi", r.R, np.nan, b.index[k]))
    ev.sort(key=lambda x: x[0])
    eq, rows = C.START, []
    for t, s, R, lev, day in ev:
        if start is not None and day < pd.Timestamp(start): continue
        if end is not None and day > pd.Timestamp(end): continue
        risk = rm if s == "momentum" else rg
        if s == "momentum" and cap and lev > cap: risk *= cap / lev
        pnl = eq * risk * R
        rows.append({"time": t, "day": day, "strategy": s, "R": R, "risk_pct": risk * 100, "pnl": pnl, "eq_before": eq}); eq += pnl
    tr = pd.DataFrame(rows)
    first = pd.Timestamp(start) if start is not None else tr["day"].min()
    idx = b.loc[max(first, b.index[0]):(pd.Timestamp(end) if end is not None else tr["day"].max())].index
    eqd = C.START + tr.groupby("day")["pnl"].sum().reindex(idx, fill_value=0.0).cumsum()
    ret = eqd / eqd.shift(1).fillna(C.START) - 1
    return ret, eqd, tr


def main():
    first, last = m["day"].min(), m["day"].max()
    cfg = {"Momentum alone": dict(rm=0.005, rg=0, cap=CAP, filt=FILT),
           "Gotobi alone": dict(rm=0, rg=0.0175),
           "Both, one account": dict(rm=0.005, rg=0.0175, cap=CAP, filt=FILT),
           "Without the cost filter": dict(rm=0.005, rg=0.0175, cap=CAP),
           "Old setting: 1% / 1%": dict(rm=0.01, rg=0.01)}
    S, MONTHS, CURVES = {}, {}, {}
    for name, kw in cfg.items():
        ret, eq, tr = run(start=first, end=last, **kw)
        S[name], MONTHS[name] = C.stats(ret, eq, tr, b)
        CURVES[name] = eq
        S[name]["by_strategy_usd"] = {x: round(float(tr[tr.strategy == x].pnl.sum())) for x in ("momentum", "gotobi")}
        if name == "Both, one account":
            tr.to_csv(ROOT / "combo_v2_trades.csv", index=False)
            # worst fall since 2015, date back above start, first momentum trade
            dd = eq / eq.cummax() - 1
            S[name]["worst_fall_since_2015_pct"] = round(float(dd.loc["2015":].min() * 100), 1)
            S[name]["worst_fall_since_2015_date"] = str(dd.loc["2015":].idxmin().date())
            above = eq[(eq.index > dd.idxmin()) & (eq >= eq.loc[:dd.idxmin()].max())]
            S[name]["recovered_date"] = str(above.index[0].date()) if len(above) else None
            S[name]["first_momentum_trade"] = str(tr[tr.strategy == "momentum"].day.min().date())
    ret, eq, tr = run(rm=0, rg=0.0175)
    S["Gotobi alone, 2004–26"], _ = C.stats(ret, eq, tr, b)
    rm_, _, _ = run(start=first, end=last, **cfg["Momentum alone"])
    rg_, _, _ = run(start=first, end=last, **cfg["Gotobi alone"])
    corr = round(float(pd.concat([rm_, rg_], axis=1).fillna(0).corr().iloc[0, 1]), 3)
    kept = m[m.cost_R <= FILT]
    lev = kept["lev1"] * 0.5
    mlev = {"trades_total": int(len(m)), "trades_kept": int(len(kept)), "first_kept": str(kept["day"].min().date()),
            "kept_by_year_pct": {int(y): round(float(v * 100), 0) for y, v in (m.cost_R <= FILT).groupby(m.day.dt.year).mean().items()},
            "median": round(float(lev.median()), 1), "p90": round(float(lev.quantile(0.9)), 1), "max": round(float(lev.max()), 1),
            "share_over_3x_pct": round(float((lev > 3).mean() * 100), 1), "share_over_20x_pct": round(float((lev > 20).mean() * 100), 2),
            "share_loss_beyond_1R_pct": round(float((kept["R"] < -1.0).mean() * 100), 1), "worst_R": round(float(kept["R"].min()), 2)}
    bench = {}
    for bn in ("SPY", "QQQ"):
        r = b[bn].loc[first:last]; e = C.START * (1 + r).cumprod()
        yrs = (e.index[-1] - e.index[0]).days / 365.25; ex = r - b["cash"].loc[first:last]
        bench[bn] = {"final": round(float(e.iloc[-1]), 0), "return_yr_pct": round(((e.iloc[-1] / C.START) ** (1 / yrs) - 1) * 100, 2),
                     "vol_pct": round(r.std() * np.sqrt(252) * 100, 2), "sharpe": round(r.mean() / r.std() * np.sqrt(252), 2),
                     "sharpe_after_cash": round(ex.mean() / ex.std() * np.sqrt(252), 2),
                     "worst_fall_pct": round(((e / e.cummax()) - 1).min() * 100, 1)}
        CURVES[bn] = e
    out = {"settings": {"momentum_risk_pct": 0.5, "gotobi_risk_pct": 1.75, "momentum_cap_x": CAP, "cost_filter_share": FILT},
           "stats": S, "corr_momentum_gotobi_daily": corr, "momentum_leverage_at_0_5pct": mlev, "bench": bench}
    (ROOT / "results_combo_v2.json").write_text(json.dumps(out, indent=1, default=str))
    pd.DataFrame(MONTHS).to_csv(ROOT / "combo_v2_monthly.csv")
    pd.DataFrame(CURVES).to_csv(ROOT / "combo_v2_curves.csv")
    keys = ["final", "return_yr_pct", "vol_pct", "sharpe", "sharpe_after_cash", "sortino", "worst_fall_pct", "worst_fall_date", "calmar",
            "longest_underwater_days", "beta_SPY", "alpha_yr_pct_SPY", "alpha_t_SPY", "beta_QQQ", "alpha_t_QQQ", "trades", "win_pct",
            "avg_win_R", "avg_loss_R", "ev_R", "ev_usd_at_10k", "profit_factor", "longest_losing_streak", "months_positive_pct",
            "best_month_pct", "worst_month_pct", "years_positive", "by_strategy_usd"]
    L = ["# Momentum 0.5% (20x cap, cost filter) + gotobi 1.75% on one $10,000 account", "",
         f"Correlation {corr}. Momentum: {json.dumps(mlev)}", "", "| | " + " | ".join(S) + " |", "|---|" + "---|" * len(S)]
    L += [f"| {k} | " + " | ".join(str(S[n].get(k)) for n in S) + " |" for k in keys]
    L += ["", "Years: " + json.dumps({n: S[n]["years"] for n in S}), "", "Benchmarks: " + json.dumps(bench)]
    (ROOT / "results_combo_v2.md").write_text("\n".join(L)); print("\n".join(L))


if __name__ == "__main__":
    main()
