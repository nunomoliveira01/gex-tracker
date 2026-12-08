"""Test 18 - Algovibes gotobi USDJPY short at the Tokyo fix (rules: claude/gotobi-usdjpy-teste-pre-registo.md).
Input: research/data/usdjpy/{bid,ask}_YYYY.csv (timestamp ms UTC = bar start, open, high, low, close), 1-minute bars.
Usage: python gotobi_test.py [data_dir] [out_prefix]"""
import calendar
import datetime as dt
import glob
import json
import os
import sys

import holidays
import numpy as np
import pandas as pd

DATA = sys.argv[1] if len(sys.argv) > 1 else "data/usdjpy"
OUT = sys.argv[2] if len(sys.argv) > 2 else "results_gotobi"
PIP, STOP, SLIP, COMM = 0.01, 12.0, 0.2, 0.7
N_RAND = int(os.environ.get("NRAND", 10000))
ENTRY_MIN, EXIT_MIN = 55, 90  # 00:55 and 01:30 UTC, minutes after midnight
rng = np.random.default_rng(18)
PERIODS = {"2004-15 (out of sample)": ("2004-01-01", "2015-12-31"),
           "2016-26 (video period)": ("2016-01-01", "2026-12-31"),
           "2004-26 (all)": ("2004-01-01", "2026-12-31")}


def load(side):
    fs = sorted(glob.glob(f"{DATA}/{side}_*.csv"))
    d = pd.concat([pd.read_csv(f) for f in fs], ignore_index=True)
    t = pd.to_datetime(d.timestamp, unit="ms", utc=True)
    d["date"], d["m"] = t.dt.date, t.dt.hour * 60 + t.dt.minute
    return d.drop(columns="timestamp")


def day_results(bid, ask):
    """One short per day: bid at 00:55 open, 12-pip stop on ask, exit at 01:30 ask open."""
    b = bid[bid.m == ENTRY_MIN].set_index("date").open
    sp = (ask[ask.m == ENTRY_MIN].set_index("date").open - b) / PIP
    a = ask[(ask.m >= ENTRY_MIN) & (ask.m <= EXIT_MIN)].sort_values(["date", "m"])
    rows = []
    for d, g in a.groupby("date", sort=False):
        if d not in b.index or g.m.iloc[-1] != EXIT_MIN:
            continue
        e, stop = b[d], b[d] + STOP * PIP
        fill, hit = g.open.iloc[-1], False
        for o, h in zip(g.open.values[:-1], g.high.values[:-1]):
            if o >= stop:
                fill, hit = o, True; break
            if h >= stop:
                fill, hit = stop, True; break
        rows.append((d, (e - fill) / PIP - SLIP, hit, sp.get(d, np.nan)))
    r = pd.DataFrame(rows, columns=["date", "pips", "stopped", "spread"]).set_index("date")
    r.index = pd.to_datetime(r.index)
    return r


def jp_business_days(start, end):
    hol = holidays.JP(years=range(start.year, end.year + 1))
    days = pd.bdate_range(start, end)
    bank = {(12, 31), (1, 1), (1, 2), (1, 3)}
    return pd.DatetimeIndex([d for d in days if d.date() not in hol and (d.month, d.day) not in bank])


def gotobi_days(bdays, shift=0):
    bset, pos = set(bdays), {d: i for i, d in enumerate(bdays)}
    out = set()
    for y in range(bdays[0].year, bdays[-1].year + 1):
        for mo in range(1, 13):
            last = calendar.monthrange(y, mo)[1]
            for dd in [5, 10, 15, 20, 25, 30] + ([last] if mo == 2 else []):
                if dd > last:
                    continue
                d = pd.Timestamp(y, mo, dd)
                while d not in bset and d >= bdays[0]:
                    d -= pd.Timedelta(days=1)
                if d in bset:
                    i = pos[d] + shift
                    if 0 <= i < len(bdays):
                        out.add(bdays[i])
    return pd.DatetimeIndex(sorted(out))


def stats(p):
    p = np.asarray(p, float)
    n = len(p)
    if n < 2:
        return {"trades": n}
    return {"trades": n, "avg_pips": round(p.mean(), 2), "t": round(p.mean() / (p.std(ddof=1) / np.sqrt(n)), 2),
            "win_pct": round(100 * (p > 0).mean(), 1), "total_pips": round(p.sum(), 0), "worst": round(p.min(), 1),
            "median": round(float(np.median(p)), 2)}


def money(p, dates, comm):
    risk = STOP + SLIP + comm
    r = 0.005 * np.asarray(p) / risk
    eq = pd.Series(np.cumprod(1 + r), index=dates)
    yrs = (dates[-1] - dates[0]).days / 365.25
    dd = (eq / eq.cummax() - 1).min()
    return {"return_per_year_pct": round(100 * (eq.iloc[-1] ** (1 / yrs) - 1), 2), "max_dd_pct": round(100 * dd, 2)}


