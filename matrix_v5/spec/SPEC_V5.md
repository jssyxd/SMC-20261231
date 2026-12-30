# Matrix v5 冻结规格（60m/2h/4h 合成周期 + 美股时段分层）

本规格是 `../matrix_v4_20260915/SPEC_V4.md` 的扩展（并沿用 `../matrix_v3_20260915/SPEC.md` 的策略基线）。除本文件明确改动的条款外，其余策略规则、打分、执行状态机、数量/保证金/冷却/费用与指标定义全部沿用 v4/v3 SPEC。两引擎各自独立实现，直接读取 governed parquet，不互读脚本或结果；交叉校验只在主验证阶段进行。

## 1. 数据源（W:/database governed lake）

根目录：`W:/database/03_governed_lake/v2_parquet_lake/crypto/smc_matrix_v5/{exchange}/{symbol}/{tf}/{symbol}_{tf}.parquet`

- `exchange`：`okx`（symbol 为 `BTC-USDT-SWAP` / `ETH-USDT-SWAP` / `BNB-USDT-SWAP`）或 `bybit`（`BTCUSDT` / `ETHUSDT` / `BNBUSDT`）。
- 策略周期 `tf` ∈ {`60m`, `2h`, `4h`}，由扩展 5m OHLCV 以 **UTC epoch 对齐桶** 合成：
  - `bucket = floor(timestamp / tf_ms) * tf_ms`（tf_ms: 60m=3600000, 2h=7200000, 4h=14400000）。
  - 仅当桶内 5m bar 数量等于 `tf_ms / 300000`（12 / 24 / 48）时输出一根 bar（无前向填充）。
  - OHLCV：open=桶内第一根 5m open；high=max；low=min；close=最后一根 5m close；volume=Σ；quote_volume=Σ。
  - 时间覆盖：2026-01-01 00:00 UTC 至 2026-12-30 00:00 UTC（close_dt 截止）。5m 基座为 2026-01-01..2026-12-30（其中 2026-01-01..2026-06-30 用于满足 4h us_open 的 200 根预热）。
- 细粒度成交数据：`W:/database/03_governed_lake/v2_parquet_lake/crypto/smc_matrix_v3/{exchange}/{symbol}/10s/{symbol}_10s.parquet`（governed 10s OHLCV，左开时间戳，覆盖 2026-09-15..2026-12-29 23:59:50 UTC，缺口已在 v3 audit_report.json 记录）。
- 治理清单：`smc_matrix_v5/manifest.json` 与 `audit_report.json`；10s 引用登记在 `manifest.json.fine_ref_v3`（path/rows/sha256）。manifest 中 24 个 v5 策略数据集（2 ex × 3 sym × {5m,60m,2h,4h}）须全部 `governance_status == PASS`。

## 2. 美股交易时段分类

标的 bar 的归属由该 bar 的 **左开时间戳 timestamp** 转换到 `America/New_York`（自动处理 DST）后判定：

- `us_open`：本地日期为周一至周五、不是 2026 年 NYSE 假日、且本地时间落在 `[09:30, 收盘)`；收盘默认 16:00，提前收盘日 2026-11-27 与 2026-12-24 为 13:00。
- `us_closed`：其余所有时间。
- 2026 年 NYSE 假日：`2026-01-01`、`2026-01-19`、`2026-02-16`、`2026-04-03`、`2026-05-25`、`2026-06-19`、`2026-07-03`、`2026-09-07`、`2026-11-26`、`2026-12-25`。
- 每次回测只处理属于所选 `session` 的 bar（session 过滤后的 bar 流独立运行）：
  - 预热：取过滤后流中 `close_dt <= slice_start` 的最近 200 根同 session bar 喂给特征状态（两种 session 各有独立特征状态与预热，不混用全天 bar）。
  - 时间轴：所选 universe 内各标的过滤后 bar 的 `close_dt` 并集；每个时刻按 BTC→ETH→BNB 顺序处理。
  - pending TTL/冷却计数以过滤后流中该标的的 bar 数为单位。
  - 出场检查只在过滤后流的 bar 上执行（用该 bar 真实 high/low，收盘价 c 出场）。

## 3. 冻结策略规则（与 v4/v3 相同）

- 预热 200 根、切片初始权益 5000 USDT、u/C 门控删除、TP2=2R、SL=1.5ATR 且 0.5% 兜底、1% 风险、3x 保证金、90% 池、3 连亏冷却 48 bar、maker 2bps/taker 5bps、最大持仓 1/1/2/2、500 张上限（OKX）。
- 打分规则：`is_bull = c > o`；EMA 回踩项 `if is_bull and |l-EMA20|/ATR14 < 0.5: long += 15; elif (not is_bull) and |h-EMA20|/ATR14 < 0.5: short += 15`（doji 视为非阳线）；ATR 首根预热 bar 无前收盘，TR=h-l，并以此初始化 ATR14/ATR50。
- 入场模式：
  - `m1_existing`：long `round(c - 0.2*ATR14, prec)`，short `round(c + 0.2*ATR14, prec)`；TTL=3 bar；bar 级撮合（long low<=limit / short high>=limit），成交价=limit。
  - `m2_limit_close`：long `round(c, prec) - tick`，short `round(c, prec) + tick`；TTL=1 bar。
  - `m3_limit_0.1atr`：long `round(c - 0.1*ATR14, prec)`，short `round(c + 0.1*ATR14, prec)`；TTL=1 bar。
