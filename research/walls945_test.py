"""Test 14 — walls from 09:45 option prices, entries only after 09:45 (rules: claude/walls945-teste-pre-registo.md).
Both wall strategies, exit = opposite wall or flip (first) from the next day, no add-on, daily, no costs, SPY terms.
Versions on the same days: A old walls; B point-in-time (previous-day prices) walls; C = B with entries only after
09:45; D = 09:45 walls with entries only after 09:45 (main); E = placebo of D. Writes results_walls945.md/json."""
import json
import sys

import numpy as np
import pandas as pd

from backtest import ROOT
from exact_level import level_price
from walls_pit_test import score

rng = np.random.default_rng(14)
NAME = {"P": "Put wall long", "S": "Call wall short"}


def clip(px, lo, hi):
    return float(min(max(px, lo), hi))


def trades(d, side, walls, after945):
    """walls: DataFrame with put_wall/call_wall. after945: entry only from 09:45 (s945, low_after, high_after)."""
    long = side == "P"; sign = 1 if long else -1
    ent, opp = ("put_wall", "call_wall") if long else ("call_wall", "put_wall")
    out, pos = [], None
    for i, (t, r) in enumerate(d.iterrows()):
        W, O = walls.at[t, ent], walls.at[t, opp]
        if pos is None:
            if pd.isna(W):
                continue
            if after945:
                s, lo, hi = r["s945"], r["low_after"], r["high_after"]
                if (long and s <= W) or (not long and s >= W):
                    pos = {"e": t, "e_px": float(s)}
                elif (long and lo <= W) or (not long and hi >= W):
                    pos = {"e": t, "e_px": float(W)}
            else:
                if (long and r["spy_low"] <= W) or (not long and r["spy_high"] >= W):
                    px = r["open"] if ((long and r["open"] < W) or (not long and r["open"] > W)) else W
                    pos = {"e": t, "e_px": clip(px, r["spy_low"], r["spy_high"])}
            continue
        lv = []
        if (long and r["gex_high"] >= 0) or (not long and r["gex_low"] <= 0):
            fp = r["flip"] if pd.notna(r["flip"]) else level_price(r, 0.0)
            lv.append(fp if fp is not None else r["open"])
        if pd.notna(O) and ((long and r["spy_high"] >= O) or (not long and r["spy_low"] <= O)):
            lv.append(O)
        if lv:
            x = min(lv) if long else max(lv)
            px = r["open"] if ((long and r["open"] >= x) or (not long and r["open"] <= x)) else x
            out.append({**pos, "x": t, "x_px": clip(px, r["spy_low"], r["spy_high"]), "open": False}); pos = None
    if pos:
        out.append({**pos, "x": d.index[-1], "x_px": float(d["spy_close"].iloc[-1]), "open": True})
    return out