def main():
    res = day_results(load("bid"), load("ask"))
    first, last = res.index.min(), res.index.max()
    bdays = jp_business_days(first, last)
    res = res[res.index.isin(bdays)]
    g0 = gotobi_days(bdays)
    out = {"data": {"first": str(first.date()), "last": str(last.date()), "days": len(res),
                    "median_spread_at_fix": round(float(res.spread.median()), 2)}, "periods": {}}
    for name, (a, b) in PERIODS.items():
        R = res[(res.index >= a) & (res.index <= b)]
        if R.empty:
            continue
        isg = R.index.isin(g0)
        G, O = R[isg], R[~isg]
        row = {"gotobi": stats(G.pips), "gotobi_after_0.7_comm": stats(G.pips - COMM), "other_days": stats(O.pips),
               "stopped_pct": round(100 * G.stopped.mean(), 1), "median_spread": round(float(G.spread.median()), 2)}
        # random calendars: same number of days drawn from all business days in the period
        allp, n = R.pips.values, len(G)
        means = np.array([rng.choice(allp, n, replace=False).mean() for _ in range(N_RAND)])
        row["random"] = {"median": round(float(np.median(means)), 2), "best": round(float(means.max()), 2),
                         "p": round(float((means >= G.pips.mean()).mean()), 4)}
        row["shifted"] = {str(s): stats(R[R.index.isin(gotobi_days(bdays, s))].pips).get("avg_pips")
                          for s in (-2, -1, 1, 2)}
        by = G.pips.groupby(G.index.year)
        row["by_year"] = {int(y): {"n": len(v), "avg": round(v.mean(), 2)} for y, v in by}
        row["years_positive"] = f"{int((by.mean() > 0).sum())}/{by.ngroups}"
        row["money_0.5pct_risk"] = money(G.pips.values, G.index, 0)
        row["money_0.5pct_risk_after_comm"] = money(G.pips.values - COMM, G.index, COMM)
        out["periods"][name] = row
    oos = out["periods"].get("2004-15 (out of sample)")
    if oos:
        s = oos["gotobi"]
        yp, yn = map(int, oos["years_positive"].split("/"))
        checks = {"avg>0 and t>=2": s["avg_pips"] > 0 and s["t"] >= 2, "random p<0.05": oos["random"]["p"] < 0.05,
                  "beats other days": s["avg_pips"] > oos["other_days"]["avg_pips"], ">=8 of 12 years positive": yp >= 8}
        out["verdict"] = {"checks": checks, "PASS": all(checks.values())}
    res.assign(gotobi=res.index.isin(g0)).to_csv(f"{OUT}_days.csv")
    json.dump(out, open(f"{OUT}.json", "w"), indent=1, default=str)
    L = [f"# Test 18 - gotobi USDJPY short, Dukascopy 1-min, {out['data']['first']} -> {out['data']['last']}", "",
         f"Median spread at 00:55 UTC: {out['data']['median_spread_at_fix']} pips. Slippage {SLIP} pip/trade.", "",
         "| Period | Trades | Avg pips | t | Win | Stopped | After 0.7 comm | Other days avg | Random median / best / p | Shift -2/-1/+1/+2 | Years + | %/yr at 0.5% risk (after comm) | Max DD |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for k, r in out["periods"].items():
        g, rd, sh = r["gotobi"], r["random"], r["shifted"]
        L.append(f"| {k} | {g['trades']} | {g['avg_pips']} | {g['t']} | {g['win_pct']}% | {r['stopped_pct']}% | "
                 f"{r['gotobi_after_0.7_comm']['avg_pips']} | {r['other_days']['avg_pips']} | {rd['median']} / {rd['best']} / {rd['p']} | "
                 f"{' / '.join(str(sh[s]) for s in ('-2', '-1', '1', '2'))} | {r['years_positive']} | "
                 f"{r['money_0.5pct_risk']['return_per_year_pct']} ({r['money_0.5pct_risk_after_comm']['return_per_year_pct']}) | "
                 f"{r['money_0.5pct_risk_after_comm']['max_dd_pct']}% |")
    if "2004-26 (all)" in out["periods"]:
        L += ["", "## Avg pips by year", ""] + [f"- {y}: {v['avg']} ({v['n']} trades)" for y, v in out["periods"]["2004-26 (all)"]["by_year"].items()]
    if "verdict" in out:
        L += ["", f"## Verdict (2004-15): {'PASS' if out['verdict']['PASS'] else 'FAIL'}", ""] + [f"- {k}: {v}" for k, v in out["verdict"]["checks"].items()]
    open(f"{OUT}.md", "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
