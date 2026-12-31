# SMC-20261231 — SMC V6 最佳推荐 + v4/v5/v6 双引擎回测矩阵

本仓库包含两部分：

1. **按 v4 回测矩阵最佳配置改写后的策略实现**：`strategy/smc_v4_best_strategy.py`
   （事件驱动、仅标准库依赖、可直接回测/接入实盘适配器）。
2. **1,920 组合回测矩阵的完整产物与审计**：`matrix/`（NautilusTrader + VectorBT
   双引擎、OKX + Bybit 双交易所、7 个切片、每交易所 1,920 个配置）。

> 数据湖（`W:/database/...`）不随仓库分发；仓库提供完整规格、引擎源码、汇总结果、
> 排名、边际统计、最佳配置交易台账与独立审计报告。重新跑全矩阵需要原始 governed
> parquet 数据；策略模块自带的 `strategy/run_best_backtest.py` 可在有数据时逐切片
> 复现最佳配置结果。

---

## 0. 当前最佳推荐 — V6 全局第 1（2,496 配置 × 两所合计）

**结论：V6 全矩阵（13 个 `(timeframe, sl_variant)` 单元 × 192 配置 = 每交易所每切片 2,496 配置）中，两交易所 7 切片合计 `total_net_pnl` 排名第 1 的配置是：**

| 参数 | 值 |
|---|---|
| timeframe | **10m**（5m 整桶合成） |
| sl_variant | **sl250** — `SL = max(2.5*ATR14, 0.005*close)`，`TP = 2R = 5.0*ATR14` |
| universe | **BTC+ETH**（max_positions = 2） |
| min_score | **90**（90 / 95 / 100 在本数据上结果完全相同；等价于只留 100 分信号） |
| direction | **short_only** |
| entry_mode | **m2_limit_close**（回踩收盘价挂限价单，TTL = 1 根 10m，10s fine 撮合） |
| 7 切片合计 | **OKX +2,957.93 / Bybit +2,784.54 / 两所合计 +5,742.47 USDT** |
| 交易数 / 手续费 | 330 笔 / 1,361.91 USDT |
| 正收益切片 | 11 / 14（OKX 6/7、Bybit 5/7） |
| 最差切片回撤 | −10.89% |

- 排名：两所合计第 **1 / 2,496**；按“较弱交易所净盈亏”（min_exchange）也是第 **1 / 2,496**；OKX 单所第 **1**（+2,957.93），Bybit 单所第 **7**（+2,784.54；Bybit 单所第 1 是 `m1_existing` +3,075.65）。同配置 `m3_limit_0.1atr` 备选：两所合计 +5,568.18、12/14 切片正、最差回撤 −11.24%。
- 证据：`matrix_v6/results/rankings/ranking_combined_2496.csv`、`ranking_{okx,bybit}_2496.csv`；逐切片 `matrix_v6/results/best_recommended/best_slices_{nautilus,vectorbt}.csv`；双引擎 34,944 / 34,944 行 0 mismatch（`matrix_v6/verify/FINAL_VERIFICATION_REPORT_V6.md`）。
- 完整说明：`docs/V6_BEST_RECOMMENDED.md`。

> **风险提示**：这是 2026-09-15 → 2026-12-30 七个切片（约 3.5 个月）上的**样本内**最大值（2,496 个配置中挑 1 个），未做锁箱 / 样本外；未计资金费与滑点；第一个切片（09-15 → 09-30）两所均亏（OKX −435.31 / Bybit −389.87），收益集中在 11 → 12 月。它是**候选推荐**，不是已证明的实盘 edge；上线前必须做滚动样本外 / 锁箱验证与资金费、滑点压力测试。

---

---

## 1. v4 最佳配置（历史版本，已被 §0 的 v6 推荐替代）

| 项目 | OKX 最佳 | Bybit 最佳（全矩阵第一） |
|---|---|---|
| session | `us_closed` | `us_closed` |
| timeframe | `45m`（5m 合成） | `45m`（5m 合成） |
| universe | `BTC+ETH+BNB` | `BTC+ETH+BNB` |
| min_score | `60` | `70` |
| direction | `short_only` | `short_only` |
| entry_mode | `m3_limit_0.1atr` | `m3_limit_0.1atr` |
| 7 切片合计 `total_net_pnl` | **+2,024.45 USDT** | **+3,748.85 USDT** |
| 正收益切片 | 5 / 7 | 5 / 7 |
| 已平仓交易数 | 225 | 210 |
| 单切片初始权益 | 5,000 USDT | 5,000 USDT |

