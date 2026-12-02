"""Descriptive check (not a pre-registered strategy test): what happens to Nasdaq 100 (QQQ, with dividends)
after VIX closes at or above 30? Mar 1999 -> latest. Signal acts from the next close."""
import json

import numpy as np
import pandas as pd

from backtest import ROOT

H = {"1 month": 21, "3 months": 63, "6 months": 126, "12 months": 252}


def yahoo(sym, adjust=False):
    import yfinance as yf
    h = yf.Ticker(sym).history(start="1999-03-10", interval="1d", auto_adjust=adjust)
    h.index = pd.to_datetime(h.index).tz_localize(None).normalize()
    return h[~h.index.duplicated()]


def fwd(px, i, n):
    j = min(i + n, len(px) - 1)
    seg = px[i:j + 1]
    return seg[-1] / seg[0] - 1, (seg / np.maximum.accumulate(seg) - 1).min(), seg.min() / seg[0] - 1


def main():
    q = yahoo("QQQ", adjust=True)["Close"]
    v = yahoo("^VIX")["Close"].reindex(q.index).ffill()
    px = q.to_numpy()
    n = len(px)
    above = (v >= 30).to_numpy()
    # first close at/above 30 after 20+ trading days below 30 = a new "fear episode"
    first = [i for i in range(20, n) if above[i] and not above[i - 20:i].any()]
    res = {"episodes": [], "summary": {}}
    for i in first:
        e = {"date": str(q.index[i].date()), "vix": round(float(v.iloc[i]), 1)}
        for lab, h in H.items():
            if i + h < n:
                r, dd, low = fwd(px, i + 1, h)       # buy at the next close
                e[lab] = round(r * 100, 1)
        if i + 253 < n:
            e["further_fall_12m"] = round(fwd(px, i + 1, 252)[2] * 100, 1)
        res["episodes"].append(e)
    for lab, h in H.items():
        ep = np.array([e[lab] for e in res["episodes"] if lab in e])
        allr = np.array([px[i + h] / px[i] - 1 for i in range(n - h)]) * 100
        days30 = np.array([px[i + 1 + h] / px[i + 1] - 1 for i in range(n - h - 1) if above[i]]) * 100
        res["summary"][lab] = {"episodes_n": len(ep), "episodes_avg": round(ep.mean(), 1), "episodes_median": round(float(np.median(ep)), 1),
                               "episodes_win_pct": round((ep > 0).mean() * 100), "episodes_worst": round(ep.min(), 1),
                               "all_vix30_days_avg": round(days30.mean(), 1), "all_vix30_days_win_pct": round((days30 > 0).mean() * 100),
                               "any_day_avg": round(allr.mean(), 1), "any_day_win_pct": round((allr > 0).mean() * 100)}
    # two simple ways to use it, vs buy and hold (daily, no costs, cash earns 0)
    r = q.pct_change().fillna(0)
    sig = pd.Series(above, index=q.index)
    hold12 = pd.Series(0.0, index=q.index)
    last = -10**9
    for i in range(n):
        if above[i]:
            last = i
        if 0 < i - last <= 252:
            hold12.iloc[i] = 1.0                 # in QQQ for 12 months after any VIX >= 30 close
    W = {"Buy and hold QQQ": pd.Series(1.0, index=q.index), "Only after VIX>=30, hold 12m": hold12,
         "Hold always, 2x for 12m after VIX>=30": 1 + hold12}
    strat = {}
    for name, w in W.items():
        rr = w.shift(1).fillna(0) * r
        curve = (1 + rr).cumprod()
        yrs = len(rr) / 252
        strat[name] = {"return_yr_pct": round((curve.iloc[-1] ** (1 / yrs) - 1) * 100, 1), "vol_pct": round(rr.std() * np.sqrt(252) * 100, 1),
                       "sharpe_no_rf": round(rr.mean() / rr.std() * np.sqrt(252), 2), "worst_fall_pct": round((curve / curve.cummax() - 1).min() * 100, 1),
                       "in_market_pct": round(float((w > 0).mean() * 100), 1)}
    res["strategies"] = strat
    res["last_day"] = str(q.index[-1].date())
    (ROOT / "results_vix30.json").write_text(json.dumps(res, indent=1))
    L = [f"# Nasdaq 100 (QQQ) after VIX closes >= 30 ({q.index[0].date()} -> {q.index[-1].date()}; buy at the next close)", "",
         "| Horizon | New fear episodes: n / avg / median / win / worst | Every VIX>=30 day: avg / win | Any day: avg / win |", "|---|---|---|---|"]
    for lab, s in res["summary"].items():
        L.append(f"| {lab} | {s['episodes_n']} / {s['episodes_avg']}% / {s['episodes_median']}% / {s['episodes_win_pct']}% / {s['episodes_worst']}% | "
                 f"{s['all_vix30_days_avg']}% / {s['all_vix30_days_win_pct']}% | {s['any_day_avg']}% / {s['any_day_win_pct']}% |")
    L += ["", "## Episodes", "", "| Date | VIX | 1m | 3m | 6m | 12m | Further fall within 12m |", "|---|---|---|---|---|---|---|"]
    for e in res["episodes"]:
        L.append(f"| {e['date']} | {e['vix']} | {e.get('1 month', '')} | {e.get('3 months', '')} | {e.get('6 months', '')} | {e.get('12 months', '')} | {e.get('further_fall_12m', '')} |")
    L += ["", "## Simple uses (daily, no costs, cash earns 0)", "", "| Version | Return/yr | Vol | Sharpe | Worst fall | In market |", "|---|---|---|---|---|---|"]
    for k, s in strat.items():
        L.append(f"| {k} | {s['return_yr_pct']}% | {s['vol_pct']}% | {s['sharpe_no_rf']} | {s['worst_fall_pct']}% | {s['in_market_pct']}% |")
    (ROOT / "results_vix30.md").write_text("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()
