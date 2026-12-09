"""Gotobi USDJPY strategy (Test 18) - live paper record for the site, same rules as mt5/GotobiUSDJPY.mq5.

Rules: on gotobi days (calendar day 5, 10, 15, 20, 25, 30 and the last day of February; if that is not a Japanese
business day - weekend, Japanese holiday, 31 Dec-3 Jan - the previous business day) sell USDJPY at 00:55 UTC
(09:55 Tokyo, the Tokyo fix), stop 12 pips above, buy back at 01:30 UTC (10:30 Tokyo).

Each snapshot: Yahoo's 5-minute USDJPY bars (JPY=X, mid prices) -> paper trades since config "gotobi.start".
Yahoo has no bid/ask, so each paper trade pays a typical spread (config spread_pips), 0.2-pip slippage and the
0.7-pip commission, as in the backtest. Closed trades are kept in data/gotobi_live.csv. Writes docs/GOTOBI_signal.json
(with the backtest from research/data/gotobi_days.csv) and docs/COMBO_backtest.json (research/results_combo_v2.json).
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

PIP, STOP, SLIP, COMM = 0.01, 12.0, 0.2, 0.7
RISK_PIPS = STOP + SLIP + COMM                    # what one R costs, in pips (the backtest's sizing)
ENTRY_MIN, EXIT_MIN = 55, 90                      # 00:55 and 01:30 UTC
ROOT = Path(__file__).resolve().parent

# Japanese national holidays 2004-2035, the same table as the MT5 robot
JP_HOL = {
    20040101, 20040112, 20040211, 20040320, 20040429, 20040503, 20040504, 20040505, 20040719, 20040920,
    20040923, 20041011, 20041103, 20041123, 20041223, 20050101, 20050110, 20050211, 20050320, 20050321,
    20050429, 20050503, 20050504, 20050505, 20050718, 20050919, 20050923, 20051010, 20051103, 20051123,
    20051223, 20060101, 20060102, 20060109, 20060211, 20060321, 20060429, 20060503, 20060504, 20060505,
    20060717, 20060918, 20060923, 20061009, 20061103, 20061123, 20061223, 20070101, 20070108, 20070211,
    20070212, 20070321, 20070429, 20070430, 20070503, 20070504, 20070505, 20070716, 20070917, 20070923,
    20070924, 20071008, 20071103, 20071123, 20071223, 20071224, 20080101, 20080114, 20080211, 20080320,
    20080429, 20080503, 20080504, 20080505, 20080506, 20080721, 20080915, 20080923, 20081013, 20081103,
    20081123, 20081124, 20081223, 20090101, 20090112, 20090211, 20090320, 20090429, 20090503, 20090504,
    20090505, 20090506, 20090720, 20090921, 20090922, 20090923, 20091012, 20091103, 20091123, 20091223,
    20100101, 20100111, 20100211, 20100321, 20100322, 20100429, 20100503, 20100504, 20100505, 20100719,
    20100920, 20100923, 20101011, 20101103, 20101123, 20101223, 20110101, 20110110, 20110211, 20110321,
    20110429, 20110503, 20110504, 20110505, 20110718, 20110919, 20110923, 20111010, 20111103, 20111123,
    20111223, 20120101, 20120102, 20120109, 20120211, 20120320, 20120429, 20120430, 20120503, 20120504,
    20120505, 20120716, 20120917, 20120922, 20121008, 20121103, 20121123, 20121223, 20121224, 20130101,
    20130114, 20130211, 20130320, 20130429, 20130503, 20130504, 20130505, 20130506, 20130715, 20130916,
    20130923, 20131014, 20131103, 20131104, 20131123, 20131223, 20140101, 20140113, 20140211, 20140321,
    20140429, 20140503, 20140504, 20140505, 20140506, 20140721, 20140915, 20140923, 20141013, 20141103,
    20141123, 20141124, 20141223, 20150101, 20150112, 20150211, 20150321, 20150429, 20150503, 20150504,
    20150505, 20150506, 20150720, 20150921, 20150922, 20150923, 20151012, 20151103, 20151123, 20151223,
    20160101, 20160111, 20160211, 20160320, 20160321, 20160429, 20160503, 20160504, 20160505, 20160718,
    20160811, 20160919, 20160922, 20161010, 20161103, 20161123, 20161223, 20170101, 20170102, 20170109,
    20170211, 20170320, 20170429, 20170503, 20170504, 20170505, 20170717, 20170811, 20170918, 20170923,
    20171009, 20171103, 20171123, 20171223, 20180101, 20180108, 20180211, 20180212, 20180321, 20180429,
    20180430, 20180503, 20180504, 20180505, 20180716, 20180811, 20180917, 20180923, 20180924, 20181008,
    20181103, 20181123, 20181223, 20181224, 20190101, 20190114, 20190211, 20190321, 20190429, 20190430,
    20190501, 20190502, 20190503, 20190504, 20190505, 20190506, 20190715, 20190811, 20190812, 20190916,
    20190923, 20191014, 20191022, 20191103, 20191104, 20191123, 20200101, 20200113, 20200211, 20200223,
    20200224, 20200320, 20200429, 20200503, 20200504, 20200505, 20200506, 20200723, 20200724, 20200810,
    20200921, 20200922, 20201103, 20201123, 20210101, 20210111, 20210211, 20210223, 20210320, 20210429,
    20210503, 20210504, 20210505, 20210722, 20210723, 20210808, 20210809, 20210920, 20210923, 20211103,
    20211123, 20220101, 20220110, 20220211, 20220223, 20220321, 20220429, 20220503, 20220504, 20220505,
    20220718, 20220811, 20220919, 20220923, 20221010, 20221103, 20221123, 20230101, 20230102, 20230109,
    20230211, 20230223, 20230321, 20230429, 20230503, 20230504, 20230505, 20230717, 20230811, 20230918,
    20230923, 20231009, 20231103, 20231123, 20240101, 20240108, 20240211, 20240212, 20240223, 20240320,
    20240429, 20240503, 20240504, 20240505, 20240506, 20240715, 20240811, 20240812, 20240916, 20240922,
    20240923, 20241014, 20241103, 20241104, 20241123, 20250101, 20250113, 20250211, 20250223, 20250224,
    20250320, 20250429, 20250503, 20250504, 20250505, 20250506, 20250721, 20250811, 20250915, 20250923,
    20251013, 20251103, 20251123, 20251124, 20260101, 20260112, 20260211, 20260223, 20260320, 20260429,
    20260503, 20260504, 20260505, 20260506, 20260720, 20260811, 20260921, 20260922, 20260923, 20261012,
    20261103, 20261123, 20270101, 20270111, 20270211, 20270223, 20270321, 20270322, 20270429, 20270503,
    20270504, 20270505, 20270719, 20270811, 20270920, 20270923, 20271011, 20271103, 20271123, 20280101,
    20280110, 20280211, 20280223, 20280320, 20280429, 20280503, 20280504, 20280505, 20280717, 20280811,
    20280918, 20280922, 20281009, 20281103, 20281123, 20290101, 20290108, 20290211, 20290212, 20290223,
    20290320, 20290429, 20290430, 20290503, 20290504, 20290505, 20290716, 20290811, 20290917, 20290923,
    20290924, 20291008, 20291103, 20291123, 20300101, 20300114, 20300211, 20300223, 20300320, 20300429,
    20300503, 20300504, 20300505, 20300506, 20300715, 20300811, 20300812, 20300916, 20300923, 20301014,
    20301103, 20301104, 20301123, 20310101, 20310113, 20310211, 20310223, 20310224, 20310321, 20310429,
    20310503, 20310504, 20310505, 20310506, 20310721, 20310811, 20310915, 20310923, 20311013, 20311103,
    20311123, 20311124, 20320101, 20320112, 20320211, 20320223, 20320320, 20320429, 20320503, 20320504,
    20320505, 20320719, 20320811, 20320920, 20320921, 20320922, 20321011, 20321103, 20321123, 20330101,
    20330110, 20330211, 20330223, 20330320, 20330321, 20330429, 20330503, 20330504, 20330505, 20330718,
    20330811, 20330919, 20330923, 20331010, 20331103, 20331123, 20340101, 20340102, 20340109, 20340211,
    20340223, 20340320, 20340429, 20340503, 20340504, 20340505, 20340717, 20340811, 20340918, 20340923,
    20341009, 20341103, 20341123, 20350101, 20350108, 20350211, 20350212, 20350223, 20350321, 20350429,
    20350430, 20350503, 20350504, 20350505, 20350716, 20350811, 20350917, 20350923, 20350924, 20351008,
    20351103, 20351123,
}


def jp_business_day(d):
    d = pd.Timestamp(d)
    if d.weekday() >= 5 or (d.month == 12 and d.day == 31) or (d.month == 1 and d.day <= 3):
        return False
    return int(f"{d:%Y%m%d}") not in JP_HOL


def gotobi_days(start, end):
    """All gotobi trade days (UTC dates) between start and end, sorted."""
    start, end = pd.Timestamp(start).normalize(), pd.Timestamp(end).normalize()
    out = set()
    for mo in pd.period_range(start - pd.offsets.MonthBegin(1), end + pd.offsets.MonthEnd(1), freq="M"):
        last = mo.days_in_month
        targets = [5, 10, 15, 20, 25, 30] + ([last] if mo.month == 2 else [])
        for dd in targets:
            if dd > last:
                continue
            d = pd.Timestamp(year=mo.year, month=mo.month, day=dd)
            for _ in range(15):
                if jp_business_day(d):
                    break
                d -= pd.Timedelta(days=1)
            if start <= d <= end:
                out.add(d)
    return sorted(out)


def yahoo_bars(sym="JPY=X"):
    import yfinance as yf
    b = yf.Ticker(sym).history(period="60d", interval="5m")
    b = b[["Open", "High", "Low", "Close"]].rename(columns=str.lower).dropna()
    b.index = pd.to_datetime(b.index).tz_convert("UTC").tz_localize(None)
    now = pd.Timestamp.now(tz="UTC").tz_localize(None)
    return b[(b.index + pd.Timedelta(minutes=5) <= now) & (b.high >= b.low) & (b.close > 0)]


def day_trade(g, cost_pips):
    """g: that day's 5-minute bars 00:55..01:30 UTC (index = bar start). Returns a closed trade, an open one, or None."""
    m = g.index.hour * 60 + g.index.minute
    if not (m == ENTRY_MIN).any():
        return None
    e = float(g.open[m == ENTRY_MIN].iloc[0])
    stop = e + STOP * PIP
    d0 = g.index[0].normalize()
    path = g[(m >= ENTRY_MIN) & (m < EXIT_MIN)]
    for t, r in path.iterrows():
        if r.open >= stop or r.high >= stop:
            fill = max(r.open, stop)
            gross = (e - fill) / PIP
            return {"date": f"{d0:%Y-%m-%d}", "entry": round(e, 3), "exit": round(fill, 3), "t_out": f"{t:%H:%M}", "why": "stop",
                    "gross_pips": round(gross, 1), "pips": round(gross - cost_pips, 1), "R": round((gross - cost_pips) / RISK_PIPS, 3)}
    if (m == EXIT_MIN).any():
        x = float(g.open[m == EXIT_MIN].iloc[0])
        gross = (e - x) / PIP
        return {"date": f"{d0:%Y-%m-%d}", "entry": round(e, 3), "exit": round(x, 3), "t_out": "01:30", "why": "10:30 Tokyo",
                "gross_pips": round(gross, 1), "pips": round(gross - cost_pips, 1), "R": round((gross - cost_pips) / RISK_PIPS, 3)}
    last = path.iloc[-1]
    gross = (e - float(last.close)) / PIP
    return {"open": True, "date": f"{d0:%Y-%m-%d}", "entry": round(e, 3), "stop": round(stop, 3), "last": round(float(last.close), 3),
            "last_time": f"{path.index[-1] + pd.Timedelta(minutes=5):%H:%M}", "pips_now": round(gross - cost_pips, 1),
            "R_now": round((gross - cost_pips) / RISK_PIPS, 3)}


