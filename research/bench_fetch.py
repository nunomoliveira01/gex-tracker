"""Daily total returns of SPY and QQQ and the daily cash rate (13-week T-bill), 2003 -> today, for research scripts.
Writes research/data/bench_daily.csv (date, SPY, QQQ, cash). Runs in GitHub Actions (Yahoo)."""
from pathlib import Path

import pandas as pd
import yfinance as yf

out = {}
for tk in ("SPY", "QQQ", "^IRX"):
    h = yf.Ticker(tk).history(start="2003-12-01", interval="1d", auto_adjust=True)["Close"]
    h.index = pd.to_datetime(h.index).tz_localize(None).normalize()
    out[tk] = h
df = pd.DataFrame({"SPY": out["SPY"].pct_change(), "QQQ": out["QQQ"].pct_change()}).dropna()
df["cash"] = (out["^IRX"].reindex(df.index).ffill() / 100 / 252).fillna(0)
df.index.name = "date"
df.round(8).to_csv(Path(__file__).resolve().parent / "data" / "bench_daily.csv")
print(len(df), df.index[0].date(), df.index[-1].date())
