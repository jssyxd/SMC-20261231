# Matrix V7：V6 10m 最佳方案 × 长历史 × 自然月上下半月切片

## 1. 设计与冻结契约

把 v6 的 10m 最佳方案（`sl250`）放到长历史区间，用 NautilusTrader 与 VectorBT
两套独立引擎回测；自然月按上/下半月切分为独立切片。

- **策略冻结**：timeframe=`10m`；`sl_variant=sl250`（`sl_dist=max(2.5*ATR14, 0.005*c)`，
  `tp_dist=2.0*sl_dist`）；universe=`BTC+ETH`（max_positions=2，BTC→ETH）；
  direction=`short_only`；entry_mode=`m2_limit_close`；min_score ∈ {90,95,100}
  （v6 中三者并列最佳，主口径 95）。
- **切片**：自然月上下半月 `[每月1日00:00, 16日00:00)`、`[16日00:00, 下月1日00:00)`，
  按 `(slice_start, slice_end]` on `close_dt` 处理；每个切片独立 5,000 USDT、200 根暖机。
  - `binance_um`：167 个切片（2020-01-16 至 2026-12-16_2027-01-01，末切片按 10m 数据
    结束 2026-12-26 18:00 截断）
  - `okx` / `bybit`：各 23 个切片（2026-01-16 至 2026-12-16_2027-01-01）
- **v7 执行 delta**：m2 细粒度成交改用 governed **5m 子 bar**（来自 manifest
  `source_5m_refs`：binance_um 用 futures_um 5m consolidated；okx/bybit 用 v5 5m）。
  成交窗口 `[bar.ts, bar.ts+600000)`；第一根触价 5m 子 bar 成交，`entry_ts`=该 5m ts；
  出场从下一根 10m bar 开始；成交价固定 limit；TTL=1；PnL/交易数与 10s 细粒度一致，
  仅 `entry_ts` 分辨率变为 5m。
- **Venue**：`binance_um`（新）、`okx`、`bybit`；每引擎 **639 行**
  （binance_um 501 / okx 69 / bybit 69 = 3 scores × 213 切片）。
- **prec 修正**：`binance_um` BTCUSDT 历史 2020–2022 为 2 位小数，Spec 修正为
  `price_precision=2, tick=0.01`（ETH 已是 2/0.01）；两引擎按修正后规格重跑
  binance_um；okx/bybit 不变。

## 2. 双引擎验证

| 项目 | 结果 |
|---|---|
| Nautilus / VectorBT 行数 | 各 **639**（binance_um 501, okx 69, bybit 69） |
| 缺失/多/重/空 | 0 / 0 / 0 / 0 |
| 逐键对比 | compared=639, **mismatch_rows=0** |
| `n_trades_closed` 最大差 | 0 |
| `final_equity` 最大差 | 0.0 |
| 逐笔不变量 | fee/gross/net/entry_ts/5m touch/exit_px 全部 0 违规 |
| provenance | 每引擎/venue 4/4（2 个 10m + 2 个 5m 源）sha/rows 匹配 |
| ref_sim_v7 | Nautilus 14/14、VectorBT 14/14 |
| 裁决 | **PASS** |

详细：`matrix_v7/verify/FINAL_VERIFICATION_REPORT_V7.md`、`full_audit_report.json`。

## 3. 结果（两引擎完全一致）

### 3.1 主口径 min_score=95，按 venue

| venue | slices | total_net | mean_net/slice | median_net/slice | positive_slices | positive_share | trades | total_fees | mean_slice_return% | worst_slice_net | worst_slice_maxDD% |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| binance_um | 167 | **-14,805.30** | -88.65 | -123.52 | 55/167 | 32.9% | 3,763 | 14,731.49 | -1.77% | -778.79 | -16.06% |
| okx | 23 | **+1,808.75** | +78.64 | +94.20 | 13/23 | 56.5% | 553 | 2,332.32 | +1.57% | -612.29 | -15.33% |
| bybit | 23 | **+2,064.60** | +89.77 | +63.64 | 12/23 | 52.2% | 580 | 2,489.34 | +1.80% | -567.29 | -13.55% |

