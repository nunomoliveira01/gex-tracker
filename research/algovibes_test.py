"""Test 17 - Algovibes viewer strategy on Nasdaq 100, rebuilt from the published rules (claude/algovibes-nq-teste-pre-registo.md).
Input: research/data/duka/{bid,ask}_*.csv from dukascopy-node (timestamp ms UTC = bar start, open, high, low, close), 5-minute bars."""
import glob
import json
import sys

import numpy as np
import pandas as pd

from backtest import ROOT

COST = float(sys.argv[1]) if len(sys.argv) > 1 else 0.5
SMA_N, HH_N, ER_N, ER_MIN, ATR_N, NOISE_N = 16, 8, 20, 0.40, 14, 14
STOP_ATR, TRAIL_ATR = 2.0, 3.5
N_RANDOM = int(__import__("os").environ.get("NRAND", 200))
rng = np.random.default_rng(17)


def load():
    def read(side):
        fs = sorted(glob.glob(str(ROOT / "data" / "duka" / f"{side}_*.csv")))
        d = pd.concat([pd.read_csv(f) for f in fs]).drop_duplicates("timestamp").set_index("timestamp").sort_index()
        return d[["open", "high", "low", "close"]]
    b, a = read("bid"), read("ask")
    j = b.join(a, lsuffix="_b", rsuffix="_a", how="inner")
    m = pd.DataFrame({k: (j[k + "_b"] + j[k + "_a"]) / 2 for k in ("open", "high", "low", "close")})
    m["spread"] = (j["close_a"] - j["close_b"])
    m.index = pd.to_datetime(m.index, unit="ms", utc=True).tz_convert("America/New_York").tz_localize(None)
    m = m[(m.high >= m.low) & (m.close > 0)]
    # drop weekend bars and flat filler days (Dukascopy fills closed days with flat candles; a broker feed has none)
    m = m[m.index.dayofweek < 5]
    day = m.index.normalize()
    rng_day = m.groupby(day).agg(hi=("high", "max"), lo=("low", "min"))
    live = rng_day.index[rng_day.hi > rng_day.lo]
    m = m[day.isin(live)]
    return m


def indicators(m):
    c, h, l = m.close, m.high, m.low
    m["sma"] = c.rolling(SMA_N).mean()
    m["sma_up"] = m.sma > m.sma.shift(1)
    m["sma_dn"] = m.sma < m.sma.shift(1)
    m["hh"] = h.shift(1).rolling(HH_N).max()
    m["ll"] = l.shift(1).rolling(HH_N).min()
    m["er"] = (c - c.shift(ER_N)).abs() / c.diff().abs().rolling(ER_N).sum()
    tr = pd.concat([h - l, (h - c.shift(1)).abs(), (l - c.shift(1)).abs()], axis=1).max(axis=1)
    m["atr"] = tr.ewm(alpha=1 / ATR_N, adjust=False).mean()
    # sessions: bars starting 09:30 .. 15:55 New York
    t = m.index.hour * 60 + m.index.minute
    m["tmin"] = t
    m["date"] = m.index.normalize()
    rth = m[(t >= 570) & (t <= 955)]
    op = rth[rth.tmin == 570].groupby("date")["open"].first()
    cl = rth[rth.tmin == 955].groupby("date")["close"].last()
    days = op.index.intersection(cl.index)
    prev_cl = cl.reindex(days).shift(1)
    m["day_open"] = m.date.map(op)
    m["prev_close"] = m.date.map(prev_cl)
    move = (rth.close / rth.date.map(op) - 1).abs()
    piv = pd.DataFrame({"date": rth.date, "tmin": rth.tmin, "mv": move}).pivot_table(index="date", columns="tmin", values="mv")
    piv = piv.reindex(days)
    sig = piv.rolling(NOISE_N, min_periods=NOISE_N).mean().shift(1)
    s = sig.stack().rename("sigma").reset_index()
    m.index.name = "ts"
    m = m.reset_index().merge(s, on=["date", "tmin"], how="left").set_index("ts")
    m["ub"] = np.maximum(m.day_open, m.prev_close) * (1 + m.sigma)
    m["lb"] = np.minimum(m.day_open, m.prev_close) * (1 - m.sigma)
    return m


