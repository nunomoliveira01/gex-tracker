"""Test 16 - 2-state hidden Markov model (calm / stressed) as an on/off switch for NQ and a filter for the
point-in-time put wall long. Rules: claude/markov-teste-pre-registo.md (Stock Picks project), fixed before running."""
import json

import numpy as np
import pandas as pd
from hmmlearn.hmm import GaussianHMM
from scipy.stats import kurtosis, norm, skew

from backtest import ROOT
from metrics import stats as acct_stats

COST = 0.0002
PERIODS = {"2008-26": ("2008-01-02", "2026-12-31"), "2008-17": ("2008-01-02", "2017-12-31"), "2018-26": ("2018-01-01", "2026-12-31")}


def yahoo(sym, start="1993-01-01", adjust=False):
    import yfinance as yf
    h = yf.Ticker(sym).history(start=start, interval="1d", auto_adjust=adjust)
    h.index = pd.to_datetime(h.index).tz_localize(None).normalize()
    return h[~h.index.duplicated()]


def fit(x, seed_base):
    best, best_ll = None, -np.inf
    for s in range(5):
        m = GaussianHMM(n_components=2, covariance_type="diag", n_iter=200, random_state=seed_base + s, tol=1e-4)
        try:
            m.fit(x)
            ll = m.score(x)
        except Exception:
            continue
        if np.isfinite(ll) and ll > best_ll:
            best, best_ll = m, ll
    return best


def forward_filter(m, x):
    """Filtered state probabilities P(state_t | x_1..x_t), forward pass only."""
    var = m.covars_.reshape(2, -1)[:, 0]
    mu = m.means_[:, 0]
    dens = np.exp(-0.5 * (x[:, None] - mu) ** 2 / var) / np.sqrt(2 * np.pi * var)
    p = m.startprob_.copy()
    out = np.empty((len(x), 2))
    A = m.transmat_
    for t in range(len(x)):
        if t > 0:
            p = p @ A
        p = p * dens[t]
        s = p.sum()
        p = p / s if s > 0 else np.array([0.5, 0.5])
        out[t] = p
    return out


def calm_prob(ret):
    """For each day: P(calm) at that close, using the model fitted at the previous month end."""
    x = (ret.to_numpy() * 100).reshape(-1, 1)
    idx = ret.index
    month_ends = idx.to_series().groupby(idx.to_period("M")).max()
    out = pd.Series(np.nan, index=idx)
    prev_model = None
    fits = []
    for k, me in enumerate(month_ends):
        n_fit = idx.get_loc(me) + 1
        if n_fit < 750:                      # need ~3 years before the first fit
            continue
        # days of the NEXT month use this fit (fit at month end, after its close)
        nxt = month_ends.iloc[k + 1] if k + 1 < len(month_ends) else idx[-1]
        m = fit(x[:n_fit], 100 + k)
        if m is None:
            m = prev_model
        if m is None:
            continue
        prev_model = m
        calm = int(np.argmin(m.covars_.reshape(2, -1)[:, 0]))
        lo = n_fit                            # first day after this month end
        hi = idx.get_loc(nxt) + 1 if k + 1 < len(month_ends) else len(idx)
        if lo >= len(idx):
            break
        filt = forward_filter(m, x[:hi, 0])
        out.iloc[lo:hi] = filt[lo:hi, calm]
        fits.append({"month_end": str(me.date()), "calm_vol_pct_day": round(float(np.sqrt(m.covars_.reshape(2, -1)[calm, 0])), 3),
                     "stress_vol_pct_day": round(float(np.sqrt(m.covars_.reshape(2, -1)[1 - calm, 0])), 3),
                     "stay_calm": round(float(m.transmat_[calm, calm]), 4), "stay_stress": round(float(m.transmat_[1 - calm, 1 - calm]), 4)})
    # the month end itself (and earlier days of the first fitted month) are filled by the previous fit; the first
    # month after the start has no prior fit and stays NaN.
    return out, fits


def dsr(sr_day, srs_day, T, rets):
    N, g = len(srs_day), 0.5772156649
    sr0 = np.sqrt(np.var(srs_day, ddof=1)) * ((1 - g) * norm.ppf(1 - 1 / N) + g * norm.ppf(1 - 1 / (N * np.e)))
    den = np.sqrt(max(1e-12, 1 - skew(rets) * sr_day + (kurtosis(rets, fisher=False) - 1) / 4 * sr_day ** 2))
    return float(norm.cdf((sr_day - sr0) * np.sqrt(T - 1) / den))


def part_a(calm, vix):
    nq = yahoo("NQ=F", start="2007-06-01")["Close"]
    spy_tr = yahoo("SPY", start="2007-06-01", adjust=True)["Close"]
    rf_all = yahoo("^IRX", start="2007-06-01")["Close"] / 100 / 252
    idx = nq.loc["2008-01-02":].index.intersection(spy_tr.index)
    r_nq = nq.pct_change().reindex(idx).fillna(0)
    pc = calm.reindex(nq.index).ffill().shift(1).reindex(idx)          # P(calm) at the previous close
    vprev = vix.reindex(nq.index).ffill().shift(1).reindex(idx)
    w = {"Buy and hold NQ": pd.Series(1.0, index=idx),
         "HMM switch (main)": (pc > 0.5).astype(float),
         "HMM dial": pc.fillna(1.0).clip(0, 1),
         "VIX switch (VIX < 25)": (vprev < 25).astype(float)}
    rf = rf_all.reindex(idx).ffill().fillna(0)
    spy_ex = spy_tr.pct_change().reindex(idx).fillna(0) - rf
    rows, daily = {}, {}
    for name, wt in w.items():
        for with_cost in (True, False):
            r = wt * r_nq - (COST * wt.diff().abs().fillna(0) if with_cost else 0)
            for per, (a, b) in PERIODS.items():
                rr = r.loc[a:b]
                st = acct_stats(rr, spy_ex.loc[rr.index], rf.loc[rr.index])
                st["in_market_pct"] = round(float(wt.loc[a:b].mean() * 100), 1)
                st["changes_per_yr"] = round(float((wt.loc[a:b].diff().abs() > 0).sum() / (len(rr) / 252)), 1)
                rows[f"{per}|{name}|{'cost' if with_cost else 'no cost'}"] = st
            if with_cost:
                daily[name] = r.loc["2008-01-02":]
    agree = float(((pc > 0.5) == (vprev < 25)).loc[pc.notna()].mean() * 100)
    return rows, daily, agree, pc


