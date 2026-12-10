"""Test 19 - "Beat the Market" intraday momentum (Zarattini, Aziz & Barbon 2024), rules in
claude/beat-the-market-teste-pre-registo.md. Input: research/data/dukav/<mkt>/{bid,ask}_YYYY.csv (5-min, tick volume).
usage: python beat_market_test.py <mkt: ndx|spx> <cost per fill, index points> [vwap|twap]"""
import glob
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
MKT = sys.argv[1] if len(sys.argv) > 1 else "ndx"
COST = float(sys.argv[2]) if len(sys.argv) > 2 else (0.79 if MKT == "ndx" else 0.25)
AVG = sys.argv[3] if len(sys.argv) > 3 else "vwap"
NOISE_N, VOL_N, TARGET, MAXLEV, NRAND = 14, 14, 0.02, 4.0, 200
CHECKS = list(range(600, 960, 30))          # 10:00 .. 15:30, minutes after midnight
rng = np.random.default_rng(19)


def load():
    def read(side):
        fs = sorted(glob.glob(str(ROOT / "data" / "dukav" / MKT / f"{side}_*.csv")))
        d = pd.concat([pd.read_csv(f) for f in fs]).drop_duplicates("timestamp").set_index("timestamp").sort_index()
        return d
    b, a = read("bid"), read("ask")
    j = b.join(a, lsuffix="_b", rsuffix="_a", how="inner")
    m = pd.DataFrame({k: (j[k + "_b"] + j[k + "_a"]) / 2 for k in ("open", "high", "low", "close")})
    m["vol"] = j["volume_b"].fillna(0) + j["volume_a"].fillna(0)
    m.index = pd.to_datetime(m.index, unit="ms", utc=True).tz_convert("America/New_York").tz_localize(None)
    m = m[(m.high >= m.low) & (m.close > 0) & (m.index.dayofweek < 5)]
    day = m.index.normalize()
    r = m.groupby(day).agg(hi=("high", "max"), lo=("low", "min"))
    m = m[day.isin(r.index[r.hi > r.lo])]
    mins = m.index.hour * 60 + m.index.minute
    return m[(mins >= 570) & (mins <= 955)]


def sessions(m):
    """One row per day: arrays of the 78 session candles (09:30..15:55); days missing candles are dropped."""
    m = m.copy(); m["d"] = m.index.normalize(); m["k"] = (m.index.hour * 60 + m.index.minute - 570) // 5
    out = {}
    for f in ("open", "high", "low", "close", "vol"):
        p = m.pivot_table(index="d", columns="k", values=f)
        out[f] = p.reindex(columns=range(78))
    full = out["close"].notna().sum(axis=1) >= 76
    for f in out:
        out[f] = out[f][full].ffill(axis=1).bfill(axis=1)
    return out


def simulate(S, dirs_override=None):
    O, H, L, C, V = (S[f].values for f in ("open", "high", "low", "close", "vol"))
    days = S["close"].index
    n = len(days)
    dopen = O[:, 0]
    move = np.abs(C / dopen[:, None] - 1)                               # |close at candle k / open - 1|
    sig = pd.DataFrame(move).rolling(NOISE_N).mean().shift(1).values    # previous 14 sessions
    prevc = np.r_[np.nan, C[:-1, -1]]
    tp = (H + L + C) / 3
    w = V if (AVG == "vwap" and np.nanmean(V > 0) > 0.9) else np.ones_like(V)
    vwap = np.cumsum(tp * w, axis=1) / np.maximum(np.cumsum(w, axis=1), 1e-12)
    dret = pd.Series(C[:, -1] / prevc - 1)
    vol14 = dret.rolling(VOL_N).std().shift(1).values                    # daily vol known before the day
    lev = np.minimum(MAXLEV, TARGET / vol14)
    trades, daily = [], np.zeros(n)
    ti = 0
    for i in range(n):
        if np.isnan(sig[i, 0]) or np.isnan(prevc[i]) or np.isnan(lev[i]):
            daily[i] = np.nan; continue
        up_base, lo_base = max(dopen[i], prevc[i]), min(dopen[i], prevc[i])
        pos, entry, ent_k = 0, 0.0, 0
        day_r = 0.0
        for t in CHECKS:
            k = (t - 570) // 5 - 1            # candle ending at time t
            p = C[i, k]
            ub, lb = up_base * (1 + sig[i, k]), lo_base * (1 - sig[i, k])
            want = pos
            if pos == 1 and p < max(ub, vwap[i, k]): want = -1 if p < lb else 0
            elif pos == -1 and p > min(lb, vwap[i, k]): want = 1 if p > ub else 0
            elif pos == 0: want = 1 if p > ub else (-1 if p < lb else 0)
            if want != pos:
                fill = O[i, k + 1]
                if pos != 0:
                    r = pos * (fill - entry) / entry - 2 * COST / entry
                    trades.append((days[i], ent_k, k + 1, pos, entry, fill, r)); day_r += r
                pos = want
                if pos != 0:
                    if dirs_override is not None:
                        pos = dirs_override[ti % len(dirs_override)]; ti += 1
                    entry, ent_k = fill, k + 1
        if pos != 0:
            fill = C[i, -1]
            r = pos * (fill - entry) / entry - 2 * COST / entry
            trades.append((days[i], ent_k, 77, pos, entry, fill, r)); day_r += r
        daily[i] = day_r
    tr = pd.DataFrame(trades, columns=["day", "k_in", "k_out", "dir", "entry", "exit", "ret"])
    tr["pts"] = tr["dir"] * (tr["exit"] - tr["entry"]) - 2 * COST
    d = pd.DataFrame({"r1": daily, "lev": lev}, index=days).dropna()
    d["rv"] = d.r1 * d.lev
    return tr, d


