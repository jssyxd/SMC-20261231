#!/usr/bin/env python3
"""Cross-timeframe trade-frequency vs expected-return analysis using v3/v4/v5 verified summaries."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parents[2]
V3 = BASE / "matrix_v3_20260915"
V4 = BASE / "matrix_v4_20260915"
V5 = BASE / "matrix_v5_20260915"
OUT = Path(__file__).resolve().parents[1] / "compare"
SLICE_DAYS = {
    "2026-09-15_2026-09-30": 16.0, "2026-10-01_2026-10-15": 15.0, "2026-10-16_2026-10-31": 16.0,
    "2026-11-01_2026-11-15": 15.0, "2026-11-16_2026-11-30": 15.0, "2026-12-01_2026-12-15": 15.0,
    "2026-12-16_2026-12-30": 14.0,
}
TF_ORDER = ["15m", "30m", "45m", "60m", "2h", "4h"]


def load_matrix(root: Path, engine: str = "nautilus") -> pd.DataFrame:
    frames = []
    for ex in ("okx", "bybit"):
        p = root / "results" / engine / ex / f"summary_{ex}.parquet"
        if not p.is_file():
            return pd.DataFrame()
        d = pd.read_parquet(p)
        d["exchange"] = ex
        frames.append(d)
    return pd.concat(frames, ignore_index=True)


def main() -> None:
    d3 = load_matrix(V3)
    d4 = load_matrix(V4)
    d5 = load_matrix(V5)
    d3["matrix"] = "v3"
    d4["matrix"] = "v4"
    d5["matrix"] = "v5"
    if "session" not in d3.columns:
        d3["session"] = "all_day"
    df = pd.concat([d3, d4, d5], ignore_index=True)
    df["slice_days"] = df["slice"].map(SLICE_DAYS)
    df["trades_per_day"] = df["n_trades_closed"] / df["slice_days"]
    df["net"] = df["total_net_pnl"].astype(float)
    df["gross"] = df["gross_pnl"].astype(float)
    df["fee_sum"] = df["fees"].astype(float)

    # 1) Trades per day by timeframe / exchange / session (mean over config-slices)
    rows = []
    for tf in TF_ORDER:
        sub = df[df["timeframe"] == tf]
        if sub.empty:
            continue
        for ex in ("okx", "bybit", "both"):
            s = sub if ex == "both" else sub[sub["exchange"] == ex]
            for sess in sorted(s["session"].unique()):
                ss = s[s["session"] == sess]
                rows.append({
                    "timeframe": tf, "exchange": ex, "session": sess,
                    "config_slices": len(ss),
                    "mean_trades_per_day": round(float(ss["trades_per_day"].mean()), 2),
                    "median_trades_per_day": round(float(ss["trades_per_day"].median()), 2),
                    "p10": round(float(ss["trades_per_day"].quantile(0.10)), 2),
                    "p90": round(float(ss["trades_per_day"].quantile(0.90)), 2),
                    "mean_trades_per_slice": round(float(ss["n_trades_closed"].mean()), 1),
                    "mean_net_per_slice": round(float(ss["net"].mean()), 2),
                    "mean_gross_per_slice": round(float(ss["gross"].mean()), 2),
                    "mean_fees_per_slice": round(float(ss["fee_sum"].mean()), 2),
                    "mean_net_per_trade": round(float(ss["net"].sum() / max(ss["n_trades_closed"].sum(), 1)), 3),
                    "positive_config_slices_share": round(float((ss["net"] > 0).mean()), 3),
                })
    tpd = pd.DataFrame(rows)
    tpd.to_csv(OUT / "trade_frequency_by_timeframe.csv", index=False)

    # Session-combined daily trades for v4/v5 (sum of open + closed per config-slice)
    combo_rows = []
    for tf in TF_ORDER:
        sub = df[df["timeframe"] == tf]
        if sub.empty:
            continue
        for ex in ("okx", "bybit"):
            s = sub[sub["exchange"] == ex]
            if sorted(s["session"].unique()) == ["us_closed", "us_open"]:
                piv = s.groupby(["slice", "universe", "min_score", "timeframe", "direction", "entry_mode"]).agg(
                    tpd=("trades_per_day", "sum"), net=("net", "sum"), gross=("gross", "sum"), fees=("fee_sum", "sum")).reset_index()
                combo_rows.append({"timeframe": tf, "exchange": ex, "session": "open+closed (independent runs summed)",
                                   "config_slices": len(piv),
                                   "mean_trades_per_day": round(float(piv["tpd"].mean()), 2),
                                   "median_trades_per_day": round(float(piv["tpd"].median()), 2),
                                   "mean_net_per_slice": round(float(piv["net"].mean()), 2),
                                   "mean_gross_per_slice": round(float(piv["gross"].mean()), 2),
                                   "mean_fees_per_slice": round(float(piv["fees"].mean()), 2)})
            else:
                s2 = s.copy()
                combo_rows.append({"timeframe": tf, "exchange": ex, "session": "all_day (v3)",
                                   "config_slices": len(s2),
                                   "mean_trades_per_day": round(float(s2["trades_per_day"].mean()), 2),
                                   "median_trades_per_day": round(float(s2["trades_per_day"].median()), 2),
                                   "mean_net_per_slice": round(float(s2["net"].mean()), 2),
                                   "mean_gross_per_slice": round(float(s2["gross"].mean()), 2),
                                   "mean_fees_per_slice": round(float(s2["fee_sum"].mean()), 2)})
    combo = pd.DataFrame(combo_rows)
    combo.to_csv(OUT / "trade_frequency_combined.csv", index=False)

    # 2) Trade count vs expected return relationship per timeframe (within-tf correlation) and pooled v4+v5 (same method)
    def spearman(x, y):
        return float(pd.Series(x).rank().corr(pd.Series(y).rank()))

    rel = []
    for tf in TF_ORDER:
        sub = df[df["timeframe"] == tf]
        if sub.empty:
            continue
        for ex in ("okx", "bybit"):
            s = sub[sub["exchange"] == ex]
            rel.append({
                "timeframe": tf, "exchange": ex, "n_config_slices": len(s),
                "spearman_trades_vs_net": round(spearman(s["n_trades_closed"], s["net"]), 3),
                "mean_net_per_slice": round(float(s["net"].mean()), 2),
                "mean_gross_per_slice": round(float(s["gross"].mean()), 2),
                "mean_fees_per_slice": round(float(s["fee_sum"].mean()), 2),
                "fee_to_abs_gross_ratio": round(float(s["fee_sum"].abs().sum() / max(s["gross"].abs().sum(), 1e-9)), 3),
            })
    rel_df = pd.DataFrame(rel)
    rel_df.to_csv(OUT / "trades_vs_return_relation.csv", index=False)

    # pooled same-method v4+v5 (session-split timeframes 45m/60m/2h/4h) trade-count quartile table
    same = df[df["matrix"].isin(["v4", "v5"]) & df["timeframe"].isin(["45m", "60m", "2h", "4h"])].copy()
    qrows = []
    for tf in ["45m", "60m", "2h", "4h"]:
        s = same[same["timeframe"] == tf]
        if s.empty:
            continue
        s = s.copy()
        s["q"] = pd.qcut(s["n_trades_closed"].rank(method="first"), 4, labels=["Q1_lowest_trades", "Q2", "Q3", "Q4_highest_trades"])
        for q, g in s.groupby("q", observed=True):
            qrows.append({"timeframe": tf, "quartile": str(q), "n": len(g),
                          "mean_trades_per_day": round(float(g["trades_per_day"].mean()), 2),
                          "mean_net": round(float(g["net"].mean()), 2),
                          "mean_gross": round(float(g["gross"].mean()), 2),
                          "mean_fees": round(float(g["fee_sum"].mean()), 2),
                          "win_share": round(float((g["net"] > 0).mean()), 3)})
    pd.DataFrame(qrows).to_csv(OUT / "trade_quartile_by_timeframe.csv", index=False)

    # 3) Cross-timeframe summary (pooled configs, mean per slice) for chart-like table
    cross = (df.groupby(["timeframe", "exchange"]).agg(
        config_slices=("net", "size"),
        mean_trades_per_day=("trades_per_day", "mean"),
        mean_net=("net", "mean"),
        mean_gross=("gross", "mean"),
        mean_fees=("fee_sum", "mean"),
        pos_share=("net", lambda s: (s > 0).mean()),
    ).reset_index())
    cross.to_csv(OUT / "cross_timeframe_summary.csv", index=False)
    print(tpd.to_string(index=False))
    print("\n=== combined trades/day ===")
    print(combo.to_string(index=False))
    print("\n=== relation ===")
    print(rel_df.to_string(index=False))
    print("\n=== quartiles (v4+v5 same method) ===")
    print(pd.DataFrame(qrows).to_string(index=False))
    print("\n=== cross ===")
    print(cross.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
