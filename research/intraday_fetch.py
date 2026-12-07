"""Test 18 data: SPY half-hour checkpoints for the "Beat the Market" intraday momentum test.

Raw minute bars are NEVER saved: each day is reduced to the open plus, at every half hour from 10:00 to 16:00,
the last price and the day's running VWAP. That is all the strategy needs (it only trades on the half hour).
Output: research/data/spy_halfhour.csv (one row per day). Resumable: days already in the file are skipped.

Sources (pick with --source):
  theta   Theta Terminal on localhost:25503 (needs ThetaData STOCK access, not only options - run probe first)
  alpaca  Alpaca market data API, free account is enough (secrets ALPACA_KEY_ID / ALPACA_SECRET)
  csv     a folder of minute-bar CSVs you already have (--csv-dir), columns: time (New York), open, high, low, close, volume

  python research/intraday_fetch.py probe  --source alpaca
  python research/intraday_fetch.py fetch  --source alpaca --hours 5
"""
import argparse
import io
import os
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "data" / "spy_halfhour.csv"
LEFT = ROOT / "data" / "remaining_halfhour.txt"
NY = "America/New_York"
CHECKS = [f"{h:02d}{m:02d}" for h in range(10, 17) for m in (0, 30)][:-1]      # 1000 ... 1600 (13 checks)
COLS = ["date", "open", "n_bars"] + [f"{k}{t}" for t in CHECKS for k in ("p", "v")]


# ------------------------------------------------------------------ sources -> one day's minute bars (New York time)
def theta_day(d):
    r = requests.get("http://127.0.0.1:25503/v3/stock/history/ohlc", timeout=300,
                     params={"symbol": "SPY", "date": d.strftime("%Y%m%d"), "interval": "1m", "format": "csv"})
    if r.status_code != 200 or not r.text.strip():
        return pd.DataFrame()
    df = pd.read_csv(io.StringIO(r.text))
    df.columns = [c.strip().lower() for c in df.columns]
    if "timestamp" in df.columns:
        t = pd.to_datetime(df["timestamp"])
        t = t.dt.tz_convert(NY).dt.tz_localize(None) if t.dt.tz is not None else t    # Theta gives New York time
    else:                                                                               # older format
        t = pd.Timestamp(d) + pd.to_timedelta(df["ms_of_day"], unit="ms")
    return pd.DataFrame({"t": t, "open": df["open"], "close": df["close"], "high": df["high"],
                         "low": df["low"], "volume": df["volume"]})


_alpaca_cache = {}


def alpaca_month(y, m):
    """Alpaca is fastest a month at a time; cache the month in memory (never on disk)."""
    if (y, m) in _alpaca_cache:
        return _alpaca_cache[(y, m)]
    hdr = {"APCA-API-KEY-ID": os.environ["ALPACA_KEY_ID"], "APCA-API-SECRET-KEY": os.environ["ALPACA_SECRET"]}
    start = datetime(y, m, 1, tzinfo=timezone.utc)
    end = min(datetime(y + (m == 12), m % 12 + 1, 1, tzinfo=timezone.utc),
              datetime.now(timezone.utc) - timedelta(minutes=20))       # free plan: nothing from the last 15 min
    rows, token = [], None
    while True:
        p = {"timeframe": "1Min", "start": start.isoformat(), "end": end.isoformat(), "limit": 10000,
             "adjustment": "raw", "feed": "sip"}
        if token:
            p["page_token"] = token
        for attempt in range(4):
            r = requests.get("https://data.alpaca.markets/v2/stocks/SPY/bars", headers=hdr, params=p, timeout=120)
            if r.status_code == 200:
                break
            time.sleep(5 * (attempt + 1))
        r.raise_for_status()
        j = r.json()
        rows += j.get("bars") or []
        token = j.get("next_page_token")
        if not token:
            break
    df = pd.DataFrame(rows)
    if not df.empty:
        t = pd.to_datetime(df["t"], utc=True).dt.tz_convert(NY).dt.tz_localize(None)
        df = pd.DataFrame({"t": t, "open": df["o"], "high": df["h"], "low": df["l"], "close": df["c"], "volume": df["v"]})
    _alpaca_cache.clear()
    _alpaca_cache[(y, m)] = df
    return df


def alpaca_day(d):
    df = alpaca_month(d.year, d.month)
    return df[df["t"].dt.date == d] if not df.empty else df


