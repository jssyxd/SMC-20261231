# Matrix v7 独立验证状态（10m V6 最佳方案 × 长历史 × 自然月上下半月切片）

状态: **PASS（双引擎 639 / 639 行逐键一致，全量独立审计 0 违规，ref_sim 14/14 × 2 引擎）**
时间: 2026-12-31

- 数据治理: `W:/database/03_governed_lake/v2_parquet_lake/crypto/smc_10m_longhist_v7/` — 6 个 10m 数据集 PASS（binance_um BTCUSDT/ETHUSDT 367,452 根，2020-01-01..2026-12-26；okx/bybit 52,272 根，2026 全年）+ 6 个 5m 源引用 PASS；warmup 审计 426/426 PASS；okx/bybit 10m 与 v6 governed 10m 逐值一致。
- 切片: 自然月上半月 [1 日 00:00, 16 日 00:00)、下半月 [16 日 00:00, 下月 1 日 00:00)，`(start,end]` on close_dt；binance_um 167 切片（2020-01-16..2026-12-16），okx/bybit 各 23 切片（2026-01-16..2026-12-16）；每切片独立 5000 USDT、200 根预热。
- 策略: V6 10m 最佳方案 = 10m、sl250(SL 2.5ATR/0.5% 兜底，TP 2R=5ATR)、BTC+ETH、short_only、m2_limit_close、min_score ∈ {90,95,100}（三阈值结果完全相同）；m2 细粒度成交用 governed 5m 子 bar（entry_ts 分辨率 5m，PnL/交易数与 10s 细粒度一致）。binance_um 合约规格：价格精度 2、tick 0.01、ct=1、qty step/min 0.001、size_precision 3（匹配 2020-2022 历史 2 位小数报价，修正后 exit_px 与 governed close 完全一致）。
- 覆盖/一致性: nautilus 639 & vectorbt 639（binance_um 501 / okx 69 / bybit 69），missing/extra/dups/nulls=0，cap 违规 0，同标的无重叠；逐键对比 639 行 mismatch_rows=0（n_trades 差 0，final_equity 差 0，gross/fees max diff ≤2.3e-13）；逐笔抽样 32/32 多重集合一致（行序不同 32/32，nautilus 按 symbol 写出）。 
- 账本不变量（两引擎）：binance_um 11,289 笔 / okx 1,659 / bybit 1,740；费用公式 0 违规、毛盈亏公式 0 违规、`net=gross−fees` 0 违规、entry_ts 5m 对齐 0 违规、exit_ts 10m 对齐 0 违规；全部成交 5m 触价 100%（11289+1659+1740）；exit_px 全部 == governed 10m close（200/200 ×3 venue）。 
- 溯源: 每引擎每 venue 4 条（2 个 10m 策略数据集 + 2 个 5m 细粒度源引用）sha/rows 全匹配，manifest_file_sha_ok=True，covered 4/4。 
- 参考模拟器: `verify/ref_sim_v7.py` + `ref_spot_checks_v7.py`（14 个抽查：3 venue、2020/2021/2023/2024/2025/2026 早晚期、min_score 90/95/100）nautilus 14/14、vectorbt 14/14 匹配。 
- 结果摘要（主口径 min_score=95）:
  - binance_um（167 切片）: 总净 -14,805.30，均值 -88.65/切片，正收益 55/167（32.9%），交易 3,763，毛 -662.32，费 14,731.49；分年 2020 -2,340.53、2021 -3,312.08、2022 -1,472.28、2023 -3,717.02、2024 -4,093.01、2025 -1,930.70、2026 +2,060.32（12/24 正）。 
  - okx（23 切片，2026）: 总净 +1,808.75，均值 +78.64，正收益 13/23（56.5%），交易 553，毛 4,197.38，费 2,332.32。 
  - bybit（23 切片，2026）: 总净 +2,064.60，均值 +89.77，正收益 12/23（52.2%），交易 580，毛 4,600.23，费 2,489.34。 
  - min_score 90/95/100 全 venue 结果相同。
- rea-quant 归因: `attribution/rea_quant_summary.{csv,json}`（binance 全历史/2020-2022/2023-2026、okx 2026、bybit 2026 五个账本，10m governed 5m market dir）：Binance 全历史 entry alpha -0.004%（p=0.574），2020-2022 -0.033%（p=0.837），2023-2026 +0.016%（p=0.319）；okx +0.018%（p=0.287），bybit -0.042%（p=0.833）；均不显著。exit winner H7_sl_tp_bracket / H1_fixed_tp / H4_time_decay_tp；feasibility GREEN；bot_score 60；MAE/MFE 约 0.56-0.88%/0.70-1.01%。 
- 产物: `verify/FINAL_VERIFICATION_REPORT_V7.md`、`verify/full_audit_report.json`、`verify/ref_spot_{nautilus,vectorbt}.json`、`compare/{venue_summary_score95,venue_score_summary,venue_year_summary_score95,venue_half_summary_score95,trade_stats,half_month_slices}.csv`、`attribution/`、`SPEC_V7.md`、`lake/build_v7_governed.py`。
