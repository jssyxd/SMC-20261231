#!/usr/bin/env python3
"""Run rea-quant dissect on v7 ledgers with matching 10m market dirs + extract summary."""
from __future__ import annotations

import json, subprocess, sys, time
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent
RUNS = ROOT / "rea_quant_runs"; RUNS.mkdir(exist_ok=True)


def main():
    meta = []
    for lp in sorted((ROOT / "ledgers").glob("*.csv")):
        name = lp.stem
        out = RUNS / name / "dissect"
        if (out / "forensics.json").exists():
            print("skip", name, flush=True); continue
        out.mkdir(parents=True, exist_ok=True)
        ex = "okx" if name.startswith("okx") else ("bybit" if name.startswith("bybit") else "binance_um")
        cmd = [sys.executable, "-m", "rea_quant.cli", "dissect", str(lp), "-o", str(out),
               "--name", name, "--initial-balance", "5000"]
        md = ROOT / f"market_{ex}"
        if md.is_dir():
            cmd += ["--market-dir", str(md)]
        t0 = time.time()
        p = subprocess.run(cmd, capture_output=True, text=True)
        meta.append({"name": name, "rc": p.returncode, "sec": round(time.time() - t0, 1),
                     "stderr_tail": p.stderr[-500:]})
        print(name, "rc=", p.returncode, "sec=", round(time.time() - t0, 1), flush=True)
        if p.returncode != 0:
            print(p.stderr[-1200:], flush=True)
    (ROOT / "run_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    # extraction
    rows = []
    for d in sorted(RUNS.iterdir()):
        fp = d / "dissect" / "forensics.json"
        if not fp.exists():
            continue
        doc = json.loads(fp.read_text(encoding="utf-8"))
        fx = doc.get("forensics", {}); hl = fx.get("headline", {})
        b = doc.get("botness", {}); ds = doc.get("decomposition", {}) or {}
        er = doc.get("exit_reverse", {}) or {}
        ea = ds.get("entry_alpha", {}) or {}; sa = ds.get("sizing_alpha", {}) or {}
        mm = fx.get("mae_mfe", {}) or {}
        win = er.get("winner") if isinstance(er, dict) else None
        feas = doc.get("feasibility", {}) or {}
        rows.append(dict(
            name=d.name, closed_positions=hl.get("closed_positions"), net_pnl_usd=hl.get("net_pnl_usd"),
            win_rate=hl.get("win_rate"), profit_factor=hl.get("profit_factor"),
            daily_sharpe_ann=hl.get("daily_sharpe_ann"), max_drawdown_pct=hl.get("max_drawdown_pct"),
            median_hold_sec=hl.get("median_hold_sec"), bot_score=b.get("bot_score"),
            archetype=b.get("primary_archetype"), feasibility=feas.get("traffic_light"),
            barrier_codes=",".join(feas.get("barrier_codes", []) or []),
            entry_alpha_delta_pct=ea.get("entry_alpha_delta_pct"), entry_alpha_p=ea.get("stale_shift_p_value"),
            sizing_rho=sa.get("spearman_size_return_rho"), sizing_cov_delta=sa.get("sizing_cov_delta"),
            exit_rule_winner=(win.get("rule") if isinstance(win, dict) else win),
            mae_median_pct=mm.get("median_mae_pct"), mfe_median_pct=mm.get("median_mfe_pct"),
        ))
    rdf = pd.DataFrame(rows) if rows else pd.DataFrame()
    rdf.to_csv(ROOT / "rea_quant_summary.csv", index=False)
    (ROOT / "rea_quant_summary.json").write_text(json.dumps(rows, indent=2, default=str), encoding="utf-8")
    print(rdf.round(3).to_string(index=False) if len(rdf) else "no outputs")


if __name__ == "__main__":
    main()