配置定义在 `strategy/smc_v4_best_strategy.py`：
`OKX_BEST_CONFIG`、`BYBIT_BEST_CONFIG`、`OVERALL_BEST_CONFIG`（默认 Bybit）。
最佳配置的主逻辑：

- **仅交易美股休市时段（`us_closed`）**；按 bar 左开时间戳在
  `America/New_York` 判定（周一至周五、排除 2026 NYSE 假日、常规收盘 16:00、
  提前收盘 13:00）。
- **45m 周期**：由 5m OHLCV 按 UTC epoch 对齐桶合成；桶内必须恰好 9 根 5m bar。
- **只做空（`short_only`）**，评分阈值 OKX 60 / Bybit 70；评分 >= 阈值且
  `score_short > score_long` 才触发。
- **m3 限价入场**：空单 `limit = round(close + 0.1 * ATR14, price_precision)`；
  TTL = 1 根 45m bar。
- **10s 细粒度成交**：在下一根被处理策略 bar 自身窗口 `[w0, w1)`
  （`w0 = bar.timestamp`, `w1 = w0 + 45m`）内按时间顺序遍历 governed 10s bar；
  第一根 `high >= limit` 的 10s bar 成交，成交价固定为 `limit`，`entry_ts`
  记为该 10s bar 左开时间戳；无 10s bar 或未触及则永不成交并撤单。
- **出场**：成交后的下一根策略 bar 开始检查；空单 `high >= SL` 或
  `low <= TP` 触发，以该策略 bar 收盘价市价平仓；`SL = max(1.5*ATR14, 0.005*close)`，
  `TP = 2R`。
- **风控/资金**：1% 风险预算、3x 保证金、90% 可用资金池、按 score 权重分配、
  最大并发持仓 2（BTC+ETH+BNB 组合）、连续 3 笔亏损后冷却 48 根过滤后 bar、
  maker 2 bps / taker 5 bps、OKX 单标的最大 500 张。

> **风险提示**：这是 2026-09-15 至 2026-12-30 共 7 个切片（约 3.5 个月）的
> 样本内矩阵最优结果；7 个切片中有 2 个切片亏损（OKX 首尾切片、Bybit 首尾切片），
> 全矩阵 1,920 配置整体平均为负，最佳配置存在明显选择偏差与时段依赖。
> 不可直接视为可实盘稳定获利的策略；需要滚动样本外验证、资金费率/滑点压力测试
> 和小资金实盘/模拟盘观察。

---

## 2. 1920 组合回测矩阵

每个交易所、每个切片的配置空间：

```
session(2) × universe(4) × min_score(8) × timeframe(5) × direction(2) × entry_mode(3)
= 2 × 4 × 8 × 5 × 2 × 3 = 1,920 配置
```

- 交易所：OKX、Bybit
- 切片：7 个（与 v3 相同，`2026-09-15` 至 `2026-12-30`）
- 每引擎每交易所：7 切片 × 1,920 = **13,440 行**
- 每引擎总计：2 交易所 × 13,440 = **26,880 行**
- 双引擎逐键汇总：**26,880 对**（每对含 Nautilus + VectorBT 指标）→ 共 53,760 条引擎结果

**最终双引擎逐键一致性：26,880 / 26,880 完全一致（0 mismatch，最大浮点差 2.73e-12）。**

### 2.1 关键结果

| 指标 | OKX | Bybit |
|---|---:|---:|
| 正收益配置（1,920 配置，7 切片合计） | 817（`us_open` 487 / `us_closed` 330） | 790（`us_open` 510 / `us_closed` 280） |
| 最佳配置 | `us_closed` 45m BTC+ETH+BNB 60 short_only m3 → +2,024.45 | `us_closed` 45m BTC+ETH+BNB 70 short_only m3 → +3,748.85 |
| `us_open` 每配置切片平均净收益 | -14.61 | -4.53 |
| `us_closed` 每配置切片平均净收益 | -57.03 | -70.21 |
| `45m` 每配置切片平均净收益 | +24.59 | +27.34 |
| `40m` 每配置切片平均净收益 | +16.59 | -2.29 |
| `10m/20m/25m` | 均为负 | 均为负 |
| `short_only` 平均 | +5.26 | +7.95 |
| `long_short` 平均 | -76.90 | -82.69 |