- `min_score` 90 / 95 / 100 在每个 venue 产生**完全相同的交易集合与结果**
  （binance_um 3×3,763=11,289 笔；okx 3×553=1,659；bybit 3×580=1,740；
  合计 14,688 笔）。
- binance_um 长历史（2020–2026）整体为负，只有 2026 年为正（+2,060.32，
  12/24 切片正收益）；2020–2025 年均为负（详见 `compare/venue_year_summary_score95.csv`）。
- okx/bybit 2026 年样本均为正（+1,808.75 / +2,064.60），与 v6 中 10m sl250 的表现方向一致。

### 3.2 binance_um 按年份（score 95）

| year | slices | total_net | positive_slices | trades | total_fees |
|---|---:|---:|---:|---:|---:|
| 2020 | 23 | -2,340.53 | 7 | 474 | 1,709.87 |
| 2021 | 24 | -3,312.08 | 7 | 550 | 1,415.74 |
| 2022 | 24 | -1,472.28 | 10 | 591 | 2,075.44 |
| 2023 | 24 | -3,717.02 | 6 | 513 | 2,561.40 |
| 2024 | 24 | -4,093.01 | 4 | 565 | 2,398.33 |
| 2025 | 24 | -1,930.70 | 9 | 515 | 2,116.41 |
| 2026 | 24 | +2,060.32 | 12 | 555 | 2,454.31 |

完整逐切片：`compare/half_month_slices.csv`；按 venue/year：
`compare/venue_year_summary_score95.csv`。

## 4. rea-quant 归因

归因报告：`matrix_v7/attribution/`（`rea_quant_summary.{csv,json}`、`ledgers/`、
`rea_quant_runs/`、`market_*`）；归因摘要亦写入
`matrix_v7/verify/FINAL_VERIFICATION_REPORT_V7.md` §6.1。

- 5 个 ledger（market-dir=5m 源）：`binance_um_2020_2022`、`binance_um_2023_2026`、
  `binance_um_score95`、`bybit_score95`、`okx_score95`。
- 归因摘要（最终 `rea_quant_summary.csv`）：
  - binance_um 2020–2022：net -7,324.73，PF 0.862，win 32.8%，entry alpha -0.033%（p=0.837），H7_sl_tp_bracket；
  - binance_um 2023–2026：net -7,998.00，PF 0.881，win 34.6%，entry alpha +0.016%（p=0.319），H1_fixed_tp；
  - binance_um score95 全期：net -15,322.72，PF 0.873，win 33.9%，entry alpha -0.004%（p=0.574），H7_sl_tp_bracket；
  - bybit score95：net +2,118.97，PF 1.123，win 38.3%，entry alpha -0.042%（p=0.833），H4_time_decay_tp；
  - okx score95：net +1,870.85，PF 1.117，win 38.0%，entry alpha +0.018%（p=0.287），H1_fixed_tp；
  - 全部 GREEN，bot_score 60，archetype `trend_momentum_breakout`；entry alpha 全部不显著；
    MAE/MFE 中位数 0.56–0.88% / 0.70–1.01%；sizing_rho 正但 binance sizing_cov_delta 明显为正、
    okx/bybit 接近 0/略负。v6 7 切片上的显著 entry alpha（+0.21%/+0.31%, p=0.004）
    在 v7 全 2026 半月切片 / 7 年长历史上不持续。
- 详细 dissect 报告：`attribution/rea_quant_runs/<ledger>/dissect/`（sqlite/html/json）。

## 5. 限制

- 3 个 venue 的样本长度差异极大：binance_um 7 年、okx/bybit 仅 2026 年 23 个
  半月切片；跨 venue 直接比较需考虑样本期与市场结构差异。
- 10m sl250 方案在 binance_um 长历史上整体为负，仅 2026 年转正；okx/bybit
  2026 年结果同样受样本窗口/极端行情影响，存在选择偏差。
- 回测不计资金费率、滑点、部分成交；Binance UM 最小名义价值未建模；
  v7 用 5m 子 bar 成交（entry_ts 分辨率 5m；PnL/交易数应与 10s 细粒度一致）。
- min_score 90/95/100 在本方案上完全相同，阈值敏感性在此数据上未体现差异。
