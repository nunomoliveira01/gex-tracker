"""Test 17 follow-up: the Algovibes NQ strategy as a real account ($10k and $100k): beta, alpha, Sharpe, Monte Carlo.
Same rules/data as algovibes_test.py (full rules, trailing stop, 0.5 pt per fill). Sizing: risk 0.5% of equity per trade,
max 3x leverage, lots rounded DOWN to the instrument's step; a trade is skipped if the size is below the minimum."""
import json

import numpy as np
import pandas as pd

import algovibes_test as av
from backtest import ROOT

av.COST = 0.5
RISK, MAXLEV = 0.005, 3.0
INSTR = {  # value per index point per lot, lot step, minimum lot
    "CFD, contract 1, min 0.01 lot": (1.0, 0.01, 0.01),
    "CFD, contract 1, min 0.1 lot": (1.0, 0.1, 0.1),
    "MNQ futures ($2/pt, 1 contract)": (2.0, 1.0, 1.0),
}
ACCOUNTS = [10_000, 100_000]
N_MC, MC_YEARS = int(__import__("os").environ.get("NMC", 10_000)), (1, 5)
rng = np.random.default_rng(171)


def trade_list():
    m = av.indicators(av.load())
    A = {k: m[k].to_numpy() for k in ("open", "high", "low", "close", "atr", "tmin")}
    A["date"] = m["date"].to_numpy()
    sig = av.signals(m)
    out, busy = [], -1
    for i in np.flatnonzero(sig != 0):
        if i <= busy:
            continue
        r = av.run_trade(A, i, sig[i], True)
        if r is None:
            continue
        ex, R, e, x = r
        out.append({"day": m["date"].iloc[i], "dir": int(sig[i]), "entry": e, "exit": x, "risk_pts": av.STOP_ATR * A["atr"][i], "R": R})
        busy = ex
    T = pd.DataFrame(out)
    # Nasdaq 100 daily close (16:00 NY) from the same data, for beta/alpha
    t = m.tmin
    idx_close = m[t == 955].groupby("date")["close"].last()
    return T, idx_close


def simulate(T, E0, vpp, step, mn, price_scale=None):
    """Compounding account. Returns daily equity (only trade days change it) and trade count taken."""
    E, eq, taken = E0, {}, 0
    for r in T.itertuples():
        e, x, rp = r.entry, r.exit, r.risk_pts
        if price_scale is not None:                      # Monte Carlo: move the trade to today's price level
            k = price_scale / e
            e, x, rp = e * k, x * k, rp * k
        lots = min(E * RISK / (rp * vpp), MAXLEV * E / (e * vpp))
        lots = np.floor(lots / step + 1e-9) * step
        if lots >= mn:
            E += lots * vpp * (r.dir * (x - e) - 2 * av.COST)
            taken += 1
        eq[r.day] = E
        if E <= 0:
            break
    return pd.Series(eq), taken


def stats(eq, E0, idx_ret, a, b):
    days = idx_ret.loc[a:b].index
    e = eq.reindex(days.union(eq.index)).sort_index().ffill().reindex(days).fillna(E0)
    r = e.pct_change()
    r.iloc[0] = e.iloc[0] / E0 - 1
    x = idx_ret.loc[days].fillna(0)
    X = np.vstack([np.ones(len(r)), x]).T
    coef, *_ = np.linalg.lstsq(X, r.values, rcond=None)
    res = r.values - X @ coef
    se = np.sqrt(res @ res / (len(r) - 2) * np.diag(np.linalg.inv(X.T @ X)))
    yrs = len(r) / 252
    curve = (1 + r).cumprod()
    return {"return_yr_pct": round(float((curve.iloc[-1] ** (1 / yrs) - 1) * 100), 1), "vol_pct": round(float(r.std() * np.sqrt(252) * 100), 1),
            "sharpe": round(float(r.mean() / r.std() * np.sqrt(252)), 2) if r.std() > 0 else None,
            "worst_fall_pct": round(float((curve / curve.cummax() - 1).min() * 100), 1),
            "beta_ndx": round(float(coef[1]), 3), "alpha_pct_yr": round(float(coef[0] * 252 * 100), 1), "alpha_t": round(float(coef[0] / se[0]), 2),
            "corr_ndx": round(float(np.corrcoef(r, x)[0, 1]), 2), "end_equity": round(float(e.iloc[-1]))}


