"""Tests 24 (earnings vol crush) and 25 (weekly option-implied bands). Rules: claude/vol-crush-e-bandas-semanais-teste-pre-registo.md
  python optev_tests.py earnings   -> results_earnings_crush.md/.json
  python optev_tests.py bands      -> results_weekly_bands.md/.json"""
import json
import sys
from math import sqrt

import numpy as np
import pandas as pd

ROOT = __import__("pathlib").Path(__file__).resolve().parent
D = ROOT / "data" / "optev"
HALVES = {"2016-20": ("2016-01-01", "2020-12-31"), "2021-26": ("2021-01-01", "2026-12-31")}


def tstat(x):
    x = pd.Series(x).dropna()
    return round(float(x.mean() / x.std() * sqrt(len(x))), 2) if len(x) > 2 and x.std() > 0 else None


def summ(x):
    x = pd.Series(x).dropna()
    if not len(x):
        return {"n": 0}
    s = x.sort_values()
    return {"n": int(len(x)), "avg": round(float(x.mean()), 4), "median": round(float(x.median()), 4), "t": tstat(x),
            "win_pct": round(float((x > 0).mean() * 100), 1), "worst": round(float(x.min()), 3), "best": round(float(x.max()), 3),
            "avg_without_best5pct": round(float(s.iloc[: int(len(s) * 0.95)].mean()), 4) if len(s) >= 20 else None}


