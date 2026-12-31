# Matrix v7 冻结规格（10m V6 最佳方案 × 历史长周期 × 自然月上下半月切片）

本规格把 `matrix_v6` 的 10m 最佳方案（sl250）放到更长的历史区间，用 NautilusTrader 与 vectorbt 两套独立引擎回测；每个自然月的上/下半月各自作为独立切片窗口。除本文件明确改动的条款外，策略规则、执行状态机、费用与指标定义沿用 `matrix_v6`/`matrix_v5`/`v3 SPEC`。

## 1. 策略：V6 10m 最佳方案（冻结）

- timeframe = `10m`；sl_variant = `sl250`：`sl_dist = max(2.5 × ATR14, 0.005 × c)`，`tp_dist = 2.0 × sl_dist`（= 5.0 ATR14 当 2.5×ATR 分支生效）；`sl_dist` 同时用于风险预算仓位。
- universe = `BTC+ETH`（max_positions = 2，BTC→ETH 处理顺序；单标的最大持仓 1）。
- direction = `short_only`；entry_mode = `m2_limit_close`。
- min_score ∈ {90, 95, 100}：v6 中三者结果并列最佳（在 v6 的 7 个切片上 90/95/100 产生完全相同的交易），本矩阵保留三个阈值做阈值敏感性；`min_score=95` 为主口径。
- 其余冻结规则与 v3/v4/v5/v6 完全一致：预热 200 根、切片初始权益 5000 USDT、1% 风险、3x 保证金、90% 池、评分加权分配（当批多信号按 score/Σscore 分配池与风险预算，`rb = free*0.01*(w*n)`）、3 连亏冷却 48 bar、maker 0.0002 / taker 0.0005、不计资金费率、无滑点/部分成交、OKX 500 张上限。
- 打分规则、ATR/EMA/CLV/vol_ratio 计算、入场价与出场逻辑沿用 v3 SPEC：
  - `m2_limit_close`：long `round(c, prec) - tick`，short `round(c, prec) + tick`；TTL = 1 根策略 bar。
  - **细粒度成交（v7 改动，粒度统一为 governed 5m 子 bar）**：pending 在下一根被处理的策略 bar 上检查；成交窗口为该 10m bar 自身区间 `[w0, w1)`，`w0 = bar.timestamp`，`w1 = w0 + 600000`。按时间序遍历区间内的 governed 5m 子 bar（来自 v7 manifest `source_5m_refs` 的 5m 源数据），第一根触价子 bar（long: low <= limit；short: high >= limit）成交，`entry_ts` = 该 5m 子 bar 的 timestamp，成交价固定 `limit`。若区间内无 5m bar 或均未触价 → 不成交，TTL=1 根策略 bar 后撤单。出场从成交后的下一根 10m 策略 bar 开始检查（成交所在策略 bar 不检查出场），bar high/low 触 SL/TP 后（STOP_LOSS 优先）按该 bar 收盘价 c 出场，taker 5bps。
  - 说明：v6 使用 10s 子 bar；v7 用 5m 子 bar。由于成交价固定为 limit 且出场从下一根 10m bar 开始，触价存在性与成交决策与子 bar 粒度无关（只要子 bar 完整覆盖同一 10m 区间），PnL/交易数一致；仅 `entry_ts` 分辨率变为 5m。两引擎共享此规范。
  - 止损/止盈价格：short `sl = entry_px + sl_dist`，`tp = entry_px - tp_dist`；long 反之（本方案 short_only，但引擎按通用代码实现）。
  - 出场触发判断与 v3/v6 相同：bar 触及 SL/TP 后以该 bar 收盘价出场，费用公式 `entry_fee = maker*qty*ct*entry_px`，`exit_fee = taker*qty*ct*exit_px`，`gross=(exit-entry)*qty*ct*side`，`net=gross-fees`。

## 2. 交易标的与合约规格（3 个 venue × BTC/ETH）