def paper(bars, start, cost_pips):
    closed, pos = [], None
    if bars is None or not len(bars):
        return closed, pos
    for d in gotobi_days(max(pd.Timestamp(start), bars.index[0].normalize()), bars.index[-1]):
        g = bars[(bars.index >= d + pd.Timedelta(minutes=ENTRY_MIN)) & (bars.index <= d + pd.Timedelta(minutes=EXIT_MIN))]
        if not len(g):
            continue
        t = day_trade(g, cost_pips)
        if t is None:
            continue
        if t.get("open"):
            pos = t
        else:
            closed.append(t)
    return closed, pos


def backtest():
    f = ROOT / "research" / "data" / "gotobi_days.csv"
    if not f.exists():
        return None
    g = pd.read_csv(f, parse_dates=["date"])
    g = g[g.gotobi].copy()
    g["R"] = (g.pips - COMM) / RISK_PIPS
    g["yr"] = g.date.dt.year

    def per(x):
        if not len(x):
            return {}
        cum = x.R.cumsum()
        yp = x.groupby("yr").R.sum()
        return {"trades": int(len(x)), "avg_R": round(float(x.R.mean()), 3), "win_pct": round(float((x.R > 0).mean() * 100), 1),
                "profit_factor": round(float(x.R[x.R > 0].sum() / -x.R[x.R < 0].sum()), 2),
                "max_dd_R": round(float((cum - cum.cummax()).min()), 1), "years_positive": f"{int((yp > 0).sum())}/{len(yp)}",
                "avg_pips": round(float(x.pips.mean() - COMM), 2)}

    def account(x, risk=0.0175):
        eq, curve = 10000.0, []
        for r in x.itertuples():
            eq *= 1 + risk * r.R
            curve.append(eq)
        s = pd.Series(curve, index=x.date.values)
        yrs = (x.date.iloc[-1] - x.date.iloc[0]).days / 365.25
        return {"start": 10000.0, "end": round(float(eq), 2), "return_yr_pct": round(((eq / 10000) ** (1 / yrs) - 1) * 100, 1),
                "worst_fall_pct": round(float((s / s.cummax() - 1).min() * 100), 1), "from": f"{x.date.iloc[0]:%Y-%m-%d}", "risk_pct": round(risk * 100, 2)}

    by = g.groupby("yr").agg(R=("R", "sum"), trades=("R", "size")).reset_index()
    return {"data": "Dukascopy USDJPY 1-minute bid and ask", "costs": "real spread + 0.2-pip slippage + 0.7-pip commission",
            "periods": {"2004-11": per(g[g.yr <= 2011]), "2012-19": per(g[(g.yr >= 2012) & (g.yr <= 2019)]),
                        "2020-26": per(g[g.yr >= 2020]), "all": per(g)},
            "by_year": [{"year": str(int(r.yr)), "R": round(float(r.R), 1), "trades": int(r.trades)} for r in by.itertuples()],
            "account": account(g), "account_2012": account(g[g.date >= "2012-02-08"]),
            "trades": [{"date": f"{r.date:%Y-%m-%d}", "pips": round(float(r.pips - COMM), 1), "stopped": bool(r.stopped),
                        "spread": round(float(r.spread), 1), "R": round(float(r.R), 3)} for r in g.tail(300).itertuples()]}