def csv_day(d, folder):
    f = Path(folder) / f"SPY_{d:%Y-%m-%d}.csv"           # one file per day; adapt here if yours differ
    if not f.exists():
        return pd.DataFrame()
    df = pd.read_csv(f)
    df.columns = [c.strip().lower() for c in df.columns]
    df["t"] = pd.to_datetime(df[[c for c in df.columns if c in ("t", "time", "timestamp", "datetime")][0]])
    return df[["t", "open", "high", "low", "close", "volume"]]


# ------------------------------------------------------------------ minute bars -> derived row
def reduce_day(d, bars):
    """Bars are labelled by their start minute: the 09:59 bar closes at 10:00."""
    b = bars[(bars["t"].dt.time >= pd.Timestamp("09:30").time()) & (bars["t"].dt.time < pd.Timestamp("16:00").time())]
    b = b.sort_values("t").drop_duplicates("t")
    if len(b) < 30:
        return None
    typ = (b["high"] + b["low"] + b["close"]) / 3
    vwap = (typ * b["volume"]).cumsum() / b["volume"].cumsum().replace(0, np.nan)
    end = b["t"] + pd.Timedelta(minutes=1)                       # when each bar closes
    row = {"date": d.isoformat(), "open": float(b["open"].iloc[0]), "n_bars": int(len(b))}
    for t in CHECKS:
        at = pd.Timestamp(d) + pd.Timedelta(hours=int(t[:2]), minutes=int(t[2:]))
        k = end[end <= at]
        if k.empty or at > end.iloc[-1] + pd.Timedelta(minutes=1):    # after an early close: leave empty
            row[f"p{t}"], row[f"v{t}"] = np.nan, np.nan
        else:
            i = k.index[-1]
            row[f"p{t}"], row[f"v{t}"] = float(b.loc[i, "close"]), float(vwap.loc[i])
    return row


# ------------------------------------------------------------------ main
def trading_days():
    d = pd.read_csv(ROOT / "data" / "daily.csv", usecols=["date"])["date"]      # same days as the gamma history
    first = pd.Timestamp(d.min()) - pd.Timedelta(days=30)                         # 14-day warm-up for the bands
    import yfinance as yf
    h = yf.Ticker("SPY").history(start=first, interval="1d")
    return [x.date() for x in pd.to_datetime(h.index).tz_localize(None).normalize()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["probe", "fetch"])
    ap.add_argument("--source", choices=["theta", "alpaca", "csv"], default="alpaca")
    ap.add_argument("--csv-dir", default="")
    ap.add_argument("--hours", type=float, default=5.0)
    a = ap.parse_args()
    get = {"theta": theta_day, "alpaca": alpaca_day, "csv": lambda d: csv_day(d, a.csv_dir)}[a.source]

    if a.mode == "probe":                                    # one recent day; shapes only, no prices printed
        d = date.today() - timedelta(days=7)
        while d.weekday() > 4:
            d -= timedelta(days=1)
        bars = get(d)
        print(f"{a.source} {d}: {len(bars)} bars, columns={list(bars.columns)}")
        row = reduce_day(d, bars) if len(bars) else None
        print("reduced OK" if row else "could not reduce - check access / columns")
        return

    t_end = time.time() + a.hours * 3600
    done = set(pd.read_csv(OUT)["date"]) if OUT.exists() else set()
    today = datetime.now(timezone.utc).date()
    days = [d for d in trading_days() if d.isoformat() not in done and d < today]
    print(f"{len(done)} days done, {len(days)} to go")
    new = []
    for i, d in enumerate(days):
        if time.time() > t_end:
            break
        try:
            bars = get(d)
            row = reduce_day(d, bars) if len(bars) else None
            if row is None:                       # answered but empty: record it so the chain doesn't retry forever
                row = {"date": d.isoformat(), "open": np.nan, "n_bars": 0}
        except Exception as e:                    # network / access error: leave for the next run
            print(f"{d}: {e}")
            row = None
        if row:
            new.append(row)
        if len(new) >= 50 or (i == len(days) - 1 and new):       # save in batches so a crash loses little
            pd.DataFrame(new, columns=COLS).to_csv(OUT, mode="a", header=not OUT.exists(), index=False)
            new = []
    if new:
        pd.DataFrame(new, columns=COLS).to_csv(OUT, mode="a", header=not OUT.exists(), index=False)
    done = set(pd.read_csv(OUT)["date"]) if OUT.exists() else set()
    left = len([d for d in days if d.isoformat() not in done])
    LEFT.write_text(str(left))
    print(f"saved; {left} days left")


if __name__ == "__main__":
    main()
