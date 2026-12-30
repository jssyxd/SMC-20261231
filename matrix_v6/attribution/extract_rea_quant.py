#!/usr/bin/env python3
"""Extract concise rea-quant forensic metrics from all v6 dissect outputs into one table."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
RUNS = ROOT / "rea_quant_runs"
rows = []
for d in sorted(RUNS.iterdir()):
    fp = d / "dissect" / "forensics.json"
    if not fp.exists():
        continue
    doc = json.loads(fp.read_text(encoding="utf-8"))
    fx = doc.get("forensics", {})
    hl = fx.get("headline", {})
    b = doc.get("botness", {})
    e = doc.get("exit_reverse", {}) or {}
    ds = doc.get("decomposition", {}) or {}
    sl = (e.get("stop_loss_audit") or {}) if isinstance(e, dict) else {}
    winner = e.get("winner") if isinstance(e, dict) else None
    feas = doc.get("feasibility", {}) or {}
    ea = ds.get("entry_alpha", {}) or {}
    fx2 = fx or {}
    sa = (ds.get("sizing_alpha") or {}) if isinstance(ds, dict) else {}
    cc = fx2.get("concurrency_and_exposure", {}) or {}
    em = fx2.get("execution_modes", {}) or {}
    sr = fx2.get("structural_regime_shift", {}) or {}
    rows.append(dict(
        name=d.name,
        closed_positions=hl.get("closed_positions"),
        net_pnl_usd=hl.get("net_pnl_usd"),
        win_rate=hl.get("win_rate"),
        profit_factor=hl.get("profit_factor"),
        daily_sharpe_ann=hl.get("daily_sharpe_ann"),
        max_drawdown_pct=hl.get("max_drawdown_pct"),
        median_hold_sec=hl.get("median_hold_sec"),
        bot_score=b.get("bot_score"),
        bot_verdict=b.get("verdict"),
        archetype=b.get("primary_archetype"),
        archetype_conf=b.get("primary_confidence"),
        feasibility=feas.get("traffic_light"),
        feasibility_tier=feas.get("tier"),
        barrier_codes=",".join(feas.get("barrier_codes", []) or []),
        exit_rule_winner=(winner.get("rule") if isinstance(winner, dict) else winner),
        exit_holdout_score=(winner.get("holdout_score") if isinstance(winner, dict) else None),
        entry_alpha_delta_pct=ea.get("entry_alpha_delta_pct"),
        entry_alpha_p=ea.get("stale_shift_p_value"),
        best_price_stop_pct=sl.get("best_price_stop_pct") if isinstance(sl, dict) else None,
        sizing_rho=sa.get("spearman_size_return_rho"),
        sizing_cov_delta=sa.get("sizing_cov_delta"),
        passive_limit_share=em.get("passive_limit_share"),
        logical_orders_per_day=em.get("logical_orders_per_day"),
        peak_concurrent_positions=cc.get("peak_concurrent_positions"),
        simultaneous_long_short_rate=cc.get("simultaneous_long_short_rate"),
        regime_shift_detected=sr.get("detected"),
        dsr=doc.get("dsr"),
    ))
df = pd.DataFrame(rows)
df.to_csv(ROOT / "rea_quant_summary.csv", index=False)
(ROOT / "rea_quant_summary.json").write_text(json.dumps(rows, indent=2, default=str), encoding="utf-8")
print(df.to_string(index=False) if len(df) else "no dissect outputs yet")
