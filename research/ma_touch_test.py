"""Test 13 - NQ long/short when SPY touches its 20-day or 20-week moving average in negative gamma.
Rules: claude/ma-touch-teste-pre-registo.md (Stock Picks project), fixed before running.
Daily bars, no costs. Exit: +1.5% on NQ (from the day after entry) or the close of the 5th trading day."""
import json
import sys

import numpy as np
import pandas as pd
from scipy.stats import kurtosis, norm, skew

from backtest import ROOT
from metrics import stats as acct_stats
import walls_oos

PERIODS = {"all": ("2018-11-19", "2026-11-17"), "2018-23": ("2018-11-19", "2023-07-31"), "2023-26": ("2023-11-17", "2026-11-17")}
TARGET, MAX_DAYS, N_RANDOM = 0.015, 5, 10000
MAS = {"ma20d": "20-day average", "ma20w": "20-week average"}
SIDES = {"L": "Long at support", "S": "Short at resistance"}
rng = np.random.default_rng(13)


def load(yahoo):
    d = pd.read_csv(ROOT / "data" / "daily.csv", parse_dates=["date"]).drop_duplicates("date").set_index("date").sort_index()
    spy = yahoo("SPY")                                   # not adjusted, as on a chart
    c = spy["Close"]
    ma20d = c.rolling(20).mean().shift(1)                # previous 20 daily closes
    wk = c.index.to_period("W-FRI")
    wk_close = c.groupby(wk).last()
    ma20w = wk_close.rolling(20).mean().shift(1)         # previous 20 completed weeks
    D = pd.DataFrame(index=d.index)
    D["open"], D["high"], D["low"], D["close"] = (spy[k].reindex(d.index) for k in ("Open", "High", "Low", "Close"))
    for k, col in (("high", "spy_high"), ("low", "spy_low"), ("close", "spy_close")):
        D[k] = D[k].fillna(d[col])
    D["open"] = D["open"].fillna(D["close"].shift(1))
    D["prev_close"] = D["close"].shift(1)
    D["ma20d"] = ma20d.reindex(d.index)
    D["ma20w"] = pd.Series(ma20w.reindex(d.index.to_period("W-FRI")).to_numpy(), index=d.index)
    D["gamma_prev"] = d["gex_close"].shift(1)
    nq = yahoo("NQ=F").reindex(d.index).ffill()
    for k in ("Open", "High", "Low", "Close"):
        D["nq_" + k.lower()] = nq[k]
    rf = (yahoo("^IRX")["Close"].reindex(d.index).ffill() / 100 / 252).fillna(0)
    spy_tr = yahoo("SPY", adjust=True)["Close"].reindex(d.index).ffill()
    return D, rf, spy_tr


def trades(D, ma, side, gamma_on, beta):
    long = side == "L"
    out, pos = [], None
    idx = D.index
    for i in range(1, len(D)):
        r = D.iloc[i]
        if pos is not None:
            held = i - pos["i"]
            tgt = pos["e_nq"] * (1 + TARGET) if long else pos["e_nq"] * (1 - TARGET)
            if (long and r.nq_high >= tgt) or (not long and r.nq_low <= tgt):
                px = max(tgt, r.nq_open) if long else min(tgt, r.nq_open)
                out.append({**pos, "x": idx[i], "x_i": i, "x_nq": float(px), "hit": True, "open": False}); pos = None
            elif held >= MAX_DAYS:
                out.append({**pos, "x": idx[i], "x_i": i, "x_nq": float(r.nq_close), "hit": False, "open": False}); pos = None
            continue                                     # no new entry on a day with a position or an exit
        m = r[ma]
        if pd.isna(m) or pd.isna(r.prev_close):
            continue
        if gamma_on and not (r.gamma_prev < 0):
            continue
        if long and r.prev_close > m and r.low <= m:
            spx = r.open if r.open < m else m
        elif not long and r.prev_close < m and r.high >= m:
            spx = r.open if r.open > m else m
        else:
            continue
        spx = min(max(spx, r.low), r.high)
        e_nq = r.nq_close * (1 + beta * (spx / r.close - 1))
        pos = {"e": idx[i], "i": i, "e_nq": float(e_nq), "e_spy": float(spx), "gamma_prev": float(r.gamma_prev) if pd.notna(r.gamma_prev) else None}
    if pos:
        out.append({**pos, "x": idx[-1], "x_i": len(D) - 1, "x_nq": float(D.nq_close.iloc[-1]), "hit": False, "open": True})
    return out


