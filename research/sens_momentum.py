"""Test 22 (momentum part) - settings check, rules in claude/sensibilidade-momentum-gotobi-teste-pre-registo.md.
One setting changed at a time around the live values of Test 17 (algovibes_test.py). Same data (Dukascopy Nasdaq 100
CFD 5-min, research/data/duka) and the live cost of 0.79 pt per fill. Writes research/results_sens_momentum.json/.md."""
import json

import numpy as np
import pandas as pd

import algovibes_test as av
from momentum_backtest import cost_per_fill, CFG
from backtest import ROOT

LIVE = {"SMA_N": 16, "HH_N": 8, "ER_N": 20, "ER_MIN": 0.40, "ATR_N": 14, "NOISE_N": 14, "STOP_ATR": 2.0, "TRAIL_ATR": 3.5}
GRID = {"SMA_N": [12, 14, 16, 18, 20], "HH_N": [6, 7, 8, 9, 10], "ER_N": [15, 20, 25], "ER_MIN": [0.30, 0.35, 0.40, 0.45, 0.50],
        "ATR_N": [10, 14, 20], "NOISE_N": [10, 14, 20], "STOP_ATR": [1.5, 1.75, 2.0, 2.25, 2.5], "TRAIL_ATR": [2.5, 3.0, 3.5, 4.0, 4.5]}
NAMES = {"SMA_N": "SMA length", "HH_N": "Breakout lookback", "ER_N": "Efficiency length", "ER_MIN": "Efficiency minimum",
         "ATR_N": "ATR length", "NOISE_N": "Noise band days", "STOP_ATR": "Initial stop (x ATR)", "TRAIL_ATR": "Trailing stop (x ATR)"}
PERIODS = {"2012-19": ("2012-01-01", "2019-12-31"), "2020-26": ("2020-01-01", "2026-12-31"), "all": ("2012-01-01", "2026-12-31")}
COST = cost_per_fill()
MAX_SHARE = CFG.get("max_cost_share", 0.1)


def run(base, **over):
    for k, v in {**LIVE, **over}.items():
        setattr(av, k, v)
    av.COST = COST
    m = av.indicators(base.copy())
    A = {k: m[k].to_numpy() for k in ("open", "high", "low", "close", "atr", "tmin")}
    A["date"] = m["date"].to_numpy()
    tr = av.backtest(A, av.signals(m), True)
    ts = m.index
    return pd.DataFrame({"t": [ts[t[0]] for t in tr], "day": [A["date"][t[1]] for t in tr], "R": [t[3] for t in tr],
                         "stop_pts": [av.STOP_ATR * A["atr"][t[0]] for t in tr]})


def stats(T, a, b, alldays):
    t = T[(T.t >= a) & (T.t <= pd.Timestamp(b) + pd.Timedelta(days=1))]
    if not len(t):
        return {"trades": 0}
    days = alldays[(alldays >= pd.Timestamp(a)) & (alldays <= pd.Timestamp(b))]
    d = t.groupby("day").R.sum().reindex(days, fill_value=0.0)
    pos, neg = t.R[t.R > 0].sum(), -t.R[t.R <= 0].sum()
    return {"trades": int(len(t)), "avg_R": round(float(t.R.mean()), 4), "total_R": round(float(t.R.sum()), 1),
            "pf": round(float(pos / neg), 3) if neg else None, "win": round(float((t.R > 0).mean() * 100), 1),
            "sharpe": round(float(d.mean() / d.std() * np.sqrt(252)), 3) if d.std() > 0 else None}


def main():
    base = av.load()
    alldays = pd.DatetimeIndex(sorted(base.index.normalize().unique()))
    rows = []
    for k, vals in GRID.items():
        for v in vals:
            T = run(base, **{k: v})
            filt = T[2 * COST <= MAX_SHARE * T.stop_pts]
            r = {"setting": k, "value": v, "live": v == LIVE[k]}
            for pn, (a, b) in PERIODS.items():
                r[pn] = stats(T, a, b, alldays)
            r["filtered_all"] = stats(filt, "2012-01-01", "2026-12-31", alldays)
            rows.append(r)
            print(k, v, r["all"], flush=True)
    # verdict per setting (pre-registered)
    verdict = {}
    for k, vals in GRID.items():
        rr = [r for r in rows if r["setting"] == k]
        i = vals.index(LIVE[k]); live = rr[i]["all"]["avg_R"]
        n1 = [rr[j]["all"]["avg_R"] for j in (i - 1, i + 1) if 0 <= j < len(rr)]
        n2 = [rr[j]["all"]["avg_R"] for j in (i - 2, i + 2) if 0 <= j < len(rr)]
        smooth = all(x > 0 and x >= 0.5 * live for x in n1) and all(x > 0 for x in n2)
        peak = all(live > 1.25 * x for x in n1) if n1 and all(x > 0 for x in n1) else False
        verdict[k] = {"smooth": bool(smooth), "lone_peak_flag": bool(peak), "live_avg_R": live, "one_step": n1, "two_step": n2}
    out = {"cost_per_fill": COST, "live": LIVE, "rows": rows, "verdict": verdict,
           "pass": all(v["smooth"] for v in verdict.values())}
    (ROOT / "results_sens_momentum.json").write_text(json.dumps(out, indent=1, default=str))
    L = [f"# Test 22 - momentum settings check (cost {COST:.2f} pt per fill)", "",
         "| Setting | Value | Avg R 2012-19 | Avg R 2020-26 | Avg R all | PF all | Sharpe all | Trades | Avg R with cost filter |", "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        L.append(f"| {NAMES[r['setting']]} | {r['value']}{' *' if r['live'] else ''} | {r['2012-19'].get('avg_R')} | {r['2020-26'].get('avg_R')} | "
                 f"{r['all'].get('avg_R')} | {r['all'].get('pf')} | {r['all'].get('sharpe')} | {r['all'].get('trades')} | {r['filtered_all'].get('avg_R')} |")
    L += ["", "| Setting | Smooth | Lone peak flag |", "|---|---|---|"] + [f"| {NAMES[k]} | {v['smooth']} | {v['lone_peak_flag']} |" for k, v in verdict.items()]
    L += ["", f"**Momentum verdict: {'PASS' if out['pass'] else 'FAIL'}**"]
    (ROOT / "results_sens_momentum.md").write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
