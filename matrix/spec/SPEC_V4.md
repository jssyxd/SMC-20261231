# Matrix v4 冻结规格（分钟合成周期 + 美股时段分层）

本规格是 `../matrix_v3_20260915/SPEC.md` 的扩展。除本文件明确改动的条款外，其余策略规则、打分、执行状态机、数量/保证金/冷却/费用与指标定义全部沿用 v3 SPEC（v3 SPEC 为基线契约）。两引擎各自独立实现，直接读取 governed parquet，不互读脚本或结果；交叉校验只在主验证阶段进行。

## 1. 数据源（W:/database governed lake）

根目录：`W:/database/03_governed_lake/v2_parquet_lake/crypto/smc_matrix_v4/{exchange}/{symbol}/{tf}/{symbol}_{tf}.parquet`

- `exchange`：`okx`（symbol 为 `BTC-USDT-SWAP` / `ETH-USDT-SWAP` / `BNB-USDT-SWAP`）或 `bybit`（`BTCUSDT` / `ETHUSDT` / `BNBUSDT`）。
- 策略周期 `tf` ∈ {`10m`, `20m`, `25m`, `40m`, `45m`}，由扩展 5m OHLCV 以 **UTC epoch 对齐桶** 合成：
  - `bucket = floor(timestamp / tf_ms) * tf_ms`（tf_ms: 10m=600000, 20m=1200000, 25m=1500000, 40m=2400000, 45m=2700000）。
  - 仅当桶内 5m bar 数量等于 `tf_ms / 300000` 时输出一根 bar（无前向填充）。
  - OHLCV：open=桶内第一根 5m open；high=max；low=min；close=最后一根 5m close；volume=Σ；quote_volume=Σ。
  - 时间覆盖：2026-07-01 00:00 UTC 至 2026-12-30 00:00 UTC（close_dt 截止）。
- 细粒度成交数据：`W:/database/03_governed_lake/v2_parquet_lake/crypto/smc_matrix_v3/{exchange}/{symbol}/10s/{symbol}_10s.parquet`（governed 10s OHLCV，左开时间戳，覆盖 2026-09-15..2026-12-29 23:59:50 UTC，缺口已在 v3 audit_report.json 记录）。
- 治理清单：`smc_matrix_v4/manifest.json` 与 `audit_report.json`；10s 引用登记在 `manifest.json.fine_ref_v3`（path/rows/sha256）。所有 30 个策略数据集须 `governance_status == PASS`。

## 2. 美股交易时段分类（分类乙）

标的 bar 的归属由该 bar 的 **左开时间戳 timestamp** 转换到 `America/New_York`（自动处理 DST：2026-11-01 由 EDT 切 EST）后判定：

- `us_open`：本地日期为周一至周五、不是 2026 年 NYSE 假日、且本地时间落在 `[09:30, 收盘)`；收盘默认 16:00，提前收盘日 2026-11-27 与 2026-12-24 为 13:00。
- `us_closed`：其余所有时间（含周末、假日、盘前、盘后、以及提前收盘日 13:00 之后）。
- 2026 年 NYSE 假日（本数据窗口相关）：`2026-07-03`、`2026-09-07`、`2026-11-26`、`2026-12-25`。
- 每次回测只处理属于所选 `session` 的 bar（**session 过滤后的 bar 流**独立运行）：
  - 预热：取过滤后流中 `close_dt <= slice_start` 的最近 200 根同 session bar 喂给特征状态（两种 session 各有独立特征状态与预热，不混用全天 bar）。
  - 时间轴：所选 universe 内各标的过滤后 bar 的 `close_dt` 并集；每个时刻按 BTC→ETH→BNB 顺序处理。
  - pending TTL/冷却计数以过滤后流中该标的的 bar 数为单位。
  - 出场检查只在过滤后流的 bar 上执行（用该 bar 真实 high/low，收盘价 c 出场）。

## 3. 与 v3 的差异与冻结规则

- 周期：{10m, 20m, 25m, 40m, 45m}。
- 预热 200 根、切片初始权益 5000 USDT、u/C 门控删除、TP2=2R、SL=1.5ATR 且 0.5% 兜底、1% 风险、3x 保证金、90% 池、3 连亏冷却 48 bar、maker 2bps/taker 5bps、最大持仓 1/1/2/2、500 张上限（OKX）等与 v3 完全一致。
- 打分规则与 v3 一致，包括：`is_bull = c > o`；EMA 回踩项 `if is_bull and |l-EMA20|/ATR14 < 0.5: long += 15; elif (not is_bull) and |h-EMA20|/ATR14 < 0.5: short += 15`（doji c==o 视为非阳线，给 short 项）；ATR 首根预热 bar 无前收盘，TR=h-l，并以此初始化 ATR14/ATR50。
- 入场模式（与 v3 相同的限价价格公式）：
  - `m1_existing`：long `round(c - 0.2*ATR14, prec)`，short `round(c + 0.2*ATR14, prec)`；TTL=3 bar；bar 级撮合（long low<=limit / short high>=limit），成交价=limit。
  - `m2_limit_close`：long `round(c, prec) - tick`，short `round(c, prec) + tick`；TTL=1 bar。
  - `m3_limit_0.1atr`：long `round(c - 0.1*ATR14, prec)`，short `round(c + 0.1*ATR14, prec)`；TTL=1 bar。