def main(n_placebo):
    pit = pd.read_csv(ROOT / "data" / "walls_pit.csv", parse_dates=["date"]).drop_duplicates("date").set_index("date").sort_index().rename(columns={"spy_open": "open"})
    w9 = pd.read_csv(ROOT / "data" / "walls_945.csv", parse_dates=["date"]).drop_duplicates("date").set_index("date").sort_index()
    idx = pit.index.intersection(w9.index)
    d = pit.loc[idx].join(w9[["s945", "low_after", "high_after"]])
    W9 = w9.loc[idx, ["put_wall", "call_wall"]]
    WP = pit.loc[idx, ["put_wall", "call_wall"]]
    pw = pd.read_csv(ROOT / "data" / "putwall.csv", parse_dates=["date"]).drop_duplicates("date").set_index("date")["put_wall"]
    cw = pd.read_csv(ROOT / "data" / "callwall.csv", parse_dates=["date"]).drop_duplicates("date").set_index("date")["call_wall"]
    WA = pd.DataFrame({"put_wall": pw, "call_wall": cw}).reindex(idx)
    # sanity: the minute feed should agree with the daily bars
    chk = {"s945_vs_open_median_pct": float(((d["s945"] / d["open"] - 1).abs() * 100).median()),
           "low_after_below_day_low_pct": float((d["low_after"] < d["spy_low"] - 0.02).mean() * 100),
           "days": len(d), "first": str(idx[0].date()), "last": str(idx[-1].date())}
    first = idx[0].strftime("%Y-%m-%d")
    per = {"2016–18 (never seen)": (first, "2018-11-16"), "2018–23": ("2018-11-19", "2023-07-31"),
           "2023–26": ("2023-08-01", "2026-11-27"), "all": (first, "2026-11-27")}
    out = {"check": chk}
    L = ["# Test 14 — walls from 09:45 option prices, entries after 09:45 (SPY terms, daily exits, no costs)", "",
         f"Days: {chk['days']} ({chk['first']} → {chk['last']}). Minute feed check: SPY at 09:45 vs the open, median gap {chk['s945_vs_open_median_pct']:.2f}%; "
         f"post-09:45 low below the day's low on {chk['low_after_below_day_low_pct']:.1f}% of days (should be ~0).", "",
         "| Strategy | Version | Period | Trades | EV/trade | Won | Worst | Sharpe | Alpha t | Worst fall |", "|---|---|---|---|---|---|---|---|---|---|"]
    vers = [("A old walls, any time", WA, False), ("B prev-day walls, any time", WP, False),
            ("C prev-day walls, after 09:45", WP, True), ("D 09:45 walls, after 09:45", W9, True)]
    T = {}
    for side in "PS":
        sign = 1 if side == "P" else -1
        for lab, W, a9 in vers:
            tr = trades(d, side, W, a9); T[(side, lab)] = tr
            for pn, (a, b) in per.items():
                if lab.startswith("A") and pn.startswith("2016"):
                    continue
                aa = "2018-11-19" if lab.startswith("A") and pn == "all" else a
                s = score(d, tr, sign, aa, b); out[f"{side}|{lab}|{pn}"] = s
                L.append(f"| {NAME[side]} | {lab} | {pn} | {s['trades']} | {s['ev_pct']}% | {s['win_pct']}% | {s['worst_pct']}% | {s['sharpe']} | {s['alpha_t']} | {s['worst_fall_pct']}% |")
    moved = {w: float(((W9[w] - WP[w]).abs() > 0.01).mean() * 100) for w in ("put_wall", "call_wall")}
    L += ["", f"- 09:45 wall differs from the previous-day wall on {moved['put_wall']:.0f}% (put) / {moved['call_wall']:.0f}% (call) of days.", ""]
    out["moved_vs_pit_pct"] = moved

    L += ["## Placebo for D (random distances from the previous close, whole period)", "", "| Strategy | Real Sharpe | Random median | Random best 5% | Share ≥ real |", "|---|---|---|---|---|"]
    a, b = per["all"]
    for side in "PS":
        sign = 1 if side == "P" else -1
        ent = "put_wall" if side == "P" else "call_wall"
        real = score(d, T[(side, "D 09:45 walls, after 09:45")], sign, a, b)["sharpe"]
        dist = (W9[ent] / d["prev_close"] - 1).to_numpy()
        sh = []
        for _ in range(n_placebo):
            Wr = W9.copy(); Wr[ent] = d["prev_close"].to_numpy() * (1 + rng.permutation(dist))
            sh.append(score(d, trades(d, side, Wr, True), sign, a, b)["sharpe"])
        sh = np.array(sh); share = float((sh >= real).mean())
        out[f"placebo|{side}"] = {"real": real, "median": float(np.median(sh)), "p95": float(np.percentile(sh, 95)), "share": share}
        L.append(f"| {NAME[side]} | {real} | {np.median(sh):.2f} | {np.percentile(sh, 95):.2f} | {share:.3f} |")

    L += ["", "## By year, version D (average trade)", "", "| Strategy | " + " | ".join(str(y) for y in range(idx[0].year, 2027)) + " |", "|---|" + "---|" * (2027 - idx[0].year)]
    for side in "PS":
        sign = 1 if side == "P" else -1
        tr = [s for s in T[(side, "D 09:45 walls, after 09:45")] if not s["open"]]
        g = pd.Series({s["e"]: sign * (s["x_px"] / s["e_px"] - 1) for s in tr})
        g = g.groupby(g.index.year).mean() * 100
        out[f"year|{side}"] = {int(k): round(float(v), 3) for k, v in g.items()}
        L.append(f"| {NAME[side]} | " + " | ".join(f"{g.get(y, float('nan')):+.2f}%" for y in range(idx[0].year, 2027)) + " |")
    (ROOT / "results_walls945.json").write_text(json.dumps(out, indent=1, default=str))
    (ROOT / "results_walls945.md").write_text("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 200)