- 最佳排序：`ranking_okx_1920.csv`、`ranking_bybit_1920.csv`
  （每行一个配置 × 7 切片聚合：total_net、mean/median/std、正收益切片数、交易数、信号数、费用等）。
- 边际统计：`marginals/marginals_{exchange}.csv`、`by_slice_{exchange}.csv`。
- 最佳配置切片表：`best_config/best_slices_{vectorbt,nautilus}_{exchange}.csv`。
- 最佳配置交易台账：`best_config/best_trades_{vectorbt,nautilus}_{exchange}.parquet`
  （225 + 210 笔已平仓交易；与逐笔台账一致）。
- 全矩阵逐引擎结果：
  - `summary_vectorbt_{okx,bybit}.parquet`（各 13,440 行）
  - `summary_nautilus_{okx,bybit}.parquet`（各 13,440 行）
  - `summary_combined.parquet`（26,880 行宽表，每行同时包含两引擎指标）

### 2.2 最佳配置逐切片结果（VectorBT；Nautilus 完全一致）

| 切片 | OKX total_net | OKX trades | OKX 持仓末 | Bybit total_net | Bybit trades | Bybit 持仓末 |
|---|---:|---:|---:|---:|---:|---:|
| 2026-09-15_2026-09-30 | -636.72 | 28 | 0 | -720.04 | 26 | 0 |
| 2026-10-01_2026-10-15 | +398.75 | 31 | 0 | +615.30 | 30 | 0 |
| 2026-10-16_2026-10-31 | +342.55 | 35 | 2 | +417.58 | 32 | 2 |
| 2026-11-01_2026-11-15 | +1,305.65 | 36 | 2 | +1,566.51 | 38 | 1 |
| 2026-11-16_2026-11-30 | +186.02 | 37 | 0 | +358.39 | 31 | 1 |
| 2026-12-01_2026-12-15 | +866.60 | 36 | 2 | +1,702.30 | 31 | 2 |
| 2026-12-16_2026-12-30 | -438.41 | 22 | 2 | -191.19 | 22 | 2 |
| **合计** | **+2,024.45** | **225** | | **+3,748.85** | **210** | |

注：`total_net_pnl = final_equity - 5000`，包含切片末未平仓持仓的浮动盈亏；
`best_trades_*.parquet` 中的 `net_pnl` 只含已平仓交易，因此其合计（OKX 1,918.19、
Bybit 3,599.02）小于 `total_net_pnl`；差额来自切片末未平仓持仓及入场手续费。

---

## 2.3 v5 扩展（60m/2h/4h）与跨周期分析

v5 矩阵新增 `60m / 2h / 4h`（1,152 配置/交易所/切片；每交易所 8,064 行；
每引擎 16,128 行；双引擎 16,128/16,128 一致，0 mismatch，最大差 9.09e-13）。
结果：OKX 正收益 697/1,152，最佳 `us_closed` 60m BTC+ETH+BNB 60 short_only m3
+1,413.97；Bybit 正收益 734/1,152，最佳 `us_closed` 60m BTC+ETH 75 long_short m3
+1,869.99。v5 整体配置池净收益为正（OKX +98,937.63 / Bybit +183,005.79），
但最佳配置低于 v4 最佳（45m）。

跨周期交易频率—预期收益分析（v3 15m/30m + v4 45m + v5 60m/2h/4h）详见
`docs/V5_MATRIX_AND_ANALYSIS.md`，数据在 `matrix_v5/compare/`。核心结论：
1m/5m 高频下手续费（平均 fees/slice 440–937 USDT）远超毛利润，净收益深度为负；
30m–4h 低频率区间净期望为正，但 2h/4h 交易数少（0.25–0.50 笔/天）、统计噪声大。
完整报告：`matrix_v5/verify/FINAL_VERIFICATION_REPORT_V5.md`。

## 2.4 v6：SL 放宽小周期 vs 原 SL 大周期 + rea-quant 归因

v6 比较 Arm A（`sl250`: SL=2.5×ATR14/TP=2R，小周期 1m–60m）与 Arm B（`base`:
SL=1.5×ATR14/TP=2R，大周期 45m–1d），13 个 (timeframe, sl_variant) 单元；
全天流、无 session；每交易所 17,472 行、每引擎 **34,944 行**；双引擎
34,944/34,944 完全一致（0 mismatch，最大差 3.64e-12）。

关键结果：
- **Arm A 总体 -1,079,363.17 USDT**，亏损全部来自 1m/5m（1m+5m 净 -1,966,596.21，
  费用 3,054,890.72）；1m 单笔毛利仅 0.86/0.72 USDT，单笔费用 4.52/4.67 USDT。
