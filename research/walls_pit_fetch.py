"""Test 13 data: point-in-time walls and dealer gamma (rules: claude/walls-pit-teste-pre-registo.md).

Same definitions as putwall_fetch.py (walls) and theta_fetch.py (gamma at the low/close/high, flip), with ONE change:
the implied vols come from the PREVIOUS day's end-of-day option quotes (priced against the previous close), so every
input is known before day d opens. Open interest is day d's start-of-day figure, as before.
Only derived numbers are saved (research/data/walls_pit.csv); raw data is never written. Resumable.

  python research/walls_pit_fetch.py probe              # earliest date the plan serves (no data printed)
  python research/walls_pit_fetch.py fetch --hours 5    # 2018-11-19 onwards (or --start YYYY-MM-DD)
"""
import argparse
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

import numpy as np
import pandas as pd
import yfinance as yf

import theta_fetch as tf

OUT = tf.ROOT / "data" / "walls_pit.csv"
COLS = ["date", "spy_open", "spy_low", "spy_high", "spy_close", "prev_close", "put_wall", "call_wall",
        "gex_close", "gex_low", "gex_high", "flip", "n_iv_prev", "n_iv_missing"]
KEY = ["expiration", "strike", "right"]


def mid(df):
    bid, ask = df.get("bid", pd.Series(0, index=df.index)), df.get("ask", pd.Series(0, index=df.index))
    return np.where((bid > 0) & (ask > 0), (bid + ask) / 2, df.get("close", np.nan))


def prev_iv(eod_prev, d_prev, S_prev):
    """Implied vol per contract from the previous day's end-of-day quotes, priced against the previous close."""
    e = eod_prev.copy()
    e["px"] = mid(e)
    e["T"] = (e["expiration"] - pd.Timestamp(d_prev)).dt.days / 365.0
    e = e[(e["T"] > 0) & (e["px"] > 0)]
    e["iv"] = tf.implied_vol(e["px"].to_numpy(float), S_prev, e["strike"].to_numpy(float), e["T"].to_numpy(float),
                             (e["right"] == "C").to_numpy())
    return e[KEY + ["iv"]].dropna()


def wall(df, d, S0, side):
    """As putwall_fetch.wall, but with the vols already attached (column iv)."""
    if side == "call":
        x = df[(df["right"] == "C") & (df["strike"] >= S0) & (df["strike"] <= S0 * 1.05)].copy()
    else:
        x = df[(df["right"] == "P") & (df["strike"] >= S0 * 0.95) & (df["strike"] <= S0)].copy()
    x["T"] = ((x["expiration"] - pd.Timestamp(d)).dt.days.clip(lower=0) + 0.25) / 365.0
    x = x[x["oi"] > 0]
    if x.empty:
        return None
    x["g"] = tf.gamma(S0, x["strike"].to_numpy(float), x["T"].to_numpy(float), x["iv"].to_numpy(float)) * x["oi"]
    return float(x.groupby("strike")["g"].sum().idxmax())


