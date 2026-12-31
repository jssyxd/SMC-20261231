# 工作过程记录（v3 → v4 → 最佳配置策略）

本文件记录从旧生产策略到 SMC v4 双引擎矩阵、再按最佳配置改写策略的完整过程、
关键修复与验证证据。对应的冻结规格是 `SPEC_V4.md`（继承 v3 SPEC 基线）。

## 1. 阶段 0：旧生产策略与问题

旧生产策略 `smc_live_trader.py` 是 NautilusTrader OKX 演示盘上的 15m、4 标的
（BTC/ETH/SOL/BNB）策略，包含 Dirichlet u/C 不确定性门控、0.1% 风险、
3.2R 止盈、0.2884 ATR 限价偏置。研究阶段需要回答：

1. 在固定的 SMC 评分/状态机规则下，不同 timeframe、session、universe、score、
   direction、entry_mode 的组合表现如何；
2. 能否用两套独立引擎（NautilusTrader 与 VectorBT）逐笔对齐，排除实现偏差；
3. 找到最佳配置后，能否把它改写成干净、可复现、可接入实盘的策略代码。

因此先建立 v3 矩阵（15m/1m/5m/30m，96 组合 × 切片），再扩展 v4（合成
10m/20m/25m/40m/45m + 美股时段分层，每交易所每切片 1,920 组合）。

## 2. 阶段 1：v3 双引擎矩阵与缺陷修复

- **冻结规格**：`matrix_v3_20260915/SPEC.md` 冻结策略评分、状态机、费用、风控和
  切片边界。两套引擎独立实现、直接读取同一 governed parquet，互不读脚本/结果。
- **NautilusTrader 引擎**：自建 `MatrixStrategy` 事件驱动实现，含挂单 TTL、10s/1m
  细粒度成交、限价/市价手续费、仓位上限与冷却；用 `matching_test.py` 验证
  Nautilus 的 bar 撮合顺序（bar n 撮合先于 on_bar(n)、限价单被动成交、
  reduce-only 市价单按收盘价成交）。
- **VectorBT 引擎**：用 Numba 状态机生成完整订单/成交台账，再用 `vbt.Portfolio`
  对同一成交序列做对账（最大权益差 ≤ 5e-7 USDT）。
- **v3 审计中发现并修复的缺陷**：
  1. m2 限价 `round(close, prec) - tick` 未二次舍入导致浮点噪声产生非 tick 限价；
     修复为 `round(round(close, prec) - tick, prec)`，short 对称。
  2. 细粒度验证门与匹配 bar 窗口语义；当 governed 数据缺失分钟时，以**实际下一个
     被处理 bar 自身的窗口** `[w0, w1)` 做 10s 触及判定和 entry_ts 解析。
  3. 入场成交价必须固定为 `limit`（wish/event.last_px 可能因匹配 bar 的极值展开
     而变化），手续费也按该 `limit` 计算。
  4. 匹配 bar 的合成 close 保持真实策略 close，low/high 用细粒度极值展开并包含
     close，防止新挂被动限价单被错误视为可立即成交。
- **v3 最终结果**：10,752/10,752 配置逐项一致（0 mismatch，最大浮点差 3.64e-12）；
  Nautilus/VectorBT 各 961,037 笔已平仓交易；独立审计 PASS，覆盖数据治理、双引擎
  一致性、逐笔恒等式、仓位上限、参考模拟器抽查等。

## 3. 阶段 2：v4 任务与数据治理

v4 由数据/审计侧与引擎侧分工完成：

- **数据侧（governed lake / 规格 / 独立验证）**：
  - 扩展 5m 数据至 2026-07-01..2026-12-30 UTC，按 UTC epoch 桶合成
    `10m/20m/25m/40m/45m`；仅当桶内 5m bar 数恰为 `tf_ms/300000` 才输出，无前向填充。
  - 生成 `smc_matrix_v4` governed parquet、`manifest.json`、`audit_report.json`、
    `session_warmup_audit.json`：30 个策略数据集 PASS、6 个 v3 10s 引用 PASS、
    420 个暖机审计条目 0 问题（最小暖机 468 根 ≥200；最小切片 bar 68 >0）。
  - 冻结 `SPEC_V4.md`：新增 session 维度（`us_open`/`us_closed`，按 bar 左开时间
    在 `America/New_York` 判定，含 2026 NYSE 假日、2026-11-27/12-24 提前收盘、
    2026-11-01 DST）；所有周期 m2/m3 使用 governed 10s 成交。
  - 提供独立参考模拟器 `verify/ref_sim_v4.py`、`verify/full_audit.py` 和 NYSE
    日历审计。
- **引擎侧（本仓库中的 `matrix/engines/`）**：
  - `nautilus-v4`：复制并改造 v3 Nautilus 引擎，支持 5 个合成周期、session 过滤流、
    独立 200 根同 session 暖机、全周期 10s 细粒度匹配、session 列输出、v4 provenance。
  - `vectorbt-v4`：独立实现 v4 向量化/Numba 状态机与 `vbt.Portfolio` 对账，
    同样输出 5 周期 × 2 session × 7 切片 × 1,920 配置。
  - 两个引擎使用独立目录（`nautilus_engine/`、`vectorbt_engine/`）与独立结果目录，
    互不读取对方代码/结果。
