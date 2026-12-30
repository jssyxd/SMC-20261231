# Matrix V5（60m/2h/4h）与跨周期交易频率—收益分析

v5 是 v4 的周期扩展：策略周期为 `60m / 2h / 4h`，由 5m OHLCV 按 UTC epoch 桶合成
（桶内需 12 / 24 / 48 根 5m；无前向填充）；5m 基座扩展至 2026-01-01..2026-12-30，
用于满足 4h `us_open` 的 200 根暖机；细粒度成交仍使用 governed v3 10s；规则、session
定义（含 2026 全年 NYSE 假日、提前收盘与 DST）、切片、费用与风控全部沿用 v4/v3。

## 1. 覆盖率与一致性

| 项目 | 数值 |
|---|---:|
| 每交易所每切片配置 | 1,152 = 2 session ×4 universe ×8 score ×3 tf ×2 direction ×3 mode |
| 每交易所 summary | 8,064 行（7 × 1,152） |
| 每引擎 total | 16,128 行 |
| 双引擎 | Nautilus 16,128 / VectorBT 16,128 |
| 逐键一致性 | 16,128 / 16,128，0 mismatch |
| `n_trades_closed` 最大差 | 0 |
| `final_equity` 最大差 | 9.09e-13 |
| 独立审计 | PASS（ref_sim 6/6 + 6/6；provenance 12/12/引擎/交易所） |
| 数据治理 | manifest 24/24 PASS（18 策略 + 6 5m base）、fine_ref 6/6 PASS、252/252 暖机条目 OK |

详细报告：`matrix_v5/verify/FINAL_VERIFICATION_REPORT_V5.md`、`full_audit_report.json`。

## 2. v5 结果

| 指标 | OKX | Bybit |
|---|---:|---:|
| 正收益配置（1,152 配置，7 切片合计） | 697 / 1,152 | 734 / 1,152 |
| 全部配置切片合计净盈亏 | +98,937.63 USDT | +183,005.79 USDT |
| 最佳配置 | `us_closed` 60m BTC+ETH+BNB 60 short_only m3 → **+1,413.97**（5/7） | `us_closed` 60m BTC+ETH 75 long_short m3 → **+1,869.99**（5/7） |
| 最佳配置已平仓交易 | 162 | 141 |
| timeframe 每配置切片均值 | 4h +17.26 / 2h +14.48 / 60m +5.07 | 60m +30.31 / 4h +27.22 / 2h +10.56 |
| session 每配置切片均值 | us_closed +14.71 / us_open +9.83 | us_closed +31.11 / us_open +14.28 |

完整 1,152 配置排名：`matrix_v5/results/rankings/ranking_{okx,bybit}_1152.csv`；
边际统计：`matrix_v5/results/marginals/`。

v5 最佳（OKX +1,413.97、Bybit +1,869.99）均低于 v4 最佳（OKX +2,024.45、
Bybit +3,748.85）；但 v5 整体配置池为正收益（OKX +98,937.63 / Bybit +183,005.79），
与 v4 的 45m 及更短周期形成明显分层。

## 3. 跨周期交易频率 vs 预期收益分析

分析使用 v3（1m/5m/15m/30m）、v4（10m/20m/25m/40m/45m）、v5（60m/2h/4h）的
双交易所汇总，脚本与数据：

- `matrix_v5/verify/trade_freq_analysis.py`
- `matrix_v5/compare/trade_frequency_by_timeframe.csv`（按 tf × exchange × session）
- `matrix_v5/compare/trade_frequency_combined.csv`
- `matrix_v5/compare/trade_quartile_by_timeframe.csv`
- `matrix_v5/compare/trades_vs_return_relation.csv`
- `matrix_v5/compare/cross_timeframe_summary.csv`

### 3.1 交易频率与单笔/单切片收益

核心观察（跨周期、按配置切片聚合）：

