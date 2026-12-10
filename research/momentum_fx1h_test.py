"""Test 21 - Test 17 momentum rules on EURUSD 1-hour candles, held overnight (claude/momentum-eurusd-1h-teste-pre-registo.md).
usage: python momentum_fx1h_test.py <A|B> <cost per fill, pips> <fin|nofin>
Input: research/data/dukav/eurusd/{bid,ask}_YYYY.csv (5-min) and research/data/bench_daily.csv (13-week T-bill)."""
import glob
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
VER = sys.argv[1] if len(sys.argv) > 1 else "A"
COST_PIPS = float(sys.argv[2]) if len(sys.argv) > 2 else 0.45
FIN = (sys.argv[3] if len(sys.argv) > 3 else "fin") == "fin"
PIP, COST = 0.0001, COST_PIPS * 0.0001
SMA_N, HH_N, ER_N, ER_MIN, ATR_N, NOISE_N, STOP_ATR, TRAIL_ATR = 16, 8, 20, 0.40, 14, 14, 2.0, 3.5
MARKUP, NRAND = 0.005, 200
rng = np.random.default_rng(21)
# ECB deposit facility rate (effective date, % a year). Values after mid-2025 assumed unchanged at 2.00.
ECB = [("2011-12-14", 0.25), ("2012-07-11", 0.00), ("2014-06-11", -0.10), ("2014-09-10", -0.20), ("2015-12-09", -0.30),
       ("2016-03-16", -0.40), ("2019-09-18", -0.50), ("2022-07-27", 0.00), ("2022-09-14", 0.75), ("2022-11-02", 1.50),
       ("2022-12-21", 2.00), ("2023-02-08", 2.50), ("2023-03-22", 3.00), ("2023-05-10", 3.25), ("2023-06-21", 3.50),
       ("2023-08-02", 3.75), ("2023-09-20", 4.00), ("2024-06-12", 3.75), ("2024-09-18", 3.50), ("2024-10-23", 3.25),
       ("2024-12-18", 3.00), ("2025-02-05", 2.75), ("2025-03-12", 2.50), ("2025-04-23", 2.25), ("2025-06-11", 2.00)]


def load_hourly():
    def read(side):
        fs = sorted(glob.glob(str(ROOT / "data" / "dukav" / "eurusd" / f"{side}_*.csv")))
        return pd.concat([pd.read_csv(f) for f in fs]).drop_duplicates("timestamp").set_index("timestamp").sort_index()
    b, a = read("bid"), read("ask")
    j = b.join(a, lsuffix="_b", rsuffix="_a", how="inner")
    m = pd.DataFrame({k: (j[k + "_b"] + j[k + "_a"]) / 2 for k in ("open", "high", "low", "close")})
    m.index = pd.to_datetime(m.index, unit="ms", utc=True).tz_convert("America/New_York").tz_localize(None)
    m = m[(m.high >= m.low) & (m.close > 0)]
    # drop flat filler candles (weekends / closed days)
    m = m[~((m.high == m.low) & (m.open == m.close))]
    h = m.resample("1h").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    fx = h.index + pd.Timedelta(hours=7)                     # 17:00 New York -> 00:00 of the next FX day
    h["fxday"] = fx.normalize()
    h["fxhour"] = fx.hour
    h = h[h.fxday.dt.dayofweek < 5]
    return h