- **数据治理门禁**：引擎启动时强制检查 manifest 30/30 PASS、fine_ref_v3 6/6 PASS、
  session_warmup_audit 420/420；不通过则拒绝运行。

## 4. 阶段 3：v4 全矩阵运行

| 引擎 | 命令 | 运行时间 | 并发 | 结果 |
|---|---|---:|---:|---|
| NautilusTrader | `python -m nautilus_engine.run_nautilus_matrix --exchange both --workers 4` | 642.6 s | 4 | 140 jobs × 192 配置 = 26,880 行；每交易所 13,440 |
| VectorBT | `python run_vectorbt_matrix.py --exchange both --workers 7` | 63.9 s | 7 | 26,880 行；每交易所 13,440 |

- 每引擎已平仓交易：OKX 212,848 笔 + Bybit 214,346 笔 = **427,194 笔**。
- 两引擎逐键对比（含 session）：26,880 对全部一致，0 mismatch；
  `n_trades_closed` 最大差 0；`final_equity` 最大差 2.73e-12。
- 为什么这么快：v4 周期是 10m/20m/25m/40m/45m（bar 数远少于 1m），且按
  `(exchange, slice, session, timeframe)` 复用特征与细粒度数组；Nautilus 每个 job
  约 3–48 秒，7 切片 × 2 session × 5 周期 × 2 交易所 = 140 个 job。

## 5. 阶段 4：独立审计与验收

独立审计侧对最终输出执行：

1. **覆盖**：每引擎 26,880 行（每交易所 13,440）、每切片 1,920 配置；
   missing/extra/dups/nulls 全 0；session 6,720/6,720；5 周期各 2,688 行/交易所。
2. **逐笔恒等式**：gross = (exit-entry)×qty×ct_val×side；net = gross - fees；
   手续费 maker/taker 公式；qty 满足 step/min/cap；0 违规。
3. **风控**：并发持仓 ≤ max_positions（最大 2）；同标的无重叠持仓；
   `n_open_positions`、`n_fills`、`n_orders`、`n_signals` 一致性 0 违规。
4. **价格一致性**：所有已平仓交易的 `exit_px` 等于 governed 策略 bar 在 `exit_ts`
   的 close（每周期每交易所各 200/200 抽查）。
5. **provenance**：每引擎每交易所 18 个数据集的 path/rows/sha256/status 与
   v4/v3 manifest 一致；切片喂入/消费行数重算一致。
6. **独立参考模拟器**：Nautilus 8/8（seed 909）、VectorBT 8/8（seed 555），覆盖
   两个 session、全部 5 周期、m1/m2/m3、两个交易所；结果 8 项指标完全一致。
7. **session 日历**：与 `pandas_market_calendars` NYSE 日历对照，0 mismatch。
8. **最终裁决**：**PASS**。报告见 `matrix/verify/FINAL_VERIFICATION_REPORT_V4.md`、
   `full_audit_report.json`。

## 6. 阶段 5：按最佳配置改写策略

从 1,920 × 2 交易所的 1,920 配置聚合排名选出：

- OKX 最佳：`us_closed / 45m / BTC+ETH+BNB / 60 / short_only / m3_limit_0.1atr`
  → 7 切片合计 **+2,024.45 USDT**（225 笔已平仓，5/7 切片正收益）。
- Bybit 最佳（全矩阵第一）：`us_closed / 45m / BTC+ETH+BNB / 70 / short_only / m3_limit_0.1atr`
  → **+3,748.85 USDT**（210 笔，5/7 切片正收益）。

改写实现 `strategy/smc_v4_best_strategy.py`：

- 纯标准库实现（无第三方依赖），可嵌入实盘/模拟盘适配器；
- 精确复制 v4 特征、session 日历、45m 合成、10s 细粒度成交、批处理资金分配、
  冷却与风控；
- 暴露 `order_requests`（`submit_limit`/`submit_market_exit`）供 broker adapter 映射；
- `strategy/run_best_backtest.py` 读取 governed 数据，逐切片复现并与保存的矩阵结果
  对比。

验证：

- `python strategy/run_best_backtest.py --exchange both --verify-matrix`
  输出 14 个切片行，无 DIFF；OKX 7 切片合计 **+2,024.45**，Bybit **+3,748.85**，
  与矩阵完全一致。
- `python -m unittest discover -s tests -v`：11/11 PASS（日历/合成/特征/限价/冒烟）。
- 注意：`total_net_pnl` 含切片末未平仓浮动盈亏；最佳配置交易台账的已平仓
  `net_pnl` 合计分别为 OKX 1,918.19、Bybit 3,599.02（差额为未平仓与费用）。

## 6-bis. 阶段 6：v5（60m/2h/4h）与跨周期分析

