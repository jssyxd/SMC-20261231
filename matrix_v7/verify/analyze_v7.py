#!/usr/bin/env python3
"""Aggregate v7 long-history half-month results: venue/year/month-half/scores + trade stats."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parents[1]
CMP = BASE / "compare"
RES = BASE / "results"
CMP.mkdir(exist_ok=True)
VENUES = ["binance_um", "okx", "bybit"]


def load_trades(ex: str) -> pd.DataFrame:
    frames = []
    for p in sorted((RES / "nautilus" / ex / "trades").glob("*.parquet")):
        frames.append(pd.read_parquet(p))
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def main() -> None:
    sm = pd.read_parquet(CMP / "summary_combined.parquet")
    sm["min_score"] = sm["min_score"].astype(int)
    sm["net"] = sm["total_net_pnl_nautilus"].astype(float)
    sm["realized"] = sm["net_pnl_realized_nautilus"].astype(float)
    sm["gross"] = sm["gross_pnl_nautilus"].astype(float)
    sm["fees"] = sm["fees_nautilus"].astype(float)
    sm["trades"] = sm["n_trades_closed_nautilus"].astype(int)
    sm["open_pos"] = sm["n_open_positions_nautilus"].astype(int)
    sm["open_float"] = sm["net"] - sm["realized"]
    sm["slice_start"] = sm["slice"].str.slice(0, 10)
    sm["year"] = sm["slice_start"].str.slice(0, 4).astype(int)
    # half: first half ends 16th -> slice start day 01; second half starts 16th
    sm["half"] = np.where(sm["slice_start"].str.slice(8, 10) == "16", "H2", "H1")
    sm = sm.sort_values(["exchange", "min_score", "slice_start"]).reset_index(drop=True)

    # per-slice table (all scores)
    slices_out = sm[["exchange", "min_score", "slice", "slice_start", "half", "year",
                     "net", "realized", "gross", "fees", "open_float", "trades", "open_pos",
                     "return_pct_nautilus", "max_drawdown_pct_nautilus", "win_rate_nautilus",
                     "profit_factor_nautilus", "sharpe_annualized_nautilus"]].copy()
    slices_out = slices_out.rename(columns=lambda c: c.replace("_nautilus", ""))
    slices_out.to_csv(CMP / "half_month_slices.csv", index=False)

    # venue x min_score summary
    def agg_summary(g: pd.DataFrame) -> pd.Series:
        return pd.Series({
            "n_slices": int(len(g)),
            "total_net": float(g["net"].sum()),
            "mean_net_per_slice": float(g["net"].mean()),
            "median_net_per_slice": float(g["net"].median()),
            "std_net_per_slice": float(g["net"].std(ddof=1)) if len(g) > 1 else 0.0,
            "positive_slices": int((g["net"] > 0).sum()),
            "positive_slice_share": float((g["net"] > 0).mean()),
            "total_gross": float(g["gross"].sum()),
            "total_fees": float(g["fees"].sum()),
            "trades": int(g["trades"].sum()),
            "mean_return_pct": float(g["return_pct_nautilus"].mean()),
            "worst_slice_net": float(g["net"].min()),
            "worst_slice_return_pct": float(g["return_pct_nautilus"].min()),
            "worst_slice_max_dd_pct": float(g["max_drawdown_pct_nautilus"].min()),
            "mean_slice_max_dd_pct": float(g["max_drawdown_pct_nautilus"].mean()),
        })
    def group_summary(df, keys):
        rows = []
        for k, g in df.groupby(keys):
            rec = dict(zip(keys if isinstance(keys, list) else [keys], k if isinstance(k, tuple) else (k,)))
            rec.update(agg_summary(g).to_dict())
            rows.append(rec)
        return pd.DataFrame(rows)
    def cast_int(df):
        for c in ("n_slices", "positive_slices", "trades"):
            if c in df.columns:
                df[c] = df[c].astype(int)
        return df
    vs = cast_int(group_summary(sm, ["exchange", "min_score"]))
    vs.to_csv(CMP / "venue_score_summary.csv", index=False)

    # primary score = 95 by venue
    prim = sm[sm["min_score"] == 95].copy()
    vy = cast_int(group_summary(prim, ["exchange", "year"]))
    vy.to_csv(CMP / "venue_year_summary_score95.csv", index=False)
    vh = cast_int(group_summary(prim, ["exchange", "half"]))
    vh.to_csv(CMP / "venue_half_summary_score95.csv", index=False)
    v95 = cast_int(group_summary(prim, ["exchange"]))
    v95.to_csv(CMP / "venue_summary_score95.csv", index=False)

    # trade-level stats from nautilus (per venue x score; per venue x year for score95)
    tr_rows = []
    for ex in VENUES:
        tr = load_trades(ex)
        if tr.empty:
            continue
        ct_map = {"okx": {"BTC": 0.01, "ETH": 0.1}, "bybit": {"BTC": 1.0, "ETH": 1.0},
                  "binance_um": {"BTC": 1.0, "ETH": 1.0}}[ex]
        tr["ct"] = tr["symbol"].map(ct_map)
        tr["notional"] = tr["qty"].astype(float) * tr["ct"] * tr["entry_px"].astype(float)
        tr["hold_min"] = (tr["exit_ts"].astype("int64") - tr["entry_ts"].astype("int64")) / 60000.0
        tr["year"] = tr["slice"].str.slice(0, 4).astype(int)
        for sc in (90, 95, 100):
            s = tr[tr["min_score"] == sc]
            if len(s):
                tr_rows.append(dict(exchange=ex, grouping="score", key=str(sc), n=int(len(s)),
                                    gross_mean=float(s["gross_pnl"].mean()), fees_mean=float(s["fees"].mean()),
                                    net_mean=float(s["net_pnl"].mean()), win_rate_net=float((s["net_pnl"] > 0).mean()),
                                    tp_rate=float((s["reason"] == "TAKE_PROFIT").mean()),
                                    median_hold_min=float(s["hold_min"].median()),
                                    mean_notional=float(s["notional"].mean())))
        s = tr[tr["min_score"] == 95]
        for yr, s2 in s.groupby("year"):
            if len(s2):
                tr_rows.append(dict(exchange=ex, grouping="year", key=str(yr), n=int(len(s2)),
                                    gross_mean=float(s2["gross_pnl"].mean()), fees_mean=float(s2["fees"].mean()),
                                    net_mean=float(s2["net_pnl"].mean()), win_rate_net=float((s2["net_pnl"] > 0).mean()),
                                    tp_rate=float((s2["reason"] == "TAKE_PROFIT").mean()),
                                    median_hold_min=float(s2["hold_min"].median()),
                                    mean_notional=float(s2["notional"].mean())))
    tdf = pd.DataFrame(tr_rows)
    tdf.to_csv(CMP / "trade_stats.csv", index=False)

    # exact trades vs summary reconciliation
    recs = []
    for ex in VENUES:
        tr = load_trades(ex)
        if tr.empty:
            continue
        tg = tr.groupby(["min_score"]).agg(n_tr=("net_pnl", "size"), net_tr=("net_pnl", "sum"), gross_tr=("gross_pnl", "sum")).reset_index()
        sg = sm[sm["exchange"] == ex].groupby(["min_score"]).agg(n_sm=("trades", "sum"), realized=("realized", "sum"), gross=("gross", "sum")).reset_index()
        m = tg.merge(sg, on="min_score")
        recs.append({"exchange": ex, "n_max_diff": int((m["n_tr"] - m["n_sm"]).abs().max()),
                     "net_max_diff": float((m["net_tr"] - m["realized"]).abs().max()),
                     "gross_max_diff": float((m["gross_tr"] - m["gross"]).abs().max())})
    pd.set_option("display.width", 300)
    print("reconciliation:", recs)
    print("\nvenue_score_summary:")
    print(vs.round(2).to_string(index=False))
    print("\nvenue_summary_score95:")
    print(v95.round(2).to_string(index=False))
    print("\nvenue_year_summary_score95:")
    print(vy.round(2).to_string(index=False))
    print("\nvenue_half_summary_score95:")
    print(vh.round(2).to_string(index=False))
    print("\ntrade_stats:")
    print(tdf.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