def indicators(h):
    c, hi, lo = h.close, h.high, h.low
    h["sma"] = c.rolling(SMA_N).mean()
    h["hh"] = hi.shift(1).rolling(HH_N).max()
    h["ll"] = lo.shift(1).rolling(HH_N).min()
    h["er"] = (c - c.shift(ER_N)).abs() / c.diff().abs().rolling(ER_N).sum()
    tr = pd.concat([hi - lo, (hi - c.shift(1)).abs(), (lo - c.shift(1)).abs()], axis=1).max(axis=1)
    h["atr"] = tr.ewm(alpha=1 / ATR_N, adjust=False).mean()
    op = h.groupby("fxday")["open"].first()
    cl = h.groupby("fxday")["close"].last()
    h["day_open"] = h.fxday.map(op)
    h["prev_close"] = h.fxday.map(cl.shift(1))
    mv = (h.close / h.day_open - 1).abs()
    piv = pd.DataFrame({"d": h.fxday, "k": h.fxhour, "mv": mv}).pivot_table(index="d", columns="k", values="mv")
    sig = piv.rolling(NOISE_N, min_periods=NOISE_N).mean().shift(1).stack().rename("sigma").reset_index()
    h.index.name = "ts"
    h = h.reset_index().merge(sig, left_on=["fxday", "fxhour"], right_on=["d", "k"], how="left").drop(columns=["d", "k"]).set_index("ts")
    h["ub"] = np.maximum(h.day_open, h.prev_close) * (1 + h.sigma)
    h["lb"] = np.minimum(h.day_open, h.prev_close) * (1 - h.sigma)
    return h


def signals(h):
    ok = h.atr.notna() & h.sma.notna() & h.er.notna()
    up, dn = h.sma > h.sma.shift(1), h.sma < h.sma.shift(1)
    lo = ok & (h.close > h.sma) & up & (h.close > h.hh) & (h.er > ER_MIN)
    sh = ok & (h.close < h.sma) & dn & (h.close < h.ll) & (h.er > ER_MIN)
    if VER == "A":
        lo &= h.sigma.notna() & (h.close > h.ub)
        sh &= h.sigma.notna() & (h.close < h.lb)
    return np.where(lo, 1, np.where(sh, -1, 0))


def rates(days):
    usd = pd.read_csv(ROOT / "data" / "bench_daily.csv", parse_dates=["date"]).set_index("date")["cash"] * 252
    eur = pd.Series([v / 100 for _, v in ECB], index=pd.to_datetime([d for d, _ in ECB]))
    idx = pd.DatetimeIndex(sorted(set(days)))
    u = usd.reindex(usd.index.union(idx)).ffill().bfill().reindex(idx)
    e = eur.reindex(eur.index.union(idx)).ffill().bfill().reindex(idx)
    return (e - u)                     # euro minus dollar rate, per year


def run(A, sig, dirs=None):
    o, hi, lo, c, atr, fxd = A["open"], A["high"], A["low"], A["close"], A["atr"], A["fxday"]
    n, trades, i = len(o), [], 0
    idx = np.flatnonzero(sig != 0)
    busy = -1
    for i in idx:
        if i <= busy or i + 1 >= n:
            continue
        d = int(sig[i] if dirs is None else dirs[i])
        j = i + 1
        entry, risk = o[j], STOP_ATR * atr[i]
        if not risk > 0:
            continue
        stop, ext, k = entry - d * risk, entry, j
        exit_px = None
        while k < n:
            if (d == 1 and lo[k] <= stop) or (d == -1 and hi[k] >= stop):
                exit_px = min(stop, o[k]) if d == 1 else max(stop, o[k]); break
            ext = max(ext, hi[k]) if d == 1 else min(ext, lo[k])
            t = ext - d * TRAIL_ATR * atr[k]
            stop = max(stop, t) if d == 1 else min(stop, t)
            k += 1
        if exit_px is None:
            k, exit_px = n - 1, c[n - 1]
        nights = int((fxd[k] - fxd[j]) / np.timedelta64(1, "D"))
        fin = 0.0
        if FIN and nights > 0:
            diff = A["rate_gap"][j]                              # euro minus dollar rate at entry
            fin = (d * diff - MARKUP) / 360 * entry * nights       # long earns the gap, short pays it; markup always paid
        gross = d * (exit_px - entry)
        R = (gross - 2 * COST + fin) / risk
        trades.append((i, k, d, R, fin / risk, nights, risk / PIP))
        busy = k
    return trades


