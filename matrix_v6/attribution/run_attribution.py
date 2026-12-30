#!/usr/bin/env python3
"""Run `rea-quant dissect` on every ledger in ledgers/ and extract the summary table."""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LEDGERS = ROOT / "ledgers"
RUNS = ROOT / "rea_quant_runs"
RUNS.mkdir(exist_ok=True)


def main() -> None:
    only = sys.argv[1:] if len(sys.argv) > 1 else None
    meta = []
    for lp in sorted(LEDGERS.glob("*.csv")):
        name = lp.stem
        if only and name not in only:
            continue
        out = RUNS / name / "dissect"
        if (out / "forensics.json").exists():
            print("skip existing", name, flush=True)
            continue
        out.mkdir(parents=True, exist_ok=True)
        cmd = [sys.executable, "-m", "rea_quant.cli", "dissect", str(lp), "-o", str(out),
               "--name", name, "--initial-balance", "5000"]
        if name.startswith("best_"):
            ex = name.split("_")[1]
            md = ROOT / f"market_{ex}"
            if md.is_dir():
                cmd += ["--market-dir", str(md)]
        t0 = time.time()
        p = subprocess.run(cmd, capture_output=True, text=True)
        meta.append({"name": name, "returncode": p.returncode, "seconds": round(time.time() - t0, 1),
                     "stdout_tail": p.stdout[-800:], "stderr_tail": p.stderr[-800:]})
        print(name, "rc=", p.returncode, "sec=", round(time.time() - t0, 1), flush=True)
        if p.returncode != 0:
            print(p.stderr[-1500:], flush=True)
    (ROOT / "run_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    subprocess.run([sys.executable, str(ROOT / "extract_rea_quant.py")])


if __name__ == "__main__":
    main()
