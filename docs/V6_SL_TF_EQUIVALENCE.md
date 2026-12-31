# Matrix V6：SL 放宽小周期 vs 原 SL 大周期 等价性比较 + rea-quant 归因

## 1. 设计

v6 拆开比较两条“让行情在更宽区间走”的路径，全部沿用 v3/v4/v5 基线规则，
**无 session 分层（全天流）**，7 个切片，200 根暖机，m2/m3 用 10s 细粒度成交，
maker 2 bps / taker 5 bps，1% 风险、3x 杠杆、90% 池、3 连亏冷却 48 bar、caps 1/1/2/2。

13 个 `(timeframe, sl_variant)` 单元：

| 臂 | sl_variant | timeframes | sl_dist | tp_dist |
|---|---|---|---|---|
| Arm A（放宽 SL/TP，小周期） | `sl250` | 1m, 5m, 10m, 15m, 20m, 30m, 45m, 60m | `max(2.5*ATR14, 0.005*c)` | `2*sl_dist`（≈5 ATR14） |
| Arm B（原 SL/TP，大周期） | `base` | 45m, 60m, 2h, 4h, 1d | `max(1.5*ATR14, 0.005*c)` | `2*sl_dist`（≈3 ATR14） |

每个交易所每切片 = 13 × 4 universe × 8 min_score × 2 direction × 3 entry_mode
= **2,496 配置**；每交易所 **17,472 行**；每引擎 **34,944 行**（两引擎合计 69,888 行）。
`sl_variant` 是 summary（紧跟 timeframe）与 trades 的显式列；无 session 列。
`sl_dist` 同时驱动风险预算仓位 `target=floor_step(risk_budget/(sl_dist*ct), step)`，
因此 sl250 在相同 1% 风险预算下持仓更小、费用更低。

数据：`smc_matrix_v6`（66 个策略数据集：2 所×3 标的×11 周期，含 15m；
1m 来自 v3 governed，5m..1d 由 v5 5m 整桶合成；`fine_ref_v3` 6 个 10s）；
warmup 462/462 PASS；切片边界与 v3/v4/v5 一致 `(start, end]`。

## 2. 双引擎与独立审计

| 项目 | 结果 |
|---|---|
| Nautilus / VectorBT 行数 | 各 **34,944**（每交易所 17,472） |
| 13 单元 | 每所每单元 1,344 行（7 切片 × 192 配置） |
| 缺失 / 多 / 重 / 空 | 0 / 0 / 0 / 0 |
| 逐键对比 | compared=34,944, **mismatch_rows=0** |
| `n_trades_closed` 最大差 | 0 |
| `final_equity` 最大差 | 3.64e-12 |
| 逐笔不变量 | 费用/毛利/净收益/入场时间戳/触价/exit_px 全部 0 违规 |
| provenance | 每引擎每所 36 条（30 governed + 3 derived 15m + 3 fine），sha/rows 全匹配 |
| ref_sim_v6 | Nautilus 16/16、VectorBT 16/16 |
| 裁决 | **PASS** |

详细：`matrix_v6/verify/FINAL_VERIFICATION_REPORT_V6.md`、`full_audit_report.json`。

## 3. 结果

### 3.1 两臂总体

| 交易所 | 臂 | total_net | fees | trades | mean_net/cfg-slice |
|---|---|---:|---:|---:|---:|
| OKX | A sl250 小周期 | **-527,195.73** | 2,010,040.95 | 509,778 | -49.03 |
| OKX | B base 大周期 | **+290,137.31** | 151,230.61 | 58,045 | 43.18 |
| Bybit | A sl250 小周期 | **-552,167.44** | 2,111,387.36 | 510,788 | -51.29 |
| Bybit | B base 大周期 | **+313,423.09** | 162,561.79 | 57,948 | 46.64 |
| 两所 | A sl250 小周期 | **-1,079,363.17** | 4,121,428.31 | 1,020,566 | -50.19 |
| 两所 | B base 大周期 | **+603,560.40** | 313,792.41 | 115,993 | 44.91 |

**Arm A 的亏损全部由 1m/5m 造成**：1m+5m 合计净 -1,966,596.21、费用 3,054,890.72、
毛盈亏 1,036,490.83、交易 675,082 笔；1m 单笔毛均值仅 0.86(OKX)/0.72(Bybit) USDT，
单笔费用 4.52/4.67 USDT，放宽 SL/TP 无法抵消高频固定成本。

**Arm A 剔除 1m/5m 后（10m–60m sl250）反而优于 Arm B**：

| 两所 | 臂（excl 1m/5m） | total_net | mean/cfg-slice | trades |
|---|---|---:|---:|---:|
| OKX | sl250 10m–60m | +408,615.01 | 50.67 | 173,152 |
| Bybit | sl250 10m–60m | +478,618.03 | 59.35 | 172,332 |
| OKX | base 45m–1d | +290,137.31 | 43.18 | 58,045 |
| Bybit | base 45m–1d | +313,423.09 | 46.64 | 57,948 |

即“放宽 SL/TP”在 10m–60m 有效，但到 1m/5m 因交易次数与固定 bps 成本过高而失效。

### 3.2 同周期配对：45m / 60m（sl250 vs base）

