"""Test 13 — point-in-time walls, placebo walls and disaster stops (rules: claude/walls-pit-teste-pre-registo.md).
Both wall strategies, exit = opposite wall or flip (first), no add-on, daily, no costs. Writes results_walls_pit.md/json."""
import json
import sys

import numpy as np
import pandas as pd

from backtest import ROOT
from exit_walls import trades
from metrics import stats as acct_stats
from walls_oos import PERIODS, legs_account, per_trade, yahoo

rng = np.random.default_rng(13)
SIDES = {"P": ("put_wall", "call_wall", 1), "S": ("call_wall", "put_wall", -1)}
NAME = {"P": "Put wall long", "S": "Call wall short"}


def load():
    cur = pd.read_csv(ROOT / "data" / "daily.csv", parse_dates=["date"]).drop_duplicates("date").set_index("date").sort_index()
    pw = pd.read_csv(ROOT / "data" / "putwall.csv", parse_dates=["date"]).drop_duplicates("date").set_index("date")
    cw = pd.read_csv(ROOT / "data" / "callwall.csv", parse_dates=["date"]).drop_duplicates("date").set_index("date")
    cur = cur.join(pw[["put_wall", "prev_close"]]).join(cw[["call_wall"]])
    pit = pd.read_csv(ROOT / "data" / "walls_pit.csv", parse_dates=["date"]).drop_duplicates("date").set_index("date").sort_index()
    pit = pit.rename(columns={"spy_open": "open"})
    common = cur.index.intersection(pit.index)
    cur = cur.loc[common].copy()
    cur["open"] = pit.loc[common, "open"]   # same real SPY opens for both versions
    return cur, pit                          # pit may start earlier (2016-18: never used to build the rules)


def spy_daily(d, tr, sign):
    """Daily return of a 1-unit SPY account from a trade list."""
    r = pd.Series(0.0, index=d.index)
    cl = d["spy_close"]
    for s in tr:
        prev = s["e_px"]
        for t in d.loc[s["e"]:s["x"]].index:
            px = s["x_px"] if t == s["x"] else cl[t]
            r[t] += sign * (px / prev - 1); prev = px
    return r


def score(d, tr, sign, a, b):
    idx = d.loc[a:b].index
    tr = [s for s in tr if pd.Timestamp(a) <= s["e"] <= pd.Timestamp(b) and not s["open"]]
    r = spy_daily(d, tr, sign).loc[idx]
    rr = np.array([sign * (s["x_px"] / s["e_px"] - 1) for s in tr])
    spy = d["spy_close"].pct_change().fillna(0).loc[idx]
    X = np.vstack([np.ones(len(r)), spy]).T
    bta, *_ = np.linalg.lstsq(X, r.values, rcond=None); res = r.values - X @ bta
    se = np.sqrt(res @ res / (len(r) - 2) * np.linalg.inv(X.T @ X)[0, 0])
    eq = (1 + r).cumprod()
    return {"trades": len(rr), "ev_pct": round(rr.mean() * 100, 3) if len(rr) else None, "win_pct": round((rr > 0).mean() * 100) if len(rr) else None,
            "worst_pct": round(rr.min() * 100, 2) if len(rr) else None, "sharpe": round(r.mean() / r.std() * np.sqrt(252), 2),
            "alpha_t": round(bta[0] / se, 2), "worst_fall_pct": round((eq / eq.cummax() - 1).min() * 100, 1)}


def with_stop(d, tr, side, k):
    """Disaster stop k (fraction) from the entry price, entry day included; fill = stop or the open if gapped past it.
    If the normal exit is also reachable that day, the stop is assumed first unless the normal exit filled at the open."""
    long = side == "P"; out = []
    for s in tr:
        st = s["e_px"] * (1 - k) if long else s["e_px"] * (1 + k)
        hit = None
        for t in d.loc[s["e"]:s["x"]].index:
            r = d.loc[t]
            if not ((long and r["spy_low"] <= st) or (not long and r["spy_high"] >= st)):
                continue
            if t == s["x"] and abs(s["x_px"] - r["open"]) < 0.005:
                break
            px = st if t == s["e"] else (r["open"] if ((long and r["open"] < st) or (not long and r["open"] > st)) else st)
            hit = {**s, "x": t, "x_px": float(px), "stopped": True}; break
        out.append(hit or s)
    return out