def part_b(calm, vix):
    from exit_walls import trades
    from walls_pit_test import load, score
    _, pit = load()
    tr = trades(pit, "P", "first", pit.index[0])
    pc = calm.reindex(pit.index).ffill()
    vx = vix.reindex(pit.index).ffill()
    prev_calm = pc.shift(1)
    prev_vix = vx.shift(1)
    sets = {"All trades": tr,
            "HMM calm only": [s for s in tr if prev_calm.get(s["e"], np.nan) > 0.5],
            "VIX < 25 only": [s for s in tr if prev_vix.get(s["e"], np.nan) < 25]}
    first = pit.index[0].strftime("%Y-%m-%d")
    per = {"2016-18 (never seen)": (first, "2018-11-16"), "2018-23": ("2018-11-19", "2023-07-31"),
           "2023-26": ("2023-11-17", "2026-11-17"), "2016-26": (first, "2026-11-17")}
    rows = {}
    for name, t in sets.items():
        for pn, (a, b) in per.items():
            rows[f"{pn}|{name}"] = score(pit, t, 1, a, b)
    return rows, per


def main():
    spy = yahoo("SPY", adjust=True)["Close"]
    ret = np.log(spy).diff().dropna()
    calm, fits = calm_prob(ret)
    vix = yahoo("^VIX")["Close"]
    A, daily, agree, pc = part_a(calm, vix)
    B, bper = part_b(calm, vix)
    # deflated Sharpe, N = 3 (switch, dial, put-wall filter)
    keys = ["HMM switch (main)", "HMM dial"]
    srs = [daily[k].mean() / daily[k].std() for k in keys]
    pb = B["2016-26|HMM calm only"]
    srs.append(pb["sharpe"] / np.sqrt(252))
    T = len(daily[keys[0]])
    for k, sr in zip(keys, srs[:2]):
        A[f"2008-26|{k}|cost"]["dsr"] = round(dsr(sr, srs, T, daily[k].to_numpy()), 3)
    # verdicts
    def g(p, n): return A[f"{p}|{n}|cost"]
    pa = all(g(p, "HMM switch (main)")["sharpe"] > g(p, "Buy and hold NQ")["sharpe"] and
             g(p, "HMM switch (main)")["sharpe"] > g(p, "VIX switch (VIX < 25)")["sharpe"] and
             g(p, "HMM switch (main)")["max_dd_pct"] > g(p, "Buy and hold NQ")["max_dd_pct"] for p in ("2008-17", "2018-26"))
    pbok = all(B[f"{p}|HMM calm only"]["sharpe"] > B[f"{p}|All trades"]["sharpe"] and
               B[f"{p}|HMM calm only"]["sharpe"] > B[f"{p}|VIX < 25 only"]["sharpe"] for p in list(bper)[:3]) and B["2016-26|HMM calm only"]["alpha_t"] >= 2
    verdict = {"part_a": "PASS" if pa else "FAIL", "part_b": "PASS" if pbok else "FAIL"}
    (ROOT / "results_markov.json").write_text(json.dumps({"A": A, "B": B, "verdict": verdict, "agree_pct": agree, "fits": fits[-24:]}, indent=1, default=str))
    L = ["# Test 16 - 2-state hidden Markov model (calm / stressed) as a switch for NQ and a filter for the put wall long", "",
         "## Part A: NQ futures (switch acts the day after the signal)", "",
         "| Period | Version | Costs | Return/yr | Sharpe | Worst fall | Beta | Alpha/yr | Alpha t | In market | Switches/yr | Deflated SR |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for k, r in A.items():
        p, n, c = k.split("|")
        L.append(f"| {p} | {n} | {c} | {r['cagr_pct']}% | {r['sharpe']} | {r['max_dd_pct']}% | {r['beta']} | {r['alpha_pct_yr']}% | {r['alpha_t']} | {r['in_market_pct']}% | {r['changes_per_yr']} | {r.get('dsr', '')} |")
    L += ["", f"- HMM switch and VIX switch agree on {agree:.0f}% of days.",
          f"- Latest fit: {fits[-1] if fits else 'n/a'}", "",
          "## Part B: put wall long, point-in-time walls (SPY terms)", "",
          "| Period | Filter | Trades | EV/trade | Won | Worst | Sharpe | Alpha t | Worst fall |", "|---|---|---|---|---|---|---|---|---|"]
    for k, r in B.items():
        p, n = k.split("|")
        L.append(f"| {p} | {n} | {r['trades']} | {r['ev_pct']}% | {r['win_pct']}% | {r['worst_pct']}% | {r['sharpe']} | {r['alpha_t']} | {r['worst_fall_pct']}% |")
    L += ["", "## Verdicts (pre-registered)", "", f"- Part A (NQ switch): {verdict['part_a']}", f"- Part B (put wall filter): {verdict['part_b']}"]
    (ROOT / "results_markov.md").write_text("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()
