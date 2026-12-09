"""Momentum strategy (Algovibes rules, Test 17) - live paper record for the site.

Each snapshot: Yahoo's 5-minute Nasdaq futures bars (NQ=F, ~10 min delayed) -> the same indicators and rules as
research/algovibes_test.py -> today's conditions, the open paper position and closed paper trades since the start
date (config.json "momentum.start"). Closed trades are kept in data/momentum_live.csv, so the record survives
Yahoo's 60-day window. Writes docs/MOM_signal.json for live.html.

Rules (5-minute candles, New York time):
  long  when a candle closing 09:40-15:00 is above a RISING 16-candle average, above the highest high of the previous
        8 candles, the 20-candle efficiency ratio is above 0.40, and it is above the upper noise band
  short the mirror image
  enter at the next candle's open; stop 2 x ATR(14); trailing stop 3.5 x ATR behind the best price; out at 15:55
  noise bands: max/min(today's open, yesterday's 15:55 close) x (1 +/- average |move from the open| at that time
  of day over the previous 14 days)
  cost filter (main case, 9 Dec 2026): skip a signal when the round-trip cost (2 x cost per fill) is more than
  config "max_cost_share" (10%) of the stop distance - same rule as mt5/AlgovibesNQ.mq5 v1.20
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

SMA_N, HH_N, ER_N, ER_MIN, ATR_N, NOISE_N = 16, 8, 20, 0.40, 14, 14
STOP_ATR, TRAIL_ATR = 2.0, 3.5
OPEN_T, LAST_T, FIRST_SIG, LAST_SIG = 570, 955, 575, 895        # bar-start minutes: 09:30, 15:55, 09:35, 14:55


def cost_per_fill(cfg):
    per_pt_001 = 0.01 * cfg.get("contract_size", 10)
    comm_rt = cfg.get("commission_eur_rt_per_001_lot", 0.05) * cfg.get("eurusd_backtest", 1.16) / per_pt_001
    return cfg.get("spread_pts", 1.0) / 2 + comm_rt / 2


def yahoo_bars(sym="NQ=F"):
    import yfinance as yf
    b = yf.Ticker(sym).history(period="60d", interval="5m", prepost=True)
    b = b[["Open", "High", "Low", "Close"]].rename(columns=str.lower).dropna()
    b.index = pd.to_datetime(b.index).tz_convert("America/New_York").tz_localize(None)
    now = pd.Timestamp.now(tz="America/New_York").tz_localize(None)
    b = b[b.index + pd.Timedelta(minutes=5) <= now]               # drop the candle still forming
    return b[(b.high >= b.low) & (b.close > 0)]


def indicators(m):
    """Same as research/algovibes_test.py indicators()."""
    m = m.copy()
    c, h, l = m.close, m.high, m.low
    m["sma"] = c.rolling(SMA_N).mean()
    m["sma_up"] = m.sma > m.sma.shift(1)
    m["sma_dn"] = m.sma < m.sma.shift(1)
    m["hh"] = h.shift(1).rolling(HH_N).max()
    m["ll"] = l.shift(1).rolling(HH_N).min()
    m["er"] = (c - c.shift(ER_N)).abs() / c.diff().abs().rolling(ER_N).sum()
    tr = pd.concat([h - l, (h - c.shift(1)).abs(), (l - c.shift(1)).abs()], axis=1).max(axis=1)
    m["atr"] = tr.ewm(alpha=1 / ATR_N, adjust=False).mean()
    t = m.index.hour * 60 + m.index.minute
    m["tmin"] = t
    m["date"] = m.index.normalize()
    rth = m[(t >= OPEN_T) & (t <= LAST_T)]
    op = rth[rth.tmin == OPEN_T].groupby("date")["open"].first()
    cl = rth[rth.tmin == LAST_T].groupby("date")["close"].last()
    days = op.index.intersection(cl.index)               # full sessions, as in the backtest ...
    if len(op) and op.index[-1] not in days:             # ... plus today's session while it is still running
        days = days.append(op.index[-1:])
    prev_cl = cl.reindex(days).shift(1)
    m["day_open"] = m.date.map(op)
    m["prev_close"] = m.date.map(prev_cl)
    move = (rth.close / rth.date.map(op) - 1).abs()
    piv = pd.DataFrame({"date": rth.date, "tmin": rth.tmin, "mv": move}).pivot_table(index="date", columns="tmin", values="mv")
    sig = piv.reindex(days).rolling(NOISE_N, min_periods=NOISE_N).mean().shift(1)
    s = sig.stack().rename("sigma").reset_index()
    m.index.name = "ts"
    m = m.reset_index().merge(s, on=["date", "tmin"], how="left").set_index("ts")
    m["ub"] = np.maximum(m.day_open, m.prev_close) * (1 + m.sigma)
    m["lb"] = np.minimum(m.day_open, m.prev_close) * (1 - m.sigma)
    return m


def conditions(m):
    win = (m.tmin >= FIRST_SIG) & (m.tmin <= LAST_SIG)
    ok = win & m.sigma.notna() & m.prev_close.notna() & m.atr.notna()
    lo = ok & (m.close > m.sma) & m.sma_up & (m.close > m.hh) & (m.er > ER_MIN) & (m.close > m.ub)
    sh = ok & (m.close < m.sma) & m.sma_dn & (m.close < m.ll) & (m.er > ER_MIN) & (m.close < m.lb)
    return np.where(lo, 1, np.where(sh, -1, 0))


def paper_trades(m, start, cost, max_share=0.10, skipped=None):
    """Trades whose signal candle starts at or after `start`. Returns (closed list, open position or None).
    Signals whose round-trip cost is more than max_share of the stop are skipped (listed in `skipped`)."""
    sig = conditions(m)
    o, h, l, c = (m[k].to_numpy() for k in ("open", "high", "low", "close"))
    tmin, date, atr, ts = m.tmin.to_numpy(), m.date.to_numpy(), m.atr.to_numpy(), m.index
    n, closed, busy = len(m), [], -1
    for i in np.flatnonzero((sig != 0) & (ts >= start)):
        if i <= busy:
            continue
        d, j = int(sig[i]), i + 1
        if max_share and 2 * cost > max_share * STOP_ATR * atr[i]:
            if skipped is not None:
                skipped.append({"time": f"{ts[i]:%Y-%m-%d %H:%M}", "dir": d, "stop_pts": round(float(STOP_ATR * atr[i]), 2),
                                "cost_share_pct": round(float(200 * cost / (STOP_ATR * atr[i])), 1)})
            continue
        if j >= n:                                     # signal on the last candle: enter at the next open
            return closed, {"dir": d, "signal_time": f"{ts[i]:%Y-%m-%d %H:%M}", "pending": True,
                            "stop_pts": round(float(STOP_ATR * atr[i]), 2)}
        if date[j] != date[i] or tmin[j] >= LAST_T:
            continue
        entry, risk = o[j], STOP_ATR * atr[i]
        stop, best, k = entry - d * risk, entry, j
        while True:
            if k >= n:                                 # still open
                last = c[n - 1]
                return closed, {"dir": d, "t_in": f"{ts[j]:%Y-%m-%d %H:%M}", "entry": round(float(entry), 2),
                                "stop": round(float(stop), 2), "stop_pts": round(float(risk), 2), "best": round(float(best), 2),
                                "last": round(float(last), 2), "last_time": f"{ts[n - 1]:%Y-%m-%d %H:%M}",
                                "R_now": round(float((d * (last - entry) - 2 * cost) / risk), 3)}
            if date[k] != date[j] or tmin[k] >= LAST_T:
                px = o[k] if (date[k] == date[j] and tmin[k] == LAST_T) else c[k - 1]
                ex, why = (k if date[k] == date[j] else k - 1), "end of day"
            elif (d == 1 and l[k] <= stop) or (d == -1 and h[k] >= stop):
                px = min(stop, o[k]) if d == 1 else max(stop, o[k])
                ex, why = k, "trailing stop" if abs(stop - (entry - d * risk)) > 1e-9 else "stop"
            else:
                best = max(best, h[k]) if d == 1 else min(best, l[k])
                stop = max(stop, best - TRAIL_ATR * atr[k]) if d == 1 else min(stop, best + TRAIL_ATR * atr[k])
                k += 1
                continue
            closed.append({"t_in": f"{ts[j]:%Y-%m-%d %H:%M}", "t_out": f"{ts[ex]:%Y-%m-%d %H:%M}", "dir": d,
                           "entry": round(float(entry), 2), "exit": round(float(px), 2), "stop_pts": round(float(risk), 2),
                           "pts": round(float(d * (px - entry) - 2 * cost), 2),
                           "R": round(float((d * (px - entry) - 2 * cost) / risk), 3), "why": why})
            busy = ex
            break
    return closed, None


def main_case(bt, cost, risk=0.005, cap=20.0, share=0.10):
    """The backtest with the main-case rules: cost filter, 0.5% risk, position at most `cap` x the account."""
    tr = [t for t in bt.get("trades", []) if 2 * cost <= share * t["stop_pts"]]
    if not tr:
        return None
    eq, peak, worst, curve = 10000.0, 10000.0, 0.0, []
    for t in tr:
        lev = risk * t["entry"] / t["stop_pts"]
        r = risk * (cap / lev if lev > cap else 1.0)
        eq *= 1 + r * t["R"]
        peak = max(peak, eq); worst = min(worst, eq / peak - 1)
    R = np.array([t["R"] for t in tr])
    first, last = pd.Timestamp(bt["trades"][0]["t_in"]), pd.Timestamp(bt["trades"][-1]["t_in"])
    yrs = (last - first).days / 365.25
    return {"trades": len(tr), "of": len(bt["trades"]), "first": tr[0]["t_in"][:10], "avg_R": round(float(R.mean()), 3),
            "win_pct": round(float((R > 0).mean() * 100), 1), "profit_factor": round(float(R[R > 0].sum() / -R[R < 0].sum()), 2),
            "end": round(eq, 2), "return_yr_pct": round(((eq / 10000) ** (1 / yrs) - 1) * 100, 1), "worst_fall_pct": round(worst * 100, 1)}


def now_state(m):
    """Every condition on the last finished candle, for the 'Now' card."""
    r = m.iloc[-1]
    t = int(r.tmin)
    f = lambda v, nd=2: None if pd.isna(v) else round(float(v), nd)
    return {"time": f"{m.index[-1]:%Y-%m-%d %H:%M}", "close": f(r.close), "sma": f(r.sma), "sma_up": bool(r.sma_up),
            "sma_dn": bool(r.sma_dn), "hh": f(r.hh), "ll": f(r.ll), "er": f(r.er, 3), "atr": f(r.atr), "ub": f(r.ub), "lb": f(r.lb),
            "day_open": f(r.day_open), "prev_close": f(r.prev_close), "in_window": FIRST_SIG <= t <= LAST_SIG,
            "stop_pts_if_entered": f(STOP_ATR * r.atr)}



def run(docs: Path, data: Path, cfg: dict, bars=None):
    cfg = cfg or {}
    cost = cost_per_fill(cfg)
    start = pd.Timestamp(cfg.get("start", "2026-12-07 00:00"))
    m = indicators(bars if bars is not None else yahoo_bars(cfg.get("yahoo", "NQ=F")))
    share = cfg.get("max_cost_share", 0.10)
    skipped = []
    closed, pos = paper_trades(m, start, cost, share, skipped)
    # keep closed trades across Yahoo's 60-day window
    store = data / "momentum_live.csv"
    old = pd.read_csv(store).to_dict("records") if store.exists() else []
    seen = {t["t_in"] for t in closed}
    allc = sorted([t for t in old if t["t_in"] not in seen and t["t_in"] >= f"{start:%Y-%m-%d %H:%M}"] + closed, key=lambda t: t["t_in"])
    if allc:
        pd.DataFrame(allc).to_csv(store, index=False)
    bt_file = Path(__file__).resolve().parent / "research" / "data" / "mom_backtest.json"
    bt = json.loads(bt_file.read_text()) if bt_file.exists() else None
    if bt:
        bt["main_case"] = main_case(bt, cost, cfg.get("risk_pct", 0.5) / 100, cfg.get("max_leverage", 20.0), share)
        bt["trades"] = bt.get("trades", [])[-400:]
    out = {"name": cfg.get("name", "Momentum strategy"), "start": f"{start:%Y-%m-%d}", "updated": pd.Timestamp.now(tz="UTC").isoformat(),
           "source": cfg.get("yahoo", "NQ=F"), "cost_per_fill_pts": round(cost, 3), "contract_size": cfg.get("contract_size", 10),
           "risk_pct": cfg.get("risk_pct", 0.5), "eurusd": cfg.get("eurusd_backtest", 1.16), "max_leverage": cfg.get("max_leverage", 20.0), "spread_pts": cfg.get("spread_pts", 1.0), "max_cost_share": share,
           "skipped": skipped[-50:],
           "now": now_state(m), "position": pos, "closed": allc, "backtest": bt}
    (docs / "MOM_signal.json").write_text(json.dumps(out, separators=(",", ":"), default=str))
    state = "flat" if not pos else ("pending " if pos.get("pending") else "") + ("long" if pos["dir"] > 0 else "short")
    print(f"  momentum: {state}, {len(allc)} closed live trade(s), last candle {out['now']['time']}")
    return out
