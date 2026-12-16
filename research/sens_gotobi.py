"""Test 22 (gotobi part) - settings check, rules in claude/sensibilidade-momentum-gotobi-teste-pre-registo.md.
  python sens_gotobi.py dates                -> data/gotobi_m1/dates.txt (gotobi days 2004 -> today, UTC)
  python sens_gotobi.py run                  -> results_sens_gotobi.json/.md
Data: Dukascopy USDJPY 1-minute bid/ask (node/duka_gotobi.js). Short at the bid at the entry minute's open, buy back at
the ask; 0.2-pip slippage per fill; stop = entry + N pips, hit when the ask reaches it (fill at the stop, or the ask open
if it opened beyond); 0.7-pip commission per round trip. 1R = stop + 0.2 + 0.7 pips (robot sizing)."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import gotobi as G  # noqa: E402

ROOT = Path(__file__).resolve().parent
D = ROOT / "data" / "gotobi_m1"
PIP, SLIP, COMM = 0.01, 0.2, 0.7
LIVE = {"entry": 55, "exit": 90, "stop": 12.0}
GRID = {"entry": [45, 50, 55], "exit": [75, 80, 85, 90, 95, 100, 105], "stop": [8.0, 10.0, 12.0, 14.0, 16.0, None]}
EXTRA = [("entry", 60)]                                   # after the 09:55 Tokyo fix: reported only
PERIODS = {"2004-11": (2004, 2011), "2012-19": (2012, 2019), "2020-26": (2020, 2026), "all": (2004, 2026)}


def load():
    def rd(side):
        x = pd.read_csv(D / f"{side}.csv").dropna().drop_duplicates("timestamp")
        x.index = pd.to_datetime(x.timestamp, unit="ms")
        return x[["open", "high", "low", "close"]]
    b, a = rd("bid"), rd("ask")
    j = b.join(a, lsuffix="_b", rsuffix="_a", how="inner").sort_index()
    j["day"] = j.index.normalize()
    j["m"] = j.index.hour * 60 + j.index.minute
    return {d: g for d, g in j.groupby("day")}


def trade(g, entry, exit_, stop):
    e_row = g[g.m == entry]
    x_row = g[g.m == exit_]
    if not len(e_row) or not len(x_row):
        return None
    e = float(e_row.open_b.iloc[0]) - SLIP * PIP
    spread = (float(e_row.open_a.iloc[0]) - float(e_row.open_b.iloc[0])) / PIP
    if stop is not None:
        lvl = e + stop * PIP
        for r in g[(g.m >= entry) & (g.m < exit_)].itertuples():
            if r.open_a >= lvl or r.high_a >= lvl:
                fill = max(r.open_a, lvl) + SLIP * PIP
                return (e - fill) / PIP, True, spread
    x = float(x_row.open_a.iloc[0]) + SLIP * PIP
    return (e - x) / PIP, False, spread


def run(days, **over):
    p = {**LIVE, **over}
    rows = []
    for d, g in days.items():
        t = trade(g, p["entry"], p["exit"], p["stop"])
        if t:
            rows.append((d, *t))
    T = pd.DataFrame(rows, columns=["date", "pips", "stopped", "spread"])
    T["net"] = T.pips - COMM
    T["R"] = T.net / (p["stop"] + SLIP + COMM) if p["stop"] else np.nan
    return T


def stats(T, y0, y1):
    t = T[(T.date.dt.year >= y0) & (T.date.dt.year <= y1)]
    if not len(t):
        return {"trades": 0}
    per_yr = len(t) / max(1, y1 - y0 + 1)
    out = {"trades": int(len(t)), "avg_pips": round(float(t.net.mean()), 3), "win": round(float((t.net > 0).mean() * 100), 1),
           "t_stat": round(float(t.net.mean() / t.net.std() * np.sqrt(len(t))), 2),
           "sharpe": round(float(t.net.mean() / t.net.std() * np.sqrt(per_yr)), 3)}
    if t.R.notna().any():
        out["avg_R"] = round(float(t.R.mean()), 4)
    return out


def main():
    if sys.argv[1] == "dates":
        D.mkdir(parents=True, exist_ok=True)
        ds = G.gotobi_days("2004-01-01", pd.Timestamp.now().normalize() - pd.Timedelta(days=1))
        (D / "dates.txt").write_text("\n".join(f"{d:%Y-%m-%d}" for d in ds) + "\n")
        print(len(ds), "days")
        return
    days = load()
    print("days with data:", len(days))
    # rebuild check against the saved backtest
    T = run(days)
    old = pd.read_csv(ROOT / "data" / "gotobi_days.csv", parse_dates=["date"])
    old = old[old.gotobi]
    j = T.merge(old, on="date", suffixes=("", "_old"))
    check = {"matched_days": int(len(j)), "avg_pips_new": round(float(j.pips.mean()), 3), "avg_pips_old": round(float(j.pips_old.mean()), 3),
             "corr": round(float(j.pips.corr(j.pips_old)), 3), "same_within_0.5pip_pct": round(float(((j.pips - j.pips_old).abs() <= 0.5).mean() * 100), 1)}
    check["ok"] = abs(check["avg_pips_new"] - check["avg_pips_old"]) <= 0.15
    print("rebuild check", check, flush=True)
    rows = []
    for k, vals in list(GRID.items()) + [(k, [v]) for k, v in EXTRA]:
        for v in vals:
            T = run(days, **{k: v})
            r = {"setting": k, "value": v, "live": v == LIVE[k], "extra": (k, v) in EXTRA}
            for pn, (a, b) in PERIODS.items():
                r[pn] = stats(T, a, b)
            rows.append(r)
            print(k, v, r["all"], flush=True)
    verdict = {}
    for k, vals in GRID.items():
        rr = [r for r in rows if r["setting"] == k and not r["extra"]]
        i = vals.index(LIVE[k])
        val = lambda r: r["all"].get("avg_R", r["all"]["avg_pips"] / (LIVE["stop"] + SLIP + COMM))   # no-stop run: pips in live R units
        live = val(rr[i])
        n1 = [val(rr[j]) for j in (i - 1, i + 1) if 0 <= j < len(rr)]
        n2 = [val(rr[j]) for j in (i - 2, i + 2) if 0 <= j < len(rr)]
        smooth = all(x > 0 and x >= 0.5 * live for x in n1) and all(x > 0 for x in n2)
        peak = bool(n1) and all(x > 0 for x in n1) and all(live > 1.25 * x for x in n1)
        verdict[k] = {"smooth": bool(smooth), "lone_peak_flag": bool(peak), "live": round(live, 4),
                      "one_step": [round(x, 4) for x in n1], "two_step": [round(x, 4) for x in n2]}
    out = {"rebuild_check": check, "live": LIVE, "rows": rows, "verdict": verdict, "pass": all(v["smooth"] for v in verdict.values())}
    (ROOT / "results_sens_gotobi.json").write_text(json.dumps(out, indent=1, default=str))
    hm = lambda m: f"{m // 60:02d}:{m % 60:02d}"
    L = ["# Test 22 - gotobi settings check (Dukascopy USDJPY 1-min bid/ask, 0.2-pip slippage per fill, 0.7-pip commission)", "",
         f"Rebuild check vs research/data/gotobi_days.csv: {check}", "",
         "| Setting | Value | Avg R 2004-11 | 2012-19 | 2020-26 | Avg R all | Avg pips all | t | Sharpe all | Trades |", "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        v = hm(r["value"]) if r["setting"] in ("entry", "exit") else (r["value"] if r["value"] is not None else "none")
        L.append(f"| {r['setting']} | {v}{' *' if r['live'] else ''}{' (after the fix, reported only)' if r['extra'] else ''} | "
                 f"{r['2004-11'].get('avg_R')} | {r['2012-19'].get('avg_R')} | {r['2020-26'].get('avg_R')} | {r['all'].get('avg_R')} | "
                 f"{r['all'].get('avg_pips')} | {r['all'].get('t_stat')} | {r['all'].get('sharpe')} | {r['all'].get('trades')} |")
    L += ["", "| Setting | Smooth | Lone peak flag |", "|---|---|---|"] + [f"| {k} | {v['smooth']} | {v['lone_peak_flag']} |" for k, v in verdict.items()]
    L += ["", f"**Gotobi verdict: {'PASS' if out['pass'] else 'FAIL'}**"]
    (ROOT / "results_sens_gotobi.md").write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
