"""Test 21 - the Test 17 momentum rules on 13 more markets (US stocks removed before running) (claude/momentum-multi-mercados-teste-pre-registo.md).
usage: python momentum_multi_test.py <market key> [cost multiplier, 1 = base, 2 = stress]
Input: research/data/dukav/<key>/{bid,ask}_YYYY.csv (5-min, from node/duka_fetch_v.js).
Output: research/results_mm/<key>_<mult>.json (+ trades csv for the base run)."""
import glob
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
SMA_N, HH_N, ER_N, ER_MIN, ATR_N, NOISE_N = 16, 8, 20, 0.40, 14, 14
STOP_ATR, TRAIL_ATR = 2.0, 3.5
NRAND = int(os.environ.get("NRAND", 400))

NY, FR, PA, LO = "America/New_York", "Europe/Berlin", "Europe/Paris", "Europe/London"
US_IDX, EU_IDX, UK_IDX, METAL, ENERGY = (NY, "09:30", "16:00"), (FR, "09:00", "17:30"), (LO, "08:00", "16:30"), (NY, "08:20", "13:30"), (NY, "09:00", "14:30")
# key: (dukascopy instrument, group, (tz, open, close), cost per fill: ("abs", price units) or ("bp", basis points))
MARKETS = {
    "ndx": ("usatechidxusd", "reference", US_IDX, ("abs", 0.5)),
    "spx": ("usa500idxusd", "US indices", US_IDX, ("abs", 0.5)),
    "dow": ("usa30idxusd", "US indices", US_IDX, ("abs", 2.0)),
    "rut": ("ussc2000idxusd", "US indices", US_IDX, ("abs", 0.2)),
    "dax": ("deuidxeur", "EU indices", EU_IDX, ("abs", 1.0)),
    "sx5e": ("eusidxeur", "EU indices", EU_IDX, ("abs", 2.0)),
    "cac": ("fraidxeur", "EU indices", (PA, "09:00", "17:30"), ("abs", 1.0)),
    "ftse": ("gbridxgbp", "EU indices", UK_IDX, ("abs", 1.0)),
    "gold": ("xauusd", "Metals", METAL, ("abs", 0.20)),
    "silver": ("xagusd", "Metals", METAL, ("abs", 0.01)),
    "copper": ("coppercmdusd", "Metals", METAL, ("copper", 0.001)),
    "wti": ("lightcmdusd", "Energy", ENERGY, ("abs", 0.02)),
    "brent": ("brentcmdusd", "Energy", ENERGY, ("abs", 0.02)),
    "natgas": ("gascmdusd", "Energy", ENERGY, ("abs", 0.002)),
}


def hm(s):
    h, m = s.split(":")
    return int(h) * 60 + int(m)


def load(key, tz):
    def read(side):
        fs = sorted(glob.glob(str(ROOT / "data" / "dukav" / key / f"{side}_*.csv")))
        return pd.concat([pd.read_csv(f) for f in fs]).drop_duplicates("timestamp").set_index("timestamp").sort_index()
    b, a = read("bid"), read("ask")
    j = b.join(a, lsuffix="_b", rsuffix="_a", how="inner")
    m = pd.DataFrame({k: (j[k + "_b"] + j[k + "_a"]) / 2 for k in ("open", "high", "low", "close")})
    m["spread"] = j["close_a"] - j["close_b"]
    m.index = pd.to_datetime(m.index, unit="ms", utc=True).tz_convert(tz).tz_localize(None)
    m = m[(m.high >= m.low) & (m.close > 0) & (m.index.dayofweek < 5)]
    day = m.index.normalize()
    r = m.groupby(day).agg(hi=("high", "max"), lo=("low", "min"))
    return m[day.isin(r.index[r.hi > r.lo])]