def account(D, tr, sign, weight=1.0):
    r = pd.Series(0.0, index=D.index)
    c = D.nq_close
    for s in tr:
        for k in range(s["i"], s["x_i"] + 1):
            start = s["e_nq"] if k == s["i"] else c.iloc[k - 1]
            end = s["x_nq"] if k == s["x_i"] else c.iloc[k]
            r.iloc[k] += weight * sign * (end / start - 1)
    return r


def dsr(sr_day, srs_day, T, rets):
    """Deflated Sharpe (Bailey & Lopez de Prado 2014), daily units; srs_day = Sharpe of every version tried."""
    N, g = len(srs_day), 0.5772156649
    v = np.var(srs_day, ddof=1)
    sr0 = np.sqrt(v) * ((1 - g) * norm.ppf(1 - 1 / N) + g * norm.ppf(1 - 1 / (N * np.e)))
    sk, ku = skew(rets), kurtosis(rets, fisher=False)
    den = np.sqrt(max(1e-12, 1 - sk * sr_day + (ku - 1) / 4 * sr_day ** 2))
    return float(norm.cdf((sr_day - sr0) * np.sqrt(T - 1) / den)), float(sr0 * np.sqrt(252))


def main(yahoo=walls_oos.yahoo):
    D, rf_all, spy_tr = load(yahoo)
    nq_ret, spy_ret = D.nq_close.pct_change(), D.close.pct_change()
    out, rows, daily = {}, {}, {}
    for per, (a, b) in PERIODS.items():
        idx = D.loc[a:b].index
        win = nq_ret.loc[a:b].dropna().index
        beta = float(np.cov(nq_ret.loc[win], spy_ret.loc[win].fillna(0))[0, 1] / spy_ret.loc[win].var())
        rf = rf_all.loc[idx]
        spy_ex = spy_tr.pct_change().loc[idx].fillna(0) - rf
        Dp = D.loc[:b]
        cnq = np.log(D.nq_close.loc[a:b]).to_numpy()
        for ma in MAS:
            for side, sign in (("L", 1), ("S", -1)):
                for gamma_on in (True, False):
                    tr = [s for s in trades(Dp, ma, side, gamma_on, beta) if s["e"] >= pd.Timestamp(a)]
                    acct = account(Dp, tr, sign).reindex(idx).fillna(0)
                    done = [s for s in tr if not s["open"]]
                    key = f"{per}|{ma}|{side}|{'gamma<0' if gamma_on else 'any gamma'}"
                    daily[key] = acct
                    if not done:
                        rows[key] = {"n": 0}; continue
                    st = acct_stats(acct, spy_ex, rf)
                    rets = np.array([sign * (s["x_nq"] / s["e_nq"] - 1) for s in done])
                    days = np.array([s["x_i"] - s["i"] for s in done])
                    hits = 0
                    span = len(cnq) - days.max() - 1
                    for _ in range(N_RANDOM):
                        k = rng.integers(0, span, len(days))
                        hits += np.expm1(sign * (cnq[k + days] - cnq[k])).mean() >= rets.mean()
                    by_year = pd.Series(rets, index=[s["e"].year for s in done]).groupby(level=0).agg(["count", "mean"])
                    rows[key] = {**st, "n": len(done), "ev_pct": round(rets.mean() * 100, 2), "won_pct": int(round((rets > 0).mean() * 100)),
                                 "hit_target_pct": int(round(np.mean([s["hit"] for s in done]) * 100)), "avg_days": round(float(days.mean()), 1),
                                 "worst_pct": round(rets.min() * 100, 2), "best_pct": round(rets.max() * 100, 2), "random_p": round(hits / N_RANDOM, 4),
                                 "in_market_pct": round(float((acct != 0).mean() * 100), 1), "still_open": len(tr) - len(done), "beta_nq_spy": round(beta, 2),
                                 "by_year": {int(y): [int(c), round(m * 100, 2)] for y, (c, m) in by_year.iterrows()}}
            # long + short together, half the capital each, gamma filter on
            trL = [s for s in trades(Dp, ma, "L", True, beta) if s["e"] >= pd.Timestamp(a)]
            trS = [s for s in trades(Dp, ma, "S", True, beta) if s["e"] >= pd.Timestamp(a)]
            acct = (account(Dp, trL, 1, 0.5) + account(Dp, trS, -1, 0.5)).reindex(idx).fillna(0)
            rows[f"{per}|{ma}|L+S|gamma<0"] = {**acct_stats(acct, spy_ex, rf), "n": len(trL) + len(trS)}
    # deflated Sharpe over the 8 versions, full period
    keys8 = [k for k in daily if k.startswith("all|")]
    srs = [daily[k].mean() / daily[k].std() if daily[k].std() > 0 else 0.0 for k in keys8]
    T = len(daily[keys8[0]])
    for k, sr in zip(keys8, srs):
        if rows[k].get("n"):
            rows[k]["dsr"], rows[k]["sr0_annual"] = (round(x, 3) for x in dsr(sr, srs, T, daily[k].to_numpy()))
    # verdicts
    verdicts = {}
    for ma in MAS:
        for side in SIDES:
            f = rows[f"all|{ma}|{side}|gamma<0"]
            subs = [rows[f"{p}|{ma}|{side}|gamma<0"] for p in ("2018-23", "2023-26")]
            ok = (f.get("n", 0) > 0 and f["alpha_pct_yr"] > 0 and f["alpha_t"] >= 2.0 and f["random_p"] < 0.10 and f.get("dsr", 0) >= 0.95
                  and all(s.get("n", 0) > 0 and s["ev_pct"] > 0 for s in subs))
            g_adds = all(rows[f"{p}|{ma}|{side}|gamma<0"].get("sharpe", -9) > rows[f"{p}|{ma}|{side}|any gamma"].get("sharpe", -9) for p in ("2018-23", "2023-26"))
            verdicts[f"{ma}|{side}"] = {"pass": bool(ok), "gamma_adds_value": bool(g_adds)}
    out = {"rows": rows, "verdicts": verdicts}
    (ROOT / "results_ma_touch.json").write_text(json.dumps(out, indent=1, default=str))
    L = ["# Test 13 - NQ at SPY's 20-day / 20-week average in negative gamma (exit +1.5% or 5 days; daily, no costs)", "",
         "| Period | Average | Side | Gamma | Trades | EV/trade | Won | Hit +1.5% | Avg days | Worst | Return/yr | Sharpe | Worst fall | Beta | Alpha/yr | Alpha t | Random p | Deflated SR |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for k, r in rows.items():
        per, ma, side, g = k.split("|")
        if not r.get("n"):
            L.append(f"| {per} | {MAS[ma]} | {side} | {g} | 0 | | | | | | | | | | | | | |"); continue
        if side == "L+S":
            L.append(f"| {per} | {MAS[ma]} | L+S (half each) | {g} | {r['n']} | | | | | | {r['cagr_pct']}% | {r['sharpe']} | {r['max_dd_pct']}% | {r['beta']} | {r['alpha_pct_yr']}% | {r['alpha_t']} | | |"); continue
        L.append(f"| {per} | {MAS[ma]} | {SIDES[side]} | {g} | {r['n']} | {r['ev_pct']}% | {r['won_pct']}% | {r['hit_target_pct']}% | {r['avg_days']} | {r['worst_pct']}% | "
                 f"{r['cagr_pct']}% | {r['sharpe']} | {r['max_dd_pct']}% | {r['beta']} | {r['alpha_pct_yr']}% | {r['alpha_t']} | {r['random_p']} | {r.get('dsr', '')} |")
    L += ["", "## By year (full period, gamma<0): trades, EV per trade %", ""]
    for ma in MAS:
        for side in SIDES:
            r = rows[f"all|{ma}|{side}|gamma<0"]
            if r.get("n"):
                L.append(f"- {MAS[ma]}, {SIDES[side]}: " + ", ".join(f"{y}: {c} / {m}%" for y, (c, m) in r["by_year"].items()))
    L += ["", "## Verdicts (pre-registered)", ""] + [f"- {k}: {'PASS' if v['pass'] else 'FAIL'}; gamma filter adds value: {'yes' if v['gamma_adds_value'] else 'no'}" for k, v in verdicts.items()]
    (ROOT / "results_ma_touch.md").write_text("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()