| venue | symbol (BTC/ETH) | ct | price_precision | tick | qty step | min qty | size precision | max qty |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| okx | BTC-USDT-SWAP / ETH-USDT-SWAP | 0.01 / 0.1 | 1 / 2 | 0.1 / 0.01 | 1 / 1 | 1 / 1 | 2 / 2 | 500 / 500 |
| bybit | BTCUSDT / ETHUSDT | 1 / 1 | 1 / 2 | 0.1 / 0.01 | 0.001 / 0.01 | 0.001 / 0.01 | 3 / 2 | None |
| binance_um | BTCUSDT / ETHUSDT | 1 / 1 | 2 / 2 | 0.01 / 0.01 | 0.001 / 0.001 | 0.001 / 0.001 | 3 / 3 | None |

- `binance_um` 为 Binance USDT-M 永续（governed `futures_um` 数据，按 symbol 区分 venue；BTCUSDT/ETHUSDT 与 bybit symbol 字符串相同但属于独立 venue，数据路径不同）。历史 governed 数据 2020-2022 的 BTC 价格为 2 位小数（2023+ 为 1 位小数），为不截断历史价格，binance_um 统一采用价格精度 2、tick 0.01（BTC 与 ETH），数量步长 0.001、size_precision 3。Binance UM 最小名义价值限制未建模（与 v3 对 Bybit 最小名义价值未建模一致）。
- 费用、杠杆、风险比例与 marker/taker bps 对三个 venue 一视同仁（2bps/5bps）。

## 3. 数据源（W:/database governed）

根目录：`W:/database/03_governed_lake/v2_parquet_lake/crypto/smc_10m_longhist_v7/{venue}/{symbol}/10m/{symbol}_10m.parquet`

- `binance_um`：由 `futures_um/{BTCUSDT,ETHUSDT}/5m/{symbol}_5m_consolidated.parquet`（2020-01-01 00:00..2026-12-26 18:00 UTC，连续 5m，734,905 根/标的）按 UTC epoch 对齐 **完整 2×5m 桶** 合成；得到 367,452 根 10m/标的（2020-01-01 00:00..2026-12-26 17:50 UTC，close_dt 至 18:00）。
- `okx` / `bybit`：由 `smc_matrix_v5/{venue}/{symbol}/5m/{symbol}_5m.parquet`（2026-01-01 00:00..2026-12-29 23:55 UTC，完整 104,544 根）合成；得到 52,272 根 10m/标的（2026-01-01 00:00..2026-12-29 23:50 UTC，close_dt 至 12-30 00:00）。与 `smc_matrix_v6` 的 governed 10m 逐值一致（build 脚本已断言）。
- 细粒度成交数据：`source_5m_refs` 指向的 5m parquet（binance_um 为 futures_um 5m consolidated；okx/bybit 为 v5 5m），登记在 manifest 中（path/rows/sha256/governance_status）。
- 治理清单：`smc_10m_longhist_v7/manifest.json`、`audit_report.json`、`warmup_audit.json`。6 个 10m 数据集与 6 个 5m 源引用须全部 PASS；warmup 审计 426 条全部 `warmup_bars >= 200` 且 `slice_bars > 0`。

## 4. 切片：每个自然月的上/下半月

- 切片边界（UTC，日历自然月）：上半月 `[YYYY-MM-01 00:00, YYYY-MM-16 00:00)`；下半月 `[YYYY-MM-16 00:00, 下月 1 日 00:00)`。处理规则沿用 `(slice_start, slice_end]` on `close_dt`（即 close_dt 严格大于 start 且 <= end）。首段 2020-01-01..01-16 / 2026-01-01..01-16 因预热不足 200 根被排除。
- 每个 venue 的切片列表以 `manifest.json.slices_by_exchange[venue]` 为准：
  - `binance_um`：167 个切片，`2020-01-16_2020-02-01` 至 `2026-12-16_2027-01-01`（最后切片按数据实际结束截断：10m 最后 close_dt = 2026-12-26 18:00）。
  - `okx`、`bybit`：各 23 个切片，`2026-01-16_2026-02-01` 至 `2026-12-16_2027-01-01`（最后切片 10m 最后 close_dt = 2026-12-30 00:00）。
- 每切片初始 5000 USDT、空仓、独立状态；预热取 `close_dt <= slice_start` 的最近 200 根 10m bar；时间轴为 BTC+ETH 两标的 `close_dt` 并集，每时刻按 BTC→ETH 顺序处理；同一标的无重叠持仓。