def indicators(m, t_open, t_lastbar):
    c, h, l = m.close, m.high, m.low
    m["sma"] = c.rolling(SMA_N).mean()
    m["sma_up"] = m.sma > m.sma.shift(1)
    m["sma_dn"] = m.sma < m.sma.shift(1)
    m["hh"] = h.shift(1).rolling(HH_N).max()
    m["ll"] = l.shift(1).rolling(HH_N).min()
    m["er"] = (c - c.shift(ER_N)).abs() / c.diff().abs().rolling(ER_N).sum()
    tr = pd.concat([h - l, (h - c.shift(1)).abs(), (l - c.shift(1)).abs()], axis=1).max(axis=1)
    m["atr"] = tr.ewm(alpha=1 / ATR_N, adjust=False).mean()
    t = m.index.hour * 60 + m.index.minute
    m["tmin"] = t
    m["date"] = m.index.normalize()
    ses = m[(t >= t_open) & (t <= t_lastbar)]
    op = ses[ses.tmin == t_open].groupby("date")["open"].first()
    cl = ses[ses.tmin == t_lastbar].groupby("date")["close"].last()
    days = op.index.intersection(cl.index)
    prev_cl = cl.reindex(days).shift(1)
    m["day_open"] = m.date.map(op)
    m["prev_close"] = m.date.map(prev_cl)
    move = (ses.close / ses.date.map(op) - 1).abs()
    piv = pd.DataFrame({"date": ses.date, "tmin": ses.tmin, "mv": move}).pivot_table(index="date", columns="tmin", values="mv").reindex(days)
    sig = piv.rolling(NOISE_N, min_periods=NOISE_N).mean().shift(1)
    s = sig.stack().rename("sigma").reset_index()
    m.index.name = "ts"
    m = m.reset_index().merge(s, on=["date", "tmin"], how="left").set_index("ts")
    m["ub"] = np.maximum(m.day_open, m.prev_close) * (1 + m.sigma)
    m["lb"] = np.minimum(m.day_open, m.prev_close) * (1 - m.sigma)
    return m


def signals(m, first_bar, last_bar):
    ok = (m.tmin >= first_bar) & (m.tmin <= last_bar) & m.sigma.notna() & m.prev_close.notna() & m.atr.notna()
    lo = ok & (m.close > m.sma) & m.sma_up & (m.close > m.hh) & (m.er > ER_MIN) & (m.close > m.ub)
    sh = ok & (m.close < m.sma) & m.sma_dn & (m.close < m.ll) & (m.er > ER_MIN) & (m.close < m.lb)
    return np.where(lo, 1, np.where(sh, -1, 0))


def run_trade(A, i, d, trailing, flat_bar):
    o, h, l, c, tmin, date, atr, cost = A["open"], A["high"], A["low"], A["close"], A["tmin"], A["date"], A["atr"], A["cost"]
    n = len(o)
    j = i + 1
    if j >= n or date[j] != date[i] or tmin[j] >= flat_bar:
        return None
    entry = o[j]
    risk = STOP_ATR * atr[i]
    if risk <= 0:
        return None
    fee = 2 * cost[j]
    stop = entry - d * risk
    ext = entry
    k = j
    while k < n:
        if date[k] != date[j] or tmin[k] >= flat_bar:
            if date[k] == date[j]:
                return k, (d * (o[k] - entry) - fee) / risk
            return k - 1, (d * (c[k - 1] - entry) - fee) / risk
        if (d == 1 and l[k] <= stop) or (d == -1 and h[k] >= stop):
            px = min(stop, o[k]) if d == 1 else max(stop, o[k])
            return k, (d * (px - entry) - fee) / risk
        ext = max(ext, h[k]) if d == 1 else min(ext, l[k])
        if trailing:
            tr = ext - d * TRAIL_ATR * atr[k]
            stop = max(stop, tr) if d == 1 else min(stop, tr)
        k += 1
    return None


def backtest(A, sig, trailing, flat_bar, dirs=None):
    trades, busy = [], -1
    for i in np.flatnonzero(sig != 0):
        if i <= busy:
            continue
        d = sig[i] if dirs is None else dirs[i]
        r = run_trade(A, i, d, trailing, flat_bar)
        if r is None:
            continue
        trades.append((i, r[0], int(d), r[1]))
        busy = r[0]
    return trades


def summary(tr, dates):
    if not tr:
        return {"trades": 0}
    R = np.array([t[3] for t in tr])
    yrs = pd.Series(R, index=[dates[t[0]].year for t in tr]).groupby(level=0).sum()
    eq = np.cumsum(R)
    dd = (eq - np.maximum.accumulate(np.maximum(eq, 0))).min()
    top5 = int(np.ceil(len(R) * 0.05))
    pos, neg = R[R > 0].sum(), -R[R <= 0].sum()
    longs = np.array([t[2] for t in tr]) == 1
    return {"trades": len(R), "total_R": round(float(R.sum()), 1), "avg_R": round(float(R.mean()), 3),
            "median_R": round(float(np.median(R)), 2), "win_pct": round(float((R > 0).mean() * 100), 1),
            "profit_factor": round(float(pos / neg), 2) if neg > 0 else None, "max_dd_R": round(float(dd), 1),
            "without_best_5pct_R": round(float(np.sort(R)[::-1][top5:].sum()), 1),
            "long_R": round(float(R[longs].sum()), 1), "short_R": round(float(R[~longs].sum()), 1),
            "years_positive": f"{int((yrs > 0).sum())}/{len(yrs)}", "by_year_R": {int(k): round(float(v), 1) for k, v in yrs.items()}}


