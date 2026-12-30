#!/usr/bin/env python3
"""Add governed 15m datasets (6) to smc_matrix_v6 from v5 5m and refresh manifest/audit/warmup."""
import hashlib, json, os
import numpy as np
import pandas as pd
from pathlib import Path
import build_v6_governed as B

GOV = Path("W:/database/03_governed_lake/v2_parquet_lake/crypto/smc_matrix_v6")
man = json.loads((GOV / "manifest.json").read_text())
audit = json.loads((GOV / "audit_report.json").read_text())
warm = json.loads((GOV / "warmup_audit.json").read_text())
SLICES = B.SLICES
# add 15m datasets
for ex, syms in B.EXCH.items():
    for sym in syms:
        p5 = f"{B.LAKE}/smc_matrix_v5/{ex}/{sym}/5m/{sym}_5m.parquet"
        df5 = pd.read_parquet(p5)
        d = B.compose(df5, "15m")
        outdir = GOV / ex / sym / "15m"
        outdir.mkdir(parents=True, exist_ok=True)
        outp = outdir / f"{sym}_15m.parquet"
        d.to_parquet(outp, index=False)
        inv = B.invariants(d, "15m")
        status = "PASS" if all(v == 0 for v in inv.values()) else "FAIL"
        sha = B.sha256(outp)
        key = f"{ex}/{sym}/15m"
        audit["datasets"][key] = {"checks": inv, "status": status, "rows": int(len(d)),
                                  "start": str(d["datetime"].iloc[0]), "end": str(d["datetime"].iloc[-1]),
                                  "sha256": sha}
        man["datasets"] = [x for x in man["datasets"] if not (x["exchange"] == ex and x["symbol"] == sym and x["tf"] == "15m")]
        man["datasets"].append({"exchange": ex, "symbol": sym, "tf": "15m", "path": str(outp),
                                "rows": int(len(d)), "sha256": sha, "governance_status": status,
                                "source": "composed_from_smc_matrix_v5_5m"})
        close_dt = d["timestamp"].to_numpy() + B.TF_MS["15m"]
        for name, s_ms, e_ms in zip(B.SLICE_NAMES, B.SLICE_STARTS_MS, B.SLICE_ENDS_MS):
            wb = int((close_dt <= s_ms).sum())
            sb = int(((close_dt > s_ms) & (close_dt <= e_ms)).sum())
            warm[f"{ex}/{sym}/15m/{name}"] = {"warmup_bars": wb, "slice_bars": sb}
# sort datasets deterministically by exchange, symbol, tf order
tf_order = list(B.TF_MS.keys())
man["datasets"] = sorted(man["datasets"], key=lambda x: (x["exchange"], x["symbol"], tf_order.index(x["tf"])))
man["timeframes"] = tf_order
man["tf_ms"] = B.TF_MS
man["warmup_audit_count"] = len(warm)
wbad = {k: v for k, v in warm.items() if v["warmup_bars"] < 200 or v["slice_bars"] <= 0}
man["warmup_failures"] = len(wbad)
man["overall_status"] = "PASS" if all(d["governance_status"] == "PASS" for d in man["datasets"]) and not wbad else "FAIL"
audit["overall_status"] = man["overall_status"]
audit["warmup_failures"] = wbad
(GOV / "manifest.json").write_text(json.dumps(man, indent=2, ensure_ascii=False))
(GOV / "audit_report.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False))
(GOV / "warmup_audit.json").write_text(json.dumps(warm, indent=2))
print("datasets", len(man["datasets"]), "status", man["overall_status"], "warmup", len(warm), "wbad", len(wbad))
for k in list(warm):
    if "/15m/" in k:
        print(k, warm[k]); break
print("15m rows", [d["rows"] for d in man["datasets"] if d["tf"] == "15m"])
