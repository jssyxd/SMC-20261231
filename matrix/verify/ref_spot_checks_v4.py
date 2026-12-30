#!/usr/bin/env python3
"""Randomized spot checks of a v4 engine summary against the independent ref simulator."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ref_sim_v4 as R  # noqa: E402

BASE = Path(__file__).resolve().parents[1]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", default="nautilus")
    ap.add_argument("--n", type=int, default=8)
    ap.add_argument("--seed", type=int, default=20261231)
    a = ap.parse_args()
    sm = pd.concat([pd.read_parquet(BASE / "results" / a.engine / ex / f"summary_{ex}.parquet") for ex in ("okx", "bybit")], ignore_index=True)
    rng = np.random.default_rng(a.seed)
    picks = sm.iloc[rng.choice(len(sm), size=min(a.n, len(sm)), replace=False)]
    out = []
    for row in picks.itertuples(index=False):
        ex = row.exchange
        r = R.sim(ex, row.timeframe, row.slice, row.session, row.universe, int(row.min_score), row.direction, row.entry_mode)
        ok = (int(row.n_trades_closed) == r["n_trades_closed"]
              and abs(float(row.final_equity) - r["final_equity"]) < 1e-3
              and abs(float(row.fees) - r["fees"]) < 1e-3
              and int(row.n_signals) == r["n_signals"]
              and int(row.n_orders) == r["n_orders"])
        rec = dict(exchange=ex, slice=row.slice, session=row.session, universe=row.universe,
                   min_score=int(row.min_score), timeframe=row.timeframe, direction=row.direction,
                   entry_mode=row.entry_mode, match=bool(ok), engine_trades=int(row.n_trades_closed),
                   ref_trades=r["n_trades_closed"], engine_final_eq=float(row.final_equity),
                   ref_final_eq=r["final_equity"], engine_signals=int(row.n_signals), ref_signals=r["n_signals"])
        out.append(rec)
        print(json.dumps(rec), flush=True)
    summary = {"engine": a.engine, "n": len(out), "matched": sum(x["match"] for x in out),
               "failed": [x for x in out if not x["match"]]}
    (BASE / "verify" / f"ref_spot_{a.engine}.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "failed"}))


if __name__ == "__main__":
    main()