- **Arm B 总体 +603,560.40 USDT**（费用仅为 Arm A 的约 7.6%）；最强单元 60m base
  +128,428.96/+168,693.08，45m base +81,412.10/+91,012.67。
- **Arm A 剔除 1m/5m（10m–60m sl250）反而优于 Arm B**：OKX +408,615.01
  （均值 50.67）、Bybit +478,618.03（均值 59.35） vs Arm B 43.18/46.64。
- 同周期配对 45m/60m：sl250 降费但降毛利更多，60m 净 Δ -234,875.96。
- rea-quant 归因：best A（10m sl250）entry alpha +0.211%/+0.312%（p=0.004），
  best B entry alpha 不显著（+0.038%/+0.070%）；best 均 GREEN / passive limit 100%。

详见 `docs/V6_SL_TF_EQUIVALENCE.md`、`matrix_v6/verify/FINAL_VERIFICATION_REPORT_V6.md`、
`matrix_v6/attribution/ATTRIBUTION_V6.md`。
- **全局最佳配置：10m / sl250 / BTC+ETH / min_score 90 / short_only / m2_limit_close → 两所合计 +5,742.47 USDT，2,496 配置中第 1**（详见 §0 与 `docs/V6_BEST_RECOMMENDED.md`）。

## 2.5 v7：V6 10m 最佳方案 × 长历史 × 自然月上下半月切片

v7 把 v6 的 10m 最佳方案（`sl250`、BTC+ETH、short_only、m2_limit_close、
min_score 90/95/100）放到长历史：`binance_um` 167 个半月切片（2020–2026）、
`okx`/`bybit` 各 23 个（2026），共 213 切片；每引擎 **639 行**（501/69/69）。
m2 细粒度成交改用 governed **5m 子 bar**（`entry_ts` 为 5m 时间戳；PnL/交易数
与 10s 细粒度一致）。双引擎 639/639 逐键一致（0 mismatch，final_equity 最大差 0）。

主口径 min_score=95 结果（两引擎一致）：

| venue | slices | total_net | mean/slice | 正收益切片 | trades | fees |
|---|---:|---:|---:|---:|---:|---:|
| binance_um | 167 | **-14,805.30** | -88.65 | 55/167 (32.9%) | 3,763 | 14,731.49 |
| okx | 23 | **+1,808.75** | +78.64 | 13/23 (56.5%) | 553 | 2,332.32 |
| bybit | 23 | **+2,064.60** | +89.77 | 12/23 (52.2%) | 580 | 2,489.34 |

- min_score 90/95/100 产生完全相同的交易集合与结果。
- binance_um 2020–2025 年均为负，仅 2026 年为正（+2,060.32）；okx/bybit 2026 为正。
- 修正 `binance_um` BTCUSDT 历史精度为 2 位小数/tick 0.01 后重跑；审计 exit_px
  100% 匹配 governed 10m close。
- rea-quant 5 个 ledger 归因：`matrix_v7/attribution/`。

详见 `docs/V7_LONGHIST_10M.md`、`matrix_v7/verify/FINAL_VERIFICATION_REPORT_V7.md`。

## 3. 仓库结构

