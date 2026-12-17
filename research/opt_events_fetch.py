"""Tests 24 + 25 data (rules: claude/vol-crush-e-bandas-semanais-teste-pre-registo.md). Runs in GitHub Actions next to the
Theta Terminal. Only derived numbers are saved; raw quotes are never written.
  python opt_events_fetch.py prices     -> data/optev/prices_<SYM>.csv (Yahoo daily OHLC) + earnings_dates.csv
  python opt_events_fetch.py weekly     -> data/optev/weekly_atm.csv   (ATM implied vol at each week's last close)
  python opt_events_fetch.py earnings   -> data/optev/earnings.csv     (ATM straddle around each earnings date)
Resumable: rows already in the output files are skipped."""
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone

import numpy as np
import pandas as pd

ROOT = __import__("pathlib").Path(__file__).resolve().parent
D = ROOT / "data" / "optev"
WEEKLY_SYMS = ["SPY", "QQQ", "GLD", "USO", "AAPL", "MSFT", "GOOGL", "AMZN", "META", "NVDA", "TSLA"]
EARN_SYMS = ["AAPL", "MSFT", "GOOGL", "AMZN", "META", "NVDA", "TSLA", "NFLX", "AMD", "AVGO"]
START = pd.Timestamp("2016-01-01")
COMM = 0.65


def root(sym, d):
    return "FB" if sym == "META" and pd.Timestamp(d) < pd.Timestamp("2022-06-09") else sym


# ------------------------------------------------------------------ Yahoo
def prices():
    import yfinance as yf
    D.mkdir(parents=True, exist_ok=True)
    for s in sorted(set(WEEKLY_SYMS + EARN_SYMS)):
        h = yf.Ticker(s).history(start="2014-06-01", interval="1d", auto_adjust=False)
        h.index = pd.to_datetime(h.index).tz_localize(None).normalize()
        h[["Open", "High", "Low", "Close"]].dropna().to_csv(D / f"prices_{s}.csv")
        print(s, len(h))
    rows = []
    for s in EARN_SYMS:
        try:
            e = yf.Ticker(s).get_earnings_dates(limit=100)
        except Exception as ex:
            print("earnings dates failed", s, ex)
            continue
        for ts in e.index:
            t = pd.Timestamp(ts)
            t = t.tz_convert("America/New_York") if t.tzinfo else t
            hm = t.hour + t.minute / 60
            when = "amc" if hm >= 12 else ("bmo" if 0 < hm < 9.5 else "unknown")
            rows.append({"symbol": s, "date": t.strftime("%Y-%m-%d"), "time": t.strftime("%H:%M"), "when": when})
    pd.DataFrame(rows).drop_duplicates().to_csv(D / "earnings_dates.csv", index=False)
    print("earnings dates", len(rows))


# ------------------------------------------------------------------ ThetaData helpers
def tf():
    import theta_fetch
    return theta_fetch


def expirations(sym):
    x = tf().get("option/list/expirations", symbol=sym)
    if x.empty:
        return []
    col = [c for c in x.columns if "exp" in c.lower()] or [x.columns[0]]
    return sorted(pd.to_datetime(x[col[0]].astype(str).str.replace("-", "").str[:8], format="%Y%m%d").unique())


def chain(sym, d, exp):
    t = tf()
    q = t.norm(t.get("option/history/eod", symbol=sym, expiration=pd.Timestamp(exp).strftime("%Y%m%d"),
                     start_date=pd.Timestamp(d).strftime("%Y%m%d"), end_date=pd.Timestamp(d).strftime("%Y%m%d")))
    if q.empty or not {"strike", "right", "bid", "ask"}.issubset(q.columns):
        return None
    q = q[(q.bid > 0) & (q.ask > 0) & (q.ask >= q.bid)]
    c = q[q.right == "C"].set_index("strike")[["bid", "ask"]]
    p = q[q.right == "P"].set_index("strike")[["bid", "ask"]]
    j = c.join(p, lsuffix="_c", rsuffix="_p", how="inner")
    if j.empty:
        return None
    j["cm"], j["pm"] = (j.bid_c + j.ask_c) / 2, (j.bid_p + j.ask_p) / 2
    return j


def atm(j, T):
    """ATM strike = smallest |call mid - put mid|; price from put-call parity; implied vol from both legs."""
    k = (j.cm - j.pm).abs().idxmin()
    r = j.loc[k]
    S = float(k + r.cm - r.pm)
    t = tf()
    ivc = t.implied_vol(np.array([r.cm]), S, np.array([float(k)]), np.array([T]), np.array([True]))[0]
    ivp = t.implied_vol(np.array([r.pm]), S, np.array([float(k)]), np.array([T]), np.array([False]))[0]
    iv = np.nanmean([ivc, ivp])
    return float(k), S, float(iv), r