# ------------------------------------------------------------------ Test 24
def earnings():
    e = pd.read_csv(D / "earnings.csv", parse_dates=["report", "entry", "exit"])
    e = e[(e.implied_move_pct > 0) & (e.implied_move_pct < 50)]
    res = {"events": int(len(e)), "skipped": (D / "earnings_skipped.txt").read_text() if (D / "earnings_skipped.txt").exists() else ""}
    res["all_bidask"] = summ(e.pnl_pct)
    res["all_mid"] = summ(e.pnl_mid_pct)
    res["of_premium"] = summ(e.pnl_of_premium_pct)
    res["halves"] = {h: summ(e[(e.entry >= a) & (e.entry <= b)].pnl_pct) for h, (a, b) in HALVES.items()}
    res["by_stock"] = {s: summ(g.pnl_pct) for s, g in e.groupby("symbol")}
    res["by_year"] = {int(y): summ(g.pnl_pct) for y, g in e.groupby(e.entry.dt.year)}
    res["implied_vs_actual"] = {"avg_implied_pct": round(float(e.implied_move_pct.mean()), 3), "avg_actual_pct": round(float(e.actual_move_pct.mean()), 3),
                                "share_actual_bigger_pct": round(float((e.actual_move_pct > e.implied_move_pct).mean() * 100), 1),
                                "avg_iv_before": round(float(e.iv_before.mean()), 3), "avg_iv_after": round(float(e.iv_after.mean()), 3),
                                "avg_entry_spread_pct_of_price": round(float(e.spread_entry_pct.mean()), 3)}
    a = res["all_bidask"]
    res["verdict_pass"] = bool(a["avg"] > 0 and (a["t"] or 0) >= 2 and all(res["halves"][h].get("avg", -1) > 0 for h in HALVES))
    (ROOT / "results_earnings_crush.json").write_text(json.dumps(res, indent=1, default=str))
    L = ["# Test 24 - earnings volatility crush: sell ATM straddle before, buy back after (bid/ask + $0.65/contract)", "",
         f"Events: {res['events']}. Skipped: {res['skipped']}", "", f"Implied vs actual move: {res['implied_vs_actual']}", "",
         "P&L per event, % of stock price:", "", "| Set | n | Avg | Median | t | Win % | Worst | Best | Avg without best 5% |", "|---|---|---|---|---|---|---|---|---|"]
    rows = [("All, bid/ask", res["all_bidask"]), ("All, mid", res["all_mid"]), ("All, % of premium", res["of_premium"])] + \
           [(h, v) for h, v in res["halves"].items()] + [(s, v) for s, v in res["by_stock"].items()] + [(str(y), v) for y, v in res["by_year"].items()]
    for n, s in rows:
        L.append(f"| {n} | {s.get('n')} | {s.get('avg')} | {s.get('median')} | {s.get('t')} | {s.get('win_pct')} | {s.get('worst')} | {s.get('best')} | {s.get('avg_without_best5pct')} |")
    L += ["", f"**Verdict: {'PASS' if res['verdict_pass'] else 'FAIL'}**"]
    (ROOT / "results_earnings_crush.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


# ------------------------------------------------------------------ Test 25
COST = {"SPY": 0.0002, "QQQ": 0.0002, "GLD": 0.0002, "USO": 0.0005}
GROUPS = {"ETFs (SPY QQQ GLD USO)": ["SPY", "QQQ", "GLD", "USO"], "Mag 7": ["AAPL", "MSFT", "GOOGL", "AMZN", "META", "NVDA", "TSLA"]}


def week_trades(px, wk, sym, version):
    """px: daily OHLC (Yahoo); wk: weekly rows (date, sd_pct). Returns list of trades."""
    cost = COST.get(sym, 0.0003)
    dates = px.index
    closes_w = px.Close.reindex(wk.date).values
    out = []
    wk = wk.sort_values("date").reset_index(drop=True)
    # realised weekly sd over the previous 52 week-ends (version B)
    wret = np.log(px.Close.reindex(wk.date)).diff()
    real = wret.rolling(52, min_periods=26).std().shift(0).values      # uses returns up to this week-end only
    for i in range(len(wk) - 1):
        d0, d1 = wk.date[i], wk.date[i + 1]
        c = px.Close.get(d0)
        if c is None or not np.isfinite(c):
            continue
        sdp = wk.sd_pct[i] / 100
        if version == "B":
            if not np.isfinite(real[i]):
                continue
            sdp = (sdp + real[i]) / 2
        sig = c * sdp
        days = px.loc[(dates > d0) & (dates <= d1)]
        pos, entry, stop, ent_day = 0, None, None, None
        for t, r in days.iterrows():
            if pos == 0 and entry is None:
                up, lo = c + sig, c - sig
                hit_s = r.High >= up
                hit_l = r.Low <= lo
                if hit_s and hit_l:          # both levels in one day: the one nearer the open first
                    hit_s, hit_l = (abs(r.Open - up) <= abs(r.Open - lo)), (abs(r.Open - up) > abs(r.Open - lo))
                if hit_s:
                    e = max(r.Open, up)
                    if e >= c + 2 * sig:      # opened beyond the stop: no trade
                        entry = "skip"; continue
                    pos, entry, stop, ent_day = -1, e, c + 2 * sig, t
                elif hit_l:
                    e = min(r.Open, lo)
                    if e <= c - 2 * sig:
                        entry = "skip"; continue
                    pos, entry, stop, ent_day = 1, e, c - 2 * sig, t
                if pos != 0:                  # same day: stop can hit after entry; no target on entry day
                    if (pos == 1 and r.Low <= stop) or (pos == -1 and r.High >= stop):
                        out.append((sym, ent_day, t, pos, entry, stop, sig, "stop", cost)); pos = 0
                continue
            if pos != 0:
                if pos == 1:
                    if r.Open <= stop: x, why = r.Open, "stop"
                    elif r.Low <= stop: x, why = stop, "stop"
                    elif version != "C" and r.Open >= c: x, why = r.Open, "target"
                    elif version != "C" and r.High >= c: x, why = c, "target"
                    else: x = None
                else:
                    if r.Open >= stop: x, why = r.Open, "stop"
                    elif r.High >= stop: x, why = stop, "stop"
                    elif version != "C" and r.Open <= c: x, why = r.Open, "target"
                    elif version != "C" and r.Low <= c: x, why = c, "target"
                    else: x = None
                if x is not None:
                    out.append((sym, ent_day, t, pos, entry, x, sig, why, cost)); pos = 0
        if pos != 0:
            t = days.index[-1]
            out.append((sym, ent_day, t, pos, entry, float(days.Close.iloc[-1]), sig, "week end", cost))
    T = pd.DataFrame(out, columns=["symbol", "entry_day", "exit_day", "side", "entry", "exit", "sigma", "why", "cost"])
    if len(T):
        T["ret"] = T.side * (T.exit / T.entry - 1) - 2 * T.cost
        T["R"] = T.side * (T.exit - T.entry) / T.sigma - 2 * T.cost * T.entry / T.sigma
    return T


def alpha(T, spy):
    """Equal-weight daily book: each trade's return booked on its exit day, divided by number of markets."""
    nm = T.symbol.nunique()
    p = T.groupby("exit_day").ret.sum() / nm
    days = spy.index[(spy.index >= T.entry_day.min()) & (spy.index <= T.exit_day.max())]
    p = p.reindex(days, fill_value=0.0)
    s = spy.reindex(days).fillna(0.0)
    X = np.c_[np.ones(len(s)), s.values]
    coef, *_ = np.linalg.lstsq(X, p.values, rcond=None)
    res = p.values - X @ coef
    se = np.sqrt(res.var(ddof=2) * np.linalg.inv(X.T @ X)[0, 0])
    return {"beta": round(float(coef[1]), 3), "alpha_pct_yr": round(float(coef[0] * 252 * 100), 2), "alpha_t": round(float(coef[0] / se), 2),
            "sharpe": round(float(p.mean() / p.std() * sqrt(252)), 2) if p.std() > 0 else None}


def bands():
    w = pd.read_csv(D / "weekly_atm.csv", parse_dates=["date"])
    w = w[(w.sd_pct > 0) & (w.sd_pct < 30)].sort_values(["symbol", "date"])
    # band width for the coming week (fix 17 Dec 2026, before any verdict was written): the first run used the option's
    # own expiry, often only 2-3 trading days for SPY/QQQ. Now: total variance priced to expiry, per TRADING day,
    # times the trading days in the coming week.
    cal = pd.read_csv(D / "prices_SPY.csv", index_col=0, parse_dates=True).index
    w["expiry"] = pd.to_datetime(w["expiry"])
    nxt = w.groupby("symbol").date.shift(-1)
    td_exp = np.searchsorted(cal, w.expiry.values, side="right") - np.searchsorted(cal, w.date.values, side="right")
    td_wk = np.where(nxt.notna(), np.searchsorted(cal, nxt.fillna(w.date).values, side="right") - np.searchsorted(cal, w.date.values, side="right"), 5)
    var_tot = w.iv ** 2 * ((w.expiry - w.date).dt.days + 0.25) / 365.0
    w["sd_pct"] = np.sqrt(var_tot / np.clip(td_exp, 1, None) * np.clip(td_wk, 1, None)) * 100
    spy = pd.read_csv(D / "prices_SPY.csv", index_col=0, parse_dates=True).Close.pct_change()
    res = {"weeks": {s: int(len(g)) for s, g in w.groupby("symbol")}, "versions": {}}
    # how often the week ends beyond +-1 implied sd, and how often a 1 sd touch goes on to 2 sd
    stat = {}
    for s, g in w.groupby("symbol"):
        px = pd.read_csv(D / f"prices_{s}.csv", index_col=0, parse_dates=True)
        g = g.sort_values("date").reset_index(drop=True)
        beyond = touch1 = touch2 = n = 0
        for i in range(len(g) - 1):
            c = px.Close.get(g.date[i]); sig = c * g.sd_pct[i] / 100 if c else None
            wk = px.loc[(px.index > g.date[i]) & (px.index <= g.date[i + 1])]
            if not sig or wk.empty:
                continue
            n += 1
            beyond += abs(wk.Close.iloc[-1] - c) > sig
            t1 = (wk.High.max() >= c + sig) or (wk.Low.min() <= c - sig)
            touch1 += t1
            touch2 += t1 and ((wk.High.max() >= c + 2 * sig) or (wk.Low.min() <= c - 2 * sig))
        stat[s] = {"weeks": n, "close_beyond_1sd_pct": round(beyond / n * 100, 1), "touched_1sd_pct": round(touch1 / n * 100, 1),
                   "of_touches_went_to_2sd_pct": round(touch2 / max(touch1, 1) * 100, 1)}
    res["band_behaviour"] = stat
    gex = None
    try:
        g = pd.read_csv(ROOT / "data" / "daily.csv", parse_dates=["date"]).set_index("date").gex_close
        gex = g
    except Exception:
        pass
    for v in ["main", "B", "C"]:
        Ts = []
        for s, g in w.groupby("symbol"):
            px = pd.read_csv(D / f"prices_{s}.csv", index_col=0, parse_dates=True)
            Ts.append(week_trades(px, g[["date", "sd_pct"]], s, v))
        T = pd.concat(Ts, ignore_index=True)
        T.to_csv(ROOT / f"results_weekly_bands_trades_{v}.csv", index=False)
        out = {"per_market": {s: summ(x.R) for s, x in T.groupby("symbol")}, "groups": {}}
        for gname, syms in GROUPS.items():
            x = T[T.symbol.isin(syms)]
            out["groups"][gname] = {"all": summ(x.R), **{h: summ(x[(x.entry_day >= a) & (x.entry_day <= b)].R) for h, (a, b) in HALVES.items()},
                                    "long": summ(x[x.side == 1].R), "short": summ(x[x.side == -1].R),
                                    "exits": x.why.value_counts().to_dict(), **alpha(x, spy)}
            gg = out["groups"][gname]
            gg["pass"] = bool(gg["all"].get("avg", -1) > 0 and (gg["all"].get("t") or 0) >= 2 and all(gg[h].get("avg", -1) > 0 for h in HALVES)
                              and gg["alpha_t"] >= 2)
        if gex is not None:
            x = T[T.symbol == "SPY"].copy()
            x["g"] = gex.shift(1).reindex(x.entry_day).values
            out["spy_by_gamma"] = {"gamma<0": summ(x[x.g < 0].R), "gamma>=0": summ(x[x.g >= 0].R)}
        res["versions"][v] = out
    (ROOT / "results_weekly_bands.json").write_text(json.dumps(res, indent=1, default=str))
    L = ["# Test 25 - weekly option-implied bands: fade at 1 sd, stop at 2 sd (R = 1 sd)", "",
         "## How prices behave around the bands (implied sd from ATM options)", "", "| Market | Weeks | Week closes beyond 1 sd % (normal: 31.7) | Touched 1 sd % | Of touches, went to 2 sd % |", "|---|---|---|---|---|"]
    for s, x in stat.items():
        L.append(f"| {s} | {x['weeks']} | {x['close_beyond_1sd_pct']} | {x['touched_1sd_pct']} | {x['of_touches_went_to_2sd_pct']} |")
    for v, out in res["versions"].items():
        L += ["", f"## Version {v}", "", "| Group / set | n | Avg R | t | Win % | Worst | Avg without best 5% |", "|---|---|---|---|---|---|---|"]
        for gname, gg in out["groups"].items():
            for k in ["all", "2016-20", "2021-26", "long", "short"]:
                s = gg[k]
                L.append(f"| {gname} {k} | {s.get('n')} | {s.get('avg')} | {s.get('t')} | {s.get('win_pct')} | {s.get('worst')} | {s.get('avg_without_best5pct')} |")
            L.append(f"| {gname} account | beta {gg['beta']} | alpha {gg['alpha_pct_yr']}%/yr | alpha t {gg['alpha_t']} | Sharpe {gg['sharpe']} | exits {gg['exits']} | **{'PASS' if gg['pass'] else 'FAIL'}** |")
        L += ["", "| Market | n | Avg R | t | Win % |", "|---|---|---|---|---|"] + \
             [f"| {s} | {x.get('n')} | {x.get('avg')} | {x.get('t')} | {x.get('win_pct')} |" for s, x in out["per_market"].items()]
        if "spy_by_gamma" in out:
            L.append(f"\nSPY by dealer gamma at entry: {out['spy_by_gamma']}")
    (ROOT / "results_weekly_bands.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    earnings() if sys.argv[1] == "earnings" else bands()