- 细粒度成交：`m2_limit_close` 与 `m3_limit_0.1atr` 对所有周期均使用 governed **10s** bar 模拟成交。成交窗口为该 pending 所等待的 **下一根被处理的策略 bar 自身区间** `[w0, w1)`，`w0 = bar.timestamp`，`w1 = w0 + tf_ms`：
  - 付费方（long: low<=limit；short: high>=limit）按时间序遍历 `[w0, w1)` 内 10s bar，第一根触及的 10s bar 的 `timestamp` 记为 `entry_ts`，成交价固定 `limit`。
  - 若区间内无 10s bar 或所有 10s bar 均未触价 → 不成交；TTL=1 根策略 bar 后撤单。
  - 出场从成交后的下一根策略 bar 开始检查（成交所在策略 bar 不检查出场）；出场价=该策略 bar 收盘价 c，taker 5bps。
- 切片：沿用 v3/v4 的 7 个切片：
  `2026-09-15_2026-09-30`、`2026-10-01_2026-10-15`、`2026-10-16_2026-10-31`、`2026-11-01_2026-11-15`、`2026-11-16_2026-11-30`、`2026-12-01_2026-12-15`、`2026-12-16_2026-12-30`。每切片初始 5000 USDT、空仓、独立状态；处理 `slice_start < close_dt <= slice_end` 且属于所选 session 的 bar。
- 成本/费用/资金费率：与 v3/v4 一致（maker 0.0002、taker 0.0005，不计资金费率、无滑点、无部分成交）。

## 4. 矩阵维度

| 维度 | 取值 |
|---|---|
| exchange (2) | `okx`, `bybit` |
| slice (7) | 上列 7 个切片 |
| session (2) | `us_open`, `us_closed` |
| universe (4) | `BTC`, `ETH`, `BTC+ETH`, `BTC+ETH+BNB`（max_positions 1/1/2/2） |
| min_score (8) | 60, 70, 75, 80, 85, 90, 95, 100 |
| timeframe (3) | `60m`, `2h`, `4h` |
| direction (2) | `short_only`, `long_short` |
| entry_mode (3) | `m1_existing`, `m2_limit_close`, `m3_limit_0.1atr` |

每个交易所每切片配置数 = 2×4×8×3×2×3 = **1,152**。
每个引擎总行数 = 2 交易所 × 7 切片 × 1,152 = **16,128**（每交易所 8,064；两引擎合计 32,256 行）。

## 5. 输出契约

每个引擎写 `matrix_v5_20260915/results/{engine}/{exchange}/`：
- `summary_{exchange}.parquet`：每交易所 8,064 行（7 切片 × 1,152 配置），列与 v4 相同（含 `session`）：
  `exchange, engine, slice, session, universe, min_score, timeframe, direction, entry_mode, n_bars, n_signals, n_orders, n_fills, n_trades_closed, n_open_positions, gross_pnl, fees, net_pnl_realized, final_equity, total_net_pnl, return_pct, max_drawdown_pct, win_rate, profit_factor, sharpe_annualized, data_start_utc, data_end_utc, rows_consumed_strategy, rows_consumed_fine`。
  指标定义同 v3/v4 SPEC（`sharpe_annualized` 用 `sqrt(365*86400000/tf_ms)`，tf_ms 取对应周期毫秒）。
- `trades/{slice}.parquet`：全部已平仓交易，列：`slice, session, universe, min_score, timeframe, direction, entry_mode, symbol, side, qty, entry_ts, exit_ts, entry_px, exit_px, gross_pnl, fees, net_pnl, reason`；`side` ∈ {`LONG`,`SHORT`}，`symbol` ∈ {`BTC`,`ETH`,`BNB`}，时间戳 UTC ms 整数。
- `provenance_{exchange}.json`：列出引擎在本交易所读取的 9 个 v5 策略数据集（3 个周期 60m/2h/4h × 3 个标的）与 3 个 10s 细粒度引用数据集（smc_matrix_v3），共 12 条；每条含 path、rows、sha256、governance_status 与每切片消费/喂入行数。v5 manifest 另含 5m 基座数据集（每交易所 12 个策略数据集，共 24 个；5m 基座仅用于合成，引擎不直接消费）。

## 6. 校验门槛

1. 数据治理：v5 manifest 全部数据集 PASS（2 ex × 3 sym × {5m,60m,2h,4h} = 24 个）；10s 引用 6 个 PASS；session_warmup_audit 中每个 (exchange,symbol,tf,session,slice) 的 warmup_bars >= 200 且 slice_bars > 0。
2. 覆盖：每引擎 16,128 行，missing/extra/dups/nulls = 0。
3. 双引擎逐键（含 session）一致性：mismatch 0（容差 0.01 USDT / 交易数精确相等）。
4. 并发持仓 ≤ max_positions；同一标的无重叠持仓；exit_px 等于 governed 策略周期 bar 在 exit_ts 的收盘价；trades 与 summary 对账一致；provenance rows/sha256 匹配 manifest。
