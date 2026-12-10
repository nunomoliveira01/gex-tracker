"""Test 20 - the Test 17 momentum rules on EURUSD (claude/momentum-eurusd-teste-pre-registo.md).
usage: python momentum_fx_test.py <A|B> <cost per fill in pips>
A = New York clock (unchanged rules), B = London clock (08:00 London relabelled as the 09:30 session open).
Input: research/data/dukav/eurusd/{bid,ask}_YYYY.csv (5-min)."""
import glob
import json
import sys

import numpy as np
import pandas as pd

ARGS = sys.argv[1:]
sys.argv = sys.argv[:1]          # algovibes_test reads its own cost from the command line when imported
import algovibes_test as T      # noqa: E402

VER = ARGS[0] if len(ARGS) > 0 else "A"
COST_PIPS = float(ARGS[1]) if len(ARGS) > 1 else 0.45
PIP = 0.0001
T.COST = COST_PIPS * PIP
NRAND = 200
rng = np.random.default_rng(20)


def load():
    def read(side):
        fs = sorted(glob.glob(str(T.ROOT / "data" / "dukav" / "eurusd" / f"{side}_*.csv")))
        return pd.concat([pd.read_csv(f) for f in fs]).drop_duplicates("timestamp").set_index("timestamp").sort_index()
    b, a = read("bid"), read("ask")
    j = b.join(a, lsuffix="_b", rsuffix="_a", how="inner")
    m = pd.DataFrame({k: (j[k + "_b"] + j[k + "_a"]) / 2 for k in ("open", "high", "low", "close")})
    m["spread"] = j["close_a"] - j["close_b"]
    ts = pd.to_datetime(m.index, unit="ms", utc=True)
    if VER == "A":
        m.index = ts.tz_convert("America/New_York").tz_localize(None)
    else:   # London clock, shifted so that 08:00 London is labelled 09:30 (the code's session open)
        m.index = ts.tz_convert("Europe/London").tz_localize(None) + pd.Timedelta(minutes=90)
    m = m[(m.high >= m.low) & (m.close > 0) & (m.index.dayofweek < 5)]
    day = m.index.normalize()
    r = m.groupby(day).agg(hi=("high", "max"), lo=("low", "min"))
    return m[day.isin(r.index[r.hi > r.lo])]


def main():
    m = T.indicators(load())
    A = {k: m[k].to_numpy() for k in ("open", "high", "low", "close", "atr", "tmin")}
    A["date"] = m["date"].to_numpy()
    dates = m.index
    sig = T.signals(m)
    periods = {"2012-19": dates < pd.Timestamp("2020-01-01"), "2020-26": dates >= pd.Timestamp("2020-01-01"), "all": np.ones(len(dates), bool)}
    out = {"version": VER, "cost_pips_per_fill": COST_PIPS, "first": str(dates[0].date()), "last": str(dates[-1].date()),
           "median_spread_pips": round(float(m.spread.median() / PIP), 2),
           "median_stop_pips": round(float(np.nanmedian(T.STOP_ATR * m.atr[sig != 0]) / PIP), 1), "rows": {}}
    all_tr = None
    for exit_name, trailing in (("full", True), ("simple", False)):
        for pn, mask in periods.items():
            s = np.where(mask, sig, 0)
            tr = T.backtest(A, s, trailing)
            res = T.summary(tr, dates)
            if exit_name == "full" and tr:
                if pn == "all": all_tr = tr
                entries = np.zeros(len(sig), int); entries[[t[0] for t in tr]] = 1
                rnd = []
                for _ in range(NRAND):
                    dirs = np.where(rng.random(len(sig)) < 0.5, 1, -1)
                    rnd.append(sum(t[3] for t in T.backtest(A, entries, trailing, dirs)))
                rnd = np.array(rnd)
                res["random_direction"] = {"median_R": round(float(np.median(rnd)), 1), "best_R": round(float(rnd.max()), 1),
                                           "p": round(float((rnd >= res["total_R"]).mean()), 3)}
            out["rows"][f"{pn}|{exit_name}"] = res
    a = out["rows"]["all|full"]
    yp = a.get("years_positive", "0/1").split("/")
    out["verdict"] = "PASS" if (a.get("trades") and a["total_R"] > 0 and (a["profit_factor"] or 0) >= 1.15
                                and a["random_direction"]["p"] < 0.05 and int(yp[0]) >= 2 / 3 * int(yp[1])) else "FAIL"
    # correlation with Test 17 (daily R, by New York date of entry)
    if all_tr and VER == "A" and (T.ROOT / "data" / "mom_backtest.json").exists():
        fx = pd.Series([t[3] for t in all_tr], index=pd.DatetimeIndex([dates[t[0]].normalize() for t in all_tr])).groupby(level=0).sum()
        mb = pd.DataFrame(json.loads((T.ROOT / "data" / "mom_backtest.json").read_text())["trades"])
        nq = mb.groupby(pd.to_datetime(mb.t_in).dt.normalize()).R.sum()
        idx = pd.bdate_range(max(fx.index.min(), nq.index.min()), min(fx.index.max(), nq.index.max()))
        out["corr_daily_R_with_nasdaq_momentum"] = round(float(np.corrcoef(fx.reindex(idx, fill_value=0), nq.reindex(idx, fill_value=0))[0, 1]), 3)
    tag = f"{VER}_{str(COST_PIPS).replace('.', 'p')}"
    (T.ROOT / f"results_momentum_fx_{tag}.json").write_text(json.dumps(out, indent=1, default=str))
    if all_tr:
        pd.DataFrame([{"t_in": str(dates[t[0]]), "t_out": str(dates[t[1]]), "dir": t[2], "R": round(t[3], 4)} for t in all_tr]).to_csv(
            T.ROOT / f"momentum_fx_trades_{tag}.csv", index=False)
    print(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