- **细粒度成交（v4 改动）**：`m2_limit_close` 与 `m3_limit_0.1atr` 对所有周期均使用 governed **10s** bar 模拟成交（v3 中 5/15/30m 用 1m；v4 全部用 10s）。成交窗口为该 pending 所等待的 **下一根被处理的策略 bar 自身区间** `[w0, w1)`，`w0 = bar.timestamp`，`w1 = w0 + tf_ms`（连续数据时等价于 `[signal_close_dt, signal_close_dt+tf_ms)`；session 过滤导致相邻 bar 跨时段时使用实际下一根 bar 的区间）：
  - 付费方（long: low<=limit；short: high>=limit）按时间序遍历 `[w0, w1)` 内 10s bar，第一根触及的 10s bar 的 `timestamp` 记为 `entry_ts`，成交价固定 `limit`。
  - 若区间内无 10s bar 或所有 10s bar 均未触价 → 不成交；TTL=1 根策略 bar 后撤单。
  - 出场从成交后的下一根策略 bar 开始检查（成交所在策略 bar 不检查出场）；出场价=该策略 bar 收盘价 c，taker 5bps。
- 切片：沿用 v3 的 7 个切片：
  `2026-09-15_2026-09-30`、`2026-10-01_2026-10-15`、`2026-10-16_2026-10-31`、`2026-11-01_2026-11-15`、`2026-11-16_2026-11-30`、`2026-12-01_2026-12-15`、`2026-12-16_2026-12-30`。每切片初始 5000 USDT、空仓、独立状态；处理 `slice_start < close_dt <= slice_end` 且属于所选 session 的 bar。
- 成本/费用/资金费率：与 v3 一致（maker 0.0002、taker 0.0005，不计资金费率、无滑点、无部分成交）。

## 4. 矩阵维度

| 维度 | 取值 |
|---|---|
| exchange (2) | `okx`, `bybit` |
| slice (7) | 上列 7 个切片 |
| session (2) | `us_open`, `us_closed` |
| universe (4) | `BTC`, `ETH`, `BTC+ETH`, `BTC+ETH+BNB`（max_positions 1/1/2/2） |
| min_score (8) | 60, 70, 75, 80, 85, 90, 95, 100 |
| timeframe (5) | `10m`, `20m`, `25m`, `40m`, `45m` |
| direction (2) | `short_only`, `long_short` |
| entry_mode (3) | `m1_existing`, `m2_limit_close`, `m3_limit_0.1atr` |

每个交易所每切片配置数 = 2×4×8×5×2×3 = **1,920**。
每个引擎总行数 = 2 交易所 × 7 切片 × 1,920 = **26,880**（两引擎合计 53,760 行，53,760 次切片-配置回测）。

## 5. 输出契约（v4 路径）

每个引擎写 `matrix_v4_20260915/results/{engine}/{exchange}/`：
- `summary_{exchange}.parquet`：13,440 行（7 切片 × 1,920 配置），列与 v3 相同但新增 `session` 列：
  `exchange, engine, slice, session, universe, min_score, timeframe, direction, entry_mode, n_bars, n_signals, n_orders, n_fills, n_trades_closed, n_open_positions, gross_pnl, fees, net_pnl_realized, final_equity, total_net_pnl, return_pct, max_drawdown_pct, win_rate, profit_factor, sharpe_annualized, data_start_utc, data_end_utc, rows_consumed_strategy, rows_consumed_fine`。
  指标定义同 v3 SPEC：`n_bars`=所选 session 过滤后时间轴点数；`fees`=切片内全部成交手续费（含未平仓入场）；`final_equity=cash+浮动`；`total_net_pnl=final_equity-5000`；`return_pct=total_net_pnl/50`；`sharpe_annualized` 用 `sqrt(365*86400000/tf_ms)` 年化；其余同 v3。
- `trades/{slice}.parquet`：全部已平仓交易，列：`slice, session, universe, min_score, timeframe, direction, entry_mode, symbol, side, qty, entry_ts, exit_ts, entry_px, exit_px, gross_pnl, fees, net_pnl, reason`；`side` ∈ {`LONG`,`SHORT`}，`symbol` ∈ {`BTC`,`ETH`,`BNB`}，时间戳为 UTC ms 整数（m1 为策略 bar 左开；m2/m3 为 10s bar 左开）。
- `provenance_{exchange}.json`：列出 5 个策略周期数据集（smc_matrix_v4）与 10s 细粒度引用（smc_matrix_v3）的 path、rows、sha256、governance_status、以及每数据集在各切片的消费行数与喂入行数。

## 6. 校验门槛

1. 数据治理：v4 manifest 30 个策略数据集 PASS；10s 引用 6 个 PASS；session_warmup_audit 中每个 (exchange,symbol,tf,session,slice) 的 warmup_bars >= 200 且 slice_bars > 0。
2. 覆盖：每引擎 26,880 行，missing/extra/dups/nulls = 0。
3. 双引擎逐键（含 session）一致性：预期 0 或仅解释清楚的浮点尾差（容差 0.01 USDT / 交易数精确相等）。
4. 并发持仓 ≤ max_positions；同一标的无重叠持仓；exit_px 等于 governed 策略周期 bar 在 exit_ts 的收盘价；trades 与 summary 对账一致；provenance rows/sha256 匹配 manifest。
