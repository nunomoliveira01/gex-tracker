"""Dash for Cash test (rules: claude/dash-for-cash-teste-pre-registo.md, fixed 14 Dec 2026).
S&P 500 via SPY with dividends minus the 3-month T-bill; ES costs. Usage: python dash_for_cash_test.py [out_prefix]"""
import json
import os
import sys

import numpy as np
import pandas as pd

OUT = sys.argv[1] if len(sys.argv) > 1 else "results_dash_for_cash"
N_RAND = int(os.environ.get("NRAND", 10000))
LONG, SHORT = (-3, 3), (-8, -4)       # day offsets vs T (return of that day, close to close)
PERIODS = {"1993-2015 (paper's period)": ("1993-01-01", "2015-12-31"),
           "2016-26 (verdict)": ("2016-01-01", "2026-12-31"),
           "1993-2026 (all)": ("1993-01-01", "2026-12-31")}
rng = np.random.default_rng(2020)


def yahoo(sym, adjust=False):
    cache = os.environ.get("IDX_DIR")
    if cache:
        return pd.read_csv(f"{cache}/{sym.strip('^')}.csv", parse_dates=["date"]).set_index("date")["close"]
    import yfinance as yf
    h = yf.Ticker(sym).history(start="1993-01-01", interval="1d", auto_adjust=adjust)["Close"]
    h.index = pd.to_datetime(h.index).tz_localize(None).normalize()
    h = h[~h.index.duplicated()].dropna()
    return h[h > 0]


def offsets(idx):
    """For each day: offset vs the last trading day T of its month, measured so that days just after T
    (first days of next month) get +1, +2, ... Each day gets the offset closest to a month-end in -10..+5."""
    s = pd.Series(np.arange(len(idx)), index=idx)
    last = s.groupby([idx.year, idx.month]).max().values      # positions of T
    off = np.full(len(idx), 99)
    for p in last:
        for k in range(-10, 6):
            j = p + k
            if 0 <= j < len(idx) and (off[j] == 99 or abs(k) < abs(off[j])):
                off[j] = k
    return off, last


def stats(x):
    x = np.asarray(x, float)
    n = len(x)
    if n < 3:
        return {"n": n}
    return {"n": n, "avg_pct": round(100 * x.mean(), 4), "t": round(x.mean() / (x.std(ddof=1) / np.sqrt(n)), 2),
            "win_pct": round(100 * (x > 0).mean(), 1), "worst_pct": round(100 * x.min(), 2), "best_pct": round(100 * x.max(), 2)}


def welch(a, b):
    a, b = np.asarray(a), np.asarray(b)
    return round((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)), 2)


def window_trades(ex, last, lo, hi, cost_side, sign=1):
    """One trade per month: hold from close of T+lo-1 to close of T+hi. Returns DataFrame (date=T, gross, net)."""
    rows = []
    for p in last:
        a, b = p + lo, p + hi
        if a < 1 or b >= len(ex):
            continue
        g = sign * (np.prod(1 + ex[a:b + 1]) - 1)
        rows.append((p, g, g - 2 * cost_side[a - 1]))
    return pd.DataFrame(rows, columns=["pos", "gross", "net"])


def account(ex, rf, w, cost_per_day, bench_ex):
    r_ex = w * ex - cost_per_day
    tot = r_ex + rf
    yrs = len(tot) / 252
    eq = np.cumprod(1 + tot)
    X = np.column_stack([np.ones(len(bench_ex)), bench_ex])
    coef, *_ = np.linalg.lstsq(X, r_ex, rcond=None)
    res = r_ex - X @ coef
    se = np.sqrt(np.diag(np.linalg.inv(X.T @ X)) * res.var(ddof=2))
    return {"return_per_year_pct": round(100 * (eq[-1] ** (1 / yrs) - 1), 2), "vol_pct": round(100 * tot.std() * np.sqrt(252), 2),
            "sharpe": round(tot.mean() / tot.std() * np.sqrt(252), 2), "sharpe_after_cash": round(r_ex.mean() / r_ex.std() * np.sqrt(252), 2),
            "max_dd_pct": round(100 * (eq / np.maximum.accumulate(eq) - 1).min(), 2),
            "beta": round(coef[1], 3), "alpha_pct_yr": round(coef[0] * 252 * 100, 2), "alpha_t": round(coef[0] / se[0], 2),
            "time_in_market_pct": round(100 * (w != 0).mean(), 1)}


