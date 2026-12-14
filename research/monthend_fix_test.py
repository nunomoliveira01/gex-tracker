"""Month-end London 4pm fix test (rules: claude/month-end-fix-teste-pre-registo.md, fixed 14 Dec 2026).
Input: data/fix/{pair}_{bid,ask}_YYYY.csv (Dukascopy 1-min, timestamp ms UTC = bar start), index closes from Yahoo.
Usage: python monthend_fix_test.py [data_dir] [out_prefix]"""
import glob
import json
import os
import sys

import holidays
import numpy as np
import pandas as pd

DATA = sys.argv[1] if len(sys.argv) > 1 else "data/fix"
OUT = sys.argv[2] if len(sys.argv) > 2 else "results_monthend_fix"
N_RAND = int(os.environ.get("NRAND", 10000))
SLIP, COMM = 0.2, 0.7               # pips per trade
ENTRY, EXIT = 15 * 60, 16 * 60 + 5  # London minutes after midnight
LEV = 2.5                           # account notional per pair per trade (money section)
# pair: (index, fallback index, direction when gap > 0, pip size). gap > 0 = foreign stocks beat the S&P -> sell foreign currency
PAIRS = {"eurusd": ("^STOXX50E", "^GDAXI", -1, 1e-4), "gbpusd": ("^FTSE", None, -1, 1e-4),
         "usdjpy": ("^N225", None, +1, 1e-2), "audusd": ("^AXJO", None, -1, 1e-4)}
PERIODS = {"2004-13 (papers' period)": ("2004-01-01", "2013-12-31"),
           "2014-26 (verdict)": ("2014-01-01", "2026-12-31"),
           "2004-26 (all)": ("2004-01-01", "2026-12-31")}
rng = np.random.default_rng(1916)


def yahoo(sym, adjust=False):
    cache = os.environ.get("IDX_DIR")
    if cache:   # local testing
        s = pd.read_csv(f"{cache}/{sym.strip('^')}.csv", parse_dates=["date"]).set_index("date")["close"]
        return s
    import yfinance as yf
    h = yf.Ticker(sym).history(start="2003-06-01", interval="1d", auto_adjust=adjust)["Close"]
    h.index = pd.to_datetime(h.index).tz_localize(None).normalize()
    h = h[~h.index.duplicated()].dropna()
    return h[h > 0]


def mtd_before(close, days):
    """Return from the last close of the previous month to the last close strictly before each day (NaN if missing)."""
    c = close.sort_index()
    out = {}
    for d in days:
        prev = c.loc[:d - pd.Timedelta(days=1)]
        base = c.loc[:d.replace(day=1) - pd.Timedelta(days=1)]
        if prev.empty or base.empty or (d.replace(day=1) - base.index[-1]).days > 10:
            out[d] = np.nan; continue
        if prev.index[-1] < d.replace(day=1):     # no close yet this month
            out[d] = 0.0; continue
        out[d] = prev.iloc[-1] / base.iloc[-1] - 1
    return pd.Series(out)


def load(pair, side):
    fs = sorted(glob.glob(f"{DATA}/{pair}_{side}_*.csv"))
    d = pd.concat([pd.read_csv(f) for f in fs if os.path.getsize(f) > 40], ignore_index=True)
    t = pd.to_datetime(d.timestamp, unit="ms", utc=True).dt.tz_convert("Europe/London")
    d["date"] = pd.to_datetime(t.dt.date)
    d["m"] = t.dt.hour * 60 + t.dt.minute
    return d[d.m.isin([ENTRY, EXIT])].drop_duplicates(["date", "m"]).set_index(["date", "m"]).open


def uk_bdays(a, b):
    hol = holidays.country_holidays("GB", subdiv="ENG", years=range(a.year, b.year + 1))
    return pd.DatetimeIndex([d for d in pd.bdate_range(a, b) if d.date() not in hol])


def month_ends(bdays, shift=0):
    s = pd.Series(bdays, index=bdays)
    last = s.groupby([bdays.year, bdays.month]).max().values
    pos = {d: i for i, d in enumerate(bdays)}
    return pd.DatetimeIndex([bdays[pos[d] + shift] for d in last if 0 <= pos[d] + shift < len(bdays)])


