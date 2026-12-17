"""Test 26 - diversified trend following on Darwinex-tradeable CFDs (+ correlation with momentum + gotobi).
Rules: claude/trend-multimercados-teste-pre-registo.md (Hurst, Ooi & Pedersen style; fixed before the data).
  python trend_multi.py fetch    -> data/trend/yahoo_*.csv (GitHub Actions; Dukascopy files come from node/duka_daily.js)
  python trend_multi.py run      -> results_trend_multi.md/.json"""
import json
import sys
from math import sqrt, erf

import numpy as np
import pandas as pd

ROOT = __import__("pathlib").Path(__file__).resolve().parent
D = ROOT / "data" / "trend"
IDX = {"SP500": ("^GSPC", "usa500idxusd"), "NDX": ("^NDX", "usatechidxusd"), "WS30": ("^DJI", "usa30idxusd"),
       "GDAXI": ("^GDAXI", "deuidxeur"), "STOXX50E": ("^STOXX50E", "eusidxeur"), "UK100": ("^FTSE", "gbridxgbp"),
       "J225": ("^N225", "jpnidxjpy"), "SPA35": ("^IBEX", "espidxeur")}
FX = {"EURUSD": "eurusd", "GBPUSD": "gbpusd", "USDJPY": "usdjpy", "AUDUSD": "audusd", "USDCAD": "usdcad", "USDCHF": "usdchf", "NZDUSD": "nzdusd"}
COM = {"XAUUSD": "xauusd", "XAGUSD": "xagusd", "XTIUSD": "lightcmdusd", "XNGUSD": "gascmdusd"}
GROUP = {**{k: "indices" for k in IDX}, **{k: "fx" for k in FX}, "XAUUSD": "metals", "XAGUSD": "metals", "XTIUSD": "energy", "XNGUSD": "energy"}
TCOST = {"indices": 0.0002, "fx": 0.0001, "metals": 0.0003, "XTIUSD": 0.0005, "XNGUSD": 0.0010}
FIN = {"indices": 0.025, "fx": 0.01, "metals": 0.025, "energy": 0.025}
MAIN = dict(lookbacks=(21, 63, 252), vol_win=60, rebal="weekly", tmult=1.0, fmult=1.0)
TARGET, CAP, BUFFER = 0.10, 5.0, 0.10


# ------------------------------------------------------------------ data
def fetch():
    import yfinance as yf
    D.mkdir(parents=True, exist_ok=True)
    for name, tick in [(k, v[0]) for k, v in IDX.items()] + [("SPY", "SPY"), ("IRX", "^IRX")]:
        h = yf.Ticker(tick).history(start="1990-01-01", interval="1d", auto_adjust=(name == "SPY"))
        h.index = pd.to_datetime(h.index).tz_localize(None).normalize()
        h[["Open", "High", "Low", "Close"]].dropna().to_csv(D / f"yahoo_{name}.csv")
        print(name, len(h), h.index[0].date() if len(h) else None)


def read_duka(inst):
    f = D / "duka" / f"{inst}.csv"
    if not f.exists():
        return None
    d = pd.read_csv(f)
    if d.empty:
        return None
    d.index = pd.DatetimeIndex(pd.to_datetime(d.timestamp, unit="ms")).normalize()
    d = d[(d.index.dayofweek < 5) & (d.high > d.low)]
    return d.close[~d.index.duplicated()]


def closes(source="main"):
    out = {}
    for k, (y, dk) in IDX.items():
        if source == "duka":
            s = read_duka(dk)
        else:
            f = D / f"yahoo_{k}.csv"
            s = pd.read_csv(f, index_col=0, parse_dates=True).Close if f.exists() else None
        if s is not None and len(s) > 300:
            out[k] = s[s > 0]
    if source == "main":
        for k, dk in {**FX, **COM}.items():
            s = read_duka(dk)
            if s is not None and len(s) > 300:
                out[k] = s[s > 0]
    px = pd.DataFrame(out).sort_index()
    px = px[px.index.dayofweek < 5]
    return px.ffill(limit=5)


