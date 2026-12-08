"""List the Algovibes NQ signals and trades of the last days (check of the live robot)."""
import sys
import numpy as np
import pandas as pd
START = sys.argv[1] if len(sys.argv) > 1 else "2026-11-23"
sys.argv = sys.argv[:1]
import algovibes_test as av  # noqa: E402

av.COST = 0.5
start = pd.Timestamp(START)
m = av.indicators(av.load())
A = {k: m[k].to_numpy() for k in ("open", "high", "low", "close", "atr", "tmin")}
A["date"] = m["date"].to_numpy()
sig = av.signals(m)
print("Data up to:", m.index[-1])
print("\nSessions since", start.date(), "(bar = 5-min candle START, NY time):")
for d, g in m[m.index >= start].groupby("date"):
    rth = g[(g.tmin >= 570) & (g.tmin <= 955)]
    win = g[(g.tmin >= 575) & (g.tmin <= 895)]
    if not len(rth):
        continue
    w = win.copy()
    cond = pd.DataFrame({
        "trend_up": (w.close > w.sma) & w.sma_up, "break_up": w.close > w.hh, "er": w.er > 0.40, "above_band": w.close > w.ub,
        "trend_dn": (w.close < w.sma) & w.sma_dn, "break_dn": w.close < w.ll, "below_band": w.close < w.lb})
    longs = cond.trend_up & cond.break_up & cond.er & cond.above_band
    shorts = cond.trend_dn & cond.break_dn & cond.er & cond.below_band
    print(f"\n{d.date()}: open {rth.open.iloc[0]:.1f}, close {rth.close.iloc[-1]:.1f}, move {100*(rth.close.iloc[-1]/rth.open.iloc[0]-1):+.2f}%, "
          f"band sigma at 10:30 {100*w[w.tmin==630].sigma.iloc[0] if (w.tmin==630).any() else float('nan'):.2f}%")
    print(f"  long signals: {int(longs.sum())}  short signals: {int(shorts.sum())}  | bars with: ER>0.4 {int(cond.er.sum())}, above band {int(cond.above_band.sum())}, below band {int(cond.below_band.sum())}")
    for t in w.index[longs | shorts]:
        print("   signal", t.strftime("%H:%M"), "LONG" if longs[t] else "SHORT", f"close {w.close[t]:.1f} band {w.lb[t]:.1f}/{w.ub[t]:.1f} ER {w.er[t]:.2f}")
# trades
busy = -1
print("\nTrades (full rules):")
for i in np.flatnonzero(sig != 0):
    if m.index[i] < start or i <= busy:
        continue
    r = av.run_trade(A, i, sig[i], True)
    if r is None:
        continue
    ex, R, e, x = r
    busy = ex
    print(f"  {m.index[i+1]} {'LONG ' if sig[i]==1 else 'SHORT'} entry {e:.1f} exit {m.index[ex]} at {x:.1f}  R {R:+.2f}")