def summary(tr, dates):
    if not tr: return {"trades": 0}
    R = np.array([t[3] for t in tr]); F = np.array([t[4] for t in tr]); N = np.array([t[5] for t in tr])
    yrs = pd.Series(R, index=[dates[t[0]].year for t in tr]).groupby(level=0).sum()
    eq = np.cumsum(R); dd = (eq - np.maximum.accumulate(np.maximum(eq, 0))).min()
    longs = np.array([t[2] for t in tr]) == 1
    pos, neg = R[R > 0].sum(), -R[R <= 0].sum()
    srt = np.sort(R)[::-1]; top5 = int(np.ceil(len(R) * 0.05))
    return {"trades": len(R), "per_year": round(len(R) / max(1, len(yrs)), 0), "total_R": round(float(R.sum()), 1),
            "avg_R": round(float(R.mean()), 3), "win_pct": round(float((R > 0).mean() * 100), 1),
            "profit_factor": round(float(pos / neg), 2) if neg > 0 else None, "max_dd_R": round(float(dd), 1),
            "years_positive": f"{int((yrs > 0).sum())}/{len(yrs)}", "by_year_R": {int(k): round(float(v), 1) for k, v in yrs.items()},
            "long_R": round(float(R[longs].sum()), 1), "short_R": round(float(R[~longs].sum()), 1),
            "financing_R": round(float(F.sum()), 1), "avg_nights": round(float(N.mean()), 2),
            "median_stop_pips": round(float(np.median([t[6] for t in tr])), 1),
            "without_best_5pct_R": round(float(srt[top5:].sum()), 1), "pct_at_0.5pct_risk": round(float(R.sum() * 0.5), 1)}


def main():
    h = indicators(load_hourly())
    gap = rates(h.fxday)
    A = {k: h[k].to_numpy() for k in ("open", "high", "low", "close", "atr")}
    A["fxday"] = h.fxday.to_numpy()
    A["rate_gap"] = h.fxday.map(gap).to_numpy()
    dates = h.index
    sig = signals(h)
    periods = {"2012-19": dates < pd.Timestamp("2020-01-01"), "2020-26": dates >= pd.Timestamp("2020-01-01"), "all": np.ones(len(dates), bool)}
    out = {"version": VER, "cost_pips_per_fill": COST_PIPS, "financing": FIN, "first": str(dates[0]), "last": str(dates[-1]), "rows": {}}
    all_tr = None
    for pn, mask in periods.items():
        tr = run(A, np.where(mask, sig, 0))
        res = summary(tr, dates)
        if tr:
            if pn == "all": all_tr = tr
            ent = np.zeros(len(sig), int); ent[[t[0] for t in tr]] = 1
            rnd = np.array([sum(t[3] for t in run(A, ent, np.where(rng.random(len(sig)) < 0.5, 1, -1))) for _ in range(NRAND)])
            res["random_direction"] = {"median_R": round(float(np.median(rnd)), 1), "best_R": round(float(rnd.max()), 1),
                                       "p": round(float((rnd >= res["total_R"]).mean()), 3)}
        out["rows"][pn] = res
    a = out["rows"]["all"]; yp = a.get("years_positive", "0/1").split("/")
    out["verdict"] = "PASS" if (a.get("trades") and a["total_R"] > 0 and (a["profit_factor"] or 0) >= 1.15
                                and a["random_direction"]["p"] < 0.05 and int(yp[0]) >= 2 / 3 * int(yp[1])) else "FAIL"
    if all_tr and (ROOT / "data" / "mom_backtest.json").exists():
        fx = pd.Series([t[3] for t in all_tr], index=pd.DatetimeIndex([dates[t[1]].normalize() for t in all_tr])).groupby(level=0).sum()
        mb = pd.DataFrame(json.loads((ROOT / "data" / "mom_backtest.json").read_text())["trades"])
        nq = mb.groupby(pd.to_datetime(mb.t_in).dt.normalize()).R.sum()
        ix = pd.bdate_range(max(fx.index.min(), nq.index.min()), min(fx.index.max(), nq.index.max()))
        out["corr_daily_R_with_nasdaq_momentum"] = round(float(np.corrcoef(fx.reindex(ix, fill_value=0), nq.reindex(ix, fill_value=0))[0, 1]), 3)
    tag = f"{VER}_{str(COST_PIPS).replace('.', 'p')}_{'fin' if FIN else 'nofin'}"
    (ROOT / f"results_momentum_fx1h_{tag}.json").write_text(json.dumps(out, indent=1, default=str))
    print(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