# ------------------------------------------------------------------ weekly (Test 25)
def weekly(hours):
    out = D / "weekly_atm.csv"
    done = set(map(tuple, pd.read_csv(out)[["symbol", "date"]].values)) if out.exists() else set()
    cal = pd.read_csv(D / "prices_SPY.csv", index_col=0, parse_dates=True).index
    cal = cal[(cal >= START) & (cal < pd.Timestamp(datetime.now(timezone.utc).date()))]
    wk_end = pd.Series(cal, index=cal).groupby([cal.isocalendar().year.values, cal.isocalendar().week.values]).max().tolist()
    jobs = []
    for s in WEEKLY_SYMS:
        exps = {r: expirations(r) for r in {root(s, START), root(s, "2026-01-01")}}
        for d in wk_end:
            if (s, d.strftime("%Y-%m-%d")) in done:
                continue
            ex = [e for e in exps[root(s, d)] if 4 <= (e - d).days <= 12]
            if ex:
                jobs.append((s, d, ex[0]))
    print(f"weekly: {len(done)} done, {len(jobs)} to go", flush=True)
    t_end = time.time() + hours * 3600

    def one(job):
        s, d, e = job
        try:
            j = chain(root(s, d), d, e)
            if j is None:
                return None
            T = ((e - d).days + 0.25) / 365.0
            k, S, iv, r = atm(j, T)
            return {"symbol": s, "date": d.strftime("%Y-%m-%d"), "expiry": e.strftime("%Y-%m-%d"), "S_parity": round(S, 4),
                    "strike": k, "iv": round(iv, 5), "sd_pct": round(iv * np.sqrt(T) * 100, 4),
                    "straddle_pct": round((r.cm + r.pm) / S * 100, 4),
                    "spread_pct": round((r.ask_c - r.bid_c + r.ask_p - r.bid_p) / S * 100, 4)}
        except Exception as ex:
            print(s, d.date(), str(ex)[:120], file=sys.stderr)
            return None
    n = 0
    with ThreadPoolExecutor(3) as pool:
        for i in range(0, len(jobs), 60):
            if time.time() > t_end:
                break
            rows = [r for r in pool.map(one, jobs[i:i + 60]) if r]
            if rows:
                pd.DataFrame(rows).to_csv(out, mode="a", header=not out.exists(), index=False)
                n += len(rows)
            print(f"  weekly {i + 60}/{len(jobs)} jobs, {n} rows", flush=True)


# ------------------------------------------------------------------ earnings (Test 24)
def earnings():
    out = D / "earnings.csv"
    ev = pd.read_csv(D / "earnings_dates.csv")
    ev["date"] = pd.to_datetime(ev["date"])
    ev = ev[(ev.date >= START) & (ev.date < pd.Timestamp(datetime.now(timezone.utc).date()))]
    rows, skipped = [], {"unknown_time": int((ev.when == "unknown").sum())}
    for s, g in ev[ev.when != "unknown"].groupby("symbol"):
        cal = pd.read_csv(D / f"prices_{s}.csv", index_col=0, parse_dates=True).index
        exps = {r: expirations(r) for r in {root(s, START), root(s, "2026-01-01")}}
        for _, e in g.iterrows():
            d = e.date
            if e.when == "amc":
                if d not in cal:
                    continue
                i = cal.get_loc(d); d0, d1 = d, (cal[i + 1] if i + 1 < len(cal) else None)
            else:
                if d not in cal:
                    continue
                i = cal.get_loc(d); d0, d1 = (cal[i - 1] if i > 0 else None), d
            if d0 is None or d1 is None:
                continue
            rt = root(s, d0)
            ex = [x for x in exps[rt] if x > d1 and (x - d1).days <= 30]
            if not ex:
                skipped["no_expiry"] = skipped.get("no_expiry", 0) + 1
                continue
            x = ex[0]
            try:
                j0, j1 = chain(rt, d0, x), chain(rt, d1, x)
                if j0 is None or j1 is None:
                    skipped["no_quotes"] = skipped.get("no_quotes", 0) + 1
                    continue
                T0, T1 = ((x - d0).days + 0.25) / 365, ((x - d1).days + 0.25) / 365
                k, S0, iv0, r0 = atm(j0, T0)
                _, S1, iv1x, _ = atm(j1, T1)
                if k not in j1.index:
                    skipped["strike_missing_after"] = skipped.get("strike_missing_after", 0) + 1
                    continue
                r1 = j1.loc[k]
                t = tf()
                iv1 = np.nanmean([t.implied_vol(np.array([r1.cm]), S1, np.array([k]), np.array([T1]), np.array([True]))[0],
                                  t.implied_vol(np.array([r1.pm]), S1, np.array([k]), np.array([T1]), np.array([False]))[0]])
                credit_bid, credit_mid = r0.bid_c + r0.bid_p, r0.cm + r0.pm
                debit_ask, debit_mid = r1.ask_c + r1.ask_p, r1.cm + r1.pm
                comm = 4 * COMM / 100          # 2 legs x 2 sides, per share
                rows.append({"symbol": s, "report": d.strftime("%Y-%m-%d"), "when": e.when, "entry": d0.strftime("%Y-%m-%d"),
                             "exit": d1.strftime("%Y-%m-%d"), "expiry": x.strftime("%Y-%m-%d"), "S0": round(S0, 4), "S1": round(S1, 4),
                             "implied_move_pct": round(credit_mid / S0 * 100, 4), "actual_move_pct": round(abs(S1 / S0 - 1) * 100, 4),
                             "iv_before": round(iv0, 4), "iv_after": round(float(iv1), 4),
                             "pnl_pct": round((credit_bid - debit_ask - comm) / S0 * 100, 4),
                             "pnl_mid_pct": round((credit_mid - debit_mid) / S0 * 100, 4),
                             "pnl_of_premium_pct": round((credit_bid - debit_ask - comm) / credit_mid * 100, 2),
                             "spread_entry_pct": round((credit_mid - credit_bid) / S0 * 100, 4)})
            except Exception as ex2:
                print(s, d.date(), str(ex2)[:120], file=sys.stderr)
        print(s, "events so far", len(rows), flush=True)
    pd.DataFrame(rows).to_csv(out, index=False)
    print("earnings rows", len(rows), "skipped", skipped)
    (D / "earnings_skipped.txt").write_text(str(skipped))


if __name__ == "__main__":
    m = sys.argv[1]
    prices() if m == "prices" else earnings() if m == "earnings" else weekly(float(sys.argv[2]) if len(sys.argv) > 2 else 5)
