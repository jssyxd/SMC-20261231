# Matrix v5 独立验证状态（60m/2h/4h）

状态: **PASS（双引擎 16,128 / 16,128 行逐键一致）**
时间: 2026-12-31 02:40 UTC+8

- 数据治理: `W:/database/03_governed_lake/v2_parquet_lake/crypto/smc_matrix_v5/`；24 个数据集 PASS（2 ex × 3 sym × {5m,60m,2h,4h}），5m 连续拼接（2026-01-01..12-30），60m/2h/4h 重算复核精确；10s 引用 6 个 PASS；session_warmup_audit 252/252 OK（最小预热 4h us_open=219 根）。
- 引擎结果: nautilus 与 vectorbt 各 16,128 行（每交易所 8,064；2,688/周期）；missing/extra/dups/nulls=0；逐键对比 mismatch_rows=0（n_trades 差 0；final_equity 最大差 9.09e-13）；台账抽样 32/32 一致；持仓上限违规 0；provenance 12/12 数据集 sha+rows 匹配 manifest；exit_px==governed close 200/200 每周期每交易所；trades 与 summary n_mismatch=0。
- 独立参考模拟器抽查: nautilus 6/6（seed 101）、vectorbt 6/6（seed 202）全部一致。
- 关键结果（7 切片合计净盈亏，每配置切片均值）:
  - OKX: 正收益配置 697/1,152；总计 +98,937.63 USDT；最优 us_closed 60m BTC+ETH+BNB 60 short_only m3 +1,413.97（5/7 切片正）；周期均值 4h +17.26、2h +14.48、60m +5.07；session 均值 us_closed +14.71 vs us_open +9.83。
  - Bybit: 正收益配置 734/1,152；总计 +183,005.79 USDT；最优 us_closed 60m BTC+ETH 75 long_short m3 +1,869.99（5/7）；周期均值 60m +30.31、4h +27.22、2h +10.56；session 均值 us_closed +31.11 vs us_open +14.28。
- 分析产物: compare/trade_frequency_by_timeframe.csv、trade_frequency_combined.csv、trades_vs_return_relation.csv、trade_quartile_by_timeframe.csv、cross_timeframe_summary.csv（由 verify/trade_freq_analysis.py 生成，覆盖 15m/30m/45m/60m/2h/4h）。
- 报告: verify/FINAL_VERIFICATION_REPORT_V5.md、verify/full_audit_report.json、verify/ref_spot_{nautilus,vectorbt}.json。
