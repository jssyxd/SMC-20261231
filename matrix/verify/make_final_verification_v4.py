#!/usr/bin/env python3
"""Render v4 final verification + results report."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

BASE = Path(__file__).resolve().parents[1]
V = BASE / "verify"
OUT = V / "FINAL_VERIFICATION_REPORT_V4.md"
DIMS1 = ["timeframe"]
DIMS2 = ["session", "timeframe"]


def md(df: pd.DataFrame) -> str:
    cols = list(df.columns)
    lines = ["| " + " | ".join(map(str, cols)) + " |", "| " + " | ".join("---" for _ in cols) + " |"]
    for row in df.itertuples(index=False):
        lines.append("| " + " | ".join(f"{v:,.2f}" if isinstance(v, float) else str(v) for v in row) + " |")
    return "\n".join(lines)


def main() -> None:
    r = json.loads((V / "full_audit_report.json").read_text(encoding="utf-8"))
    sm = pd.read_parquet(BASE / "compare" / "summary_combined.parquet")
    L = ["# Matrix v4 独立验证与结果报告（10m/20m/25m/40m/45m × 美股时段）", ""]
    L += ["## 1. 覆盖与双引擎一致性", "",
          "| engine | rows | expected | missing | extra | dups | nulls | cap violations |",
          "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for eng in ("nautilus", "vectorbt"):
        if eng not in r:
            L.append(f"| {eng} | missing | | | | | | |")
            continue
        c = r[eng]["coverage"]
        caps = sum(x["cap_violations"] for x in r[eng]["cap"])
        L.append(f"| {eng} | {c['rows']} | {c['expected']} | {c['missing']} | {c['extra']} | {c['dups']} | {c['null_cells']} | {caps} |")
    if "parity" in r:
        p = r["parity"]
        L += ["", f"逐键对比: compared={p['compared']}, mismatch_rows={p['mismatch_rows']}", "",
              "| metric | max_abs_diff | within_tol | mismatch |", "|---|---:|---:|---:|"]
        for k in ["n_trades_closed", "gross_pnl", "fees", "net_pnl_realized", "final_equity", "total_net_pnl"]:
            v = p[k]
            L.append(f"| {k} | {v['max_abs_diff']:.6g} | {v['within_tol']} | {v['mismatch']} |")
        ls = r["ledger_sample"]
        L += ["", f"逐笔台账抽样: sampled={ls['sampled']}, equal={ls['equal']}, diff={ls['diff']}", ""]

    L += ["## 2. 数据溯源与价格核对", ""]
    for eng in ("nautilus", "vectorbt"):
        if eng not in r:
            continue
        for ex, v in r[eng]["provenance"].items():
            if isinstance(v, dict):
                L.append(f"- {eng}/{ex} provenance: datasets={v['datasets']}, sha_ok={v['sha_ok']}, rows_ok={v['rows_ok']}, consumed strategy={v['rows_consumed']['strategy']:,}, fine={v['rows_consumed']['fine']:,}")
        for pc in r[eng]["price_checks"]:
            L.append(f"- {eng}/{pc['exchange']} exit_px==governed close: " + ", ".join(f"{k.split('_')[0]}={v}" for k, v in pc.items() if k.endswith("exit_px_eq_governed_close")))
        for tvs in r[eng]["trade_vs_summary"]:
            L.append(f"- {eng}/{tvs['exchange']} trades vs summary: n_mismatch={tvs['n_mismatch']}, max_diff={tvs['net_realized_max_diff']:.2g}")
    L.append("")

    for ex in ("okx", "bybit"):
        g = sm[sm["exchange"] == ex].copy()
        g["net"] = g["total_net_pnl_nautilus"].astype(float)
        g["trades"] = g["n_trades_closed_nautilus"].astype(int)
        cfg = (g.groupby(["session", "timeframe", "universe", "min_score", "direction", "entry_mode"])
               .agg(total_net=("net", "sum"), mean_net=("net", "mean"),
                    positive_slices=("net", lambda s: int((s > 0).sum())), trades=("trades", "sum"))
               .reset_index().sort_values("total_net", ascending=False))
        L += [f"## 3.{'1' if ex == 'okx' else '2'} {ex.upper()} 结果（7 切片 × 1,920 配置）", "",
              f"全部切片-配置合计净盈亏: {g['net'].sum():,.2f} USDT；正收益配置（7 切片合计）数: {int((cfg['total_net'] > 0).sum())} / {len(cfg)}", ""]
        L += ["Top 12 配置（按 7 切片合计净盈亏）:", "", md(cfg.head(12).round(2)), ""]
        L += ["按 session × timeframe 汇总（每配置切片均值 / 正收益切片-配置数）:", ""]
        st = (g.groupby(["session", "timeframe"]).agg(mean_net=("net", "mean"), total_net=("net", "sum"),
                                                     positive=("net", lambda s: int((s > 0).sum())), n=("net", "size"))
              .reset_index())
        L += [md(st.round(2)), ""]
        L += ["session 边际:", "", md(g.groupby("session").agg(mean_net=("net", "mean"), positive=("net", lambda s: int((s > 0).sum())), n=("net", "size")).reset_index().round(2)), ""]
        L += ["timeframe 边际:", "", md(g.groupby("timeframe").agg(mean_net=("net", "mean"), positive=("net", lambda s: int((s > 0).sum())), n=("net", "size")).reset_index().round(2)), ""]
        L += ["direction / entry_mode 边际:", "",
              md(pd.concat([g.groupby("direction").agg(mean_net=("net", "mean"), positive=("net", lambda s: int((s > 0).sum())), n=("net", "size")).reset_index(),
                            g.groupby("entry_mode").agg(mean_net=("net", "mean"), positive=("net", lambda s: int((s > 0).sum())), n=("net", "size")).reset_index().assign(direction="")], ignore_index=True).round(2)), ""]
        L += ["切片汇总:", "", md(g.groupby("slice").agg(total_net=("net", "sum"), mean_net=("net", "mean"), positive=("net", lambda s: int((s > 0).sum())), n=("net", "size")).reset_index().round(2)), ""]
    L += ["## 4. 方法与限制", "",
          "- 数据：5m 扩展历史（2026-07-01..2026-12-30）合成 10m/20m/25m/40m/45m（epoch 对齐整桶）；细粒度成交使用 v3 governed 10s（缺口区间按 SPEC 视为未成交）。",
          "- 时段：America/New_York 本地时间，NYSE 假日与提前收盘已按 pandas_market_calendars 复核 0 差异；session 过滤后各自 200-bar 预热（warmup 审计最小 468 根）。",
          "- 冻结策略：u/C 门控删除、TP2=2R（3.0ATR）、SL 1.5ATR+0.5% 兜底、1% 风险、3x 保证金、3 连亏冷却 48 bar、maker 2bps/taker 5bps、持仓 1/1/2/2。",
          "- 资金费率未计入；无滑点/部分成交。", ""]
    OUT.write_text("\n".join(L), encoding="utf-8")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
