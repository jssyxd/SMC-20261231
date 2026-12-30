# Matrix v6 独立验证状态（SL 放宽小周期 vs 原 SL 大周期 + rea-quant 归因）

状态: **PASS（双引擎 34,944 / 34,944 行逐键一致，全量独立审计 0 违规，ref_sim 16/16 × 2 引擎）**
时间: 2026-12-31

- 数据治理: `W:/database/03_governed_lake/v2_parquet_lake/crypto/smc_matrix_v6/` — 66 个策略数据集 PASS（2 所 × 3 标的 × 11 周期，含 15m；1m 来自 v3 governed，5m..1d 由 v5 5m 整桶合成）；`fine_ref_v3` 6/6 PASS；warmup 审计 462/462 PASS（min warmup 257，min slice 14）。
- 切片口径: 与 v3/v4/v5 一致 `(start_ms, end_ms]`，前六切片结束于次日 00:00，末切片结束于 2026-12-30 00:00；manifest 已修正并记录。
- 13 个 `(timeframe, sl_variant)` 单元: Arm A sl250 = 1m/5m/10m/15m/20m/30m/45m/60m；Arm B base = 45m/60m/2h/4h/1d；无 session 维度；每所每切片 2,496 配置；每引擎 34,944 行（17,472/所）。
- 覆盖/一致性: nautilus 34,944 & vectorbt 34,944，missing/extra/dups/nulls=0，cap 违规 0，同标的无重叠；双引擎逐键 34,944 对比 mismatch_rows=0（n_trades 差 0，final_equity 最大差 3.64e-12）；逐笔抽样 32/32 多重集合一致（20-30 行序差异为 nautilus 按 symbol 写出，非内容差异）。
- 账本不变量（两引擎 × 两所全部成交，各 567,823 OKX / 568,736 Bybit 笔）: 费用公式违规 0、毛盈亏公式违规 0、`net=gross−fees` 违规 0、入场时间戳对齐违规 0；m1/m2/m3 抽查 4000/4000 触价（方向性 low<=limit / high>=limit）；exit_px 全部等于 governed 收盘价；trades vs summary 对账 0 差异。
- 溯源: 每引擎每所 36 条记录（30 governed 策略 + 3 derived 15m + 3 fine 10s；nautilus 以 derived_timeframes 记录）sha/rows 全匹配，strategy_covered 33/33；派生 15m 与 governed 15m 逐值一致（6/6 数据集）；vbt 顶层 manifest_sha 为其运行前快照（当时 60 数据集），其余逐项校验当前 66 数据集 manifest 通过。
- 参考模拟器: `verify/ref_sim_v6.py` 独立实现（全天流、base/sl250、10 周期、10s fine），`ref_spot_checks_v6.py` 覆盖 13 单元/两所/三种入场模式共 16 个抽查，nautilus 16/16、vectorbt 16/16 匹配。
- rea-quant 归因: `attribution/ATTRIBUTION_V6.md`、`attribution/rea_quant_summary.{csv,json}`（4 个 best 配置账本 + 4 个 arm 抽样账本；8 个 dissect 全部成功）。
- 产物: `verify/FINAL_VERIFICATION_REPORT_V6.md`、`verify/full_audit_report.json`、`verify/ref_spot_{nautilus,vectorbt}.json`、`compare/{cell_summary,arm_summary,arm_summary_excl_1m_5m,paired_45m_60m_base_vs_sl250,per_slice_cell,cell_trade_stats}.csv`、`attribution/ATTRIBUTION_V6.md`。