def main():
    key = sys.argv[1]
    mult = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0
    inst, group, (tz, o_s, c_s), (ckind, cval) = MARKETS[key]
    t_open, t_close = hm(o_s), hm(c_s)
    flat_bar = t_close - 5                     # flat at the open of the last 5-min candle
    first_bar, last_bar = t_open + 5, t_close - 65   # candle closes from open+10 to close-60
    m = indicators(load(key, tz), t_open, flat_bar)
    px_med = float(m.close.median())
    if ckind == "bp":
        cost = m.open.to_numpy() * cval * 1e-4 * mult
    else:
        c0 = cval * (2204.62 if (ckind == "copper" and px_med > 100) else 1.0)   # copper quoted per tonne -> scale the per-lb tick
        cost = np.full(len(m), c0 * mult)
    A = {k: m[k].to_numpy() for k in ("open", "high", "low", "close", "atr", "tmin")}
    A["date"], A["cost"] = m["date"].to_numpy(), cost
    dates = m.index
    sig = signals(m, first_bar, last_bar)
    rng = np.random.default_rng(21)
    periods = {"2012-19": dates < pd.Timestamp("2020-01-01"), "2020-26": dates >= pd.Timestamp("2020-01-01"), "all": np.ones(len(dates), bool)}
    stops = STOP_ATR * m.atr.to_numpy()[sig != 0]
    out = {"key": key, "instrument": inst, "group": group, "session": f"{o_s}-{c_s} {tz}", "cost_mult": mult,
           "first": str(dates[0].date()), "last": str(dates[-1].date()), "median_price": round(px_med, 4),
           "median_spread": round(float(m.spread.median()), 5),
           "cost_per_fill_median": round(float(np.median(cost)), 5),
           "cost_round_trip_in_R_median": round(float(np.median(2 * cost[np.flatnonzero(sig != 0)] / stops)), 3) if len(stops) else None,
           "rows": {}}
    all_tr = None
    for ex_name, trailing in (("full", True), ("simple", False)):
        for pn, mask in periods.items():
            tr = backtest(A, np.where(mask, sig, 0), trailing, flat_bar)
            res = summary(tr, dates)
            if ex_name == "full" and pn == "all":
                all_tr = tr
                if tr and mult == 1.0:
                    entries = np.zeros(len(sig), int); entries[[t[0] for t in tr]] = 1
                    rnd = np.array([sum(t[3] for t in backtest(A, entries, trailing, flat_bar, np.where(rng.random(len(sig)) < 0.5, 1, -1)))
                                    for _ in range(NRAND)])
                    res["random_direction"] = {"median_R": round(float(np.median(rnd)), 1), "best_R": round(float(rnd.max()), 1),
                                               "p": round(float((rnd >= res["total_R"]).mean()), 4), "runs": [round(float(x), 2) for x in rnd]}
            out["rows"][f"{pn}|{ex_name}"] = res
    a = out["rows"]["all|full"]
    if a.get("trades") and "random_direction" in a:
        yp = a["years_positive"].split("/")
        p = a["random_direction"]["p"]
        ok = a["total_R"] > 0 and (a["profit_factor"] or 0) >= 1.15 and p < 0.05 and int(yp[0]) >= 2 / 3 * int(yp[1])
        out["market_pass"] = bool(ok)
        out["worth_demo"] = bool(ok and p <= 0.0025)
    if all_tr:
        tr_df = pd.DataFrame([{"date": str(dates[t[0]].date()), "t_in": str(dates[t[0]]), "t_out": str(dates[t[1]]), "dir": t[2], "R": round(t[3], 4)} for t in all_tr])
        out["trade_R"] = [round(t[3], 4) for t in all_tr]
        out["daily_R"] = {k: round(float(v), 4) for k, v in tr_df.groupby("date").R.sum().items()}
    od = ROOT / "results_mm"
    od.mkdir(exist_ok=True)
    tag = str(mult).replace(".", "p")
    (od / f"{key}_{tag}.json").write_text(json.dumps(out, default=str))
    show = {k: v for k, v in out.items() if k not in ("daily_R", "trade_R")}
    print(key, mult, json.dumps({k: show[k] for k in show if k != "rows"}, default=str))
    for k, r in out["rows"].items():
        print(" ", k, {x: r.get(x) for x in ("trades", "total_R", "profit_factor", "years_positive", "long_R", "short_R")},
              (r.get("random_direction") or {}).get("p"))


if __name__ == "__main__":
    main()