def write_combo(docs):
    f = ROOT / "research" / "results_combo_v2.json"
    if not f.exists():
        return
    R = json.loads(f.read_text())
    keep = ["final", "return_yr_pct", "vol_pct", "sharpe", "sharpe_after_cash", "worst_fall_pct", "worst_fall_date", "longest_underwater_days",
            "beta_SPY", "alpha_yr_pct_SPY", "alpha_t_SPY", "trades", "win_pct", "ev_R", "months_positive_pct", "years_positive", "years", "by_strategy_usd"]
    out = {"settings": R["settings"], "corr": R["corr_momentum_gotobi_daily"], "period": "8 Feb 2012 - 27 Nov 2026",
           "stats": {k: {x: v.get(x) for x in keep} for k, v in R["stats"].items() if k != "Gotobi alone, 2004\u201326"},
           "bench": R["bench"]}
    (docs / "COMBO_backtest.json").write_text(json.dumps(out, separators=(",", ":"), default=str))


def run(docs: Path, data: Path, cfg: dict, bars=None):
    cfg = cfg or {}
    start = pd.Timestamp(cfg.get("start", "2026-12-01"))
    cost_pips = cfg.get("spread_pips", 0.4) + SLIP + COMM
    if bars is None:
        bars = yahoo_bars(cfg.get("yahoo", "JPY=X"))
    closed, pos = paper(bars, start, cost_pips)
    store = data / "gotobi_live.csv"
    old = pd.read_csv(store).to_dict("records") if store.exists() else []
    seen = {t["date"] for t in closed}
    allc = sorted([t for t in old if t["date"] not in seen and t["date"] >= f"{start:%Y-%m-%d}"] + closed, key=lambda t: t["date"])
    if allc:
        pd.DataFrame(allc).to_csv(store, index=False)
    now = pd.Timestamp.now(tz="UTC").tz_localize(None)
    nxt = [d for d in gotobi_days(now.normalize(), now + pd.Timedelta(days=75)) if d + pd.Timedelta(minutes=EXIT_MIN) > now][:8]
    last = None if bars is None or not len(bars) else {"time": f"{bars.index[-1] + pd.Timedelta(minutes=5):%Y-%m-%d %H:%M}", "price": round(float(bars.close.iloc[-1]), 3)}
    out = {"name": cfg.get("name", "Gotobi USDJPY"), "start": f"{start:%Y-%m-%d}", "updated": pd.Timestamp.now(tz="UTC").isoformat(),
           "source": cfg.get("yahoo", "JPY=X"), "risk_pct": cfg.get("risk_pct", 1.75), "stop_pips": STOP, "risk_pips": RISK_PIPS,
           "spread_pips": cfg.get("spread_pips", 0.4), "cost_pips": round(cost_pips, 2), "eurusd": cfg.get("eurusd", 1.16),
           "next_days": [f"{d:%Y-%m-%d}" for d in nxt], "last": last, "position": pos, "closed": allc, "backtest": backtest()}
    (docs / "GOTOBI_signal.json").write_text(json.dumps(out, separators=(",", ":"), default=str))
    write_combo(docs)
    print(f"  gotobi: {'short now' if pos else 'flat'}, {len(allc)} closed paper trade(s), next {out['next_days'][:1]}")
    return out