def main():
    cur, pit = load()
    first = pit.index[0].strftime("%Y-%m-%d")
    early = {"2016–18 (never seen)": (first, "2018-11-16")} if pit.index[0] < pd.Timestamp("2018-06-01") else {}
    PER2 = {**early, **PERIODS}
    per = {**PER2, "all": ("2018-11-19", "2026-11-17")}
    out, L = {}, ["# Test 13 — point-in-time walls, placebo walls, disaster stops (SPY terms, daily, no costs)", ""]

    # 1. point-in-time vs current walls
    L += ["## 1. Point-in-time walls vs current walls", "", "| Strategy | Walls | Period | Trades | EV/trade | Won | Worst | Sharpe | Alpha t | Worst fall |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    T = {}
    for side, (ent, opp, sign) in SIDES.items():
        for lab, d in (("current", cur), ("point-in-time", pit)):
            tr = trades(d, side, "first", d.index[0]); T[(side, lab)] = tr
            for pn, (a, b) in per.items():
                if lab == "current" and pn in early: continue
                s = score(d, tr, sign, a, b); out[f"pit|{side}|{lab}|{pn}"] = s
                L.append(f"| {NAME[side]} | {lab} | {pn} | {s['trades']} | {s['ev_pct']}% | {s['win_pct']}% | {s['worst_pct']}% | {s['sharpe']} | {s['alpha_t']} | {s['worst_fall_pct']}% |")
    same = {side: len({s['e'] for s in T[(side, 'current')]} & {s['e'] for s in T[(side, 'point-in-time')]}) for side in SIDES}
    moved = {w: float(((pit[w] - cur[w]).abs() > 0.01).mean() * 100) for w in ("put_wall", "call_wall")}
    L += ["", f"- Same entry days: put wall {same['P']}, call wall {same['S']}. Days the wall strike changed: put {moved['put_wall']:.0f}%, call {moved['call_wall']:.0f}%.", ""]
    out["pit_overlap"] = {"same_entries": same, "wall_changed_pct": moved}

    # 2. placebo walls on the point-in-time data, whole period
    L += ["## 2. Placebo walls (point-in-time data, whole period)", "", "| Strategy | Walls | Trades | EV/trade | Sharpe | Alpha t |", "|---|---|---|---|---|---|"]
    a, b = first, "2026-11-17"
    for side, (ent, opp, sign) in SIDES.items():
        real = score(pit, T[(side, "point-in-time")], sign, a, b)
        rows = [("Real", real)]
        for sh in (-0.01, -0.005, 0.005, 0.01):
            p = pit.copy(); p[ent] = p[ent] * (1 + sh)
            rows.append((f"Moved {sh*100:+.1f}%", score(p, trades(p, side, "first", a), sign, a, b)))
        dist = (pit[ent] / pit["prev_close"] - 1).to_numpy()
        sims = []
        for _ in range(int(sys.argv[1]) if len(sys.argv) > 1 else 200):
            p = pit.copy(); p[ent] = p["prev_close"] * (1 + rng.permutation(dist))
            sims.append(score(p, trades(p, side, "first", a), sign, a, b))
        S = pd.DataFrame(sims)
        share = float((S["sharpe"] >= real["sharpe"]).mean())
        rows.append(("Random distance (median)", S.median(numeric_only=True).round(2).to_dict()))
        rows.append(("Random distance (best 5%)", S.quantile(0.95, numeric_only=True).round(2).to_dict()))
        for lab, s in rows:
            L.append(f"| {NAME[side]} | {lab} | {s.get('trades')} | {s.get('ev_pct')}% | {s.get('sharpe')} | {s.get('alpha_t')} |")
        L.append(f"| {NAME[side]} | share of random runs ≥ real Sharpe | | | {share:.3f} | |")
        out[f"placebo|{side}"] = {"rows": {k: v for k, v in rows}, "share_random_ge_real": share}
    L.append("")

    # 3. disaster stops on point-in-time trades
    L += ["## 3. Disaster stops (point-in-time trades)", "", "| Strategy | Stop | Period | Trades stopped | EV/trade | Worst | Sharpe | Worst fall |", "|---|---|---|---|---|---|---|---|"]
    for side, (ent, opp, sign) in SIDES.items():
        base = T[(side, "point-in-time")]
        for k in (None, 0.01, 0.015, 0.02, 0.03):
            tr = base if k is None else with_stop(pit, base, side, k)
            for pn, (a2, b2) in PER2.items():
                s = score(pit, tr, sign, a2, b2)
                ns = sum(1 for x in tr if x.get("stopped") and pd.Timestamp(a2) <= x["e"] <= pd.Timestamp(b2))
                out[f"stop|{side}|{k}|{pn}"] = {**s, "stopped": ns}
                L.append(f"| {NAME[side]} | {'none' if k is None else f'{k*100:g}%'} | {pn} | {ns} | {s['ev_pct']}% | {s['worst_pct']}% | {s['sharpe']} | {s['worst_fall_pct']}% |")
    L.append("")

    # 4. by year
    Y = list(range(pit.index[0].year, 2027))
    L += ["## 4. By year (point-in-time trades)", "", "| Strategy | " + " | ".join(str(y) for y in Y) + " |", "|---|" + "---|" * len(Y)]
    for side, (ent, opp, sign) in SIDES.items():
        tr = [s for s in T[(side, "point-in-time")] if not s["open"]]
        ys = pd.Series({s["e"]: sign * (s["x_px"] / s["e_px"] - 1) for s in tr})
        g = ys.groupby(ys.index.year).mean() * 100
        out[f"year|{side}"] = {int(k): round(float(v), 3) for k, v in g.items()}
        L.append(f"| {NAME[side]} EV/trade | " + " | ".join(f"{g.get(y, float('nan')):+.2f}%" for y in Y) + " |")

    (ROOT / "results_walls_pit.json").write_text(json.dumps(out, indent=1, default=str))
    (ROOT / "results_walls_pit.md").write_text("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()
