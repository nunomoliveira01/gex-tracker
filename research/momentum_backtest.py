"""Momentum strategy (Test 17 rules, Algovibes) - backtest export for the site panel.

Same rules and data as algovibes_test.py (Dukascopy Nasdaq 100 CFD, 5-minute, full rules with trailing stop).
Costs = Nuno's broker: half the spread + commission, per fill, in index points (config.json "momentum").
Output: research/data/mom_backtest.json (summary by period, R by year, account curve, every trade).
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import algovibes_test as av

ROOT = Path(__file__).resolve().parent
CFG = json.loads((ROOT.parent / "config.json").read_text()).get("momentum", {})


def cost_per_fill(eurusd=None):
    """Half the spread + commission (charged once per round trip, so half of it on each fill), in index points."""
    eurusd = eurusd or CFG.get("eurusd_backtest", 1.16)
    per_pt_001 = 0.01 * CFG.get("contract_size", 10)                 # $ per index point for 0.01 lot
    comm_rt_pts = CFG.get("commission_eur_rt_per_001_lot", 0.05) * eurusd / per_pt_001
    return CFG.get("spread_pts", 1.0) / 2 + comm_rt_pts / 2


def trades(cost):
    av.COST = cost
    m = av.indicators(av.load())
    A = {k: m[k].to_numpy() for k in ("open", "high", "low", "close", "atr", "tmin")}
    A["date"] = m["date"].to_numpy()
    sig = av.signals(m)
    ts = m.index
    out, busy = [], -1
    for i in np.flatnonzero(sig != 0):
        if i <= busy:
            continue
        r = av.run_trade(A, i, sig[i], True)
        if r is None:
            continue
        ex, R, e, x = r
        out.append({"t_in": ts[i + 1].strftime("%Y-%m-%d %H:%M"), "t_out": ts[ex].strftime("%Y-%m-%d %H:%M"),
                    "dir": int(sig[i]), "entry": round(float(e), 2), "exit": round(float(x), 2),
                    "stop_pts": round(float(av.STOP_ATR * A["atr"][i]), 2), "R": round(float(R), 3)})
        busy = ex
    return out


def summary(T):
    if not T:
        return {"trades": 0}
    R = np.array([t["R"] for t in T])
    pos, neg = R[R > 0].sum(), -R[R <= 0].sum()
    yrs = pd.Series(R, index=[t["t_in"][:4] for t in T]).groupby(level=0).sum()
    eq = np.cumsum(R)
    return {"trades": len(R), "total_R": round(float(R.sum()), 1), "avg_R": round(float(R.mean()), 3),
            "win_pct": round(float((R > 0).mean() * 100), 1), "profit_factor": round(float(pos / neg), 2) if neg else None,
            "max_dd_R": round(float((eq - np.maximum.accumulate(np.maximum(eq, 0))).min()), 1),
            "years_positive": f"{int((yrs > 0).sum())}/{len(yrs)}"}


def account(T, E0=10_000.0):
    """Compounding CFD account: risk 0.5% per trade on the stop distance, max 3x, lots in 0.01 steps (rounded down)."""
    vpp, step = CFG.get("contract_size", 10), 0.01
    risk, maxlev, cost = CFG.get("risk_pct", 0.5) / 100, CFG.get("max_leverage", 3.0), av.COST
    E, curve, taken = E0, {}, 0
    for t in T:
        lots = min(E * risk / (t["stop_pts"] * vpp), maxlev * E / (t["entry"] * vpp))
        lots = np.floor(lots / step + 1e-9) * step
        if lots >= step:
            E += lots * vpp * (t["dir"] * (t["exit"] - t["entry"]) - 2 * cost)
            taken += 1
        curve[t["t_in"][:7]] = round(E, 2)
    eq = pd.Series(curve)
    yrs = len(eq) / 12
    return {"start": E0, "end": round(E, 2), "return_yr_pct": round(((E / E0) ** (1 / yrs) - 1) * 100, 2) if yrs > 0 and E > 0 else None,
            "worst_fall_pct": round(float((eq / eq.cummax() - 1).min() * 100), 1), "trades_taken": taken,
            "monthly": [[k, v] for k, v in curve.items()]}


def main():
    cost = float(sys.argv[1]) if len(sys.argv) > 1 else round(cost_per_fill(), 3)
    T = trades(cost)
    pre = [t for t in T if t["t_in"] < "2020"]
    post = [t for t in T if t["t_in"] >= "2020"]
    yrs = pd.Series([t["R"] for t in T], index=[t["t_in"][:4] for t in T]).groupby(level=0).agg(["sum", "count"])
    out = {"cost_per_fill_pts": cost, "data": "Dukascopy Nasdaq 100 CFD, 5-minute bars, mid prices",
           "periods": {"2012-19": summary(pre), "2020-26": summary(post), "all": summary(T)},
           "by_year": [{"year": y, "R": round(float(r["sum"]), 1), "trades": int(r["count"])} for y, r in yrs.iterrows()],
           "account": account(T), "trades": T}
    (ROOT / "data" / "mom_backtest.json").write_text(json.dumps(out, separators=(",", ":")))
    print(json.dumps({k: v for k, v in out.items() if k not in ("trades",)} | {"account": {k: v for k, v in out["account"].items() if k != "monthly"}}, indent=1))


if __name__ == "__main__":
    main()