- 数据侧把 5m 基座扩展至 2026-01-01..2026-12-30，合成 60m/2h/4h（桶内需
  12/24/48 根 5m），生成 `smc_matrix_v5` 治理清单：24/24 PASS（18 策略 + 6 5m base）、
  6 fine_ref PASS、252/252 暖机条目 OK；SPEC_V5 更新 2026 全年 NYSE 假日（10 天）。
- 双引擎（nautilus-v5 / vectorbt-v5）在隔离目录实现并跑全矩阵：
  1,152 配置/交易所/切片 ×7 ×2 = 16,128 行/引擎；Nautilus 84 jobs / 约 94s，
  VectorBT 约 46s；双引擎 16,128/16,128 一致，0 mismatch，最大浮点差 9.09e-13。
- 独立审计：ref_sim 6/6 + 6/6；provenance 12/12/引擎/交易所；全部 PASS。
- 跨周期交易频率—预期收益分析：使用 v3（15m/30m）、v4（45m）、v5（60m/2h/4h）
  汇总，输出 `matrix_v5/compare/trade_frequency*.csv`、`cross_timeframe_summary.csv`、
  `trades_vs_return_relation.csv`、`trade_quartile_by_timeframe.csv`；
  结论见 `docs/V5_MATRIX_AND_ANALYSIS.md`。

## 6-ter. 阶段 7：v6（SL/TF 等价性 + rea-quant 归因）

- 13 个 `(timeframe, sl_variant)` 单元：Arm A sl250（1m–60m，SL=2.5ATR/TP=2R）与
  Arm B base（45m–1d，SL=1.5ATR/TP=2R）；全天流、无 session；每所每切片 2,496 配置，
  每引擎 34,944 行（每所 17,472）。
- 数据治理：v6 66 个策略数据集 PASS（含 15m；1m 来自 v3，其余由 v5 5m 整桶合成）、
  fine 6/6、warmup 462/462；修正了 manifest 切片边界（与 v3/v4/v5 `(start, end]` 一致）
  并补齐 governed 15m；引擎内存派生 15m 与 governed 15m 逐值一致。
- 双引擎全量运行（Nautilus 6 workers 约 2,060s；VectorBT 约 46s），34,944/34,944
  逐键一致（0 mismatch，最大差 3.64e-12）；独立审计 PASS；ref_sim 16/16 ×2。
- rea-quant 归因：8 个 ledger（4 best + 4 arm 抽样）dissect OK，报告见
  `matrix_v6/attribution/ATTRIBUTION_V6.md`。
- 关键结果：Arm A 总体 -1,079,363.17（亏损全部来自 1m/5m）；Arm B 总体
  +603,560.40；Arm A 剔除 1m/5m 后（10m–60m sl250）反优于 Arm B；
  同周期 60m 放宽 SL 净差 -234,875.96。

## 6-quater. 阶段 8：v7（10m 长历史半月切片）

- 3 venues：binance_um（167 个半月切片，2020–2026）、okx/bybit（各 23 个，2026）；
  策略冻结为 v6 10m 最佳方案（sl250、BTC+ETH、short_only、m2_limit_close、
  min_score 90/95/100）；每引擎 639 行（501/69/69）；m2 细粒度成交改为 governed
  5m 子 bar（entry_ts 5m 分辨率，PnL/交易数与 10s 一致）。
- binance_um BTCUSDT 历史精度修正为 2 位小数/tick 0.01 后重跑；okx/bybit 不变。
- 双引擎 639/639 逐键一致（0 mismatch，final_equity 最大差 0）；独立审计 PASS；
  ref_sim_v7 14/14 × 2；rea-quant 5 个 ledger 归因。
- 结果：binance_um -14,805.30（167 切片，仅 2026 年为正）；okx +1,808.75；
  bybit +2,064.60；min_score 90/95/100 交易集合与结果完全相同。

## 7. 已披露的限制与风险

- 数据窗口只有 2026-09-15..2026-12-30 的 7 个切片（约 3.5 个月），且最佳配置
  按 7 切片总收益选出，存在样本内选择偏差；7 切片中有 2 个亏损。
- 全矩阵整体为负（OKX 合计 -481,423.52，Bybit -502,236.00 USDT），正收益配置
  只占约 42%；`us_open` 的平均反而好于 `us_closed`，说明 `us_closed` 的优势
  不是稳健的单调效应。
- 回测不计资金费率、滑点、部分成交；10s governed 数据存在已披露缺口；
  v4 用缺失桶丢弃规则，不补 bar。
- Nautilus `BarSpecification` 不支持 25m/40m/45m 的分钟步长，引擎使用
  `AggregationSource.EXTERNAL` + placeholder MINUTE step 1，仅作类型标识；
  真实 close_dt 由 `ts_event` 传递，行为已与参考模拟器逐项对齐。
- 策略核心是回测/仿真精确实现；真实资金接入还需要交易所 broker adapter、
  10s 数据缓存、真实成交对账与账户权益同步。
