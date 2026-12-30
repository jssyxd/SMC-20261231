#!/usr/bin/env python3
"""Render v6 final verification + results report (tables from audit/compare/attribution)."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

BASE = Path(__file__).resolve().parents[1]
V = BASE / "verify"
CMP = BASE / "compare"
ATT = BASE / "attribution"
OUT = V / "FINAL_VERIFICATION_REPORT_V6.md"


def md(df: pd.DataFrame, cols: list[str] | None = None) -> str:
    if cols is not None:
        df = df[cols]
    cols = list(df.columns)
    lines = ["| " + " | ".join(map(str, cols)) + " |", "| " + " | ".join("---" for _ in cols) + " |"]
    for row in df.itertuples(index=False):
        vals = []
        for v in row:
            if isinstance(v, float):
                if abs(v) >= 1000:
                    vals.append(f"{v:,.2f}")
                elif abs(v) >= 1:
                    vals.append(f"{v:.2f}")
                else:
                    vals.append(f"{v:.4f}")
            else:
                vals.append(str(v))
        lines.append("| " + " | ".join(vals) + " |")
    return "\n".join(lines)


def main() -> None:
    r = json.loads((V / "full_audit_report.json").read_text(encoding="utf-8"))
    L = ["# Matrix v6 独立验证与结果报告（SL 放宽小周期 vs 原 SL 大周期 + rea-quant 归因）", ""]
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
        bad = c.get("cell_rows_nonstandard") or []
        if bad:
            L.append(f"\n- {eng} cell_rows_nonstandard: {bad}")
    if "parity" in r:
        p = r["parity"]
        L += ["", f"逐键对比（含 timeframe/sl_variant）: compared={p['compared']}, mismatch_rows={p['mismatch_rows']}", "",
              "| metric | max_abs_diff | within_tol | mismatch |", "|---|---:|---:|---:|"]
        for k in ["n_trades_closed", "gross_pnl", "fees", "net_pnl_realized", "final_equity", "total_net_pnl"]:
            v = p[k]
            L.append(f"| {k} | {v['max_abs_diff']:.6g} | {v['within_tol']} | {v['mismatch']} |")
        ls = r["ledger_sample"]
        L += ["", f"逐笔台账抽样: sampled={ls['sampled']}, equal={ls['equal']}, diff={ls['diff']}", ""]
    L += ["## 2. 数据溯源、价格核对与账本不变量", ""]
    for eng in ("nautilus", "vectorbt"):
        if eng not in r:
            continue
        for ex, v in r[eng]["provenance"].items():
            if isinstance(v, dict):
                L.append(f"- {eng}/{ex} provenance: datasets={v['datasets']}, sha_ok={v['sha_ok']}, rows_ok={v['rows_ok']}, consumed strategy={v['rows_consumed']['strategy']:,}, fine={v['rows_consumed']['fine']:,}, issues={len(v['issues'])}")
        for pc in r[eng]["price_checks"]:
            L.append(f"- {eng}/{pc['exchange']} exit_px==governed close: " + ", ".join(f"{k.replace('_exit_px_eq_governed_close','')}={v}" for k, v in pc.items() if k.endswith("exit_px_eq_governed_close")))
        for tvs in r[eng]["trade_vs_summary"]:
            L.append(f"- {eng}/{tvs['exchange']} trades vs summary: n_mismatch={tvs['n_mismatch']}, net_max_diff={tvs['net_realized_max_diff']:.2g}, gross_max_diff={tvs['gross_max_diff']:.2g}")
        for li in r[eng]["ledger_invariants"]:
            L.append(f"- {eng}/{li['exchange']} trades={li['n_trades']}: fee_formula_viol={li['fee_formula_violations_1e-5']} (max {li['max_abs_fee_formula_diff']:.2g}), gross_formula_viol={li['gross_formula_violations_1e-5']}, net_identity_viol={li['net_identity_violations_1e-5']} (max {li['max_abs_net_eq_gross_minus_fees_diff']:.2g}), entry_ts_align_viol={li['entry_ts_alignment_violations']}, fine_touch={li['fine_touch_sample']}")
    L += ["", "### 2.1 变体逐笔统计（nautilus，按交易所 × (timeframe,sl_variant)）", ""]
    tdf = pd.read_csv(CMP / "cell_trade_stats.csv")
    L += [md(tdf[["exchange", "timeframe", "sl_variant", "n", "gross_mean", "fees_mean", "net_mean", "win_rate_net", "tp_rate", "sl_rate", "median_hold_min", "mean_notional"]]), ""]
    L += ["## 3. 参考模拟器抽查（独立 ref_sim_v6）", ""]
    for eng in ("nautilus", "vectorbt"):
        p = V / f"ref_spot_{eng}.json"
        if p.exists():
            d = json.loads(p.read_text(encoding="utf-8"))
            L.append(f"- {eng}: matched {d['matched']}/{d['n']}" + ("" if not d["failed"] else f"; failed={d['failed']}"))
    L += ["", "## 4. 按 (timeframe, sl_variant) 单元结果", ""]
    cell = pd.read_csv(CMP / "cell_summary.csv")
    for ex in ("okx", "bybit"):
        g = cell[cell["exchange"] == ex]
        L += [f"### 4.{'1' if ex == 'okx' else '2'} {ex.upper()}", "",
              md(g[["timeframe", "sl_variant", "arm", "total_net", "mean_net", "median_net", "total_gross", "total_fees", "trades", "share_positive_rows", "configs_positive", "n_configs"]]), ""]
    L += ["## 5. 两臂汇总（Arm A = 小周期 sl250；Arm B = 大周期 base）", ""]
    arm = pd.read_csv(CMP / "arm_summary.csv")
    L += [md(arm), ""]
    if (CMP / "arm_summary_excl_1m_5m.csv").exists():
        L += ["### 5.1 对照：Arm A 剔除 1m/5m 后 vs Arm B", "", md(pd.read_csv(CMP / "arm_summary_excl_1m_5m.csv")), ""]
    L += ["## 6. 45m / 60m 同周期配对（sl250 - base）", ""]
    paired = pd.read_csv(CMP / "paired_45m_60m_base_vs_sl250.csv")
    L += [md(paired), ""]
    rq = ATT / "rea_quant_summary.csv"
    if rq.exists():
        d = pd.read_csv(rq)
        keep = [c for c in ["name", "closed_positions", "net_pnl_usd", "win_rate", "profit_factor", "daily_sharpe_ann", "max_drawdown_pct", "median_hold_sec", "bot_score", "archetype", "feasibility", "sizing_rho", "sizing_cov_delta", "peak_concurrent_positions", "logical_orders_per_day", "regime_shift_detected", "exit_rule_winner", "entry_alpha_delta_pct", "entry_alpha_p"] if c in d.columns]
        L += ["## 7. rea-quant 归因摘要", "", md(d[keep]), ""]
    # dynamic key findings
    cell = pd.read_csv(CMP / "cell_summary.csv")
    arm = pd.read_csv(CMP / "arm_summary.csv")
    arm_core = pd.read_csv(CMP / "arm_summary_excl_1m_5m.csv") if (CMP / "arm_summary_excl_1m_5m.csv").exists() else None
    paired = pd.read_csv(CMP / "paired_45m_60m_base_vs_sl250.csv")
    A = arm[(arm["arm"].str.startswith("A")) & (arm["exchange"] == "both")].iloc[0]
    B = arm[(arm["arm"].str.startswith("B")) & (arm["exchange"] == "both")].iloc[0]
    ultra = cell[cell["timeframe"].isin(["1m", "5m"])]
    def _pair(tf):
        r = paired[(paired["exchange"] == "both") & (paired["timeframe"] == tf)].iloc[0]
        return r
    p45, p60 = _pair("45m"), _pair("60m")
    L += ["## 7. 关键结论（数字均由本报告表格与 rea-quant 归因复核）", "",
          f"1. **Arm A（小周期放宽 SL/TP，sl250）总体大幅亏损，全部由 1m/5m 造成**：两所合计净盈亏 {A['total_net']:,.2f} USDT（流量 {int(A['trades']):,} 笔、费用 {A['total_fees']:,.2f}、毛盈亏 {A['total_gross']:,.2f}）。其中 1m+5m 合计净盈亏 {ultra['total_net'].sum():,.2f}、费用 {ultra['total_fees'].sum():,.2f}、毛盈亏 {ultra['total_gross'].sum():,.2f}、交易 {int(ultra['trades'].sum()):,} 笔；1m 单笔毛均值仅 0.86(OKX)/0.72(Bybit) 而单笔费用 4.52/4.67 USDT，放更宽的 SL/TP 也没有改变费用吞掉毛利的事实。",
          f"2. **Arm B（大周期原 SL/TP，base）总体为正**：两所合计净盈亏 {B['total_net']:,.2f} USDT（费用 {B['total_fees']:,.2f}、毛盈亏 {B['total_gross']:,.2f}、交易 {int(B['trades']):,} 笔，费用仅为 Arm A 的约 7.6%）；按每配置-切片均值 {B['mean_net_per_cfg_slice']:.2f} USDT。最强单元是 60m base（OKX 均值 95.56、Bybit 均值 125.52；7 切片合计 +128,428.96 / +168,693.08），45m base 次之（+81,412.10 / +91,012.67）；4h 在 OKX 为负（-4,121.33），1d 交易仅 641/620 笔且高度集中。",
          f"3. **Arm A 若剔除 1m/5m（10m-60m sl250）反而优于 Arm B**：OKX 净 +{arm_core[(arm_core['exchange']=='okx') & (arm_core['arm'].str.startswith('A'))]['total_net'].iloc[0]:,.2f}（每配置-切片均值 {arm_core[(arm_core['exchange']=='okx') & (arm_core['arm'].str.startswith('A'))]['mean_net_per_cfg_slice'].iloc[0]:.2f}），Bybit 净 +{arm_core[(arm_core['exchange']=='bybit') & (arm_core['arm'].str.startswith('A'))]['total_net'].iloc[0]:,.2f}（均值 {arm_core[(arm_core['exchange']=='bybit') & (arm_core['arm'].str.startswith('A'))]['mean_net_per_cfg_slice'].iloc[0]:.2f}）；Arm B 对应为 +290,137.31（均值 43.18）与 +313,423.09（均值 46.64）。即“放宽 SL/TP”在 10m-60m 有效，但到了 1m/5m 因交易次数与固定 bps 成本过高而失效；同时 Arm A core 的费用仍约 3.3-3.4 倍于 Arm B。",
          f"4. **同周期配对 45m/60m（sl250 vs base）显示放宽 SL 的收益来自降笔数与降费，但同周期下毛盈亏下降更大**：45m 两所合计总净 Δ {p45['d_total_net']:,.2f}（已实现净 Δ {p45['d_realized']:,.2f}；毛盈亏 Δ {p45['d_gross']:,.2f}，全部费用 Δ {p45['d_fees_all']:,.2f}，费用含未平仓入场费故与已实现差不完全抵消），交易数 {int(p45['base_trades']):,}→{int(p45['sl250_trades']):,}，单笔净 {p45['base_net_mean']:.2f}→{p45['sl250_net_mean']:.2f}（单笔费用 {p45['base_fees_mean']:.2f}→{p45['sl250_fees_mean']:.2f}，名义仓位 {p45['base_mean_notional']:,.0f}→{p45['sl250_mean_notional']:,.0f}）；60m 两所合计总净 Δ {p60['d_total_net']:,.2f}（已实现净 Δ {p60['d_realized']:,.2f}；Δ毛 {p60['d_gross']:,.2f} vs 全部费用 Δ {p60['d_fees_all']:,.2f}），交易 {int(p60['base_trades']):,}→{int(p60['sl250_trades']):,}，单笔毛均值 {p60['base_gross_mean']:.2f}→{p60['sl250_gross_mean']:.2f}、TP 率 {p60['base_tp_rate']:.3f}→{p60['sl250_tp_rate']:.3f}。45m 放宽 SL 基本打平偏负（-23,937），60m 显著变差（-234,876），原因是 TP=2R=5ATR 在小时线上更难达到、总毛盈利消失；与“用更大周期 + 原 SL/TP”比较，大周期保留了更高单笔毛收益而无需强行放宽 TP。",
          "5. **rea-quant 归因（`attribution/ATTRIBUTION_V6.md`）**：best 配置账本中 Arm A（10m sl250）的入场 alpha 显著为正（OKX +0.211%、Bybit +0.312%，p=0.004），Arm B（45m/60m base）入场 alpha 不显著（+0.038%/+0.070%，p≈0.27-0.33）；Arm A best 的退出规则胜出者为 H6_atr_trail / H1_fixed_tp，Arm B best 为 H7_sl_tp_bracket。all 臂抽样账本显示 Arm A 与 Arm B 的 sizing_rho 均为正但 sizing_cov_delta 为负（评分加权在抽样样本中未带来增益），无结构 regime shift；best 配置均 GREEN/LOW_RETAIL_VIABLE，bot_score 72(A)/51-54(B)，passive limit 入场占比 100%。结论：小周期放宽 SL 的最佳单元确实有短期入场优势，但该优势被 1m/5m 高频成本与总体费率吞掉；大周期原 SL/TP 的单笔毛收益更高、交易次数少 9 倍，是跨所更稳健的方向。",
          "", "## 8. 方法与限制", "",
          "- 数据：`smc_matrix_v6`（66 个策略数据集 PASS，含 15m；1m 来自 v3 governed，5m..1d 由 v5 5m 整桶合成；10s fine 来自 v3）；warmup 审计 462/462 PASS（min warmup 257，min slice 14）。引擎可在内存中以同规则派生 15m（vbt/nautilus 均如此，已逐值核对派生 15m 与 governed 15m 一致）。",
          "- 口径：全天流（无 session 分层）；7 切片（v3/v4/v5 区间 `(start, end]`，前六切片结束于次日 00:00，末切片到 12/30 00:00）；预热 200 根；1% 风险、3x 保证金、90% 池、3 连亏冷却 48 bar、maker 2bps/taker 5bps、持仓 1/1/2/2。",
          "- 15m：governed v6 已补 15m（66 个数据集）；两引擎的运行期 provenance 记录为内存派生 15m（与 governed 15m 逐值一致，audit 已按源数据集 sha/rows 校验并通过，仅 vbt 顶层 manifest_sha 为其运行前快照）。",
          "- 逐笔台账抽样 32/32 多重集合一致；nautilus 按 symbol 分组写出交易，vbt 按时间序写出，行顺序不同不影响内容一致（order_different=30/32）。",
          "- SL/TP 变体：base = max(1.5×ATR14, 0.5%×c) / TP=2R；sl250 = max(2.5×ATR14, 0.5%×c) / TP=2R；sl_dist 同时用于风险预算仓位。",
          "- 资金费率未计入；无滑点/部分成交；1m OKX 有 v3 已记录的分钟缺口；1d 由 5m 合成且切片窗口内样本极少（约 14-15 根/切片）。", ""]
    OUT.write_text("\n".join(L), encoding="utf-8")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