| timeframe | 交易所 | 平均 trades/day | 平均 net/slice (USDT) | 平均 gross/slice | 平均 fees/slice | 正收益切片占比 |
|---|---|---:|---:|---:|---:|---:|
| 1m | OKX / Bybit | 12.89 / 13.03 | -713.83 / -814.48 | +171.93 / +115.76 | 895.31 / 936.81 | 14.8% / 13.3% |
| 5m | OKX / Bybit | 6.19 / 6.20 | -292.47 / -261.58 | +143.53 / +200.40 | 440.61 / 465.67 | 25.1% / 29.6% |
| 15m | OKX / Bybit | 2.96 / 2.93 | -2.93 / -70.35 | +187.04 / +128.18 | 193.70 / 205.13 | 48.4% / 40.6% |
| 30m | OKX / Bybit | 1.64 / 1.66 | +17.88 / +41.77 | +102.67 / +136.26 | 89.25 / 98.43 | 50.4% / 51.7% |
| 45m | OKX / Bybit | 0.94+0.20 / 0.97+0.19 | 合并 +49.18 / +54.68 | +91.25 / +105.03 | 51.33 / 56.93 | — |
| 60m | OKX / Bybit | 0.84 / 0.84 | +10.13 / +60.62 | +35.71 / +88.23 | 33.14 / 36.02 | — |
| 2h | OKX / Bybit | 0.50 / 0.48 | +28.97 / +21.11 | +35.68 / +27.39 | 14.65 / 15.11 | — |
| 4h | OKX / Bybit | 0.26 / 0.25 | +34.51 / +54.44 | +28.81 / +46.33 | 5.09 / 5.39 | — |

要点：

1. **交易频率与预期收益呈明显负相关/倒 U 型**：1m/5m 高频区间手续费（平均
   fees/slice 440–937 USDT）远超 gross（116–200 USDT），净收益深度为负；
   30m–4h 频率降至 0.25–1.7 trades/day 后，fees 占比下降到可接受区间。
2. **30m/45m/60m 是过渡带**：频率从 ~1.6 降到 ~0.8 trades/day，OKX/Bybit
   平均净收益从接近零转为正；45m 的跨周期汇总合并两个独立 session 后平均
   net/slice 为 +49.18（OKX）/ +54.68（Bybit）。
3. **2h/4h 低频率区间**：平均 net/slice 仍为正（+21 ~ +54 USDT），但样本内
   trades/day 仅 0.25–0.50，单切片统计噪声显著增大；2h/4h `us_open` 的
   `mean_net_per_trade` 很高（如 4h both us_open +53.84 USDT/trade）但
   `positive_config_slices_share` 仅 ~18%，说明是少数大盈利交易驱动，不稳定。
4. **费用/毛利的比例**：`trades_vs_return_relation.csv` 显示 `fee_to_abs_gross_ratio`
   从 15m 的 ~0.58 降至 4h 的 ~0.04；高频策略的毛利润被手续费吞噬是主因。
5. **交易次数 vs 净收益相关性**：`trades_vs_return_relation.csv` 的 Spearman
   相关大多接近 0（15m/30m/45m：-0.055 ~ +0.002；60m–4h：+0.05 ~ +0.13），
   说明配置内“多做几笔”本身不带来收益；真正重要的是周期/费用结构。
6. **分位数分析**（`trade_quartile_by_timeframe.csv`）：在 45m/60m/2h/4h 内，
   交易最频繁的 Q4 组平均净收益反而最高（45m +48.23、60m +96.94、2h +66.22、
   4h +41.37），但这是因为 Q4 混合了更短周期/更高波动配置；同周期内并非
   “越少交易越好”，而是**频率必须与费用/毛利比匹配**。

### 3.2 结论

- 高频（1m/5m）在本策略评分与 maker/taker 费用结构下**结构性亏损**，主要来自
  手续费（fees 远高于 gross）。
- 有效区间是 **30m–4h**，其中 45m 在 v4 全矩阵里给出了最高单配置收益，
  60m 在 v5 里贡献了 best config，2h/4h 平均也为正但交易数少、波动大。
- 跨周期选择不能只看总收益；应同时看 **trades/day、fees/gross、正收益切片占比、
  单笔期望与样本量**。1m/5m 的高交易频率没有转化为期望收益；30m–4h 的低频率
  区间才有正的净期望，但需要更多样本外数据验证。

> 注意：v3/v4/v5 的 session 维度不同（v3/v4 早期切片为全时段，v4/v5 新增
> session 分层），跨周期聚合时 45m/60m/2h/4h 采用 `open+closed independent runs
> summed`，与 v3 全时段定义并非完全同口径；分析文件已明确标注 session 口径。
