"""Test 27 - pullback-timing overlay (Pagani & Zarattini 2026) on the Nasdaq momentum robot (Test 17 rules, live settings).
Rules: claude/momentum-overlay-pullback-teste-pre-registo.md. Writes results_overlay_momentum.md/.json."""
import json
from math import sqrt

import numpy as np
import pandas as pd

import algovibes_test as av
from momentum_backtest import cost_per_fill, CFG
from backtest import ROOT

LIVE = {"SMA_N": 16, "HH_N": 8, "ER_N": 20, "ER_MIN": 0.40, "ATR_N": 14, "NOISE_N": 14, "STOP_ATR": 2.0, "TRAIL_ATR": 3.5}
COST = cost_per_fill()
MAX_SHARE = CFG.get("max_cost_share", 0.1)
PERIODS = {"2012-19": ("2012-01-01", "2019-12-31"), "2020-26": ("2020-01-01", "2026-12-31"), "all": ("2012-01-01", "2026-12-31")}


def run_trade(A, i, d, ov_entry, ov_exit):
    o, h, l, c, tmin, date, atr = A["open"], A["high"], A["low"], A["close"], A["tmin"], A["date"], A["atr"]
    n = len(o)
    j = i + 1
    if j >= n or date[j] != date[i] or tmin[j] >= 955:
        return None
    waited = 0
    if ov_entry:
        k = i + 1
        while k < n and date[k] == date[i]:
            if (d == 1 and c[k] < c[k - 1]) or (d == -1 and c[k] > c[k - 1]):
                break
            k += 1
        if k + 1 >= n or date[k] != date[i] or date[k + 1] != date[i] or tmin[k + 1] > 1500:
            return "skip"
        j, waited = k + 1, k - i
    entry = o[j]
    risk = av.STOP_ATR * atr[i]
    if risk <= 0:
        return None
    stop = entry - d * risk
    ext = entry
    k = j
    triggered = False
    while k < n:
        if date[k] != date[j] or tmin[k] >= 955:          # flat at 15:55
            px = o[k] if (date[k] == date[j] and tmin[k] == 955) else c[k - 1]
            ex = k if date[k] == date[j] else k - 1
            return ex, (d * (px - entry) - 2 * COST) / risk, entry, px, waited, j
        if triggered:                                       # waiting for a favourable bar; exit at the next open
            if (d == 1 and c[k - 1] > c[k - 2]) or (d == -1 and c[k - 1] < c[k - 2]):
                return k, (d * (o[k] - entry) - 2 * COST) / risk, entry, o[k], waited, j
            k += 1
            continue
        if (d == 1 and l[k] <= stop) or (d == -1 and h[k] >= stop):
            if not ov_exit:
                px = min(stop, o[k]) if d == 1 else max(stop, o[k])
                return k, (d * (px - entry) - 2 * COST) / risk, entry, px, waited, j
            triggered = True                                # bar k touched the stop; its own close is checked next step
            k += 1
            continue
        ext = max(ext, h[k]) if d == 1 else min(ext, l[k])
        tr = ext - d * av.TRAIL_ATR * atr[k]
        stop = max(stop, tr) if d == 1 else min(stop, tr)
        k += 1
    return None


def backtest(A, sig, ov_entry, ov_exit):
    out, skipped, busy = [], 0, -1
    for i in np.flatnonzero(sig != 0):
        if i <= busy:
            continue
        r = run_trade(A, i, sig[i], ov_entry, ov_exit)
        if r is None:
            continue
        if r == "skip":
            skipped += 1
            continue
        ex, R, e, x, waited, j = r
        out.append((i, j, ex, int(sig[i]), R, e, waited, av.STOP_ATR * A["atr"][i]))
        busy = ex
    return out, skipped


def frame(tr, A, ts):
    T = pd.DataFrame(tr, columns=["i", "j", "ex", "d", "R", "entry", "waited", "risk_pts"])
    T["t"] = [ts[i] for i in T.i]
    T["day"] = [A["date"][x] for x in T.ex]
    T["base_entry"] = A["open"][T.i + 1]
    T["entry_gain_pts"] = T.d * (T.base_entry - T.entry)
    return T