| 交易所 | TF | base total_net | sl250 total_net | Δtotal | base fees | sl250 fees | Δfees | base trades | sl250 trades |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| OKX | 45m | +81,412.10 | +76,345.51 | -5,066.59 | 72,185.89 | 27,988.54 | -44,197.35 | 23,644 | 13,994 |
| OKX | 60m | +128,428.96 | +18,984.68 | -109,444.28 | 49,658.38 | 18,439.05 | -31,219.32 | 17,926 | 10,763 |
| Bybit | 45m | +91,012.67 | +72,141.87 | -18,870.80 | 78,729.76 | 30,627.26 | -48,102.50 | 23,883 | 14,484 |
| Bybit | 60m | +168,693.08 | +43,261.40 | -125,431.68 | 53,357.36 | 19,481.87 | -33,875.49 | 17,839 | 10,611 |
| 两所 | 45m | +172,424.77 | +148,487.38 | -23,937.39 | 150,915.65 | 58,615.80 | -92,299.85 | 47,527 | 28,478 |
| 两所 | 60m | +297,122.04 | +62,246.08 | -234,875.96 | 103,015.74 | 37,920.92 | -65,094.81 | 35,765 | 21,374 |

同周期放宽 SL：费用大幅下降（-61% ~ -65%），交易数下降约 40%，单笔净收益变化：
45m 3.26→4.93、60m 7.99→2.74；但毛盈亏下降更大，尤其 60m（TP=5ATR 更难触发，
TP 率 0.389→0.357），净收益显著变差。

### 3.3 关键单元（单配置切片均值）

- 最强单元：**60m base**（OKX 均值 +95.56、Bybit +125.52），7 切片合计
  +128,428.96 / +168,693.08；
- 45m base 次之（+81,412.10 / +91,012.67）；
- 2h base +60,644 / +21,499；4h OKX -4,121、Bybit +7,506；
- 1d base +23,773 / +24,712（641 / 620 笔），样本极少；
- 10m–15m sl250 在 Arm A 中正收益较明显：OKX 10m +66,582、15m +94,283；
  Bybit 10m +139,482、15m +32,591（详见 `compare/cell_summary.csv`）。

### 3.4 全矩阵最佳配置（2,496 配置、两所合计第 1）

按 7 切片 `total_net_pnl` 两所合计排序，全矩阵第 1 的单一配置是：
**`10m / sl250 / BTC+ETH / min_score 90 / short_only / m2_limit_close`**，
OKX +2,957.93、Bybit +2,784.54、合计 **+5,742.47 USDT**，330 笔，11/14 切片正，
最差切片回撤 −10.89%；两所合计排名 1/2,496，min_exchange 排名 1/2,496。
（min_score 90/95/100 在该数据上完全等价；单所第一：OKX 同配置第 1，Bybit 第 7，
Bybit 单所第一是 `m1_existing` +3,075.65、两所合计 +5,411.58。）
逐切片与备选（m3_limit_0.1atr +5,568.18、12/14 正）见
`docs/V6_BEST_RECOMMENDED.md` 与 `matrix_v6/results/rankings/`。
注意：这是 7 切片样本内最大值、未计资金费/滑点，不是锁箱验证过的 edge。

## 4. rea-quant 归因

完整报告：`matrix_v6/attribution/ATTRIBUTION_V6.md`；
汇总：`rea_quant_summary.csv` / `.json`；8 个 ledger（4 个 best 配置 + 4 个 arm 抽样）
全部 `rea-quant dissect` 成功；完整 `ledgers/`、`rea_quant_runs/`、`market_{okx,bybit}/`
已随仓库上传（`matrix_v6/attribution/`，137 MB）。

关键发现：

- **best_okx_A / best_bybit_A（10m sl250）**：entry alpha +0.211% / +0.312%（p=0.004），
  entry alpha 显著；exit winner 分别为 `H6_atr_trail` / `H1_fixed_tp`；
  bot_score 72，feasibility GREEN，passive limit 占比 100%，sizing_rho -0.06/-0.09。
- **best_okx_B / best_bybit_B（45m/60m base）**：entry alpha +0.038% / +0.070%
  （p=0.33/0.27，不显著）；exit winner 均为 `H7_sl_tp_bracket`；
  bot_score 51–54，GREEN。
- **all 臂抽样（19,000 笔/账本）**：Arm A 与 Arm B 的 sizing_cov_delta 均为负
  （评分加权在抽样中未带来增益），无结构 regime shift；Arm B 的抽样 PF 1.156/1.163，
  Arm A 0.974/0.992；best 配置回测 PF 1.78/1.41（A/B）。（抽样账本 mixed symbol，
  headline 回撤/并发不可作实盘组合解读。）
- 归因结论：小周期放宽 SL 的最佳单元确实有短期入场优势，但该优势被 1m/5m
  高频成本与总体费率吞噬；同周期下放宽 SL 主要降低费用/名义仓位，但毛盈亏
  损失更大，尤其 60m。

## 5. 限制

- 3.5 个月样本内结果；Arm A 的 1m/5m 大面积亏损与 Arm B 的正收益都可能受
  样本窗口和极端行情影响；1d 单元只有 14–15 根/切片，统计意义有限。
- 回测不含资金费率/滑点/部分成交；1m OKX 存在已披露分钟缺口；
  15m 在引擎运行期由 5m 派生（与 governed 15m 逐值一致）。
- rea-quant 的 `all_*` 抽样账本用于成交结构/归因取证，并非可交易组合；
  不可把其回撤/并发直接外推实盘。
