"""Test 15 - NQ at SPY's option-implied expected-move bands (VIX). Rules: claude/vix-bandas-teste-pre-registo.md
(Stock Picks project), fixed before running. Daily bars, no costs."""
import json

import numpy as np
import pandas as pd
from scipy.stats import kurtosis, norm, skew

from backtest import ROOT
from metrics import stats as acct_stats

START = "2008-01-02"
PERIODS = {"2008-26": ("2008-01-02", "2026-12-31"), "2008-17": ("2008-01-02", "2017-12-31"), "2018-26": ("2018-01-01", "2026-12-31")}
TARGET, MAX_DAYS, N_RANDOM, N_PLACEBO = 0.015, 5, 10000, 300
VERSIONS = [(0.5, "A"), (1.0, "A"), (1.5, "A"), (1.0, "B")]
rng = np.random.default_rng(15)


def yahoo(sym, adjust=False):
    import yfinance as yf
    h = yf.Ticker(sym).history(start="2007-10-01", interval="1d", auto_adjust=adjust)
    h.index = pd.to_datetime(h.index).tz_localize(None).normalize()
    return h[~h.index.duplicated()]


def load(yh=yahoo):
    spy = yh("SPY")
    idx = spy.loc[START:].index
    D = pd.DataFrame(index=idx)
    for k in ("Open", "High", "Low", "Close"):
        D[k.lower()] = spy[k].reindex(idx)
    D["prev_close"] = spy["Close"].shift(1).reindex(idx)
    vix = yh("^VIX")["Close"]
    D["vix_prev"] = vix.reindex(spy.index).ffill().shift(1).reindex(idx)
    D["em_pct"] = D.vix_prev / 100 / np.sqrt(252)               # expected move as a share of the previous close
    nq = yh("NQ=F").reindex(idx).ffill()
    for k in ("Open", "High", "Low", "Close"):
        D["nq_" + k.lower()] = nq[k]
    try:
        g = pd.read_csv(ROOT / "data" / "daily.csv", parse_dates=["date"]).drop_duplicates("date").set_index("date")["gex_close"]
        D["gamma_prev"] = g.reindex(idx).shift(1)
    except Exception:
        D["gamma_prev"] = np.nan
    rf = (yh("^IRX")["Close"].reindex(idx).ffill() / 100 / 252).fillna(0)
    spy_tr = yh("SPY", adjust=True)["Close"].reindex(idx).ffill()
    D = D.dropna(subset=["open", "high", "low", "close", "prev_close", "vix_prev", "nq_close"])
    return D, rf.reindex(D.index), spy_tr.reindex(D.index)


def trades(A, dist, long, exit_kind, beta):
    """A: dict of numpy arrays. dist: band distance as a share of the previous close, per day."""
    o, h, l, c, pc = A["open"], A["high"], A["low"], A["close"], A["prev_close"]
    no, nh, nl, nc = A["nq_open"], A["nq_high"], A["nq_low"], A["nq_close"]
    n = len(c)
    out, pos = [], None
    for i in range(1, n):
        if pos is not None:
            held = i - pos[0]
            x = None
            if exit_kind == "A":
                tgt = pos[1] * (1 + TARGET) if long else pos[1] * (1 - TARGET)
                if (long and nh[i] >= tgt) or ((not long) and nl[i] <= tgt):
                    x = max(tgt, no[i]) if long else min(tgt, no[i])
            else:
                ctr = pos[2]
                if (long and h[i] >= ctr) or ((not long) and l[i] <= ctr):
                    spx = max(ctr, o[i]) if long else min(ctr, o[i])
                    spx = min(max(spx, l[i]), h[i])
                    x = nc[i] * (1 + beta * (spx / c[i] - 1))
            if x is None and held >= MAX_DAYS:
                x = nc[i]
            if x is not None:
                out.append((pos[0], i, pos[1], float(x)))
                pos = None
            continue
        band = pc[i] * (1 - dist[i]) if long else pc[i] * (1 + dist[i])
        if long and l[i] <= band:
            spx = o[i] if o[i] < band else band
        elif (not long) and h[i] >= band:
            spx = o[i] if o[i] > band else band
        else:
            continue
        spx = min(max(spx, l[i]), h[i])
        pos = (i, float(nc[i] * (1 + beta * (spx / c[i] - 1))), float(pc[i]))
    return out                                                     # (entry i, exit i, entry NQ, exit NQ); open trade dropped