def trades(pair, bdays, gap):
    _, _, sgn, pip = PAIRS[pair]
    bid, ask = load(pair, "bid"), load(pair, "ask")
    rows = []
    for d in bdays:
        try:
            be, ae, bx, ax = bid[(d, ENTRY)], ask[(d, ENTRY)], bid[(d, EXIT)], ask[(d, EXIT)]
        except KeyError:
            continue
        g = gap.get(d, np.nan)
        if not np.isfinite(g) or g == 0:
            continue
        di = int(sgn * np.sign(g))
        mid_e, mid_x = (be + ae) / 2, (bx + ax) / 2
        pnl = (bx - ae) if di > 0 else (be - ax)          # buy at ask, sell at bid
        cost_pips = ((ae - be) + (ax - bx)) / 2 / pip + SLIP
        rows.append({"date": d, "pair": pair, "dir": di, "gap": g, "spread_entry": (ae - be) / pip,
                     "gross_mid_pips": di * (mid_x - mid_e) / pip, "mid_move_pips": (mid_x - mid_e) / pip,
                     "pips": pnl / pip - SLIP, "cost_pips": cost_pips, "bp_per_pip": pip / mid_e * 1e4})
    return pd.DataFrame(rows)


def stats(x):
    x = np.asarray(x, float)
    n = len(x)
    if n < 3:
        return {"trades": n}
    return {"trades": n, "avg": round(float(x.mean()), 3), "t": round(float(x.mean() / (x.std(ddof=1) / np.sqrt(n))), 2),
            "win_pct": round(float(100 * (x > 0).mean()), 1), "worst": round(float(x.min()), 2), "best": round(float(x.max()), 2),
            "median": round(float(np.median(x)), 3)}


def money(T, bdays, spy_ex, rf):
    """Daily account: each trade = LEV x account notional. Returns stats on trading P&L (no interest)."""
    pnl = (T.bps * LEV / 1e4).groupby(T.date).sum().reindex(bdays).fillna(0.0)
    r = pnl.values
    yrs = len(r) / 252
    eq = np.cumprod(1 + r)
    b = spy_ex.reindex(bdays).fillna(0.0).values
    rfv = rf.reindex(bdays).ffill().fillna(0.0).values
    X = np.column_stack([np.ones(len(b)), b])
    coef, *_ = np.linalg.lstsq(X, r, rcond=None)
    res = r - X @ coef
    se = np.sqrt(np.diag(np.linalg.inv(X.T @ X)) * res.var(ddof=2))
    return {"return_per_year_pct": round(100 * (eq[-1] ** (1 / yrs) - 1), 2), "vol_pct": round(100 * r.std() * np.sqrt(252), 2),
            "sharpe": round(r.mean() / r.std() * np.sqrt(252), 2),
            "sharpe_after_cash": round((r.mean() - rfv.mean()) / r.std() * np.sqrt(252), 2),
            "max_dd_pct": round(100 * (eq / np.maximum.accumulate(eq) - 1).min(), 2),
            "beta": round(coef[1], 4), "beta_t": round(coef[1] / se[1], 2),
            "alpha_pct_yr": round(coef[0] * 252 * 100, 2), "alpha_t": round(coef[0] / se[0], 2),
            "corr_spy": round(float(np.corrcoef(r, b)[0, 1]), 3)}


