"""Test 21 summary: reads research/results_mm/*.json, applies the pre-registered overall verdict, writes results_mm/summary.{md,json}."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

D = Path(__file__).resolve().parent / "results_mm"
VIDEO = {"spx": 135, "dow": 47, "rut": -104}


def main():
    base = {p.stem[:-4]: json.loads(p.read_text()) for p in sorted(D.glob("*_1p0.json"))}
    stress = {p.stem[:-4]: json.loads(p.read_text()) for p in sorted(D.glob("*_2p0.json"))}
    new = [k for k, v in base.items() if v["group"] != "reference"]
    ndx = pd.Series(base["ndx"]["daily_R"]) if "ndx" in base and base["ndx"].get("daily_R") else None
    rows, runs, tradeR, daily = [], [], [], []
    for k, v in base.items():
        a = v["rows"]["all|full"]
        s = stress.get(k, {}).get("rows", {}).get("all|full", {})
        rd = a.get("random_direction", {})
        corr = None
        if ndx is not None and k != "ndx" and v.get("daily_R"):
            d = pd.Series(v["daily_R"])
            idx = pd.Index(sorted(set(d.index) | set(ndx.index)))
            x, y = d.reindex(idx, fill_value=0), ndx.reindex(idx, fill_value=0)
            corr = round(float(np.corrcoef(x, y)[0, 1]), 2)
        rows.append({"market": k, "group": v["group"], "from": v["first"], "trades": a.get("trades"), "total_R": a.get("total_R"),
                     "PF": a.get("profit_factor"), "years+": a.get("years_positive"), "R_2012_19": v["rows"]["2012-19|full"].get("total_R"),
                     "R_2020_26": v["rows"]["2020-26|full"].get("total_R"), "long_R": a.get("long_R"), "short_R": a.get("short_R"),
                     "simple_exit_R": v["rows"]["all|simple"].get("total_R"), "rand_median": rd.get("median_R"), "p": rd.get("p"),
                     "stress_R": s.get("total_R"), "stress_PF": s.get("profit_factor"), "cost_RT_in_R": v.get("cost_round_trip_in_R_median"),
                     "corr_ndx": corr, "pass": v.get("market_pass"), "worth_demo": v.get("worth_demo")})
        if k in new and rd.get("runs"):
            runs.append(np.array(rd["runs"]))
            tradeR += v.get("trade_R", [])
            daily.append(pd.Series(v["daily_R"]))
    df = pd.DataFrame(rows)
    n_pass = int(df[df.market.isin(new)]["pass"].fillna(False).sum())
    tR = np.array(tradeR)
    basket_R = float(tR.sum())
    basket_pf = float(tR[tR > 0].sum() / -tR[tR <= 0].sum())
    L = min(len(r) for r in runs)
    rnd = np.sum([r[:L] for r in runs], axis=0)
    basket_p = float((rnd >= basket_R).mean())
    overall = n_pass >= 3 and basket_R > 0 and basket_pf >= 1.10 and basket_p < 0.05
    bd = pd.concat(daily, axis=1).fillna(0).sum(axis=1).sort_index()
    bd.index = pd.to_datetime(bd.index)
    by_year = bd.groupby(bd.index.year).sum().round(1)
    groups = df[df.market.isin(new)].groupby("group")[["total_R", "R_2012_19", "R_2020_26", "stress_R"]].sum().round(1)
    out = {"n_new_markets": len(new), "n_pass": n_pass, "basket_total_R": round(basket_R, 1), "basket_PF": round(basket_pf, 3),
           "basket_random_median": round(float(np.median(rnd)), 1), "basket_p": round(basket_p, 4),
           "basket_by_year": {int(k): v for k, v in by_year.items()}, "overall": "PASS" if overall else "FAIL",
           "replication_2020_26": {k: {"ours": base[k]["rows"]["2020-26|full"].get("total_R"), "video": VIDEO[k]} for k in VIDEO if k in base},
           "groups": groups.reset_index().to_dict("records"), "markets": rows}
    (D / "summary.json").write_text(json.dumps(out, indent=1, default=str))
    md = ["# Test 21 summary", "", df.to_markdown(index=False), "", groups.to_markdown(), "",
          f"Markets passing: {n_pass}/{len(new)}. Basket: {basket_R:.1f}R, PF {basket_pf:.2f}, random median {np.median(rnd):.1f}, p {basket_p:.4f}.",
          f"Basket by year: {dict(by_year)}", f"Replication 2020-26: {out['replication_2020_26']}", f"OVERALL: {out['overall']}"]
    (D / "summary.md").write_text("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