def random_day_returns(A, long, exit_kind):
    """Return of a trade entered at NQ's close on each day, with exit A (target / 5 days). Exit B uses 5 days only."""
    nh, nl, no, nc = A["nq_high"], A["nq_low"], A["nq_open"], A["nq_close"]
    n = len(nc)
    out = []
    for i in range(n - MAX_DAYS - 1):
        pe = nc[i]
        x = None
        for j in range(i + 1, i + MAX_DAYS + 1):
            if exit_kind == "A":
                tgt = pe * (1 + TARGET) if long else pe * (1 - TARGET)
                if (long and nh[j] >= tgt) or ((not long) and nl[j] <= tgt):
                    x = max(tgt, no[j]) if long else min(tgt, no[j]); break
        if x is None:
            x = nc[i + MAX_DAYS]
        out.append((x / pe - 1) * (1 if long else -1))
    return np.array(out)


def account(n, nc, tr, sign):
    r = np.zeros(n)
    for e, x, pe, px in tr:
        for k in range(e, x + 1):
            start = pe if k == e else nc[k - 1]
            end = px if k == x else nc[k]
            r[k] += sign * (end / start - 1)
    return r


def sharpe(r):
    s = r.std()
    return float(r.mean() / s * np.sqrt(252)) if s > 0 else 0.0


def dsr(sr_day, srs_day, T, rets):
    N, g = len(srs_day), 0.5772156649
    sr0 = np.sqrt(np.var(srs_day, ddof=1)) * ((1 - g) * norm.ppf(1 - 1 / N) + g * norm.ppf(1 - 1 / (N * np.e)))
    den = np.sqrt(max(1e-12, 1 - skew(rets) * sr_day + (kurtosis(rets, fisher=False) - 1) / 4 * sr_day ** 2))
    return float(norm.cdf((sr_day - sr0) * np.sqrt(T - 1) / den))


def run(D, rf_all, spy_tr, a, b, k, ex, long, with_tests):
    Dp = D.loc[a:b]
    A = {col: Dp[col].to_numpy() for col in Dp.columns}
    nq_ret, spy_ret = Dp.nq_close.pct_change().dropna(), Dp.close.pct_change().dropna()
    beta = float(np.cov(nq_ret, spy_ret.reindex(nq_ret.index).fillna(0))[0, 1] / spy_ret.var())
    sign = 1 if long else -1
    tr = trades(A, k * A["em_pct"], long, ex, beta)
    n = len(Dp)
    acct = pd.Series(account(n, A["nq_close"], tr, sign), index=Dp.index)
    rf = rf_all.loc[Dp.index]
    spy_ex = spy_tr.pct_change().loc[Dp.index].fillna(0) - rf
    if not tr:
        return {"n": 0}, acct
    st = acct_stats(acct, spy_ex, rf)
    rets = np.array([sign * (px / pe - 1) for _, _, pe, px in tr])
    days = np.array([x - e for e, x, _, _ in tr])
    ent = Dp.index[[e for e, _, _, _ in tr]]
    res = {**st, "n": len(tr), "ev_pct": round(rets.mean() * 100, 3), "won_pct": int(round((rets > 0).mean() * 100)),
           "avg_days": round(float(days.mean()), 1), "worst_pct": round(rets.min() * 100, 2), "best_pct": round(rets.max() * 100, 2),
           "in_market_pct": round(float((acct != 0).mean() * 100), 1), "beta_nq_spy": round(beta, 2)}
    by_year = pd.Series(rets, index=ent.year).groupby(level=0).agg(["count", "mean"])
    res["by_year"] = {int(y): [int(cn), round(m * 100, 2)] for y, (cn, m) in by_year.iterrows()}
    gp = Dp["gamma_prev"].to_numpy()[[e for e, _, _, _ in tr]]
    for lab, mask in (("gamma<0", gp < 0), ("gamma>=0", gp >= 0)):
        res[f"ev_{lab}"] = [int(mask.sum()), round(float(rets[mask].mean() * 100), 3) if mask.any() else None]
    if with_tests:
        # random entry days, entered at NQ's close, with the SAME exit rule (target / 5 days)
        R = random_day_returns(A, long, ex)
        hits = 0
        for _ in range(N_RANDOM):
            kk = rng.integers(0, len(R), len(rets))
            hits += R[kk].mean() >= rets.mean()
        res["random_p"] = round(hits / N_RANDOM, 4)
        res["random_mean_pct"] = round(float(R.mean() * 100), 3)
        real_sr = sharpe(acct.to_numpy())
        base = k * A["em_pct"]
        pl = []
        for _ in range(N_PLACEBO):
            dist = rng.permutation(base)
            pl.append(sharpe(account(n, A["nq_close"], trades(A, dist, long, ex, beta), sign)))
        res["placebo_share_ge_real"] = round(float(np.mean(np.array(pl) >= real_sr)), 3)
        res["placebo_median_sharpe"] = round(float(np.median(pl)), 2)
        fixed = np.full(n, float(np.median(base)))
        res["fixed_distance_sharpe"] = round(sharpe(account(n, A["nq_close"], trades(A, fixed, long, ex, beta), sign)), 2)
    return res, acct


