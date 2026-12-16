"""Test 23 - RSI mean reversion + Donchian trend following on ES, NQ, CL, GC, 1 contract each (Unbiased Trading "holy grail").
Rules: claude/rsi-tendencia-combo-teste-pre-registo.md (fixed 16 Dec 2026 before the data).
  python rsi_trend_combo.py fetch     -> data/combo2/{ES,NQ,CL,GC,SPY}.csv from Yahoo (GitHub Actions)
  python rsi_trend_combo.py run       -> results_rsi_trend.json/.md (uses data/combo2/duka/*.csv too, if present)"""
import json
import sys
from math import erf, sqrt
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
D = ROOT / "data" / "combo2"
MKT = {"ES": dict(y="ES=F", pv=50, tick=0.25, duka="usa500idxusd"), "NQ": dict(y="NQ=F", pv=20, tick=0.25, duka="usatechidxusd"),
       "CL": dict(y="CL=F", pv=1000, tick=0.01, duka="lightcmdusd"), "GC": dict(y="GC=F", pv=100, tick=0.10, duka="xauusd")}
COMM = 2.50
START_CAP = 100_000.0
MAIN = dict(rsi_n=14, lo=30, hi=70, don_in=20, don_out=10)
PERIODS = {"2000-09 (unseen)": ("2000-01-01", "2009-12-31"), "2010-25 (video)": ("2010-01-01", "2025-12-31"), "2026 (unseen)": ("2026-01-01", "2026-12-31")}
VIDEO = "2010-25 (video)"


# ------------------------------------------------------------------ data
def fetch():
    import yfinance as yf
    D.mkdir(parents=True, exist_ok=True)
    for k, m in list(MKT.items()) + [("SPY", dict(y="SPY"))]:
        h = yf.Ticker(m["y"]).history(start="1999-01-01", interval="1d", auto_adjust=(k == "SPY"))
        h.index = pd.to_datetime(h.index).tz_localize(None).normalize()
        h = h[["Open", "High", "Low", "Close"]].dropna()
        h = h[(h.High >= h.Low) & (h.Close > 0) & (h.Open > 0)]
        h[~h.index.duplicated()].to_csv(D / f"{k}.csv")
        print(k, len(h), h.index[0].date(), h.index[-1].date())


def load(src="yahoo"):
    out = {}
    for k in MKT:
        f = D / f"{k}.csv" if src == "yahoo" else D / "duka" / f"{MKT[k]['duka']}.csv"
        if not f.exists():
            continue
        if src == "yahoo":
            d = pd.read_csv(f, index_col=0, parse_dates=True)
        else:
            d = pd.read_csv(f)
            d.index = pd.DatetimeIndex(pd.to_datetime(d.timestamp, unit="ms")).normalize()
            d = d.rename(columns=str.capitalize)[["Open", "High", "Low", "Close"]]
            d = d[d.index.dayofweek < 5]
            d = d[(d.High > d.Low)]                     # drop flat filler days
        out[k] = d[~d.index.duplicated()].sort_index()
    return out


# ------------------------------------------------------------------ signals
def rsi(c, n):
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn)


def pos_rsi(d, rsi_n, lo, hi, **_):
    r = rsi(d.Close, rsi_n)
    s = pd.Series(np.where(r < lo, 1.0, np.where(r > hi, -1.0, np.nan)), index=d.index)
    return s.ffill().fillna(0.0)                      # stop and reverse; hold until the opposite signal


def pos_trend(d, don_in, don_out, **_):
    hh = d.High.rolling(don_in).max().shift(1)
    ll = d.Low.rolling(don_out).min().shift(1)
    p, out = 0.0, []
    for c, h, l in zip(d.Close.values, hh.values, ll.values):
        if p == 0 and np.isfinite(h) and c > h:
            p = 1.0
        elif p == 1 and np.isfinite(l) and c < l:
            p = 0.0
        out.append(p)
    return pd.Series(out, index=d.index)