def analyse(ex, rf, cost_side, idx, bench_ex, label, with_money=True):
    off, last = offsets(idx)
    res = {}
    for name, (pa, pb) in PERIODS.items():
        m = (idx >= pa) & (idx <= pb)
        if m.sum() < 100:
            continue
        lastp = np.array([p for p in last if pa <= str(idx[p].date()) <= pb])
        L = window_trades(ex, lastp, *LONG, cost_side)
        S = window_trades(ex, lastp, *SHORT, cost_side, sign=-1)
        o = off[m]; e = ex[m]
        inL, inS = (o >= LONG[0]) & (o <= LONG[1]), (o >= SHORT[0]) & (o <= SHORT[1])
        rest = ~inL & ~inS
        row = {"long_trade": stats(L.net), "long_trade_before_costs": stats(L.gross), "short_trade": stats(S.net),
               "combined_trade": stats(L.merge(S, on="pos").eval("net_x + net_y")),
               "daily_long_window": stats(e[inL]), "daily_short_window": stats(e[inS]), "daily_rest": stats(e[rest]),
               "t_long_vs_rest": welch(e[inL], e[rest]), "t_short_vs_rest": welch(e[inS], e[rest])}
        # random windows: each month one random 7-day window inside that month
        S7 = np.array([np.prod(1 + ex[j:j + 7]) - 1 if j + 7 <= len(ex) else np.nan for j in range(len(ex))])
        months = pd.Series(np.arange(len(idx)), index=idx)[m]
        groups = [g.values for _, g in months.groupby([months.index.year, months.index.month]) if len(g) >= 10]
        groups = [g[S7[g] == S7[g]] for g in groups]
        act = L.gross.mean()
        rm = np.empty(N_RAND)
        for i in range(N_RAND):
            rm[i] = np.mean([S7[g[rng.integers(len(g))]] for g in groups])
        row["random_windows"] = {"median_pct": round(100 * np.median(rm), 4), "best_pct": round(100 * rm.max(), 4),
                                 "p": round(float((rm >= act).mean()), 4)}
        sg = rng.choice([-1.0, 1.0], size=(N_RAND, len(L)))
        cf = (sg * L.gross.values - (L.gross.values - L.net.values)).mean(axis=1)
        row["coin_flip"] = {"median_pct": round(100 * np.median(cf), 4), "best_pct": round(100 * cf.max(), 4),
                            "p": round(float((cf >= L.net.mean()).mean()), 4)}
        row["shifted_long_trade_pct"] = {str(s): stats(window_trades(ex, lastp, LONG[0] + s, LONG[1] + s, cost_side).net).get("avg_pct")
                                         for s in (-2, -1, 1, 2)}
        yrs = pd.Series(L.net.values, index=idx[L.pos.values].year)
        by = yrs.groupby(level=0)
        row["by_year_long_sum_pct"] = {int(y): round(100 * v.sum(), 2) for y, v in by}
        row["years_positive"] = f"{int((by.sum() > 0).sum())}/{by.ngroups}"
        if with_money:
            n = len(idx)
            wA, wB = np.zeros(n), np.zeros(n)
            cA, cB = np.zeros(n), np.zeros(n)
            for p in lastp:
                a, b = p + LONG[0], p + LONG[1]
                if a >= 1 and b < n:
                    wA[a:b + 1] = 1; wB[a:b + 1] = 1
                    cA[a] += cost_side[a - 1]; cA[b] += cost_side[b]; cB[a] += cost_side[a - 1]; cB[b] += cost_side[b]
                a2, b2 = p + SHORT[0], p + SHORT[1]
                if a2 >= 1 and b2 < n:
                    wB[a2:b2 + 1] = -1
                    cB[a2] += cost_side[a2 - 1]; cB[b2] += cost_side[b2]
            row["money_A"] = account(ex[m], rf[m], wA[m], cA[m], bench_ex[m])
            row["money_B"] = account(ex[m], rf[m], wB[m], cB[m], bench_ex[m])
            row["buy_and_hold"] = account(ex[m], rf[m], np.ones(m.sum()), np.zeros(m.sum()), bench_ex[m])
        res[name] = row
    return res