def stats(T, a, b, alldays):
    t = T[(T.t >= a) & (T.t <= pd.Timestamp(b) + pd.Timedelta(days=1))]
    days = alldays[(alldays >= pd.Timestamp(a)) & (alldays <= pd.Timestamp(b))]
    if not len(t):
        return {"trades": 0}, pd.Series(0.0, index=days)
    dR = t.groupby("day").R.sum().reindex(days, fill_value=0.0)
    pos, neg = t.R[t.R > 0].sum(), -t.R[t.R <= 0].sum()
    return {"trades": int(len(t)), "avg_R": round(float(t.R.mean()), 4), "total_R": round(float(t.R.sum()), 1),
            "pf": round(float(pos / neg), 3), "win_pct": round(float((t.R > 0).mean() * 100), 1), "worst_R": round(float(t.R.min()), 2),
            "sharpe_daily_R": round(float(dR.mean() / dR.std() * sqrt(252)), 3), "avg_bars_waited": round(float(t.waited.mean()), 2),
            "avg_entry_gain_pts": round(float(t.entry_gain_pts.mean()), 3)}, dR


def main():
    for k, v in LIVE.items():
        setattr(av, k, v)
    av.COST = COST
    m = av.indicators(av.load())
    A = {k: m[k].to_numpy() for k in ("open", "high", "low", "close", "atr", "tmin")}
    A["date"] = m["date"].to_numpy()
    sig = av.signals(m)
    ts = m.index
    alldays = pd.DatetimeIndex(sorted(pd.to_datetime(pd.Series(A["date"])).unique()))
    res, daily = {"cost_per_fill": COST, "versions": {}}, {}
    for name, (oe, ox) in {"base": (False, False), "O1 entry only": (True, False), "O2 stop exit only": (False, True),
                           "O3 entry + exit (paper)": (True, True)}.items():
        tr, skipped = backtest(A, sig, oe, ox)
        T = frame(tr, A, ts)
        T["day"] = pd.to_datetime(T.day)
        out = {"signals_skipped": skipped}
        for pn, (a, b) in PERIODS.items():
            out[pn], dR = stats(T, a, b, alldays)
            daily[(name, pn)] = dR
        f = T[2 * COST <= MAX_SHARE * T.risk_pts]
        out["live_cost_filter_all"], _ = stats(f, "2012-01-01", "2026-12-31", alldays)
        out["live_cost_filter_2020-26"], _ = stats(f, "2020-01-01", "2026-12-31", alldays)
        res["versions"][name] = out
        T.to_csv(ROOT / f"results_overlay_trades_{name.split()[0]}.csv", index=False)
        print(name, out["all"], flush=True)
    paired = {}
    for name in ["O1 entry only", "O2 stop exit only", "O3 entry + exit (paper)"]:
        paired[name] = {}
        for pn in PERIODS:
            diff = daily[(name, pn)] - daily[("base", pn)]
            paired[name][pn] = {"avg_daily_R_diff": round(float(diff.mean()), 5), "t": round(float(diff.mean() / diff.std() * sqrt(len(diff))), 2) if diff.std() > 0 else None}
    res["paired_vs_base"] = paired
    B, O = res["versions"]["base"], res["versions"]["O3 entry + exit (paper)"]
    res["verdict_pass"] = bool(all(O[p]["avg_R"] > B[p]["avg_R"] and O[p]["sharpe_daily_R"] > B[p]["sharpe_daily_R"] for p in ("2012-19", "2020-26"))
                               and (paired["O3 entry + exit (paper)"]["all"]["t"] or 0) >= 2)
    (ROOT / "results_overlay_momentum.json").write_text(json.dumps(res, indent=1, default=str))
    L = [f"# Test 27 - pullback-timing overlay on the Nasdaq momentum robot (cost {COST:.2f} pt per fill)", "",
         "| Version | Period | Trades | Avg R | Total R | PF | Win % | Worst R | Sharpe (daily R) | Bars waited | Entry gain (pts) |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for name, out in res["versions"].items():
        for pn in list(PERIODS) + ["live_cost_filter_all", "live_cost_filter_2020-26"]:
            s = out[pn] if pn in out else out.get(pn)
            L.append(f"| {name} | {pn} | {s.get('trades')} | {s.get('avg_R')} | {s.get('total_R')} | {s.get('pf')} | {s.get('win_pct')} | {s.get('worst_R')} | "
                     f"{s.get('sharpe_daily_R')} | {s.get('avg_bars_waited')} | {s.get('avg_entry_gain_pts')} |")
        L.append(f"| {name} | signals skipped | {out['signals_skipped']} | | | | | | | | |")
    L += ["", "Paired daily R difference vs base: " + json.dumps(paired), "", f"**Verdict (O3): {'PASS' if res['verdict_pass'] else 'FAIL'}**"]
    (ROOT / "results_overlay_momentum.md").write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