def pnl(d, pos, m, fill="next_open", ticks=1.0):
    """Daily $ P&L for 1 contract. pos = target position decided at each close."""
    pv, cost1 = m["pv"], COMM + ticks * m["tick"] * m["pv"]
    if fill == "next_open":
        held = pos.shift(1).fillna(0.0)               # position during day t, set at t's open
        prev = held.shift(1).fillna(0.0)
        gap = (d.Open - d.Close.shift(1)).fillna(0.0)
        intra = d.Close - d.Open
        p = pv * (prev * gap + held * intra)
        trade = (held - prev).abs()
    else:                                             # same close (as many chart backtests)
        held = pos.shift(1).fillna(0.0)
        p = pv * held * d.Close.diff().fillna(0.0)
        trade = (pos - held).abs()
    return p - trade * cost1, trade


def trades_list(pnl_s, held):
    """Split a daily P&L stream into trades (runs of the same non-zero position)."""
    key = (held != held.shift(1)).cumsum()
    g = pd.DataFrame({"p": pnl_s, "h": held, "k": key})
    g = g[g.h != 0]
    t = g.groupby("k").agg(end=("p", lambda x: x.index[-1]), p=("p", "sum"))
    return t


# ------------------------------------------------------------------ stats
def ncdf(x):
    return 0.5 * (1 + erf(x / sqrt(2)))


def stats(p, spy, a, b):
    """Fixed 1 contract, so everything is in dollars (account size does not change Sharpe, t-stats or $ drawdowns).
    Drawdown % is shown against a $1M account (about one contract of each market at 2026 prices)."""
    p = p.loc[a:b]
    if len(p) < 20:
        return {}
    cum = p.cumsum()
    dd = float((cum - np.maximum.accumulate(np.maximum(cum, 0))).min())
    yr = p.groupby(p.index.year).sum()
    out = {"pnl_usd": round(float(p.sum())), "per_year_usd": round(float(p.sum() / (len(p) / 252))),
           "sharpe": round(float(p.mean() / p.std() * sqrt(252)), 3) if p.std() > 0 else None,
           "max_dd_usd": round(dd), "max_dd_pct_1M": round(dd / 1e4, 1), "years_positive": f"{int((yr > 0).sum())}/{len(yr)}"}
    s = spy.reindex(p.index).fillna(0.0)
    if s.std() > 0:
        X = np.c_[np.ones(len(s)), s.values]
        coef, *_ = np.linalg.lstsq(X, p.values, rcond=None)
        res = p.values - X @ coef
        se = np.sqrt(res.var(ddof=2) * np.linalg.inv(X.T @ X)[0, 0])
        out.update(usd_per_1pct_spy=round(float(coef[1] / 100)), alpha_usd_yr=round(float(coef[0] * 252)), alpha_t=round(float(coef[0] / se), 2))
    return out


def deflated_sharpe(daily_r, trial_srs):
    """Bailey & Lopez de Prado. daily_r: chosen strategy's daily returns; trial_srs: daily Sharpe of every version tried."""
    sr = daily_r.mean() / daily_r.std()
    n, T = len(trial_srs), len(daily_r)
    v = np.var(trial_srs, ddof=1) if n > 1 else 0.0
    from statistics import NormalDist
    Z = NormalDist().inv_cdf
    g = 0.5772156649
    sr0 = sqrt(v) * ((1 - g) * Z(1 - 1 / n) + g * Z(1 - 1 / (n * np.e))) if n > 1 else 0.0
    sk = float(((daily_r - daily_r.mean()) ** 3).mean() / daily_r.std() ** 3)
    ku = float(((daily_r - daily_r.mean()) ** 4).mean() / daily_r.std() ** 4)
    z = (sr - sr0) * sqrt(T - 1) / sqrt(max(1e-12, 1 - sk * sr + (ku - 1) / 4 * sr ** 2))
    return round(ncdf(z), 3)


# ------------------------------------------------------------------ main
def build(data, params, fill="next_open", ticks=1.0):
    streams, held_all = {}, {}
    for k, d in data.items():
        m = MKT[k]
        for name, f in (("RSI", pos_rsi), ("Trend", pos_trend)):
            pos = f(d, **params)
            p, _ = pnl(d, pos, m, fill, ticks)
            streams[f"{name} {k}"] = p
            held_all[f"{name} {k}"] = pos.shift(1).fillna(0.0)
    df = pd.DataFrame(streams).fillna(0.0)
    df["RSI"] = df[[c for c in df if c.startswith("RSI ")]].sum(axis=1)
    df["Trend"] = df[[c for c in df if c.startswith("Trend ")]].sum(axis=1)
    df["Combined"] = df.RSI + df.Trend
    return df, held_all