def signals(m):
    # candle closes between 09:40 and 15:00 -> bar start 09:35 .. 14:55
    win = (m.tmin >= 575) & (m.tmin <= 895)
    ok = win & m.sigma.notna() & m.prev_close.notna() & m.atr.notna()
    lo = ok & (m.close > m.sma) & m.sma_up & (m.close > m.hh) & (m.er > ER_MIN) & (m.close > m.ub)
    sh = ok & (m.close < m.sma) & m.sma_dn & (m.close < m.ll) & (m.er > ER_MIN) & (m.close < m.lb)
    return np.where(lo, 1, np.where(sh, -1, 0))


def run_trade(A, i, d, trailing):
    """Signal at bar i close, direction d. Enter next bar open. Returns (exit index, R, entry px, exit px) or None."""
    o, h, l, tmin, date, atr = A["open"], A["high"], A["low"], A["tmin"], A["date"], A["atr"]
    n = len(o)
    j = i + 1
    if j >= n or date[j] != date[i] or tmin[j] >= 955:
        return None
    entry = o[j]
    risk = STOP_ATR * atr[i]
    if risk <= 0:
        return None
    stop = entry - d * risk
    ext = entry                                   # best price since entry
    k = j
    while k < n:
        if date[k] != date[j] or tmin[k] >= 955:  # flat at 15:55: exit at that bar's open (or the last bar's close)
            px = o[k] if (k < n and date[k] == date[j] and tmin[k] == 955) else A["close"][k - 1]
            ex = k if date[k] == date[j] else k - 1
            return ex, (d * (px - entry) - 2 * COST) / risk, entry, px
        # stop check with the stop set at the previous bar's close
        if (d == 1 and l[k] <= stop) or (d == -1 and h[k] >= stop):
            px = min(stop, o[k]) if d == 1 else max(stop, o[k])
            return k, (d * (px - entry) - 2 * COST) / risk, entry, px
        # update after the bar
        ext = max(ext, h[k]) if d == 1 else min(ext, l[k])
        if trailing:
            tr = ext - d * TRAIL_ATR * atr[k]
            stop = max(stop, tr) if d == 1 else min(stop, tr)
        k += 1
    return None


def backtest(A, sig, trailing, dirs=None):
    trades, i, n = [], 0, len(sig)
    idx = np.flatnonzero(sig != 0)
    p = 0
    busy_until = -1
    for i in idx:
        if i <= busy_until:
            continue
        d = sig[i] if dirs is None else dirs[i]
        r = run_trade(A, i, d, trailing)
        if r is None:
            continue
        ex, R, e, x = r
        trades.append((i, ex, d, R))
        busy_until = ex
    return trades


def summary(tr, dates):
    if not tr:
        return {"trades": 0}
    R = np.array([t[3] for t in tr])
    yrs = pd.Series(R, index=[dates[t[0]].year for t in tr]).groupby(level=0).sum()
    eq = np.cumsum(R)
    dd = (eq - np.maximum.accumulate(np.maximum(eq, 0))).min()
    srt = np.sort(R)[::-1]
    top5 = int(np.ceil(len(R) * 0.05))
    streak = cur = 0
    for x in R:
        cur = cur + 1 if x <= 0 else 0
        streak = max(streak, cur)
    pos, neg = R[R > 0].sum(), -R[R <= 0].sum()
    longs = np.array([t[2] for t in tr]) == 1
    return {"trades": len(R), "total_R": round(float(R.sum()), 1), "avg_R": round(float(R.mean()), 3), "median_R": round(float(np.median(R)), 2),
            "win_pct": round(float((R > 0).mean() * 100), 1), "profit_factor": round(float(pos / neg), 2) if neg > 0 else None,
            "max_dd_R": round(float(dd), 1), "longest_losing_streak": streak, "without_best_5pct_R": round(float(srt[top5:].sum()), 1),
            "long_R": round(float(R[longs].sum()), 1), "short_R": round(float(R[~longs].sum()), 1), "n_long": int(longs.sum()),
            "years_positive": f"{int((yrs > 0).sum())}/{len(yrs)}", "by_year_R": {int(k): round(float(v), 1) for k, v in yrs.items()},
            "pct_at_0.5pct_risk": round(float(R.sum() * 0.5), 1)}


