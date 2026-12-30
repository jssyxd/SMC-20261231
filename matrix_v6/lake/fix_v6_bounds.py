#!/usr/bin/env python3
"""Recompute v6 warmup_audit + manifest slices with the v3/v4/v5 slice bounds (no data rewrite needed)."""
import json
from pathlib import Path
import numpy as np
import pandas as pd

GOV6 = Path("W:/database/03_governed_lake/v2_parquet_lake/crypto/smc_matrix_v6")
SLICES = [("2026-09-15_2026-09-30", "2026-09-15", "2026-10-01"),
          ("2026-10-01_2026-10-15", "2026-10-01", "2026-10-16"),
          ("2026-10-16_2026-10-31", "2026-10-16", "2026-11-01"),
          ("2026-11-01_2026-11-15", "2026-11-01", "2026-11-16"),
          ("2026-11-16_2026-11-30", "2026-11-16", "2026-12-01"),
          ("2026-12-01_2026-12-15", "2026-12-01", "2026-12-16"),
          ("2026-12-16_2026-12-30", "2026-12-16", "2026-12-30")]
TF_MS = {"1m": 60000, "5m": 300000, "10m": 600000, "20m": 1200000, "30m": 1800000,
         "45m": 2700000, "60m": 3600000, "2h": 7200000, "4h": 14400000, "1d": 86400000}
man = json.loads((GOV6 / "manifest.json").read_text())
warm = {}
for d in man["datasets"]:
    ex, sym, tf = d["exchange"], d["symbol"], d["tf"]
    df = pd.read_parquet(d["path"], columns=["timestamp"])
    close_dt = df["timestamp"].to_numpy() + TF_MS[tf]
    for name, a, b in SLICES:
        s_ms = int(pd.Timestamp(a, tz="UTC").value // 1_000_000)
        e_ms = int(pd.Timestamp(b, tz="UTC").value // 1_000_000)
        wb = int((close_dt <= s_ms).sum())
        sb = int(((close_dt > s_ms) & (close_dt <= e_ms)).sum())
        warm[f"{ex}/{sym}/{tf}/{name}"] = {"warmup_bars": wb, "slice_bars": sb}
wbad = {k: v for k, v in warm.items() if v["warmup_bars"] < 200 or v["slice_bars"] <= 0}
man["slices"] = [{"name": n, "start": a, "end_exclusive": b,
                  "start_ms": int(pd.Timestamp(a, tz="UTC").value // 1_000_000),
                  "end_ms": int(pd.Timestamp(b, tz="UTC").value // 1_000_000),
                  "bounds": "(start_ms, end_ms]"} for n, a, b in SLICES]
man["warmup_audit_count"] = len(warm)
man["warmup_failures"] = len(wbad)
man["slice_convention"] = "v3/v4/v5: (start_ms, end_ms] with next-day 00:00 end; last slice ends 2026-12-30 00:00 UTC"
(GOV6 / "warmup_audit.json").write_text(json.dumps(warm, indent=2))
(GOV6 / "manifest.json").write_text(json.dumps(man, indent=2, ensure_ascii=False))
ar = json.loads((GOV6 / "audit_report.json").read_text())
ar["warmup_failures"] = wbad
(GOV6 / "audit_report.json").write_text(json.dumps(ar, indent=2, ensure_ascii=False))
print("warmup entries:", len(warm), "min warmup:", min(v["warmup_bars"] for v in warm.values()),
      "min slice:", min(v["slice_bars"] for v in warm.values()), "failures:", len(wbad))
print("slices:")
for s in man["slices"]:
    print(" ", s["name"], s["start"], s["end_exclusive"], s["start_ms"], s["end_ms"])
for k in ["okx/BTC-USDT-SWAP/5m/2026-09-15_2026-09-30", "okx/BTC-USDT-SWAP/1d/2026-09-15_2026-09-30", "okx/BTC-USDT-SWAP/1d/2026-12-16_2026-12-30"]:
    print(k, warm[k])
