"""Test 18 - Does the "Beat the Market" SPY intraday momentum strategy work better when dealers are short gamma?

Paper: Zarattini, Aziz & Barbon (2024), "Beat the Market: An Effective Intraday Momentum Strategy for SPY".
Their explanation is partly dealer hedging: short gamma -> dealers chase the move -> moves keep going.
If that's right, the strategy should earn clearly more on short-gamma days.

RULES (fix before running; do not change after seeing results)
Strategy, as in the paper, checked only on the half hour (10:00 ... 15:30), everything flat at 16:00:
  sigma(t)   = average of |price(t) / open - 1| at the same time of day over the previous 14 full days
  upper(t)   = max(open, yesterday's close) x (1 + sigma(t));  lower(t) = min(open, yesterday's close) x (1 - sigma(t))
  long       while price > max(upper, VWAP);  short while price < min(lower, VWAP);  otherwise flat
  half days (Jul 3, Dec 24, day after Thanksgiving) are not traded
  (= the paper's entry at the band with its VWAP trailing stop, except that a long is never opened below VWAP)
  fills at the half-hour price; costs 0.0035 $/share commission + 0.001 $/share slippage, each way
  "1x"   : 100% of capital, no leverage  -> the main test
  "paper": paper's sizing, capital x min(4, 2% / SPY daily volatility over the last 14 days) -> shown for reference
Gamma reading: YESTERDAY's gex_close from research/data/daily.csv (known before the open: no look-ahead).

H1 (main): average daily 1x return on short-gamma days (yesterday's gex < 0) minus long-gamma days > 0.
           One-sided p-value from a block bootstrap (10-day blocks, 5,000 draws). Pass: p < 0.05.
H2: H1's gap survives a volatility control: regression of daily return on [short-gamma, 14-day SPY volatility,
    size of the opening gap], Newey-West t (5 lags). Pass: short-gamma t > 2.
    (Short gamma comes with high volatility, and the strategy likes volatility anyway. H2 separates the two.)
H3: H1's gap is positive in each period 2018-21, 2022-23, 2024-26.
Gamma passes as a real filter only if H1, H2 and H3 all pass.
Also shown (no pass/fail): results by gamma quintile (rank vs the past year), and "always" vs "only when short gamma".
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
CHECKS = [f"{h:02d}{m:02d}" for h in range(10, 17) for m in (0, 30)][:-1]
COST_PER_SHARE = 0.0035 + 0.001
PERIODS = [("2018-21", "2018-01-01", "2021-12-31"), ("2022-23", "2022-01-01", "2023-12-31"), ("2024-26", "2024-01-01", "2026-12-31")]
rng = np.random.default_rng(18)


# ------------------------------------------------------------------ data
def load():
    h = pd.read_csv(ROOT / "data" / "spy_halfhour.csv", parse_dates=["date"]).drop_duplicates("date").set_index("date").sort_index()
    h = h[h["n_bars"] > 0]
    P = h[[f"p{t}" for t in CHECKS]].to_numpy(float)
    V = h[[f"v{t}" for t in CHECKS]].to_numpy(float)
    last = pd.DataFrame(P, index=h.index).ffill(axis=1).iloc[:, -1]            # the day's close (works on half days)
    h["close"] = last
    h["prev_close"] = last.shift(1)
    dt = h.index
    half = ((dt.month == 7) & (dt.day == 3)) | ((dt.month == 12) & (dt.day == 24)) | \
           ((dt.month == 11) & (dt.weekday == 4) & (dt.day >= 23) & (dt.day <= 29))    # 13:00 closes
    h["full"] = ~half                                       # by calendar: halt days (Mar 2020) are kept

    # sigma: average |move from open| at each check over the previous 14 FULL days
    move = pd.DataFrame(np.abs(P / h["open"].to_numpy()[:, None] - 1), index=h.index, columns=CHECKS)
    full = move[h["full"]]
    sig = full.rolling(14, min_periods=14).mean().shift(1).reindex(h.index)     # half days: NaN, not traded
    ret = h["close"] / h["prev_close"] - 1
    h["vol14"] = ret.rolling(14).std().shift(1)
    h["gap"] = (h["open"] / h["prev_close"] - 1).abs()

    g = pd.read_csv(ROOT / "data" / "daily.csv", parse_dates=["date"]).drop_duplicates("date").set_index("date").sort_index()
    gex = g["gex_close"]
    rank = gex.rolling(252, min_periods=200).apply(lambda x: (x[:-1] < x[-1]).mean(), raw=True)   # vs the past year
    h["gex_prev"] = gex.shift(1).reindex(h.index)
    h["gex_rank_prev"] = rank.shift(1).reindex(h.index)
    return h, P, V, sig.to_numpy(float)


# ------------------------------------------------------------------ strategy
def simulate(h, P, V, S):
    """Daily return at 1x, number of position changes, whether it traded at all."""
    o, pc = h["open"].to_numpy(float), h["prev_close"].to_numpy(float)
    n = len(h)
    r1, n_trades = np.full(n, np.nan), np.zeros(n)
    for i in range(n):
        if not h["full"].iat[i] or np.isnan(S[i]).any() or np.isnan(pc[i]) or np.isnan(P[i]).any():
            continue
        up, lo = max(o[i], pc[i]) * (1 + S[i]), min(o[i], pc[i]) * (1 - S[i])
        pos, r, changes = 0, 0.0, 0
        for k in range(len(CHECKS) - 1):                           # decide at 10:00 ... 15:30
            p, v = P[i, k], V[i, k]
            new = 1 if p > max(up[k], v) else (-1 if p < min(lo[k], v) else 0)
            if new != pos:
                r -= abs(new - pos) * COST_PER_SHARE / p
                changes += abs(new - pos) > 0
                pos = new
            r += pos * (P[i, k + 1] / p - 1)
        if pos:                                                     # flat at 16:00
            r -= COST_PER_SHARE / P[i, -1]
            changes += 1
        r1[i], n_trades[i] = r, changes
    out = pd.DataFrame({"r1": r1, "changes": n_trades}, index=h.index)
    out["traded"] = out["changes"] > 0
    out["lev"] = np.minimum(4.0, 0.02 / h["vol14"])
    out["rp"] = out["r1"] * out["lev"]
    return out


# ------------------------------------------------------------------ stats
def acct(r):
    r = r.dropna()
    if len(r) < 20:
        return {}
    curve = (1 + r).cumprod()
    yrs = len(r) / 252
    return {"days": int(len(r)), "return_yr_pct": round((curve.iloc[-1] ** (1 / yrs) - 1) * 100, 2),
            "sharpe": round(r.mean() / r.std() * np.sqrt(252), 2) if r.std() > 0 else None,
            "worst_fall_pct": round((curve / curve.cummax() - 1).min() * 100, 2)}


def gap_and_p(r, neg, n_boot=5000, block=10):
    """Mean(r | neg) - mean(r | not neg), and one-sided block-bootstrap p-value for 'gap <= 0'."""
    r, neg = r.to_numpy(float), neg.to_numpy(bool)
    gap = r[neg].mean() - r[~neg].mean()
    n = len(r)
    starts = rng.integers(0, n - block, size=(n_boot, n // block + 1))
    idx = (starts[:, :, None] + np.arange(block)).reshape(n_boot, -1)[:, :n]
    rb, nb = r[idx], neg[idx]
    with np.errstate(invalid="ignore"):
        gaps = np.nanmean(np.where(nb, rb, np.nan), 1) - np.nanmean(np.where(~nb, rb, np.nan), 1)
    centred = gaps - gaps.mean()                                   # distribution under "no gap"
    return float(gap), float((centred >= gap).mean())


def newey_west(y, X, lags=5):
    X = np.column_stack([np.ones(len(y)), X])
    b = np.linalg.lstsq(X, y, rcond=None)[0]
    e = y - X @ b
    XtXi = np.linalg.inv(X.T @ X)
    S = (X * e[:, None]).T @ (X * e[:, None])
    for L in range(1, lags + 1):
        w = 1 - L / (lags + 1)
        G = (X[L:] * e[L:, None]).T @ (X[:-L] * e[:-L, None])
        S += w * (G + G.T)
    se = np.sqrt(np.diag(XtXi @ S @ XtXi))
    return b, b / se


def main():
    h, P, V, S = load()
    s = simulate(h, P, V, S)
    d = h.join(s).dropna(subset=["r1", "gex_prev", "vol14"])
    d["neg"] = d["gex_prev"] < 0
    res = {"first_day": str(d.index.min().date()), "last_day": str(d.index.max().date()), "days": int(len(d)),
           "short_gamma_share_pct": round(d["neg"].mean() * 100, 1)}

    # H1
    gap, p = gap_and_p(d["r1"], d["neg"])
    res["H1"] = {"gap_bp_per_day": round(gap * 1e4, 2), "p_one_sided": round(p, 4), "pass": bool(gap > 0 and p < 0.05)}
    # H2
    X = np.column_stack([d["neg"].astype(float), d["vol14"], d["gap"]])
    b, t = newey_west(d["r1"].to_numpy(float), X)
    res["H2"] = {"short_gamma_bp": round(b[1] * 1e4, 2), "t": round(t[1], 2), "vol14_t": round(t[2], 2),
                 "gap_t": round(t[3], 2), "pass": bool(t[1] > 2)}
    # H3
    per = {}
    for name, a, z in PERIODS:
        x = d.loc[a:z]
        if len(x) > 50 and x["neg"].any() and (~x["neg"]).any():
            per[name] = float(round((x.loc[x["neg"], "r1"].mean() - x.loc[~x["neg"], "r1"].mean()) * 1e4, 2))
    res["H3"] = {"gap_bp_by_period": per, "pass": bool(per) and all(v > 0 for v in per.values())}
    res["gamma_is_a_real_filter"] = res["H1"]["pass"] and res["H2"]["pass"] and res["H3"]["pass"]

    # descriptive: quintiles of gamma rank
    q = d.dropna(subset=["gex_rank_prev"]).copy()
    q["quintile"] = np.minimum((q["gex_rank_prev"] * 5).astype(int), 4) + 1         # 1 = most negative gamma
    quint = []
    for k, x in q.groupby("quintile"):
        tr = x[x["traded"]]
        quint.append({"quintile": int(k), "days": int(len(x)), "traded_pct": round(x["traded"].mean() * 100, 1),
                      "avg_bp_per_day": round(x["r1"].mean() * 1e4, 2),
                      "win_pct_traded_days": round((tr["r1"] > 0).mean() * 100, 1) if len(tr) else None,
                      "sharpe": round(x["r1"].mean() / x["r1"].std() * np.sqrt(252), 2)})
    res["quintiles"] = quint

    # descriptive: always vs only short gamma, 1x and paper sizing
    res["accounts"] = {
        "always_1x": acct(d["r1"]), "short_gamma_only_1x": acct(d["r1"].where(d["neg"], 0.0)),
        "always_paper_sizing": acct(d["rp"]), "short_gamma_only_paper_sizing": acct(d["rp"].where(d["neg"], 0.0)),
        "spy_buy_and_hold": acct(d["close"] / d["prev_close"] - 1)}

    (ROOT / "results_intraday_gamma.json").write_text(json.dumps(res, indent=1))
    write_md(res)
    print(json.dumps(res, indent=1))


def write_md(res):
    yes = lambda b: "PASS" if b else "fail"
    L = [f"# Test 18 - SPY intraday momentum (Zarattini/Aziz/Barbon) split by dealer gamma "
         f"({res['first_day']} -> {res['last_day']}, {res['days']} days, after costs)", "",
         f"Short-gamma days: {res['short_gamma_share_pct']}% of the sample.", "",
         "| Test | Result | Verdict |", "|---|---|---|",
         f"| H1 short minus long gamma, 1x | {res['H1']['gap_bp_per_day']} bp/day, p = {res['H1']['p_one_sided']} | {yes(res['H1']['pass'])} |",
         f"| H2 same, controlling for volatility and gap | {res['H2']['short_gamma_bp']} bp/day, t = {res['H2']['t']} | {yes(res['H2']['pass'])} |",
         f"| H3 gap in every period | {res['H3']['gap_bp_by_period']} | {yes(res['H3']['pass'])} |",
         "", f"**Gamma as a filter: {'supported' if res['gamma_is_a_real_filter'] else 'not supported'}.**", "",
         "## By gamma quintile (1 = most negative vs the past year)", "",
         "| Quintile | Days | Traded | Avg/day | Win (traded days) | Sharpe |", "|---|---|---|---|---|---|"]
    for x in res["quintiles"]:
        L.append(f"| {x['quintile']} | {x['days']} | {x['traded_pct']}% | {x['avg_bp_per_day']} bp | {x['win_pct_traded_days']}% | {x['sharpe']} |")
    L += ["", "## Accounts", "", "| Version | Return/yr | Sharpe | Worst fall |", "|---|---|---|---|"]
    for k, a in res["accounts"].items():
        if a:
            L.append(f"| {k.replace('_', ' ')} | {a['return_yr_pct']}% | {a['sharpe']} | {a['worst_fall_pct']}% |")
    (ROOT / "results_intraday_gamma.md").write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