def main():
    spy = yahoo("SPY", adjust=True)
    spx = yahoo("^GSPC").reindex(spy.index).ffill()
    rf = (yahoo("^IRX").reindex(spy.index).ffill().bfill() / 100 / 252)
    idx = spy.index
    ret = spy.pct_change().fillna(0).values
    ex = ret - rf.values
    cost_side = (12.5 + 2.5) / (50 * spx.values)
    out = {"data": {"first": str(idx[1].date()), "last": str(idx[-1].date()), "days": len(idx),
                    "avg_cost_round_trip_bp": round(2e4 * float(np.nanmean(cost_side)), 3)},
           "sp500": analyse(ex, rf.values, cost_side, idx, ex, "SPY")}
    intl = {}
    for sym in ("^GDAXI", "^N225"):
        c = yahoo(sym)
        r = c.pct_change().fillna(0).values
        intl[sym] = analyse(r, np.zeros(len(r)), np.zeros(len(r)), c.index, r, sym, with_money=False)
        for v in intl[sym].values():
            v.pop("shifted_long_trade_pct", None)
    out["international_price_index_no_costs"] = intl
    v = out["sp500"]["2016-26 (verdict)"]
    yp, yn = map(int, v["years_positive"].split("/"))
    checks = {"long-window daily avg > rest with t>=2": bool(v["daily_long_window"]["avg_pct"] > v["daily_rest"]["avg_pct"] and v["t_long_vs_rest"] >= 2),
              "random-window p<0.05": bool(v["random_windows"]["p"] < 0.05),
              ">=7 of 11 years positive": yp >= 7,
              "(version B only) short-window avg < 0": bool(v["daily_short_window"]["avg_pct"] < 0)}
    out["verdict"] = {"checks": checks,
                      "PASS_version_A": all(x for k, x in checks.items() if not k.startswith("(version B")),
                      "PASS_version_B": all(checks.values())}
    json.dump(out, open(f"{OUT}.json", "w"), indent=1, default=str)
    L = [f"# Dash for Cash, S&P 500 (SPY with dividends minus T-bill), {out['data']['first']} -> {out['data']['last']}", "",
         f"ES costs: {out['data']['avg_cost_round_trip_bp']} bp per round trip on average.", "",
         "## Trades (one per month, long T-4 close -> T+3 close)", "",
         "| Period | Trades | EV % | t | Win | EV before costs % | Short leg EV % | Random windows median/best/p | Coin flip median/best/p | Shift -2/-1/+1/+2 | Years + |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    for k, r in out["sp500"].items():
        g = r["long_trade"]
        L.append(f"| {k} | {g['n']} | {g['avg_pct']} | {g['t']} | {g['win_pct']}% | {r['long_trade_before_costs']['avg_pct']} | {r['short_trade']['avg_pct']} (t {r['short_trade']['t']}) | "
                 f"{r['random_windows']['median_pct']} / {r['random_windows']['best_pct']} / {r['random_windows']['p']} | "
                 f"{r['coin_flip']['median_pct']} / {r['coin_flip']['best_pct']} / {r['coin_flip']['p']} | "
                 f"{' / '.join(str(r['shifted_long_trade_pct'][x]) for x in ('-2', '-1', '1', '2'))} | {r['years_positive']} |")
    L += ["", "## Average daily excess return by window (%)", "", "| Period | Long window T-3..T+3 | Short window T-8..T-4 | Rest | t long vs rest | t short vs rest |", "|---|---|---|---|---|---|"]
    for k, r in out["sp500"].items():
        L.append(f"| {k} | {r['daily_long_window']['avg_pct']} | {r['daily_short_window']['avg_pct']} | {r['daily_rest']['avg_pct']} | {r['t_long_vs_rest']} | {r['t_short_vs_rest']} |")
    L += ["", "## Money (1x notional)", "", "| Period | Version | Return/yr | Vol | Sharpe | Sharpe after cash | Worst fall | Beta | Alpha/yr (t) | Time in market |", "|---|---|---|---|---|---|---|---|---|---|"]
    for k, r in out["sp500"].items():
        for lab in ("money_A", "money_B", "buy_and_hold"):
            mo = r[lab]
            L.append(f"| {k} | {lab} | {mo['return_per_year_pct']}% | {mo['vol_pct']}% | {mo['sharpe']} | {mo['sharpe_after_cash']} | {mo['max_dd_pct']}% | {mo['beta']} | {mo['alpha_pct_yr']}% ({mo['alpha_t']}) | {mo['time_in_market_pct']}% |")
    L += ["", "## International (price index, no costs)", "", "| Index | Period | Long trade EV % (t) | Daily long / short / rest % | t long vs rest | Random p | Years + |", "|---|---|---|---|---|---|---|"]
    for s, d in intl.items():
        for k, r in d.items():
            L.append(f"| {s} | {k} | {r['long_trade']['avg_pct']} ({r['long_trade']['t']}) | {r['daily_long_window']['avg_pct']} / {r['daily_short_window']['avg_pct']} / {r['daily_rest']['avg_pct']} | {r['t_long_vs_rest']} | {r['random_windows']['p']} | {r['years_positive']} |")
    L += ["", "## Long trade by year, % (all)", ""] + [f"- {y}: {x}" for y, x in out["sp500"]["1993-2026 (all)"]["by_year_long_sum_pct"].items()]
    L += ["", f"## Verdict (2016-26): version A {'PASS' if out['verdict']['PASS_version_A'] else 'FAIL'}, version B {'PASS' if out['verdict']['PASS_version_B'] else 'FAIL'}", ""] + [f"- {k}: {x}" for k, x in checks.items()]
    open(f"{OUT}.md", "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