def run():
    spy = pd.read_csv(D / "SPY.csv", index_col=0, parse_dates=True).Close.pct_change()
    data = load("yahoo")
    res = {"data": {k: [str(d.index[0].date()), str(d.index[-1].date()), len(d)] for k, d in data.items()}, "main": MAIN}
    df, held = build(data, MAIN)
    rows = {}
    for col in ["RSI", "Trend", "Combined"] + [c for c in df if " " in c]:
        rows[col] = {pn: stats(df[col], spy, a, b) for pn, (a, b) in PERIODS.items()}
    res["main_rows"] = rows
    a, b = PERIODS[VIDEO]
    v = df.loc[a:b]
    res["corr_rsi_trend_daily"] = round(float(v.RSI.corr(v.Trend)), 3)
    res["corr_rsi_trend_monthly"] = round(float(v.RSI.resample("ME").sum().corr(v.Trend.resample("ME").sum())), 3)
    res["corr_by_market"] = {k: round(float(v[f"RSI {k}"].corr(v[f"Trend {k}"])), 3) for k in data}
    res["by_year"] = {c: {int(y): int(x) for y, x in df[c].groupby(df.index.year).sum().items()} for c in ["RSI", "Trend", "Combined"]}
    # variants
    var = {}
    var["same-close fills"] = build(data, MAIN, fill="close")[0]
    var["2 ticks slippage"] = build(data, MAIN, ticks=2.0)[0]
    res["variants"] = {n: {c: stats(x[c], spy, a, b) for c in ["RSI", "Trend", "Combined"]} for n, x in var.items()}
    # nearby settings (one at a time)
    grid = {"rsi_n": [10, 14, 20], "levels": [(25, 75), (30, 70), (35, 65)], "don_in": [15, 20, 30, 55], "don_out": [5, 10, 20]}
    sens, trial_srs = [], []
    for k, vals in grid.items():
        for val in vals:
            p = dict(MAIN)
            if k == "levels":
                p["lo"], p["hi"] = val
            else:
                p[k] = val
            x, _ = build(data, p)
            row = {"setting": k, "value": str(val)}
            for c in ["RSI", "Trend", "Combined"]:
                row[c] = stats(x[c], spy, a, b)
                xr = x[c].loc[a:b]
                trial_srs.append(float(xr.mean() / xr.std()))
            sens.append(row)
    res["nearby_settings"] = sens
    main_r = df.Combined.loc[a:b]
    res["versions_tried"] = len(trial_srs)
    res["deflated_sharpe_combined"] = deflated_sharpe(main_r, np.array(trial_srs))
    # shuffled trade order (extra line only)
    T = pd.concat([trades_list(df[c].loc[a:b], held[c].reindex(df.loc[a:b].index).fillna(0)) for c in held]).sort_values("end")
    tr = T.p.to_numpy()
    rng = np.random.default_rng(23)

    def worst(x):
        c = np.cumsum(x)
        return float((c - np.maximum.accumulate(np.maximum(c, 0))).min())
    real_order = worst(tr)
    sims = np.array([worst(rng.permutation(tr)) for _ in range(2000)])
    res["shuffle"] = {"trades": int(len(tr)), "real_worst_usd": round(real_order), "median_worst_usd": round(float(np.median(sims))),
                      "share_smoother_than_real_pct": round(float((sims > real_order).mean() * 100), 1)}
    # Dukascopy cross-check (roll-free)
    dk = load("duka")
    if dk:
        x, _ = build(dk, MAIN)
        res["dukascopy_check"] = {"markets": {k: [str(d.index[0].date()), str(d.index[-1].date())] for k, d in dk.items()},
                                  "rows": {c: stats(x[c], spy, max(a, "2012-01-01"), b) for c in ["RSI", "Trend", "Combined"] + [c for c in x if " " in c]},
                                  "yahoo_same_years": {c: stats(df[c], spy, max(a, "2012-01-01"), b) for c in ["RSI", "Trend", "Combined"] + [c for c in df if " " in c and c.split()[1] in dk]}}
    # verdicts
    R, T_, C = rows["RSI"][VIDEO], rows["Trend"][VIDEO], rows["Combined"][VIDEO]
    u = rows["Combined"]["2000-09 (unseen)"]
    res["verdict"] = {
        "1_combining_helps": bool(C["sharpe"] > max(R["sharpe"], T_["sharpe"]) and C["max_dd_usd"] > R["max_dd_usd"]),
        "2_uncorrelated": bool(res["corr_rsi_trend_daily"] < 0.3),
        "3_worth_trading": bool(C.get("alpha_t", 0) >= 2 and u.get("pnl_usd", 0) > 0)}
    (ROOT / "results_rsi_trend.json").write_text(json.dumps(res, indent=1, default=str))
    report(res)