## 5. 矩阵维度与行数

| 维度 | 取值 |
|---|---|
| exchange/venue (3) | `binance_um`, `okx`, `bybit` |
| slice | `manifest.slices_by_exchange[venue]`（binance_um 167；okx 23；bybit 23） |
| min_score (3) | 90, 95, 100 |
| universe (1) | `BTC+ETH` |
| timeframe (1) | `10m` |
| sl_variant (1) | `sl250` |
| direction (1) | `short_only` |
| entry_mode (1) | `m2_limit_close` |

每个引擎总行数 = 3 × (167 + 23 + 23) = **639**（binance_um 501；okx 69；bybit 69）。两引擎合计 1,278 行。

## 6. 输出契约

每个引擎写 `matrix_v7_20260915/results/{engine}/{exchange}/`（exchange ∈ {binance_um, okx, bybit}）：
- `summary_{exchange}.parquet`：列与 v6 相同（含 `timeframe`、`sl_variant`）：
  `exchange, engine, slice, universe, min_score, timeframe, sl_variant, direction, entry_mode, n_bars, n_signals, n_orders, n_fills, n_trades_closed, n_open_positions, gross_pnl, fees, net_pnl_realized, final_equity, total_net_pnl, return_pct, max_drawdown_pct, win_rate, profit_factor, sharpe_annualized, data_start_utc, data_end_utc, rows_consumed_strategy, rows_consumed_fine`。
  `sharpe_annualized` 使用 `sqrt(365*86400000/600000)`（10m tf_ms = 600000）。指标定义同 v3/v6。
- `trades/{slice}.parquet`：全部已平仓交易，列同 v6：`slice, universe, min_score, timeframe, sl_variant, direction, entry_mode, symbol, side, qty, entry_ts, exit_ts, entry_px, exit_px, gross_pnl, fees, net_pnl, reason`；`entry_ts` 为成交所在 5m 子 bar 的 timestamp（m2）；`exit_ts` 为出场 10m bar 的 timestamp。
- `provenance_{exchange}.json`：列出本 venue 读取的 2 个 10m 策略数据集（BTC/ETH）与 2 个 5m 细粒度源引用，共 4 条；每条含 path、rows、sha256、governance_status 与每切片消费/喂入行数（rows_consumed/rows_fed 口径同 v4/v5/v6 或按清单等价记录）。

## 7. 校验门槛

1. 数据治理：v7 manifest PASS（6 个 10m 数据集 + 6 个 5m 源引用）；warmup 审计 426/426 PASS（min warmup >= 200，min slice > 0）；v7 okx/bybit 10m 与 v6 governed 10m 逐值一致。
2. 覆盖：每引擎 639 行（binance_um 501、okx 69、bybit 69）；missing/extra/dups/nulls = 0；每个 venue 的切片集合与 manifest 完全一致。
3. 双引擎逐键（exchange, slice, universe, min_score, timeframe, sl_variant, direction, entry_mode）一致性：639 对比 mismatch 0（容差 0.01 USDT；n_trades 精确相等）。
4. 并发持仓 <= max_positions；同一标的无重叠；exit_px == governed 10m bar 在 exit_ts 的 close；trades 与 summary 对账；provenance rows/sha256 匹配 manifest。
5. 账本专项：`net = gross - fees`；`fees = maker*qty*ct*entry_px + taker*qty*ct*exit_px`；m2 `entry_ts % 300000 == 0` 且对应 5m 子 bar 方向性触价（long low<=entry_px；short high>=entry_px）；入场价在 tick 网格上；`sl_dist`/`tp_dist` 由独立参考模拟器 `ref_sim_v7` 对早/中/晚切片（含 binance_um 2020/2023/2026、okx/bybit 2026、min_score 90/95/100）spot check 与两引擎逐项一致（signals/orders/trades/fees/final_equity）。
6. 归因与报告：按 venue、年份、自然月上下半月汇总净值/交易数/费用/单笔均值/正收益切片占比/回撤；对 v6 7 切片同配置结果对比；可选 rea-quant dissect 账本归因。