def day(d, d_prev, S_prev, o, lo, hi, cl):
    oi = tf.norm(tf.get("option/history/open_interest", symbol="SPY", expiration="*", date=d.strftime("%Y%m%d")))
    ep = tf.norm(tf.get("option/history/eod", symbol="SPY", expiration="*",
                        start_date=d_prev.strftime("%Y%m%d"), end_date=d_prev.strftime("%Y%m%d")))
    if oi.empty or ep.empty:
        return None
    iv = prev_iv(ep, d_prev, S_prev)
    df = oi[KEY + ["oi"]].merge(iv, on=KEY, how="left")
    miss = int(df["iv"].isna().sum())
    med = float(np.nanmedian(df["iv"])) if df["iv"].notna().any() else 0.2
    df["iv"] = df["iv"].fillna(med)
    pw, cw = wall(df, d, S_prev, "put"), wall(df, d, S_prev, "call")
    # dealer gamma as theta_fetch.spy_day: options expiring today excluded, T in whole days from d
    g = df.copy()
    g["T"] = (g["expiration"] - pd.Timestamp(d)).dt.days / 365.0
    g = g[(g["T"] > 0) & (g["oi"] > 0)]
    K, T, v, n, sign = (g["strike"].to_numpy(float), g["T"].to_numpy(float), g["iv"].to_numpy(float),
                        g["oi"].to_numpy(float), np.where(g["right"] == "C", 1.0, -1.0))
    grid = np.linspace(S_prev * 0.9, S_prev * 1.1, 81)
    prof = np.array([tf.net_gex(x, K, T, v, n, sign) for x in grid])
    flip = None
    for i in range(len(grid) - 1):
        if prof[i] < 0 <= prof[i + 1] or prof[i] >= 0 > prof[i + 1]:
            f = float(grid[i] + (grid[i + 1] - grid[i]) * (-prof[i]) / (prof[i + 1] - prof[i]))
            if flip is None or abs(f - S_prev) < abs(flip - S_prev):
                flip = f
    return {"spy_open": o, "spy_low": lo, "spy_high": hi, "spy_close": cl, "prev_close": S_prev, "put_wall": pw,
            "call_wall": cw, "gex_close": tf.net_gex(cl, K, T, v, n, sign), "gex_low": tf.net_gex(lo, K, T, v, n, sign),
            "gex_high": tf.net_gex(hi, K, T, v, n, sign), "flip": flip, "n_iv_prev": int(len(iv)), "n_iv_missing": miss}


def prices(start):
    h = yf.Ticker("SPY").history(start=start - timedelta(days=10), interval="1d", auto_adjust=False)
    h.index = pd.to_datetime(h.index).tz_localize(None).normalize()
    return h[["Open", "Low", "High", "Close"]]


def probe():
    """Earliest year the plan serves SPY end-of-day quotes and open interest. Prints row counts only."""
    for y in (2012, 2014, 2016, 2017, 2018):
        ds = f"{y}0605"
        for name, path, kw in (("eod", "option/history/eod", dict(start_date=ds, end_date=ds)),
                               ("open interest", "option/history/open_interest", dict(date=ds))):
            try:
                n = len(tf.get(path, symbol="SPY", expiration="*", **kw))
                print(f"{y} {name}: {n} rows")
            except Exception as e:
                print(f"{y} {name}: FAILED {str(e)[:120]}")


def fetch(hours, start, end):
    t_end = time.time() + hours * 3600
    done = set(pd.read_csv(OUT)["date"]) if OUT.exists() else set()
    px = prices(start)
    idx = list(px.index)
    today = datetime.now(timezone.utc).date()
    todo = [(t, idx[i - 1]) for i, t in enumerate(idx) if i > 0 and start <= t.date() <= end and t.date() < today
            and t.strftime("%Y-%m-%d") not in done]
    print(f"{len(done)} days done, {len(todo)} to go ({start} -> {end})")

    def one(a):
        t, tp = a
        try:
            r = day(t.date(), tp.date(), float(px.at[tp, "Close"]), *(float(px.at[t, c]) for c in ("Open", "Low", "High", "Close")))
            return t, r, None if r else "no data"
        except Exception as e:
            return t, None, str(e)[:150]

    n = 0
    with ThreadPoolExecutor(3) as ex:
        for i in range(0, len(todo), 30):
            if time.time() > t_end:
                break
            for t, r, err in ex.map(one, todo[i:i + 30]):
                if err:
                    print(f"{t.date()}: {err}", file=sys.stderr)
                    continue
                pd.DataFrame([{"date": t.strftime("%Y-%m-%d"), **r}], columns=COLS).to_csv(OUT, mode="a", header=not OUT.exists(), index=False)
                n += 1
            print(f"  {n} days this run")
    left = len(todo) - n
    print(f"done this run: {n}; left: {left}")
    (tf.ROOT / "data" / "remaining.txt").write_text(str(max(left, 0) if n else 0))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["probe", "fetch"])
    ap.add_argument("--hours", type=float, default=5.0)
    ap.add_argument("--start", default="2018-11-19")
    ap.add_argument("--end", default="2099-12-31")
    a = ap.parse_args()
    probe() if a.mode == "probe" else fetch(a.hours, date.fromisoformat(a.start), date.fromisoformat(a.end))