```
strategy/
  smc_v4_best_strategy.py    # 改写后的策略核心（特征、时段、合成 bar、状态机、风控）
  run_best_backtest.py       # 读取 governed 数据复现最佳配置（可 --verify-matrix）
tests/
  test_strategy.py           # 11 个单元测试（日历/合成/特征/限价/冒烟）
docs/
  STRATEGY_V4_BEST.md        # 策略规则与代码映射、旧策略差异、实盘接入说明
  MATRIX_V4_1920.md          # 1920 矩阵设计、结果、维度分析
  WORK_PROCESS.md            # 完整工作过程（数据治理→引擎→修复→v4→审计）
  ARTIFACTS.md               # 所有产物清单、字段 schema、如何读取/复现
  VERIFICATION.md            # 验证门槛、双引擎一致性、独立审计结果
  V5_MATRIX_AND_ANALYSIS.md  # v5（60m/2h/4h）结果与跨周期交易频率—收益分析
  V6_SL_TF_EQUIVALENCE.md    # v6 SL/TF 等价性矩阵与 rea-quant 归因
  V7_LONGHIST_10M.md         # v7 10m 长历史半月切片与归因
matrix/
  SPEC_V4.md                 # v4 冻结规格
  results/                   # 汇总 parquet、1920 排名、边际统计、最佳配置台账、全量交易台账
  engines/                   # 双引擎源码（NautilusTrader / VectorBT v4）
  verify/                    # 独立审计脚本与最终报告
  data_provenance/           # governed 清单/审计/暖机审计快照
  spec/SPEC_V4.md
matrix_v5/
  spec/SPEC_V5.md            # v5 冻结规格
  results/                   # v5 8,064×2 行摘要、1152 排名、边际统计、全量交易台账
  compare/                   # 跨周期交易频率—收益分析 CSV + 双引擎宽表
  engines/                   # 双引擎源码 v5
  verify/                    # v5 独立审计报告与脚本
  data_provenance/           # v5 governed 清单/审计/暖机审计快照
matrix_v6/
  spec/SPEC_V6.md            # v6 冻结规格（13 单元 SL/TF 等价性）
  results/                   # 双引擎 summary（34,944 行/引擎）、全量交易台账（58 MB）、compare CSV、summary_combined
  verify/                    # v6 独立审计报告与参考模拟器
  attribution/               # 完整 rea-quant 归因（137 MB：报告、摘要、8 个 ledger、8 个 dissect run、market 15m 上下文、脚本）
  engines/                   # 双引擎源码 v6
  lake/                      # v6 数据构建脚本
  data_provenance/           # v6 governed 清单/审计/暖机审计快照（66 数据集）
matrix_v7/
  spec/SPEC_V7.md            # v7 冻结规格（10m sl250 长历史半月切片）
  results/                   # 双引擎 summary（639 行/引擎）、compare CSV、全量交易台账
  verify/                    # v7 独立审计报告与参考模拟器
  attribution/               # rea-quant 归因（5 ledgers + dissect runs + 5m market）
  engines/                   # 双引擎源码 v7
  lake/                      # v7 数据构建脚本
  data_provenance/           # v7 governed manifest/audit/warmup 快照
requirements.txt
```

详细文档见 `docs/`，尤其是 `docs/WORK_PROCESS.md` 与 `docs/ARTIFACTS.md`。

---

## 4. 快速开始

```bash
pip install -r requirements.txt

# 单元测试（不需要数据湖）
python -m unittest discover -s tests -v

# 有 governed 数据时，复现最佳配置并逐切片对比保存的矩阵结果：
python strategy/run_best_backtest.py --exchange both --verify-matrix
```

`run_best_backtest.py` 默认读取：

- `SMC_V4_ROOT` = `W:/database/03_governed_lake/v2_parquet_lake/crypto/smc_matrix_v4`
- `SMC_V3_ROOT` = `W:/database/03_governed_lake/v2_parquet_lake/crypto/smc_matrix_v3`

可用 `--v4-root/--v3-root` 或环境变量覆盖。该脚本已在本机跑通：14/14 个最佳配置
切片行与 v4 矩阵结果在容差内完全一致，OKX 合计 +2,024.45、Bybit 合计 +3,748.85。

---

## 5. 验证摘要

- 双引擎覆盖：各 26,880 行；每交易所 13,440 行；`us_open`/`us_closed` 各 6,720；
  5 个周期齐全；missing/extra/dups/nulls 全 0。
- 逐键一致性：`compared=26,880`，`mismatch_rows=0`；
  `n_trades_closed` 最大差 0；`final_equity` 最大差 2.73e-12。
- 台账抽样 32/32 一致；并发持仓上限 0 违规；同标的不重叠；`exit_px` 全部等于
  governed 策略 bar 收盘价。
- 独立参考模拟器：Nautilus 8/8、VectorBT 8/8；NYSE 日历审计 0 mismatch。
- 详细报告：`matrix/verify/FINAL_VERIFICATION_REPORT_V4.md`、
  `matrix/verify/full_audit_report.json`。

## 6. 边界与声明

- 仓库不包含原始行情数据（10s/5m/合成 parquet 数据量大，位于本机 `W:/database`）；
  包含可审计的摘要、排名、全量双引擎交易台账（`matrix/results/trades/`）、最佳配置
  台账、规格、引擎源码和验证脚本。
- 回测假设：无滑点、无部分成交、不计资金费率、maker 2 bps / taker 5 bps；
  实际成交、资金费率与流动性会改变结果。
- 最佳配置从 1,920 个组合中按 7 切片总净收益选出，属于样本内选择；
  请先做样本外/滚动验证，再考虑任何实盘部署。