def monte_carlo(T, E0, vpp, step, mn, price_now, trades_per_year):
    """Vectorised over paths: each step draws one trade per path."""
    out = {}
    k = price_now / T["entry"].to_numpy()
    pts = (T["dir"].to_numpy() * (T["exit"].to_numpy() - T["entry"].to_numpy())) * k      # trade move at today's price
    rp = T["risk_pts"].to_numpy() * k
    for yrs in MC_YEARS:
        n = int(round(trades_per_year * yrs))
        E = np.full(N_MC, float(E0)); peak = E.copy(); dd = np.zeros(N_MC); sk = np.zeros(N_MC)
        for _ in range(n):
            j = rng.integers(0, len(pts), N_MC)
            lots = np.minimum(E * RISK / (rp[j] * vpp), MAXLEV * np.maximum(E, 0) / (price_now * vpp))
            lots = np.floor(lots / step + 1e-9) * step
            ok = (lots >= mn) & (E > 0)
            sk += ~ok
            E = E + np.where(ok, lots * vpp * (pts[j] - 2 * av.COST), 0.0)
            peak = np.maximum(peak, E)
            dd = np.minimum(dd, E / peak - 1)
        ret = E / E0 - 1
        out[f"{yrs}y"] = {"trades": n, "median_return_pct": round(float(np.median(ret) * 100), 1),
                          "p5_return_pct": round(float(np.percentile(ret, 5) * 100), 1), "p95_return_pct": round(float(np.percentile(ret, 95) * 100), 1),
                          "prob_loss_pct": round(float((ret < 0).mean() * 100), 1), "median_max_dd_pct": round(float(np.median(dd) * 100), 1),
                          "p95_worst_dd_pct": round(float(np.percentile(dd, 5) * 100), 1), "prob_dd_over_20_pct": round(float((dd < -0.20).mean() * 100), 1),
                          "prob_dd_over_30_pct": round(float((dd < -0.30).mean() * 100), 1), "prob_half_lost_pct": round(float((E < 0.5 * E0).mean() * 100), 2),
                          "share_trades_skipped_pct": round(float((sk / n).mean() * 100), 1)}
    return out


def main():
    T, idx_close = trade_list()
    idx_ret = idx_close.pct_change().dropna()
    per = {"2012-19": ("2012-02-01", "2019-12-31"), "2020-26": ("2020-01-01", "2026-11-27"), "2012-26": ("2012-02-01", "2026-11-27")}
    price_now = float(idx_close.iloc[-1])
    tpy = len(T) / (len(idx_ret) / 252)
    res = {"price_now": round(price_now), "trades_per_year": round(tpy, 1), "rows": {}, "mc": {}}
    L = ["# Test 17 follow-up - Algovibes NQ strategy as a real account (risk 0.5% per trade, max 3x, 0.5 pt per fill, compounding)", "",
         f"Trades per year ~{tpy:.0f}. Beta/alpha vs the Nasdaq 100's own daily return (16:00 closes). Sharpe without the cash rate.", "",
         "## Historical (each period starts from the account size)", "",
         "| Instrument | Account | Period | Trades taken | Return/yr | Vol | Sharpe | Worst fall | Beta to NDX | Alpha/yr | Alpha t | Corr | End equity |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for iname, (vpp, step, mn) in INSTR.items():
        for E0 in ACCOUNTS:
            for pn, (a, b) in per.items():
                Tp = T[(T.day >= pd.Timestamp(a)) & (T.day <= pd.Timestamp(b))]
                eq, taken = simulate(Tp, E0, vpp, step, mn)
                st = stats(eq, E0, idx_ret, a, b) if len(eq) else {}
                st["trades_taken"] = f"{taken}/{len(Tp)}"
                res["rows"][f"{iname}|{E0}|{pn}"] = st
                if st.get("sharpe") is not None:
                    L.append(f"| {iname} | ${E0:,} | {pn} | {st['trades_taken']} | {st['return_yr_pct']}% | {st['vol_pct']}% | {st['sharpe']} | {st['worst_fall_pct']}% | "
                             f"{st['beta_ndx']} | {st['alpha_pct_yr']}% | {st['alpha_t']} | {st['corr_ndx']} | ${st['end_equity']:,} |")
                else:
                    L.append(f"| {iname} | ${E0:,} | {pn} | {st['trades_taken']} | no trades possible |||||||||")
    L += ["", f"## Monte Carlo (10,000 paths; trades drawn at random from all 2012-26 trades, moved to today's price {price_now:,.0f}; compounding)", "",
          "| Instrument | Account | Horizon | Median return | 5% worst | 5% best | Chance of a loss | Median worst fall | 1-in-20 worst fall | Fall > 20% | Fall > 30% | Half lost | Trades skipped (too small) |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for iname, (vpp, step, mn) in INSTR.items():
        for E0 in ACCOUNTS:
            mc = monte_carlo(T, E0, vpp, step, mn, price_now, tpy)
            res["mc"][f"{iname}|{E0}"] = mc
            for h, v in mc.items():
                L.append(f"| {iname} | ${E0:,} | {h} | {v['median_return_pct']}% | {v['p5_return_pct']}% | {v['p95_return_pct']}% | {v['prob_loss_pct']}% | {v['median_max_dd_pct']}% | "
                         f"{v['p95_worst_dd_pct']}% | {v['prob_dd_over_20_pct']}% | {v['prob_dd_over_30_pct']}% | {v['prob_half_lost_pct']}% | {v['share_trades_skipped_pct']}% |")
    (ROOT / "results_algovibes_money.json").write_text(json.dumps(res, indent=1, default=str))
    (ROOT / "results_algovibes_money.md").write_text("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()
