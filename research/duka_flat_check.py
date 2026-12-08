"""How many weekend / flat days are in the Dukascopy files (the bug found on 8 Dec 2026)."""
import glob, pandas as pd
from backtest import ROOT
fs = sorted(glob.glob(str(ROOT / "data" / "duka" / "bid_*.csv")))
d = pd.concat([pd.read_csv(f) for f in fs]).drop_duplicates("timestamp")
t = pd.to_datetime(d.timestamp, unit="ms", utc=True).dt.tz_convert("America/New_York").dt.tz_localize(None)
d["day"] = t.dt.normalize(); d["dow"] = t.dt.dayofweek; d["m"] = t.dt.hour * 60 + t.dt.minute
rth = d[(d.m >= 570) & (d.m <= 955)]
g = rth.groupby("day").agg(hi=("high", "max"), lo=("low", "min"), dow=("dow", "first"), n=("m", "size"), has930=("m", lambda x: (x == 570).any()))
g["year"] = g.index.year
s = g[g.has930].groupby("year").agg(sessions=("n", "size"), weekend=("dow", lambda x: (x >= 5).sum()))
s["flat"] = g[g.has930 & (g.hi == g.lo)].groupby("year").size()
print(s.fillna(0).astype(int).to_string())
