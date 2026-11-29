"""Test 14 probe: which ThetaData endpoints give (a) every SPY option's quote at 09:45 and (b) SPY's price minute by
minute. Prints status, row counts and column names only (no values)."""
import time

import theta_fetch as tf

D = "20250604"
CANDIDATES = [
    ("quote at 09:45, all contracts", "option/at_time/quote",
     dict(symbol="SPY", expiration="*", start_date=D, end_date=D, time_of_day="09:45:00.000")),
    ("quote at 09:45 (strike/right *)", "option/at_time/quote",
     dict(symbol="SPY", expiration="*", strike="*", right="both", start_date=D, end_date=D, time_of_day="09:45:00.000")),
    ("quote 1m history, one expiry", "option/history/quote",
     dict(symbol="SPY", expiration="20250606", date=D, interval="1m")),
    ("greeks 1m, one contract (underlying price)", "option/history/greeks/first_order",
     dict(symbol="SPY", expiration="20250606", strike="595.000", right="call", date=D, interval="1m")),
    ("greeks all, 1m, one contract", "option/history/greeks/all",
     dict(symbol="SPY", expiration="20250606", strike="595.000", right="call", date=D, interval="1m")),
    ("stock 1m ohlc", "stock/history/ohlc", dict(symbol="SPY", date=D, interval="1m")),
    ("index price 1m", "index/history/price", dict(symbol="SPX", date=D, interval="1m")),
]
for name, path, kw in CANDIDATES:
    t0 = time.time()
    try:
        df = tf.get(path, **kw)
        print(f"{name}: {len(df)} rows, {time.time() - t0:.1f}s, columns={list(df.columns)[:25]}")
    except Exception as e:
        print(f"{name}: FAILED {str(e)[:160]}")
