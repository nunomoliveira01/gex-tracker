"""Checks asked for by the external review of the momentum + gotobi deck (9 Dec 2026).
1) gross vs net EV per year, both strategies; 2) Kelly from the trade stats; 3) risk weights (0.5% / 1.5-2%),
cost filter (skip momentum trades whose round-trip cost > 10% of the stop), 20x broker cap; 4) different start dates."""
import json
from pathlib import Path
import numpy as np, pandas as pd
import combo_mom_gotobi as C

ROOT = Path(__file__).resolve().parent
m, g, b = C.load()
COST = 2 * 0.79
m["cost_R"] = COST / m["stop_pts"]
m["gross_R"] = m["R"] + m["cost_R"]
m["yr"] = m["day"].dt.year
g["yr"] = g["date"].dt.year
g["gross_R"] = g["pips"] / (C.G_STOP + C.G_SLIP + C.G_COMM)   # before the 0.7 commission (spread + slippage still paid)

def tstat(x): return x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))

ym = m.groupby("yr").agg(trades=("R", "size"), index=("entry", "median"), stop_pts=("stop_pts", "median"),
                         cost_R=("cost_R", "mean"), gross_EV_R=("gross_R", "mean"), net_EV_R=("R", "mean"),
                         lev_median=("lev1", "median"), over20x_pct=("lev1", lambda x: (x > 20).mean() * 100),
                         pass_filter_pct=("cost_R", lambda x: (x <= 0.10).mean() * 100)).round(3)
ym["gross_t"] = m.groupby("yr")["gross_R"].apply(tstat).round(2)
yg = g.groupby("yr").agg(trades=("R", "size"), avg_pips_before_comm=("pips", "mean"), net_EV_R=("R", "mean"),
                         spread=("spread", "median")).round(3)
yg["net_t"] = g.groupby("yr")["R"].apply(tstat).round(2)

def kelly(R):
    mu, var = R.mean(), R.var(ddof=1); se = R.std(ddof=1) / np.sqrt(len(R))
    return {"ev_R": round(mu, 3), "var_R2": round(var, 2), "se_R": round(se, 3), "t": round(mu / se, 2),
            "kelly_risk_pct": round(mu / var * 100, 2), "kelly_risk_pct_1se_lower": round((mu - se) / var * 100, 2)}
K = {"momentum all": kelly(m.R), "momentum 2015+": kelly(m[m.yr >= 2015].R), "gotobi 2012+": kelly(g[g.yr >= 2012].R),
     "gotobi 2004+": kelly(g.R)}

def run(rm=0.01, rg=0.01, cap=None, filt=None, start=None, end=None):
    ev = []
    for r in m.itertuples():
        if filt is not None and r.cost_R > filt: continue
        ev.append((r.t_in, "momentum", r.R, r.lev1, r.day))
    days = b.index
    for r in g.itertuples():
        k = days.searchsorted(r.date)
        if k < len(days): ev.append((r.t_in, "gotobi", r.R, np.nan, days[k]))
    ev.sort(key=lambda x: x[0])
    eq, rows = C.START, []
    for t, s, R, lev, day in ev:
        if start is not None and day < pd.Timestamp(start): continue
        if end is not None and day > pd.Timestamp(end): continue
        risk = rm if s == "momentum" else rg
        if s == "momentum" and cap and lev * rm / 0.01 > cap: risk = rm * cap / (lev * rm / 0.01)
        pnl = eq * risk * R
        rows.append({"time": t, "day": day, "strategy": s, "R": R, "pnl": pnl, "eq_before": eq}); eq += pnl
    tr = pd.DataFrame(rows)
    idx = b.loc[tr["day"].min():tr["day"].max()].index
    eqd = C.START + tr.groupby("day")["pnl"].sum().reindex(idx, fill_value=0.0).cumsum()
    ret = eqd / eqd.shift(1).fillna(C.START) - 1
    return ret, eqd, tr

first, last = m["day"].min(), m["day"].max()
KEYS = ["final", "return_yr_pct", "vol_pct", "sharpe", "sharpe_after_cash", "worst_fall_pct", "worst_fall_date",
        "longest_underwater_days", "alpha_t_SPY", "beta_SPY", "months_positive_pct", "years"]
cfgs = {
 "A. Deck: 1% / 1%": dict(),
 "B. Deck + 3x cap": dict(cap=3),
 "C. Deck + 20x cap (EU retail limit)": dict(cap=20),
 "D. 0.5% / 1.75%": dict(rm=0.005, rg=0.0175),
 "E. 0.5% / 1.5%": dict(rm=0.005, rg=0.015),
 "F. 0.5% / 2%": dict(rm=0.005, rg=0.02),
 "G. 0.5% / 1.75%, 20x cap": dict(rm=0.005, rg=0.0175, cap=20),
 "H. 0.5% / 1.75%, 20x cap, cost filter 10%": dict(rm=0.005, rg=0.0175, cap=20, filt=0.10),
 "I. 1% / 1%, cost filter 10%": dict(filt=0.10),
 "J. Gotobi 1.75% alone": dict(rm=0.0, rg=0.0175),
 "K. Momentum 0.5% alone, 20x cap": dict(rm=0.005, rg=0.0, cap=20),
}
P = {}
for k, kw in cfgs.items():
    ret, eq, tr = run(start=first, end=last, **kw)
    tr = tr[tr.pnl != 0] if len(tr[tr.pnl != 0]) else tr
    s, _ = C.stats(ret, eq, tr, b)
    s["profit_usd"] = {x: round(float(tr[tr.strategy == x].pnl.sum())) for x in ("momentum", "gotobi")}
    P[k] = {x: s[x] for x in KEYS + ["profit_usd"]}
# start-date sensitivity
SD = {}
for st in ["2012-02-08", "2015-01-02", "2018-01-02", "2020-01-02", "2022-01-03"]:
    for k in ["A. Deck: 1% / 1%", "B. Deck + 3x cap", "G. 0.5% / 1.75%, 20x cap", "H. 0.5% / 1.75%, 20x cap, cost filter 10%"]:
        ret, eq, tr = run(start=st, end=last, **cfgs[k])
        s, _ = C.stats(ret, eq, tr, b)
        SD[f"{st[:4]} | {k}"] = {"return_yr_pct": s["return_yr_pct"], "sharpe": s["sharpe"], "worst_fall_pct": s["worst_fall_pct"],
                                 "share_of_profit_momentum_pct": round(100 * tr[tr.strategy == "momentum"].pnl.sum() / tr.pnl.sum(), 0)}
# realised vol of each leg at 1%
legvol = {}
for k, kw in {"momentum 1%": dict(rg=0.0), "gotobi 1%": dict(rm=0.0)}.items():
    ret, eq, tr = run(start=first, end=last, **kw); legvol[k] = round(ret.std() * np.sqrt(252) * 100, 1)
out = {"momentum_by_year": ym.reset_index().to_dict("records"), "gotobi_by_year": yg.reset_index().to_dict("records"),
       "kelly": K, "portfolios": P, "start_dates": SD, "leg_vol_at_1pct": legvol,
       "momentum_trades_per_yr": round(len(m) / ((last - first).days / 365.25), 1)}
(ROOT / "results_expert_checks.json").write_text(json.dumps(out, indent=1, default=str))
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
print(ym); print(yg); print(json.dumps(K, indent=1)); print(legvol, out["momentum_trades_per_yr"])
print(pd.DataFrame(P).T.drop(columns=["years"]))
print(pd.DataFrame(SD).T)
print(pd.DataFrame({k: v["years"] for k, v in P.items()}))
