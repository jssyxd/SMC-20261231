#!/usr/bin/env python3
"""Aggregate v6 results: cell / arm / paired SL-variant comparisons + trade-level stats."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parents[1]
CMP = BASE / "compare"
RES = BASE / "results"
CMP.mkdir(exist_ok=True)
TF_ORDER = ["1m", "5m", "10m", "15m", "20m", "30m", "45m", "60m", "2h", "4h", "1d"]
CFG = ["timeframe", "sl_variant", "universe", "min_score", "direction", "entry_mode"]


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
    sm["arm"] = np.where(sm["sl_variant"] == "sl250", "A_sl250_small_tf", "B_base_large_tf")
    sm["tf_order"] = sm["timeframe"].map({t: i for i, t in enumerate(TF_ORDER)})

    # trade-level per exchange/cell
    tr_frames = []
    for ex in ("okx", "bybit"):
        tr = load_trades(ex)
        if tr.empty:
            continue
        tr["exchange"] = ex
        tr["ct"] = np.where(tr["symbol"] == "ETH", 0.1, 0.01) if ex == "okx" else 1.0
        tr["notional"] = tr["qty"].astype(float) * tr["ct"] * tr["entry_px"].astype(float)
        tr["hold_min"] = (tr["exit_ts"].astype("int64") - tr["entry_ts"].astype("int64")) / 60000.0
        tr_frames.append(tr)
    tr_all = pd.concat(tr_frames, ignore_index=True)
    tcell = (tr_all.groupby(["exchange", "timeframe", "sl_variant"]).agg(
        n=("net_pnl", "size"), gross_mean=("gross_pnl", "mean"), fees_mean=("fees", "mean"),
        net_mean=("net_pnl", "mean"), win_rate_gross=("gross_pnl", lambda x: float((x > 0).mean())),
        win_rate_net=("net_pnl", lambda x: float((x > 0).mean())),
        tp_rate=("reason", lambda x: float((x == "TAKE_PROFIT").mean())),
        sl_rate=("reason", lambda x: float((x == "STOP_LOSS").mean())),
        median_hold_min=("hold_min", "median"), mean_hold_min=("hold_min", "mean"),
        mean_notional=("notional", "mean")).reset_index())
    tcell["tf_order"] = tcell["timeframe"].map({t: i for i, t in enumerate(TF_ORDER)})
    tcell = tcell.sort_values(["exchange", "tf_order"]).drop(columns="tf_order")
    tcell.to_csv(CMP / "cell_trade_stats.csv", index=False)

    # ---- cell summary ----
    cell = (sm.groupby(["exchange", "timeframe", "sl_variant", "arm"])
            .agg(total_net=("net", "sum"), mean_net=("net", "mean"), median_net=("net", "median"),
                 realized_net=("realized", "sum"), total_gross=("gross", "sum"), total_fees=("fees", "sum"),
                 open_float=("open_float", "sum"), open_positions=("open_pos", "sum"),
                 trades=("trades", "sum"), n_rows=("net", "size"),
                 share_positive_rows=("net", lambda s: float((s > 0).mean())),
                 share_positive_realized=("realized", lambda s: float((s > 0).mean())))
            .reset_index())
    cfg_tot = (sm.groupby(["exchange"] + CFG)
               .agg(total_net=("net", "sum"), realized_net=("realized", "sum"), trades=("trades", "sum"))
               .reset_index())
    cpos = (cfg_tot.groupby(["exchange", "timeframe", "sl_variant"])
            .agg(n_configs=("total_net", "size"),
                 configs_positive=("total_net", lambda s: int((s > 0).sum())),
                 configs_positive_realized=("realized_net", lambda s: int((s > 0).sum())),
                 cfg_mean_net=("total_net", "mean"),
                 cfg_trades_mean=("trades", "mean")).reset_index())
    cell = cell.merge(cpos, on=["exchange", "timeframe", "sl_variant"], how="left")
    cell["tf_order"] = cell["timeframe"].map({t: i for i, t in enumerate(TF_ORDER)})
    cell = cell.merge(tcell.drop(columns=[c for c in ("n",) if c in tcell.columns]),
                      on=["exchange", "timeframe", "sl_variant"], how="left")
    cell = cell.sort_values(["exchange", "arm", "tf_order"]).drop(columns="tf_order")
    cell.to_csv(CMP / "cell_summary.csv", index=False)

    # ---- per-slice cell ----
    psc = (sm.groupby(["exchange", "slice", "timeframe", "sl_variant", "arm"])
           .agg(total_net=("net", "sum"), realized_net=("realized", "sum"), mean_net=("net", "mean"),
                trades=("trades", "sum"), share_positive_rows=("net", lambda s: float((s > 0).mean())))
           .reset_index())
    psc.to_csv(CMP / "per_slice_cell.csv", index=False)

    # ---- arm summary ----
    def arm_agg(g: pd.DataFrame) -> pd.DataFrame:
        return (g.groupby(["exchange", "arm"])
                .agg(total_net=("net", "sum"), realized_net=("realized", "sum"),
                     total_gross=("gross", "sum"), total_fees=("fees", "sum"),
                     open_float=("open_float", "sum"), open_positions=("open_pos", "sum"),
                     trades=("trades", "sum"), n_rows=("net", "size"),
                     mean_net_per_cfg_slice=("net", "mean"), mean_realized_per_cfg_slice=("realized", "mean"),
                     share_positive_rows=("net", lambda s: float((s > 0).mean())),
                     share_positive_realized=("realized", lambda s: float((s > 0).mean())))
                .reset_index())
    arm = arm_agg(sm)
    both = sm.copy(); both["exchange"] = "both"
    arm = pd.concat([arm, arm_agg(both)], ignore_index=True)
    arm.to_csv(CMP / "arm_summary.csv", index=False)

    # arm A excluding 1m/5m (core comparison)
    core = sm[~((sm["arm"].str.startswith("A")) & (sm["timeframe"].isin(["1m", "5m"])))].copy()
    arm_core = arm_agg(core)
    arm_core.to_csv(CMP / "arm_summary_excl_1m_5m.csv", index=False)

    # ---- paired 45m / 60m base vs sl250 ----
    paired_rows = []
    for ex in ("okx", "bybit", "both"):
        for tf in ("45m", "60m"):
            g = sm if ex == "both" else sm[sm["exchange"] == ex]
            b = g[(g["timeframe"] == tf) & (g["sl_variant"] == "base")]
            s = g[(g["timeframe"] == tf) & (g["sl_variant"] == "sl250")]
            if not len(b) or not len(s):
                continue
            bt = tr_all[(tr_all["timeframe"] == tf) & (tr_all["sl_variant"] == "base")]
            st = tr_all[(tr_all["timeframe"] == tf) & (tr_all["sl_variant"] == "sl250")]
            if ex != "both":
                bt = bt[bt["exchange"] == ex]; st = st[st["exchange"] == ex]
            paired_rows.append(dict(
                exchange=ex, timeframe=tf,
                base_total_net=float(b["net"].sum()), sl250_total_net=float(s["net"].sum()),
                d_total_net=float(s["net"].sum() - b["net"].sum()),
                base_realized=float(b["realized"].sum()), sl250_realized=float(s["realized"].sum()),
                d_realized=float(s["realized"].sum() - b["realized"].sum()),
                base_gross=float(b["gross"].sum()), sl250_gross=float(s["gross"].sum()),
                d_gross=float(s["gross"].sum() - b["gross"].sum()),
                base_fees_all=float(b["fees"].sum()), sl250_fees_all=float(s["fees"].sum()),
                d_fees_all=float(s["fees"].sum() - b["fees"].sum()),
                base_trades=int(b["trades"].sum()), sl250_trades=int(s["trades"].sum()),
                d_trades=int(s["trades"].sum() - b["trades"].sum()),
                base_gross_mean=float(bt["gross_pnl"].mean()), sl250_gross_mean=float(st["gross_pnl"].mean()),
                base_fees_mean=float(bt["fees"].mean()), sl250_fees_mean=float(st["fees"].mean()),
                base_net_mean=float(bt["net_pnl"].mean()), sl250_net_mean=float(st["net_pnl"].mean()),
                base_tp_rate=float((bt["reason"] == "TAKE_PROFIT").mean()),
                sl250_tp_rate=float((st["reason"] == "TAKE_PROFIT").mean()),
                base_mean_notional=float(bt["notional"].mean()), sl250_mean_notional=float(st["notional"].mean()),
            ))
    pd.DataFrame(paired_rows).to_csv(CMP / "paired_45m_60m_base_vs_sl250.csv", index=False)

    # ---- trades vs summary exact reconciliation (realized) ----
    tg = tr_all.groupby(["exchange", "timeframe", "sl_variant"]).agg(
        tr_net=("net_pnl", "sum"), tr_gross=("gross_pnl", "sum"), tr_fees=("fees", "sum"), tr_n=("net_pnl", "size")).reset_index()
    sg = sm.groupby(["exchange", "timeframe", "sl_variant"]).agg(
        realized=("realized", "sum"), gross=("gross", "sum"), trades=("trades", "sum")).reset_index()
    rec = tg.merge(sg, on=["exchange", "timeframe", "sl_variant"])
    print("reconciliation max diffs: net", float((rec.tr_net - rec.realized).abs().max()),
          "gross", float((rec.tr_gross - rec.gross).abs().max()), "n", int((rec.tr_n - rec.trades).abs().max()))

    pd.set_option("display.width", 250)
    print("\ncell_summary:")
    cols = ["exchange", "timeframe", "sl_variant", "arm", "total_net", "realized_net", "total_gross", "total_fees",
            "open_float", "trades", "mean_net", "share_positive_rows", "configs_positive", "n_configs"]
    print(cell[cols].round(2).to_string(index=False))
    print("\narm_summary:")
    print(arm.round(2).to_string(index=False))
    print("\narm_summary_excl_1m_5m:")
    print(arm_core.round(2).to_string(index=False))
    print("\npaired 45m/60m:")
    print(pd.DataFrame(paired_rows).round(2).to_string(index=False))


if __name__ == "__main__":
    main()