# ------------------------------------------------------------------ strategy
def run_book(px, markets, lookbacks=(21, 63, 252), vol_win=60, rebal="weekly", tmult=1.0, fmult=1.0):
    px = px[markets].dropna(how="all")
    ret = px.pct_change().fillna(0.0)
    ret[px.isna()] = 0.0
    avail = px.notna().cumsum() > 260
    sig = sum(np.sign(px / px.shift(L) - 1).fillna(0) for L in lookbacks) / len(lookbacks)
    vol = ret.rolling(vol_win).std() * sqrt(252)
    raw = (sig * TARGET / vol).where(avail & (vol > 0)).fillna(0.0)
    dates = px.index
    if rebal == "weekly":
        rd = pd.Series(dates, index=dates).groupby([dates.isocalendar().year.values, dates.isocalendar().week.values]).max().values
    elif rebal == "monthly":
        rd = pd.Series(dates, index=dates).groupby([dates.year, dates.month]).max().values
    else:
        rd = dates.values
    rd = set(pd.DatetimeIndex(rd))
    tc = np.array([TCOST.get(m, TCOST.get(GROUP[m], 0.0002)) for m in markets]) * tmult
    fin = np.array([FIN[GROUP[m]] for m in markets]) * fmult / 252
    R = ret.values
    w_cur = np.zeros(len(markets))
    pending = None
    rows = []
    for i, d in enumerate(dates):
        r_day = float(w_cur @ R[i])                             # held from the previous close
        cost = float(np.abs(w_cur) @ fin)
        if pending is not None:                               # decided at the previous close, traded at today's close
            new = pending
            chg = np.abs(new - w_cur)
            keep = chg < BUFFER * np.maximum(np.abs(new), 1e-12)
            new = np.where(keep, w_cur, new)
            cost += float(np.abs(new - w_cur) @ tc)
            w_cur, pending = new, None
        rows.append((d, r_day - cost, float(np.abs(w_cur).sum()), *w_cur))
        if d in rd and i >= 1:
            w = raw.values[i].copy()
            act = w != 0
            if act.sum():
                lo = max(0, i - 251)
                C = np.cov(R[lo:i + 1][:, act].T) * 252 if act.sum() > 1 else np.array([[R[lo:i + 1, act].var() * 252]])
                pv = sqrt(max(float(w[act] @ C @ w[act]), 1e-12))
                w = w * (TARGET / pv)
                g = np.abs(w).sum()
                if g > CAP:
                    w = w * CAP / g
            pending = w
    out = pd.DataFrame(rows, columns=["date", "ret", "gross", *markets]).set_index("date")
    first = avail.any(axis=1)
    return out.loc[first[first].index[0]:] if first.any() else out


def ncdf(x):
    return 0.5 * (1 + erf(x / sqrt(2)))


def stats(r, spy, a=None, b=None):
    r = r.loc[a:b]
    if len(r) < 60:
        return {}
    eq = (1 + r).cumprod()
    yrs = len(r) / 252
    s = spy.reindex(r.index).fillna(0.0)
    X = np.c_[np.ones(len(s)), s.values]
    coef, *_ = np.linalg.lstsq(X, r.values, rcond=None)
    res = r.values - X @ coef
    se = np.sqrt(res.var(ddof=2) * np.linalg.inv(X.T @ X)[0, 0])
    yr = r.groupby(r.index.year).apply(lambda x: (1 + x).prod() - 1)
    return {"from": str(r.index[0].date()), "to": str(r.index[-1].date()), "cagr_pct": round((eq.iloc[-1] ** (1 / yrs) - 1) * 100, 2),
            "vol_pct": round(r.std() * sqrt(252) * 100, 2), "sharpe": round(r.mean() / r.std() * sqrt(252), 3),
            "max_dd_pct": round(float((eq / eq.cummax() - 1).min() * 100), 1), "beta": round(float(coef[1]), 3),
            "alpha_pct_yr": round(float(coef[0] * 252 * 100), 2), "alpha_t": round(float(coef[0] / se), 2),
            "years_positive": f"{int((yr > 0).sum())}/{len(yr)}"}