def main(yh=yahoo):
    D, rf_all, spy_tr = load(yh)
    rows, daily = {}, {}
    last = str(D.index[-1].date())
    for per, (a, b) in PERIODS.items():
        for k, ex in VERSIONS:
            for long in (True, False):
                key = f"{per}|k={k}|exit {ex}|{'long' if long else 'short'}"
                main_v = per == "2008-26" and k == 1.0 and ex == "A"
                res, acct = run(D, rf_all, spy_tr, a, b, k, ex, long, with_tests=main_v)
                rows[key] = res
                if per == "2008-26":
                    daily[key] = acct
    keys = list(daily)
    srs = [daily[kk].mean() / daily[kk].std() if daily[kk].std() > 0 else 0.0 for kk in keys]
    T = len(daily[keys[0]])
    for kk, sr in zip(keys, srs):
        if rows[kk].get("n"):
            rows[kk]["dsr"] = round(dsr(sr, srs, T, daily[kk].to_numpy()), 3)
    verdicts = {}
    for side in ("long", "short"):
        f = rows[f"2008-26|k=1.0|exit A|{side}"]
        subs = [rows[f"{p}|k=1.0|exit A|{side}"] for p in ("2008-17", "2018-26")]
        ok = (f.get("n", 0) > 0 and f["alpha_pct_yr"] > 0 and f["alpha_t"] >= 2.0 and f["random_p"] < 0.10 and f.get("dsr", 0) >= 0.95
              and f["placebo_share_ge_real"] < 0.05 and all(s.get("n", 0) > 0 and s["ev_pct"] > 0 for s in subs))
        verdicts[side] = "PASS" if ok else "FAIL"
    (ROOT / "results_vixband.json").write_text(json.dumps({"rows": rows, "verdicts": verdicts, "last_day": last}, indent=1, default=str))
    L = [f"# Test 15 - NQ at SPY's VIX expected-move bands (2 Jan 2008 -> {last}; daily, no costs)", "",
         "| Period | k | Exit | Side | Trades | EV/trade | Won | Avg days | Worst | Return/yr | Sharpe | Worst fall | Beta | Alpha/yr | Alpha t | Deflated SR |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for kk, r in rows.items():
        per, k, ex, side = kk.split("|")
        if not r.get("n"):
            L.append(f"| {per} | {k} | {ex} | {side} | 0 |" + " |" * 11); continue
        L.append(f"| {per} | {k[2:]} | {ex[5:]} | {side} | {r['n']} | {r['ev_pct']}% | {r['won_pct']}% | {r['avg_days']} | {r['worst_pct']}% | "
                 f"{r['cagr_pct']}% | {r['sharpe']} | {r['max_dd_pct']}% | {r['beta']} | {r['alpha_pct_yr']}% | {r['alpha_t']} | {r.get('dsr', '')} |")
    L += ["", "## Main version (k = 1, exit A, 2008-26): extra checks", ""]
    for side in ("long", "short"):
        r = rows[f"2008-26|k=1.0|exit A|{side}"]
        if r.get("n"):
            L.append(f"- {side}: random-date p {r['random_p']} (random days, same exit: avg {r['random_mean_pct']}%); placebo distances: median Sharpe {r['placebo_median_sharpe']}, share >= real {r['placebo_share_ge_real']}; "
                     f"fixed distance Sharpe {r['fixed_distance_sharpe']}; gamma<0 (n, EV%) {r['ev_gamma<0']}, gamma>=0 {r['ev_gamma>=0']}")
            L.append(f"  by year (n / EV%): " + ", ".join(f"{y}: {c}/{m}" for y, (c, m) in r["by_year"].items()))
    L += ["", "## Verdicts (pre-registered)", ""] + [f"- {s}: {v}" for s, v in verdicts.items()]
    (ROOT / "results_vixband.md").write_text("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()
