#!/usr/bin/env python3
"""Curated spot checks of a v6 engine summary against independent ref simulator.

Covers all 13 (timeframe, sl_variant) cells, both exchanges and all entry modes.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ref_sim_v6 as R  # noqa: E402

BASE = Path(__file__).resolve().parents[1]
SPOTS = [
    ("okx", "1d", "base", "2026-11-01_2026-11-15", "BTC+ETH", 75, "long_short", "m1_existing"),
    ("bybit", "1d", "base", "2026-12-16_2026-12-30", "BTC+ETH+BNB", 60, "short_only", "m3_limit_0.1atr"),
    ("okx", "1d", "base", "2026-10-01_2026-10-15", "BTC", 85, "long_short", "m2_limit_close"),
    ("bybit", "4h", "base", "2026-09-15_2026-09-30", "BTC+ETH", 60, "short_only", "m2_limit_close"),
    ("okx", "2h", "base", "2026-12-01_2026-12-15", "ETH", 80, "long_short", "m3_limit_0.1atr"),
    ("okx", "60m", "base", "2026-09-15_2026-09-30", "BTC+ETH", 100, "short_only", "m2_limit_close"),
    ("bybit", "60m", "base", "2026-10-16_2026-10-31", "BTC+ETH+BNB", 75, "long_short", "m1_existing"),
    ("okx", "45m", "base", "2026-11-16_2026-11-30", "BTC+ETH", 70, "short_only", "m2_limit_close"),
    ("okx", "45m", "sl250", "2026-11-16_2026-11-30", "BTC+ETH", 70, "short_only", "m2_limit_close"),
    ("bybit", "60m", "sl250", "2026-10-16_2026-10-31", "BTC+ETH+BNB", 75, "long_short", "m1_existing"),
    ("bybit", "30m", "sl250", "2026-11-01_2026-11-15", "BTC+ETH+BNB", 60, "short_only", "m3_limit_0.1atr"),
    ("okx", "20m", "sl250", "2026-10-16_2026-10-31", "BTC+ETH+BNB", 75, "long_short", "m1_existing"),
    ("okx", "15m", "sl250", "2026-10-01_2026-10-15", "BTC+ETH", 75, "long_short", "m1_existing"),
    ("okx", "10m", "sl250", "2026-12-01_2026-12-15", "BTC+ETH", 85, "short_only", "m2_limit_close"),
    ("okx", "5m", "sl250", "2026-12-16_2026-12-30", "BTC", 90, "long_short", "m3_limit_0.1atr"),
    ("bybit", "1m", "sl250", "2026-11-16_2026-11-30", "BTC", 75, "short_only", "m1_existing"),
]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", required=True)
    a = ap.parse_args()
    sm = pd.concat([pd.read_parquet(BASE / "results" / a.engine / ex / f"summary_{ex}.parquet") for ex in ("okx", "bybit")], ignore_index=True)
    out = []
    for ex, tf, slv, slc, uni, sc, dr, mode in SPOTS:
        m = sm[(sm.exchange == ex) & (sm.timeframe == tf) & (sm.sl_variant == slv) & (sm.slice == slc) &
               (sm.universe == uni) & (sm.min_score == sc) & (sm.direction == dr) & (sm.entry_mode == mode)]
        if not len(m):
            rec = dict(exchange=ex, tf=tf, sl_variant=slv, slice=slc, universe=uni, min_score=sc,
                       direction=dr, entry_mode=mode, match=False, status="missing_row")
            out.append(rec); print(json.dumps(rec), flush=True); continue
        row = m.iloc[0]
        r = R.sim(ex, tf, slc, uni, sc, dr, mode, slv)
        ok = (int(row.n_trades_closed) == r["n_trades_closed"]
              and abs(float(row.final_equity) - r["final_equity"]) < 1e-3
              and abs(float(row.fees) - r["fees"]) < 1e-3
              and int(row.n_signals) == r["n_signals"]
              and int(row.n_orders) == r["n_orders"])
        rec = dict(exchange=ex, tf=tf, sl_variant=slv, slice=slc, universe=uni, min_score=sc,
                   direction=dr, entry_mode=mode, match=bool(ok), engine_trades=int(row.n_trades_closed),
                   ref_trades=r["n_trades_closed"], engine_final_eq=float(row.final_equity),
                   ref_final_eq=r["final_equity"], engine_fees=float(row.fees), ref_fees=r["fees"],
                   engine_signals=int(row.n_signals), ref_signals=r["n_signals"])
        out.append(rec)
        print(json.dumps(rec), flush=True)
    summary = {"engine": a.engine, "n": len(out), "matched": sum(x["match"] for x in out),
               "failed": [x for x in out if not x["match"]]}
    (BASE / "verify" / f"ref_spot_{a.engine}.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "failed"}))


if __name__ == "__main__":
    main()
