#!/usr/bin/env python3
"""Render v7 final verification + long-history half-month results report."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

BASE = Path(__file__).resolve().parents[1]
V = BASE / "verify"
CMP = BASE / "compare"
OUT = V / "FINAL_VERIFICATION_REPORT_V7.md"


def md(df: pd.DataFrame, cols: list[str] | None = None) -> str:
    if cols is not None:
        df = df[cols]
    cols = list(df.columns)
    lines = ["| " + " | ".join(map(str, cols)) + " |", "| " + " | ".join("---" for _ in cols) + " |"]
    for row in df.itertuples(index=False):
        vals = []
        for v in row:
            if isinstance(v, bool):
                vals.append(str(v))
            elif isinstance(v, float):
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
    L = ["# Matrix v7 独立验证与结果报告（10m V6 最佳方案 × 长历史 × 自然月上下半月切片）", ""]
    L += ["## 1. 覆盖与双引擎一致性", "",
          "| engine | rows | expected | missing | extra | dups | nulls | cap violations | rows/binance_um | rows/okx | rows/bybit |",
          "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for eng in ("nautilus", "vectorbt"):
        if eng not in r:
            L.append(f"| {eng} | missing | | | | | | | | | |")
            continue
        c = r[eng]["coverage"]
        caps = sum(x["cap_violations"] for x in r[eng]["cap"])
        rc = c.get("rows_by_exchange", {})
        L.append(f"| {eng} | {c['rows']} | {c['expected']} | {c['missing']} | {c['extra']} | {c['dups']} | {c['null_cells']} | {caps} | "
                 f"{rc.get('binance_um', 0)} | {rc.get('okx', 0)} | {rc.get('bybit', 0)} |")
    if "parity" in r:
        p = r["parity"]
        L += ["", f"逐键对比（含 exchange/slice/min_score）: compared={p['compared']}, mismatch_rows={p['mismatch_rows']}", "",
              "| metric | max_abs_diff | within_tol | mismatch |", "|---|---:|---:|---:|"]
        for k in ["n_trades_closed", "gross_pnl", "fees", "net_pnl_realized", "final_equity", "total_net_pnl"]:
            v = p[k]
            L.append(f"| {k} | {v['max_abs_diff']:.6g} | {v['within_tol']} | {v['mismatch']} |")
        ls = r["ledger_sample"]
        L += ["", f"逐笔台账抽样: sampled={ls['sampled']}, equal={ls['equal']}, diff={ls['diff']}, order_different={ls.get('order_different', 0)}", ""]
    L += ["## 2. 数据溯源、价格核对与账本不变量", ""]
    for eng in ("nautilus", "vectorbt"):
        if eng not in r:
            continue
        for ex, v in r[eng]["provenance"].items():
            if isinstance(v, dict):
                L.append(f"- {eng}/{ex} provenance: datasets={v['datasets']}, covered={v['covered']}/{v['expected']}, sha_ok={v['sha_ok']}, rows_ok={v['rows_ok']}, manifest_file_sha_ok={v['manifest_file_sha_ok']}, consumed strategy={v['rows_consumed']['strategy']:,}, fine={v['rows_consumed']['fine']:,}, issues={len(v['issues'])}")
        for pc in r[eng]["price_checks"]:
            L.append(f"- {eng}/{pc['exchange']} exit_px==governed 10m close: {pc['exit_px_eq_governed_close']}")
        for tvs in r[eng]["trade_vs_summary"]:
            L.append(f"- {eng}/{tvs['exchange']} trades vs summary: n_mismatch={tvs['n_mismatch']}, net_max_diff={tvs['net_realized_max_diff']:.2g}, gross_max_diff={tvs['gross_max_diff']:.2g}")
        for li in r[eng]["ledger_invariants"]:
            L.append(f"- {eng}/{li['exchange']} trades={li['n_trades']}: fee_viol={li['fee_formula_violations_1e-5']} (max {li['max_abs_fee_formula_diff']:.2g}), gross_viol={li['gross_formula_violations_1e-5']}, net_identity_viol={li['net_identity_violations_1e-5']}, entry_ts_align_viol={li['entry_ts_alignment_violations']}, exit_ts_align_viol={li['exit_ts_alignment_violations']}, fine5_touch={li.get('fine5_touch')}")
    L += ["", "## 3. 参考模拟器抽查（独立 ref_sim_v7）", ""]
    for eng in ("nautilus", "vectorbt"):
        p = V / f"ref_spot_{eng}.json"
        if p.exists():
            d = json.loads(p.read_text(encoding="utf-8"))
            L.append(f"- {eng}: matched {d['matched']}/{d['n']}" + ("" if not d["failed"] else f"; failed={d['failed']}"))
    L += ["", "## 4. 切片与数据口径", "",
          "- 自然月上下半月切片（UTC）：上半月 `[每月 1 日 00:00, 16 日 00:00)`、下半月 `[16 日 00:00, 下月 1 日 00:00)`，按 `(slice_start, slice_end]` on `close_dt` 处理；每个切片独立 5000 USDT、空仓、200 根预热。",
          "- `binance_um`（Binance USDT-M 永续，governed `futures_um` 5m 合成 10m）：167 个切片，2020-01-16_2020-02-01 至 2026-12-16_2027-01-01（末切片按 10m 数据结束 2026-12-26 18:00 close_dt 截断）；1 月前半月因预热不足剔除。",
          "- `okx` / `bybit`（v5 5m 合成 10m，2026 全年）：各 23 个切片，2026-01-16_2026-02-01 至 2026-12-16_2027-01-01（末切片 10m 数据至 2026-12-30 00:00 close_dt）。",
          "- 策略：10m、sl250（SL=2.5ATR14/0.5% 兜底，TP=2R=5ATR）、BTC+ETH、short_only、m2_limit_close、min_score ∈ {90,95,100}（v6 并列最佳阈值，主口径 95）。m2 细粒度成交用 governed 5m 子 bar（成交价固定 limit，出场从下一根 10m bar 开始；PnL/交易数决定与 10s 细粒度一致，entry_ts 分辨率 5m）。", ""]
    vs = pd.read_csv(CMP / "venue_score_summary.csv")
    v95 = pd.read_csv(CMP / "venue_summary_score95.csv")
    vy = pd.read_csv(CMP / "venue_year_summary_score95.csv")
    vh = pd.read_csv(CMP / "venue_half_summary_score95.csv")
    tdf = pd.read_csv(CMP / "trade_stats.csv")
    sl = pd.read_csv(CMP / "half_month_slices.csv")
    L += ["## 5. 结果（nautilus = vectorbt，逐键一致）", "",
          "### 5.1 venue × min_score 汇总（自然月上下半月切片）", "",
          md(vs[["exchange", "min_score", "n_slices", "total_net", "mean_net_per_slice", "median_net_per_slice", "positive_slices", "positive_slice_share", "total_gross", "total_fees", "trades", "mean_return_pct", "worst_slice_net", "worst_slice_max_dd_pct"]]), ""]
    L += ["### 5.2 主口径 min_score=95 逐 venue 汇总", "",
          md(v95[["exchange", "n_slices", "total_net", "mean_net_per_slice", "median_net_per_slice", "std_net_per_slice", "positive_slices", "positive_slice_share", "total_gross", "total_fees", "trades", "mean_return_pct", "worst_slice_net", "worst_slice_return_pct", "worst_slice_max_dd_pct", "mean_slice_max_dd_pct"]]), ""]
    L += ["### 5.3 按年份（min_score=95）", "",
          md(vy[["exchange", "year", "n_slices", "total_net", "mean_net_per_slice", "positive_slices", "positive_slice_share", "total_gross", "total_fees", "trades", "worst_slice_net", "worst_slice_max_dd_pct"]]), ""]
    L += ["### 5.4 按上半月/下半月（min_score=95）", "",
          md(vh[["exchange", "half", "n_slices", "total_net", "mean_net_per_slice", "positive_slices", "positive_slice_share", "total_gross", "total_fees", "trades"]]), ""]
    L += ["### 5.5 逐笔交易统计（nautilus）", "",
          md(tdf), ""]
    # best / worst slices score95
    L += ["### 5.6 min_score=95 最好 / 最差 5 个切片", ""]
    p95 = sl[sl["min_score"] == 95]
    for ex in ["binance_um", "okx", "bybit"]:
        g = p95[p95["exchange"] == ex]
        if g.empty:
            continue
        b = g.nlargest(5, "net")[["slice", "net", "trades", "return_pct", "max_drawdown_pct"]]
        w = g.nsmallest(5, "net")[["slice", "net", "trades", "return_pct", "max_drawdown_pct"]]
        L += [f"**{ex} 最好 5 切片**", "", md(b), "", f"**{ex} 最差 5 切片**", "", md(w), ""]
    L += ["## 6. 关键结论（数字来自本报告表格与归因产物）", ""]
    b95 = v95[v95["exchange"] == "binance_um"].iloc[0]
    o95 = v95[v95["exchange"] == "okx"].iloc[0]
    y95 = v95[v95["exchange"] == "bybit"].iloc[0]
    byr = vy[vy["exchange"] == "binance_um"].sort_values("year")
    yr_txt = "；".join(f"{int(r.year)} {r.total_net:,.2f}（{int(r.positive_slices)}/{int(r.n_slices)} 正，单笔净均值见 5.5）" for r in byr.itertuples(index=False))
    b26 = byr[byr["year"] == 2026].iloc[0]
    b_pre = byr[byr["year"] <= 2025]
    L += [
        f"1. **V6 10m 最佳方案（sl250、BTC+ETH、short_only、m2、min_score 90/95/100 等价）在 2020-2026 长历史上并不稳健**：Binance UM 167 个半月切片合计净盈亏 {b95['total_net']:,.2f} USDT（均值 {b95['mean_net_per_slice']:,.2f}/切片，中位 {b95['median_net_per_slice']:,.2f}），正收益切片 {int(b95['positive_slices'])}/{int(b95['n_slices'])}（{b95['positive_slice_share']*100:.1f}%），交易 {int(b95['trades']):,} 笔，毛盈亏 {b95['total_gross']:,.2f}，费用 {b95['total_fees']:,.2f}。分年：{yr_txt}。即 2020-2025 每年均为负（合计 {b_pre['total_net'].sum():,.2f}），唯一盈利年份为 2026（{b26['total_net']:,.2f}，{int(b26['positive_slices'])}/{int(b26['n_slices'])} 正）。",
        f"2. **2026 年三所一致为正，但这是 2026 单年现象，不是 7 年稳定 edge**：2026 年（自然月上下半月切片）OKX 净 {o95['total_net']:,.2f}（{int(o95['positive_slices'])}/{int(o95['n_slices'])} 正，均值 {o95['mean_net_per_slice']:,.2f}，交易 {int(o95['trades']):,}），Bybit 净 {y95['total_net']:,.2f}（{int(y95['positive_slices'])}/{int(y95['n_slices'])} 正，均值 {y95['mean_net_per_slice']:,.2f}，交易 {int(y95['trades']):,}），Binance UM 2026 净 {b26['total_net']:,.2f}（{int(b26['positive_slices'])}/{int(b26['n_slices'])} 正，交易 {int(b26['trades']):,}）。v6 的 7 切片（2026-09-15..12-30）只是 2026 正收益区间内的一段，不能据此推断跨周期稳健；长历史把“V6 最佳方案”降级为 **2026 区间有效、2020-2025 失效**。",
        "3. **min_score 90/95/100 完全等价**：三个阈值在三所/全部切片上产生相同交易数、相同净盈亏（见 5.1）；阈值选择对本策略无区分度（信号评分落在同一离散档位），不构成参数敏感性。",
        f"4. **上下半月切片**：Binance UM 全历史 H1 净 {vh[(vh['exchange']=='binance_um') & (vh['half']=='H1')]['total_net'].iloc[0]:,.2f}（正收益 {int(vh[(vh['exchange']=='binance_um') & (vh['half']=='H1')]['positive_slices'].iloc[0])}/{int(vh[(vh['exchange']=='binance_um') & (vh['half']=='H1')]['n_slices'].iloc[0])}），H2 净 {vh[(vh['exchange']=='binance_um') & (vh['half']=='H2')]['total_net'].iloc[0]:,.2f}（正收益 {int(vh[(vh['exchange']=='binance_um') & (vh['half']=='H2')]['positive_slices'].iloc[0])}/{int(vh[(vh['exchange']=='binance_um') & (vh['half']=='H2')]['n_slices'].iloc[0])}）；2026 年 OKX H1/H2 = {vh[(vh['exchange']=='okx') & (vh['half']=='H1')]['total_net'].iloc[0]:,.2f} / {vh[(vh['exchange']=='okx') & (vh['half']=='H2')]['total_net'].iloc[0]:,.2f}，Bybit H1/H2 = {vh[(vh['exchange']=='bybit') & (vh['half']=='H1')]['total_net'].iloc[0]:,.2f} / {vh[(vh['exchange']=='bybit') & (vh['half']=='H2')]['total_net'].iloc[0]:,.2f}。2026 三所均为下半月更强，但 Binance 全历史 H1/H2 均负且 H1 更差，说明半月效应不稳定，不能作为独立过滤因子。",
        "5. **机制：2026 的改善来自单笔毛收益/TP 命中率，而不是费用下降**。见 5.5：Binance UM 2020-2025 各年单笔毛均值在 -3.5 ~ +1.0 USDT、TP 率 0.32-0.34、单笔费用 2.6-5.0 USDT → 净亏；2026 单笔毛均值跳到 +8.19（OKX +7.59、Bybit +7.93），TP 率升至 0.38-0.39、净胜率 0.38-0.39，单笔费用 4.2-4.4 基本不变，单笔净 +3.4~+3.8；年交易笔数稳定（Binance 474-591/年）。因此 2020-2025 亏损是“无单笔毛 edge + 固定费用”组合，2026 转正来自 TP 命中/单笔毛改善，而非策略结构改变或费用下降。",
        "6. **风险**：单切片最差 Binance -778.79 USDT（-15.58%，切片最大回撤 -16.06%），OKX -612.29（-12.25%，DD -15.33%），Bybit -567.29（-11.35%，DD -13.55%）；切片级波动大（Binance 切片标准差 355），即使 2026 正收益年也只有 50%-57% 切片为正，需配合风控/仓位控制，不能将 v6 的短期结果直接实盘化。",
        ""]
    att = BASE / "attribution" / "rea_quant_summary.csv"
    if att.exists():
        d = pd.read_csv(att)
        keep = [c for c in ["name", "closed_positions", "net_pnl_usd", "win_rate", "profit_factor", "daily_sharpe_ann", "max_drawdown_pct", "median_hold_sec", "bot_score", "archetype", "feasibility", "entry_alpha_delta_pct", "entry_alpha_p", "sizing_rho", "sizing_cov_delta", "exit_rule_winner", "mae_median_pct", "mfe_median_pct"] if c in d.columns]
        L += ["### 6.1 rea-quant 归因摘要（主口径 min_score=95 账本，market-dir=5m 源）", "", md(d[keep]), ""]
    L += ["## 7. 方法与限制", "",
          "- 数据：`smc_10m_longhist_v7`（6 个 10m 数据集 + 6 个 5m 源引用 PASS；warmup 426/426 PASS）。binance_um 来自 governed `futures_um` 5m consolidated（2020-01-01..2026-12-26，连续 734,905 根/标的）；okx/bybit 来自 `smc_matrix_v5` 5m（2026-01-01..2026-12-29）。",
          "- 10m 合成：UTC epoch 对齐 2×5m 完整桶；okx/bybit 10m 与 v6 governed 10m 逐值一致。",
          "- 执行：m2_limit_close 的细粒度成交使用 governed 5m 子 bar（非 10s）；由于成交价固定 limit 且出场从下一根 10m bar 开始，触价存在性与 PnL/交易数与 10s 细粒度一致，仅 entry_ts 分辨率变为 5m。",
          "- 合约规格：okx/bybit 沿用 v3/v6；binance_um 采用 BTCUSDT/ETHUSDT 永续（ct=1，价格精度 1/2，tick 0.1/0.01，数量步长 0.001，最小 0.001，size_precision 3；最小名义价值 100 USDT 未建模）。",
          "- 风险/成本：1% 风险、3x 保证金、90% 池、3 连亏冷却 48 bar、maker 2bps/taker 5bps；不计资金费率、无滑点/部分成交。",
          "- 切片：每切片独立 5000 USDT；切片末未平仓按收盘价计入 final_equity（total_net_pnl 含浮动，gross_pnl 仅已平仓，fees 含未平仓入场费）。",
          "- Binance UM 是本次唯一同时具备 BTC/ETH 2020-2026 长历史 5m 的 database 数据源；OKX/Bybit 长历史 5m 不可得（仅 2026 年 5m 与 10s/1m 局部覆盖），因此长历史主结果来自 Binance UM，OKX/Bybit 作为 2026 全年同方案对照。", ""]
    OUT.write_text("\n".join(L), encoding="utf-8")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
