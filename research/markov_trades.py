"""Test 16 follow-up: trade-level stats of the hidden Markov switch on NQ (same model and settings as markov_test.py).
A 'trade' = one continuous stretch in the market (entered after a calm signal, left after a stressed one)."""
import json

import numpy as np
import pandas as pd

from backtest import ROOT
from markov_test import COST, PERIODS, calm_prob, yahoo
from metrics import stats as acct_stats


def runs(w, r):
    """Continuous in-market stretches: list of (start, end, return incl. costs, days)."""
    out, start = [], None
    inn = w.to_numpy() > 0
    rv = r.to_numpy()
    for i, x in enumerate(inn):
        if x and start is None:
            start = i
        if start is not None and (not x or i == len(inn) - 1):
            end = i if x else i - 1
            ret = np.prod(1 + rv[start:end + 1]) * (1 - COST) ** 2 - 1
            out.append((w.index[start], w.index[end], float(ret), end - start + 1))
            start = None
    return out


def main():
    spy = yahoo("SPY", adjust=True)["Close"]
    calm, _ = calm_prob(np.log(spy).diff().dropna())
    vix = yahoo("^VIX")["Close"]
    nq = yahoo("NQ=F", start="2007-06-01")["Close"]
    spy_tr = yahoo("SPY", start="2007-06-01", adjust=True)["Close"]
    rf_all = yahoo("^IRX", start="2007-06-01")["Close"] / 100 / 252
    idx = nq.loc["2008-01-02":].index.intersection(spy_tr.index)
    r_nq = nq.pct_change().reindex(idx).fillna(0)
    pc = calm.reindex(nq.index).ffill().shift(1).reindex(idx)
    vprev = vix.reindex(nq.index).ffill().shift(1).reindex(idx)
    rf = rf_all.reindex(idx).ffill().fillna(0)
    spy_ex = spy_tr.pct_change().reindex(idx).fillna(0) - rf
    W = {"HMM switch": (pc > 0.5).astype(float), "VIX switch (VIX < 25)": (vprev < 25).astype(float), "Buy and hold NQ": pd.Series(1.0, index=idx)}
    res = {}
    for name, w in W.items():
        r = w * r_nq - COST * w.diff().abs().fillna(0)
        for per, (a, b) in PERIODS.items():
            ww, rr = w.loc[a:b], r.loc[a:b]
            st = acct_stats(rr, spy_ex.loc[rr.index], rf.loc[rr.index])
            tr = runs(ww, r_nq.loc[a:b])
            rets = np.array([t[2] for t in tr]) if tr else np.array([])
            days = np.array([t[3] for t in tr]) if tr else np.array([])
            m = (1 + rr).resample("ME").prod() - 1
            y = (1 + rr).resample("YE").prod() - 1
            res[f"{per}|{name}"] = {
                "trades": len(tr), "trades_per_yr": round(len(tr) / (len(rr) / 252), 1),
                "win_rate_pct": round(float((rets > 0).mean() * 100), 1) if len(rets) else None,
                "avg_trade_pct": round(float(rets.mean() * 100), 2) if len(rets) else None,
                "median_trade_pct": round(float(np.median(rets) * 100), 2) if len(rets) else None,
                "avg_win_pct": round(float(rets[rets > 0].mean() * 100), 2) if (rets > 0).any() else None,
                "avg_loss_pct": round(float(rets[rets <= 0].mean() * 100), 2) if (rets <= 0).any() else None,
                "best_pct": round(float(rets.max() * 100), 2) if len(rets) else None,
                "worst_pct": round(float(rets.min() * 100), 2) if len(rets) else None,
                "avg_days": round(float(days.mean()), 1) if len(days) else None,
                "median_days": float(np.median(days)) if len(days) else None,
                "up_days_pct": round(float((rr[ww > 0] > 0).mean() * 100), 1),
                "up_months_pct": round(float((m > 0).mean() * 100), 1),
                "up_years": f"{int((y > 0).sum())}/{len(y)}",
                **{k: st[k] for k in ("cagr_pct", "vol_pct", "sharpe", "max_dd_pct", "beta", "alpha_pct_yr", "alpha_t", "corr")},
                "in_market_pct": round(float(ww.mean() * 100), 1)}
    (ROOT / "results_markov_trades.json").write_text(json.dumps(res, indent=1, default=str))
    L = ["# Test 16 follow-up - trade-level stats (NQ, with 0.02% costs; trade = one continuous stretch in the market)", "",
         "| Period | Version | Trades | Per yr | Win rate | Avg trade | Median | Avg win | Avg loss | Best | Worst | Avg days | Up months | Up years | Return/yr | Vol/yr | Sharpe | Worst fall | Beta | Corr | In market |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for k, v in res.items():
        p, n = k.split("|")
        L.append(f"| {p} | {n} | {v['trades']} | {v['trades_per_yr']} | {v['win_rate_pct']}% | {v['avg_trade_pct']}% | {v['median_trade_pct']}% | {v['avg_win_pct']}% | {v['avg_loss_pct']}% | "
                 f"{v['best_pct']}% | {v['worst_pct']}% | {v['avg_days']} | {v['up_months_pct']}% | {v['up_years']} | {v['cagr_pct']}% | {v['vol_pct']}% | {v['sharpe']} | {v['max_dd_pct']}% | {v['beta']} | {v['corr']} | {v['in_market_pct']}% |")
    (ROOT / "results_markov_trades.md").write_text("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()
