"""Test 14 data: walls from 09:45 option prices + SPY's price after 09:45 (rules: claude/walls945-teste-pre-registo.md).

Walls exactly as gex.strategy_walls (the live robot's definition): gamma x open interest at the PREVIOUS close, puts
95-100% / calls 100-105% of it, options expiring today included, time to 4pm on expiry (at least 1 hour). The only
difference from the live robot: implied vols from ThetaData quotes at 09:45 (priced against SPY at 09:45) instead of
Cboe's ~15-min delayed first reading. SPY's minute prices come from one option's greeks feed (underlying_price).
Only derived numbers are saved (research/data/walls_945.csv). Resumable.

  python research/walls945_fetch.py --hours 5 --start 2016-01-04
"""
import argparse
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

import numpy as np
import pandas as pd

import theta_fetch as tf

OUT = tf.ROOT / "data" / "walls_945.csv"
PIT = tf.ROOT / "data" / "walls_pit.csv"
COLS = ["date", "prev_close", "s945", "open_930", "low_after", "high_after", "close_1600", "put_wall", "call_wall", "n_quotes"]


def years_to_4pm(exp, d):
    secs = ((pd.to_datetime(exp) + pd.Timedelta(hours=16)) - (pd.Timestamp(d) + pd.Timedelta(hours=9, minutes=45))).dt.total_seconds()
    return np.maximum(secs.to_numpy(float), 3600) / (365.0 * 24 * 3600)


def minute_prices(d, q, S_prev):
    """SPY price by minute from the greeks feed of the nearest-expiry call closest to yesterday's close."""
    c = q[(q["right"] == "C") & (q["expiration"] >= pd.Timestamp(d))]
    exp = c["expiration"].min()
    c = c[c["expiration"] == exp]
    k = float(c.iloc[(c["strike"] - S_prev).abs().argsort()[:1]]["strike"].iloc[0])
    g = tf.norm(tf.get("option/history/greeks/first_order", symbol="SPY", expiration=exp.strftime("%Y%m%d"),
                       strike=f"{k:.3f}", right="call", date=d.strftime("%Y%m%d"), interval="1m"))
    if g.empty or "underlying_price" not in g:
        return None
    g["t"] = pd.to_datetime(g.get("underlying_timestamp", g["timestamp"]))
    g = g[(g["underlying_price"] > 0)]
    g = g[(g["t"].dt.hour * 60 + g["t"].dt.minute >= 9 * 60 + 30) & (g["t"].dt.hour * 60 + g["t"].dt.minute <= 16 * 60)]
    return g.set_index("t")["underlying_price"].astype(float)


def day(d, S_prev):
    ds = d.strftime("%Y%m%d")
    q = tf.norm(tf.get("option/at_time/quote", symbol="SPY", expiration="*", start_date=ds, end_date=ds, time_of_day="09:45:00.000"))
    oi = tf.norm(tf.get("option/history/open_interest", symbol="SPY", expiration="*", date=ds))
    if q.empty or oi.empty:
        return None
    px = minute_prices(d, q, S_prev)
    if px is None or px.empty:
        return None
    mins = px.index.hour * 60 + px.index.minute
    after = px[mins >= 9 * 60 + 45]
    if after.empty:
        return None
    S945 = float(after.iloc[0])
    key = ["expiration", "strike", "right"]
    x = q.merge(oi[key + ["oi"]], on=key, how="inner")
    x = x[(x["expiration"] >= pd.Timestamp(d)) & (x["oi"] > 0) & (x["bid"] > 0) & (x["ask"] > 0)].copy()
    x["px"] = (x["bid"] + x["ask"]) / 2
    x["T"] = years_to_4pm(x["expiration"], d)
    x["iv"] = tf.implied_vol(x["px"].to_numpy(float), S945, x["strike"].to_numpy(float), x["T"].to_numpy(float), (x["right"] == "C").to_numpy())
    x = x[x["iv"] > 0.01]
    if x.empty:
        return None
    x["g"] = tf.gamma(S_prev, x["strike"].to_numpy(float), x["T"].to_numpy(float), x["iv"].to_numpy(float)) * x["oi"]
    p = x[(x["right"] == "P") & (x["strike"] >= S_prev * 0.95) & (x["strike"] <= S_prev)].groupby("strike")["g"].sum()
    c = x[(x["right"] == "C") & (x["strike"] >= S_prev) & (x["strike"] <= S_prev * 1.05)].groupby("strike")["g"].sum()
    if p.empty or c.empty:
        return None
    return {"prev_close": S_prev, "s945": S945, "open_930": float(px.iloc[0]), "low_after": float(after.min()),
            "high_after": float(after.max()), "close_1600": float(px.iloc[-1]), "put_wall": float(p.idxmax()),
            "call_wall": float(c.idxmax()), "n_quotes": int(len(x))}


def fetch(hours, start, end):
    t_end = time.time() + hours * 3600
    done = set(pd.read_csv(OUT)["date"]) if OUT.exists() else set()
    pit = pd.read_csv(PIT, parse_dates=["date"]).drop_duplicates("date").set_index("date").sort_index()
    today = datetime.now(timezone.utc).date()
    todo = [(t, float(r.prev_close)) for t, r in pit.iterrows() if start <= t.date() <= end and t.date() < today
            and t.strftime("%Y-%m-%d") not in done]
    print(f"{len(done)} days done, {len(todo)} to go ({start} -> {end})")

    def one(a):
        t, S = a
        try:
            r = day(t.date(), S)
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
    ap.add_argument("--hours", type=float, default=5.0)
    ap.add_argument("--start", default="2016-01-04")
    ap.add_argument("--end", default="2099-12-31")
    a = ap.parse_args()
    fetch(a.hours, date.fromisoformat(a.start), date.fromisoformat(a.end))