def main():
    m = indicators(load())
    A = {k: m[k].to_numpy() for k in ("open", "high", "low", "close", "atr", "tmin")}
    A["date"] = m["date"].to_numpy()
    dates = m.index
    sig = signals(m)
    first, last = str(dates[0].date()), str(dates[-1].date())
    periods = {"pre-2020 (out of sample)": (dates < pd.Timestamp("2020-01-01")), "2020-2026 (replication)": (dates >= pd.Timestamp("2020-01-01")) & (dates <= pd.Timestamp("2026-11-28"))}
    out = {"data": {"first": first, "last": last, "bars": len(m), "median_spread_pts": round(float(m.spread.median()), 2)}, "cost_per_fill": COST, "rows": {}}
    for exit_name, trailing in (("full rules (trailing)", True), ("simple exit (stop + 15:55)", False)):
        for pn, mask in periods.items():
            s = np.where(mask, sig, 0)
            tr = backtest(A, s, trailing)
            res = summary(tr, dates)
            if exit_name.startswith("full") and tr:
                real = res["total_R"]
                rnd = []
                for _ in range(N_RANDOM):
                    dirs = np.where(rng.random(len(sig)) < 0.5, 1, -1)
                    # same entry bars as the real trades, random direction
                    entries = np.zeros(len(sig), int); entries[[t[0] for t in tr]] = 1
                    rt = backtest(A, entries, trailing, dirs)
                    rnd.append(sum(t[3] for t in rt))
                rnd = np.array(rnd)
                res["random_direction"] = {"median_R": round(float(np.median(rnd)), 1), "best_R": round(float(rnd.max()), 1), "p": round(float((rnd >= real).mean()), 3)}
            out["rows"][f"{pn}|{exit_name}"] = res
    oos = out["rows"]["pre-2020 (out of sample)|full rules (trailing)"]
    yp = oos.get("years_positive", "0/1").split("/")
    out["verdict_oos"] = "PASS" if (oos.get("trades", 0) and oos["total_R"] > 0 and (oos["profit_factor"] or 0) >= 1.15 and oos["random_direction"]["p"] < 0.05
                                    and int(yp[0]) >= 2 / 3 * int(yp[1])) else "FAIL"
    tag = str(COST).replace(".", "p")
    (ROOT / f"results_algovibes_{tag}.json").write_text(json.dumps(out, indent=1))
    L = [f"# Test 17 - Algovibes viewer strategy, Nasdaq 100 CFD (Dukascopy mid, 5-min), {first} -> {last}, cost {COST} pt per fill", "",
         f"Median bid/ask spread: {out['data']['median_spread_pts']} pts. Bars: {len(m)}.", "",
         "| Period | Exit | Trades | Total R | Avg R | Median R | Win | PF | Max DD (R) | Lose streak | Without best 5% | Long / short R | Years + | Random dir. median / best / p | % at 0.5% risk |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for k, r in out["rows"].items():
        p, e = k.split("|")
        if not r.get("trades"):
            L.append(f"| {p} | {e} | 0 |" + " |" * 12); continue
        rd = r.get("random_direction")
        rds = f"{rd['median_R']} / {rd['best_R']} / {rd['p']}" if rd else ""
        L.append(f"| {p} | {e} | {r['trades']} | {r['total_R']} | {r['avg_R']} | {r['median_R']} | {r['win_pct']}% | {r['profit_factor']} | {r['max_dd_R']} | {r['longest_losing_streak']} | "
                 f"{r['without_best_5pct_R']} | {r['long_R']} / {r['short_R']} | {r['years_positive']} | {rds} | {r['pct_at_0.5pct_risk']}% |")
    L += ["", "## R by year (full rules)", ""]
    for k, r in out["rows"].items():
        if "full" in k and r.get("trades"):
            L.append(f"- {k.split('|')[0]}: " + ", ".join(f"{y}: {v}" for y, v in r["by_year_R"].items()))
    L += ["", f"## Verdict (pre-registered, out of sample before 2020): {out['verdict_oos']}"]
    (ROOT / f"results_algovibes_{tag}.md").write_text("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()