def deflated(r, trial_srs):
    sr = r.mean() / r.std()
    n, T = len(trial_srs), len(r)
    from statistics import NormalDist
    Z = NormalDist().inv_cdf
    v = np.var(trial_srs, ddof=1)
    g = 0.5772156649
    sr0 = sqrt(v) * ((1 - g) * Z(1 - 1 / n) + g * Z(1 - 1 / (n * np.e)))
    z = (r - r.mean()) / r.std()
    sk, ku = float((z ** 3).mean()), float((z ** 4).mean())
    return round(ncdf((sr - sr0) * sqrt(T - 1) / sqrt(max(1e-12, 1 - sk * sr + (ku - 1) / 4 * sr ** 2))), 3)


def run():
    px = closes("main")
    spy = pd.read_csv(D / "yahoo_SPY.csv", index_col=0, parse_dates=True).Close.pct_change()
    UA = [m for m in IDX if m in px]
    UB = [m for m in list(IDX) + list(FX) + list(COM) if m in px]
    res = {"markets": {m: [str(px[m].first_valid_index().date()), str(px[m].last_valid_index().date())] for m in UB}, "main": MAIN}
    books = {}
    for name, U in (("B multi-asset", UB), ("A indices", UA)):
        bk = run_book(px, U, **MAIN)
        books[name] = bk
        r = bk.ret
        mid = "2009-12-31"
        out = {"all": stats(r, spy), "to 2009": stats(r, spy, None, mid), "2010-26": stats(r, spy, "2010-01-01"),
               "avg_gross": round(float(bk.gross.mean()), 2), "max_gross": round(float(bk.gross.max()), 2)}
        out["years"] = {int(y): round(float((1 + x).prod() - 1) * 100, 1) for y, x in r.groupby(r.index.year)}
        out["crises"] = {k: round(float((1 + r.loc[a:b]).prod() - 1) * 100, 1) for k, (a, b) in
                         {"2008": ("2008-01-01", "2008-12-31"), "Q1 2020": ("2020-02-19", "2020-03-31"), "2022": ("2022-01-01", "2022-12-31"),
                          "Apr 2025": ("2025-04-01", "2025-04-30")}.items()}
        out["spy_same_crises"] = {k: round(float((1 + spy.loc[a:b]).prod() - 1) * 100, 1) for k, (a, b) in
                                  {"2008": ("2008-01-01", "2008-12-31"), "Q1 2020": ("2020-02-19", "2020-03-31"), "2022": ("2022-01-01", "2022-12-31"),
                                   "Apr 2025": ("2025-04-01", "2025-04-30")}.items()}
        lag_w = bk[U].shift(1).fillna(0)
        ret = px[U].pct_change().reindex(bk.index).fillna(0)
        contrib = (lag_w * ret).sum() * 100
        out["contribution_pct_points"] = {m: round(float(contrib[m]), 1) for m in U}
        out["by_group"] = {g: round(float(contrib[[m for m in U if GROUP[m] == g]].sum()), 1) for g in sorted({GROUP[m] for m in U})}
        # variants
        var = {}
        for vn, kw in {"double costs": dict(tmult=2, fmult=2), "12m only": dict(lookbacks=(252,)), "3+12m": dict(lookbacks=(63, 252)),
                       "vol 30d": dict(vol_win=30), "vol 120d": dict(vol_win=120), "daily rebal": dict(rebal="daily"),
                       "monthly rebal": dict(rebal="monthly"), "no financing": dict(fmult=0)}.items():
            x = run_book(px, U, **{**MAIN, **kw}).ret
            var[vn] = {"all": stats(x, spy), "2010-26": stats(x, spy, "2010-01-01")}
            res.setdefault("_trials", []).append(float(x.mean() / x.std()))
        out["variants"] = var
        res[name] = out
    trials = res.pop("_trials") + [float(b.ret.mean() / b.ret.std()) for b in books.values()]
    res["versions_tried"] = len(trials)
    res["deflated_sharpe_B"] = deflated(books["B multi-asset"].ret, np.array(trials))
    # Dukascopy CFD cross-check for indices
    pdk = closes("duka")
    if not pdk.empty:
        UA2 = [m for m in IDX if m in pdk]
        a = run_book(pdk, UA2, **MAIN).ret
        y = books["A indices"].ret.loc[a.index[0]:]
        res["duka_indices_check"] = {"duka": stats(a, spy), "yahoo_same_period": stats(y, spy), "daily_corr": round(float(a.corr(y.reindex(a.index))), 3)}
    # correlation with momentum + gotobi
    cv = pd.read_csv(ROOT / "combo_v2_curves.csv", index_col=0, parse_dates=True)
    mg = cv["Both, one account"].pct_change().dropna()
    corr = {}
    for name, bk in books.items():
        t = bk.ret.reindex(mg.index).fillna(0.0)
        m1, t1 = (1 + mg).resample("ME").prod() - 1, (1 + t).resample("ME").prod() - 1
        worst = m1.nsmallest(5)
        comb = {}
        for k in (0, 0.25, 0.5, 1.0):
            sc = k * mg.std() / t.std()
            c = mg + sc * t
            eq = (1 + c).cumprod()
            comb[str(k)] = {"cagr_pct": round((eq.iloc[-1] ** (252 / len(c)) - 1) * 100, 2), "sharpe": round(c.mean() / c.std() * sqrt(252), 3),
                            "max_dd_pct": round(float((eq / eq.cummax() - 1).min() * 100), 1), "trend_leverage_vs_its_10pct_book": round(sc, 2)}
        corr[name] = {"daily_corr": round(float(mg.corr(t)), 3), "monthly_corr": round(float(m1.corr(t1)), 3),
                      "trend_in_mg_worst5_months": {str(d.date())[:7]: [round(float(worst[d]) * 100, 1), round(float(t1[d]) * 100, 1)] for d in worst.index},
                      "combined": comb, "trend_alone_same_period": stats(t, spy)}
    res["vs_momentum_gotobi"] = corr
    B = res["B multi-asset"]
    cB = corr["B multi-asset"]["combined"]
    res["verdict_B"] = {"1_sharpe_alpha": bool(B["all"]["sharpe"] >= 0.5 and B["all"]["alpha_t"] >= 2),
                        "2_both_halves": bool(B["to 2009"].get("cagr_pct", -1) > 0 and B["2010-26"]["cagr_pct"] > 0),
                        "3_low_corr": bool(corr["B multi-asset"]["monthly_corr"] < 0.3),
                        "4_improves_combo": bool(cB["0.25"]["sharpe"] > cB["0"]["sharpe"] or
                                                 (cB["0.25"]["max_dd_pct"] > cB["0"]["max_dd_pct"] and cB["0.25"]["sharpe"] >= cB["0"]["sharpe"] - 0.05))}
    A = res["A indices"]
    res["verdict_A_bars_1_3"] = {"1": bool(A["all"]["sharpe"] >= 0.5 and A["all"]["alpha_t"] >= 2),
                                 "2": bool(A["to 2009"].get("cagr_pct", -1) > 0 and A["2010-26"]["cagr_pct"] > 0),
                                 "3": bool(corr["A indices"]["monthly_corr"] < 0.3)}
    (ROOT / "results_trend_multi.json").write_text(json.dumps(res, indent=1, default=str))
    for name, bk in books.items():
        bk[["ret", "gross"]].to_csv(ROOT / f"results_trend_multi_daily_{name.split()[0]}.csv")
    print(json.dumps({k: v for k, v in res.items() if k not in ("markets",)}, indent=1, default=str)[:20000])


if __name__ == "__main__":
    fetch() if sys.argv[1] == "fetch" else run()
