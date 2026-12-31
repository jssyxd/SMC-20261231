#!/usr/bin/env python3
"""Curated spot checks of a v7 engine summary against independent ref_sim_v7 (3 venues, early/late periods, 3 scores)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ref_sim_v7 as R  # noqa: E402

BASE = Path(__file__).resolve().parents[1]
SPOTS = [
    ("binance_um", "2020-01-16_2020-02-01", 95),
    ("binance_um", "2020-03-16_2020-04-01", 90),
    ("binance_um", "2021-11-16_2021-12-01", 100),
    ("binance_um", "2023-06-01_2023-06-16", 95),
    ("binance_um", "2024-03-01_2024-03-16", 100),
    ("binance_um", "2025-01-16_2025-02-01", 90),
    ("binance_um", "2026-11-16_2026-12-01", 95),
    ("binance_um", "2026-12-16_2027-01-01", 100),
    ("okx", "2026-01-16_2026-02-01", 95),
    ("okx", "2026-06-16_2026-07-01", 90),
    ("okx", "2026-12-16_2027-01-01", 100),
    ("bybit", "2026-01-16_2026-02-01", 95),
    ("bybit", "2026-09-01_2026-09-16", 100),
    ("bybit", "2026-12-16_2027-01-01", 90),
]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", required=True)
    a = ap.parse_args()
    parts = []
    for ex in ("binance_um", "okx", "bybit"):
        p = BASE / "results" / a.engine / ex / f"summary_{ex}.parquet"
        if p.is_file():
            parts.append(pd.read_parquet(p))
    sm = pd.concat(parts, ignore_index=True)
    out = []
    for ex, slc, sc in SPOTS:
        m = sm[(sm.exchange == ex) & (sm.slice == slc) & (sm.min_score == sc) &
               (sm.timeframe == "10m") & (sm.sl_variant == "sl250") &
               (sm.universe == "BTC+ETH") & (sm.direction == "short_only") & (sm.entry_mode == "m2_limit_close")]
        if not len(m):
            rec = dict(exchange=ex, slice=slc, min_score=sc, match=False, status="missing_row")
            out.append(rec); print(json.dumps(rec), flush=True); continue
        row = m.iloc[0]
        r = R.sim(ex, slc, "BTC+ETH", sc, "short_only", "m2_limit_close", "sl250")
        ok = (int(row.n_trades_closed) == r["n_trades_closed"]
              and abs(float(row.final_equity) - r["final_equity"]) < 1e-2
              and abs(float(row.fees) - r["fees"]) < 1e-2
              and int(row.n_signals) == r["n_signals"]
              and int(row.n_orders) == r["n_orders"])
        rec = dict(exchange=ex, slice=slc, min_score=sc, match=bool(ok),
                   engine_trades=int(row.n_trades_closed), ref_trades=r["n_trades_closed"],
                   engine_final_eq=float(row.final_equity), ref_final_eq=r["final_equity"],
                   engine_fees=float(row.fees), ref_fees=r["fees"],
                   engine_signals=int(row.n_signals), ref_signals=r["n_signals"])
        out.append(rec)
        print(json.dumps(rec), flush=True)
    summary = {"engine": a.engine, "n": len(out), "matched": sum(x["match"] for x in out),
               "failed": [x for x in out if not x["match"]]}
    (BASE / "verify" / f"ref_spot_{a.engine}.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "failed"}))


if __name__ == "__main__":
    main()