def summary(tr, d, lo, hi):
    tr = tr[(tr.day >= lo) & (tr.day <= hi)]; d = d.loc[lo:hi]
    if not len(tr): return {}
    yrs = len(d) / 252
    out = {"days": len(d), "trades": len(tr), "days_with_trade_pct": round(float((d.r1 != 0).mean() * 100), 0),
           "win_pct": round(float((tr.ret > 0).mean() * 100), 1), "avg_pts": round(float(tr.pts.mean()), 2),
           "avg_ret_bp": round(float(tr.ret.mean() * 1e4), 2),
           "profit_factor": round(float(tr.ret[tr.ret > 0].sum() / -tr.ret[tr.ret < 0].sum()), 2)}
    for k, s in (("1x", d.r1), ("voltarget", d.rv)):
        eq = (1 + s).cumprod()
        out[k] = {"return_yr_pct": round(float((eq.iloc[-1] ** (1 / yrs) - 1) * 100), 1),
                  "sharpe": round(float(s.mean() / s.std() * np.sqrt(252)), 2),
                  "t": round(float(s.mean() / s.std() * np.sqrt(len(s))), 2),
                  "worst_fall_pct": round(float((eq / eq.cummax() - 1).min() * 100), 1),
                  "end_10k": round(float(10000 * eq.iloc[-1]))}
    yr = d.r1.groupby(d.index.year).sum()
    out["years_positive"] = f"{int((yr > 0).sum())}/{len(yr)}"
    out["by_year_1x_pct"] = {int(y): round(float(v * 100), 1) for y, v in yr.items()}
    best10 = d.r1.nlargest(10).index
    out["total_1x_pct"] = round(float(d.r1.sum() * 100), 1)
    out["total_without_best10_pct"] = round(float(d.r1.drop(best10).sum() * 100), 1)
    out["avg_lev"] = round(float(d.lev.mean()), 2)
    return out


def main():
    m = load()
    S = sessions(m)
    vol_ok = float((S["vol"].values > 0).mean())
    tr, d = simulate(S)
    periods = {"2012-19": ("2012-01-01", "2019-12-31"), "2020-26": ("2020-01-01", "2026-12-31"),
               "all": ("2012-01-01", "2026-12-31"), "paper_to_2024-04": ("2012-01-01", "2024-04-30"),
               "after_paper_2024-05+": ("2024-05-01", "2026-12-31")}
    res = {k: summary(tr, d, *v) for k, v in periods.items()}
    # random direction: same entry and exit decisions, direction by coin flip (re-simulated so exits follow the new side)
    rand = {k: [] for k in periods}
    for _ in range(NRAND):
        tr_r = tr.copy(); flip = rng.choice([-1, 1], size=len(tr_r))
        tr_r["ret"] = flip * tr_r["dir"] * (tr_r["exit"] - tr_r["entry"]) / tr_r["entry"] - 2 * COST / tr_r["entry"]
        tot = tr_r.groupby("day").ret.sum()
        for k, (lo, hi) in periods.items():
            rand[k].append(float(tot.loc[lo:hi].sum()))
    for k, (lo, hi) in periods.items():
        if not res[k]: continue
        real = float(tr[(tr.day >= lo) & (tr.day <= hi)].ret.sum()); r = np.array(rand[k])
        res[k]["random_dir"] = {"median_pct": round(float(np.median(r) * 100), 1), "best_pct": round(float(r.max() * 100), 1),
                                "p": round(float((r >= real).mean()), 3)}
    # correlation with Test 17 (Nasdaq only)
    corr = None
    if MKT == "ndx" and (ROOT / "data" / "mom_backtest.json").exists():
        mb = pd.DataFrame(json.loads((ROOT / "data" / "mom_backtest.json").read_text())["trades"])
        mb["day"] = pd.to_datetime(mb.t_in).dt.normalize()
        md = mb.groupby("day").R.sum().reindex(d.index, fill_value=0)
        corr = {"all": round(float(np.corrcoef(md, d.r1)[0, 1]), 3),
                "2020-26": round(float(np.corrcoef(md.loc["2020":], d.r1.loc["2020":])[0, 1]), 3)}
        # combined: Test 17 at 0.5% risk per trade + this at 1x vs vol target, equal-ish; simple sum of daily returns
        comb = {}
        for lab, s in (("test17_0.5pct", md * 0.005), ("this_voltarget_half", d.rv * 0.5), ("both", md * 0.005 + d.rv * 0.5)):
            s = s.loc["2012":]
            eq = (1 + s).cumprod()
            comb[lab] = {"sharpe": round(float(s.mean() / s.std() * np.sqrt(252)), 2),
                         "return_yr_pct": round(float((eq.iloc[-1] ** (252 / len(s)) - 1) * 100), 1),
                         "worst_fall_pct": round(float((eq / eq.cummax() - 1).min() * 100), 1)}
        res["combined_with_test17"] = comb
    tag = f"{MKT}_{str(COST).replace('.', 'p')}_{AVG}"
    out = {"market": MKT, "cost_per_fill": COST, "average": AVG, "volume_share_nonzero": round(vol_ok, 3),
           "first_day": str(d.index[0].date()), "last_day": str(d.index[-1].date()), "corr_with_test17": corr, "results": res}
    (ROOT / f"results_beatmarket_{tag}.json").write_text(json.dumps(out, indent=1, default=str))
    tr.to_csv(ROOT / f"beatmarket_trades_{tag}.csv", index=False)
    print(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