def report(res):
    L = ["# Test 23 - RSI + trend on ES, NQ, CL, GC (1 contract each, in dollars, next-open fills, $2.50 + 1 tick per side)", "",
         f"Data: {res['data']}", "", "| Stream | Period | P&L $ | $ per year | Sharpe | Max DD $ | DD % of $1M | Years + | $ per 1% SPY | Alpha $/yr | Alpha t |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for c, per in res["main_rows"].items():
        for pn, s in per.items():
            if s:
                L.append(f"| {c} | {pn} | {s['pnl_usd']:,} | {s['per_year_usd']:,} | {s['sharpe']} | {s['max_dd_usd']:,} | {s['max_dd_pct_1M']} | {s['years_positive']} | {s.get('usd_per_1pct_spy')} | {s.get('alpha_usd_yr')} | {s.get('alpha_t')} |")
    L += ["", f"Correlation RSI vs trend, 2010-25: daily {res['corr_rsi_trend_daily']}, monthly {res['corr_rsi_trend_monthly']}, by market {res['corr_by_market']}", ""]
    L += ["## Variants (2010-25)", "", "| Variant | Stream | P&L $ | Sharpe | Max DD $ |", "|---|---|---|---|---|"]
    for n, x in res["variants"].items():
        for c, s in x.items():
            L.append(f"| {n} | {c} | {s['pnl_usd']:,} | {s['sharpe']} | {s['max_dd_usd']:,} |")
    L += ["", "## Nearby settings (2010-25)", "", "| Setting | Value | RSI Sharpe | Trend Sharpe | Combined Sharpe | Combined max DD $ |", "|---|---|---|---|---|---|"]
    for r in res["nearby_settings"]:
        L.append(f"| {r['setting']} | {r['value']} | {r['RSI']['sharpe']} | {r['Trend']['sharpe']} | {r['Combined']['sharpe']} | {r['Combined']['max_dd_usd']:,} |")
    L += ["", f"Versions tried: {res['versions_tried']}; deflated Sharpe (combined): {res['deflated_sharpe_combined']}", f"Shuffle: {res['shuffle']}", ""]
    if "dukascopy_check" in res:
        L += ["## Dukascopy roll-free cross-check (2012-25)", "", f"Markets: {res['dukascopy_check']['markets']}", "", "| Stream | Dukascopy P&L $ / Sharpe | Yahoo same years P&L $ / Sharpe |", "|---|---|---|"]
        for c, s in res["dukascopy_check"]["rows"].items():
            y = res["dukascopy_check"]["yahoo_same_years"].get(c, {})
            if s:
                L.append(f"| {c} | {s['pnl_usd']:,} / {s['sharpe']} | {y.get('pnl_usd', '')} / {y.get('sharpe', '')} |")
    L += ["", f"**Verdicts: {res['verdict']}**", "", "## P&L by year ($)", "", "| Year | RSI | Trend | Combined |", "|---|---|---|---|"]
    for y in res["by_year"]["Combined"]:
        L.append(f"| {y} | {res['by_year']['RSI'][y]:,} | {res['by_year']['Trend'][y]:,} | {res['by_year']['Combined'][y]:,} |")
    (ROOT / "results_rsi_trend.md").write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    fetch() if sys.argv[1] == "fetch" else run()