def main():
    a, b = pd.Timestamp("2004-01-01"), pd.Timestamp("2026-12-12")
    bdays = uk_bdays(a, b)
    spx = mtd_before(yahoo("^GSPC"), bdays)
    gaps, src = {}, {}
    for p, (ix, fb, _, _) in PAIRS.items():
        m = mtd_before(yahoo(ix), bdays)
        src[p] = {ix: int(m.notna().sum())}
        if fb:
            mf = mtd_before(yahoo(fb), bdays)
            use_fb = m.isna() & mf.notna()
            m = m.where(~use_fb, mf)
            src[p][fb + " (fallback)"] = int(use_fb.sum())
        gaps[p] = m - spx
    T = pd.concat([trades(p, bdays, gaps[p]) for p in PAIRS], ignore_index=True)
    T["bps"] = T.pips * T.bp_per_pip
    T["bps_comm"] = (T.pips - COMM) * T.bp_per_pip
    T["gross_mid_bps"] = T.gross_mid_pips * T.bp_per_pip
    T["cost_bps"] = T.cost_pips * T.bp_per_pip
    ME = {s: set(month_ends(bdays, s)) for s in (-2, -1, 0, 1, 2)}
    T["month_end"] = T.date.isin(ME[0])
    # filtered: |gap| >= median of this pair's earlier month-end |gap| (at least 12 earlier)
    T["big_gap"] = False
    for p in PAIRS:
        idx = T[(T.pair == p) & T.month_end].sort_values("date").index
        g = T.loc[idx, "gap"].abs()
        med = g.expanding().median().shift(1)
        cnt = g.expanding().count().shift(1)
        T.loc[idx, "big_gap"] = (g >= med) & (cnt >= 12)

    spy = yahoo("SPY", adjust=True)
    rf = yahoo("^IRX") / 100 / 252
    spy_ex = spy.pct_change() - rf.reindex(spy.index).ffill()

    out = {"data": {"first": str(T.date.min().date()), "last": str(T.date.max().date()), "trades_all_days": len(T),
                    "index_sources": src,
                    "median_spread_entry_pips": {p: round(float(T[T.pair == p].spread_entry.median()), 2) for p in PAIRS},
                    "median_spread_entry_pips_month_end": {p: round(float(T[(T.pair == p) & T.month_end].spread_entry.median()), 2) for p in PAIRS}},
           "periods": {}}
    for name, (pa, pb) in PERIODS.items():
        R = T[(T.date >= pa) & (T.date <= pb)]
        G, O = R[R.month_end], R[~R.month_end]
        row = {"month_end_bps": stats(G.bps), "month_end_bps_after_comm": stats(G.bps_comm),
               "month_end_gross_mid_bps": stats(G.gross_mid_bps), "avg_cost_bps": round(G.cost_bps.mean(), 3),
               "other_days_bps": stats(O.bps), "signal_flipped_bps": stats(-G.gross_mid_bps - G.cost_bps),
               "filtered_big_gap_bps": stats(G[G.big_gap].bps),
               "by_pair": {p: {"pips": stats(G[G.pair == p].pips), "bps": stats(G[G.pair == p].bps),
                               "pips_after_comm": stats(G[G.pair == p].pips - COMM)} for p in PAIRS}}
        # random calendars: draw the same number of dates from all London business days with trades
        per = R.groupby("date").bps.agg(["sum", "count"])
        nd = G.date.nunique()
        s_arr, c_arr = per["sum"].values, per["count"].values
        rmeans = np.empty(N_RAND)
        for i in range(N_RAND):
            k = rng.choice(len(per), nd, replace=False)
            rmeans[i] = s_arr[k].sum() / c_arr[k].sum()
        act = G.bps.mean()
        row["random_calendar"] = {"median": round(float(np.median(rmeans)), 3), "best": round(float(rmeans.max()), 3),
                                  "p": round(float((rmeans >= act).mean()), 4)}
        # coin flip: same trades, random direction
        mm, cc = (G.mid_move_pips * G.bp_per_pip).values, G.cost_bps.values
        signs = rng.choice([-1.0, 1.0], size=(N_RAND, len(G)))
        cmeans = (signs * mm - cc).mean(axis=1)
        row["coin_flip"] = {"median": round(float(np.median(cmeans)), 3), "best": round(float(cmeans.max()), 3),
                            "p": round(float((cmeans >= act).mean()), 4)}
        row["shifted_bps"] = {str(s): stats(R[R.date.isin(ME[s])].bps).get("avg") for s in (-2, -1, 1, 2)}
        by = G.bps.groupby(G.date.dt.year)
        row["by_year_bps"] = {int(y): {"n": len(v), "avg": round(v.mean(), 2)} for y, v in by}
        row["years_positive"] = f"{int((by.mean() > 0).sum())}/{by.ngroups}"
        bd = bdays[(bdays >= pa) & (bdays <= pb)]
        row["money"] = money(G, bd, spy_ex, rf)
        row["money_after_comm"] = money(G.assign(bps=G.bps_comm), bd, spy_ex, rf)
        out["periods"][name] = row
    v = out["periods"]["2014-26 (verdict)"]
    s = v["month_end_bps"]
    yp, yn = map(int, v["years_positive"].split("/"))
    checks = {"avg>0 and t>=2": bool(s["avg"] > 0 and s["t"] >= 2), "random p<0.05": bool(v["random_calendar"]["p"] < 0.05),
              "beats other days": bool(s["avg"] > v["other_days_bps"]["avg"]), ">=8 of 13 years positive": yp >= 8}
    out["verdict"] = {"checks": checks, "PASS": all(checks.values())}
    T.to_csv(f"{OUT}_trades.csv", index=False)
    json.dump(out, open(f"{OUT}.json", "w"), indent=1, default=str)
    L = [f"# Month-end London 4pm fix, Dukascopy 1-min, {out['data']['first']} -> {out['data']['last']}", "",
         f"Index sources (days with a signal): {src}", f"Median entry spread (pips), all days: {out['data']['median_spread_entry_pips']}; month-ends: {out['data']['median_spread_entry_pips_month_end']}", "",
         "| Period | Trades | Avg bp | t | Win | Before costs (mid) | Avg cost | After 0.7 comm | Other days | Signal flipped | Random cal. median/best/p | Coin flip median/best/p | Shift -2/-1/+1/+2 | Years + |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for k, r in out["periods"].items():
        g = r["month_end_bps"]
        L.append(f"| {k} | {g['trades']} | {g['avg']} | {g['t']} | {g['win_pct']}% | {r['month_end_gross_mid_bps']['avg']} | {r['avg_cost_bps']} | "
                 f"{r['month_end_bps_after_comm']['avg']} | {r['other_days_bps']['avg']} | {r['signal_flipped_bps']['avg']} | "
                 f"{r['random_calendar']['median']} / {r['random_calendar']['best']} / {r['random_calendar']['p']} | "
                 f"{r['coin_flip']['median']} / {r['coin_flip']['best']} / {r['coin_flip']['p']} | "
                 f"{' / '.join(str(r['shifted_bps'][x]) for x in ('-2', '-1', '1', '2'))} | {r['years_positive']} |")
    L += ["", "## Money (2.5x notional per pair per trade)", "",
          "| Period | Costs | Return/yr | Vol | Sharpe | Sharpe after cash | Worst fall | Beta (t) | Alpha/yr (t) | Corr SPY |", "|---|---|---|---|---|---|---|---|---|---|"]
    for k, r in out["periods"].items():
        for lab, mo in (("base", r["money"]), ("+0.7 comm", r["money_after_comm"])):
            L.append(f"| {k} | {lab} | {mo['return_per_year_pct']}% | {mo['vol_pct']}% | {mo['sharpe']} | {mo['sharpe_after_cash']} | {mo['max_dd_pct']}% | "
                     f"{mo['beta']} ({mo['beta_t']}) | {mo['alpha_pct_yr']}% ({mo['alpha_t']}) | {mo['corr_spy']} |")
    L += ["", "## By pair (pips, base costs)", "", "| Period | Pair | Trades | Avg pips | t | Win | After comm |", "|---|---|---|---|---|---|---|"]
    for k, r in out["periods"].items():
        for p, q in r["by_pair"].items():
            L.append(f"| {k} | {p} | {q['pips'].get('trades')} | {q['pips'].get('avg')} | {q['pips'].get('t')} | {q['pips'].get('win_pct')}% | {q['pips_after_comm'].get('avg')} |")
    L += ["", "## Filtered (big gap only, reported not judged)", ""] + [f"- {k}: {r['filtered_big_gap_bps']}" for k, r in out["periods"].items()]
    L += ["", "## Avg bp by year (all)", ""] + [f"- {y}: {v_['avg']} ({v_['n']})" for y, v_ in out["periods"]["2004-26 (all)"]["by_year_bps"].items()]
    L += ["", f"## Verdict (2014-26): {'PASS' if out['verdict']['PASS'] else 'FAIL'}", ""] + [f"- {k}: {x}" for k, x in checks.items()]
    open(f"{OUT}.md", "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
