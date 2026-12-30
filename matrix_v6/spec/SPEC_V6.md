# Matrix v6 冻结规格（SL 放宽 vs 更大时间周期 等价性比较 + rea-quant 归因）

本规格是 `../matrix_v5_20260915/SPEC_V5.md`（并沿用 v4/v3 SPEC 基线）的扩展，目标是拆开比较两条“让行情在更宽区间走”的路径：
- **Arm A（放宽 SL/TP，小周期）**：tf ∈ {1m,5m,10m,15m,20m,30m,45m,60m}，`sl_variant = sl250`（SL=2.5×ATR14，TP=2R=5.0×ATR14）。
- **Arm B（原 SL/TP，大周期）**：tf ∈ {45m,60m,2h,4h,1d}，`sl_variant = base`（SL=1.5×ATR14，TP=2R=3.0×ATR14）。

除本文件明确改动条款外，其余策略规则（打分、执行状态机、限制、成本、指标定义）全部沿用 v3/v4/v5 SPEC。两引擎各自独立实现，直接读取 governed parquet，不互读脚本或结果；交叉校验只在主验证阶段进行。

## 1. 数据源（W:/database governed lake）

根目录：`W:/database/03_governed_lake/v2_parquet_lake/crypto/smc_matrix_v6/{exchange}/{symbol}/{tf}/{symbol}_{tf}.parquet`

- `exchange`：`okx`（symbol 为 `BTC-USDT-SWAP` / `ETH-USDT-SWAP` / `BNB-USDT-SWAP`）或 `bybit`（`BTCUSDT` / `ETHUSDT` / `BNBUSDT`）。
- `tf` ∈ {1m, 5m, 10m, 15m, 20m, 30m, 45m, 60m, 2h, 4h, 1d}，共 11 个周期 × 3 标的 × 2 所 = 66 个策略数据集。
  - `5m` 及所有合成周期（10m,20m,30m,45m,60m,2h,4h,1d）：由 `smc_matrix_v5` 的 5m 基座（2026-01-01 00:00..2026-12-29 23:55 UTC，完整 104,544 根）按 **UTC epoch 对齐桶 + 全桶才输出** 合成：`bucket = floor(timestamp / tf_ms) * tf_ms`，桶内 5m bar 数须等于 `tf_ms/300000`（10m=2, 20m=4, 30m=6, 45m=9, 60m=12, 2h=24, 4h=48, 1d=288）。OHLCV：open=首根 open，high=max，low=min，close=末根 close，volume/quote_volume=Σ。
  - `1m`：直接采用 `smc_matrix_v3` 的 governed 1m（2026-09-01 00:00..2026-12-29 23:59 UTC；OKX 有 4 分钟缺口已在 v3 audit 记录，Bybit 完整 172,800 根）。
- 细粒度成交数据：`W:/database/03_governed_lake/v2_parquet_lake/crypto/smc_matrix_v3/{exchange}/{symbol}/10s/{symbol}_10s.parquet`（governed 10s OHLCV，左开时间戳，覆盖 2026-09-15..2026-12-29 23:59:50 UTC；缺口已在 v3 audit 记录）。
- 治理清单：`smc_matrix_v6/manifest.json`、`audit_report.json`、`warmup_audit.json`；`manifest.json.fine_ref_v3` 登记 6 个 10s 引用（path/rows/sha256）。manifest 中 66 个策略数据集须全部 `governance_status == PASS`；warmup_audit 中每个 (exchange,symbol,tf,slice) 的 `warmup_bars >= 200` 且 `slice_bars > 0`（全天流口径）。

## 2. 时间轴与预热（全天流，无 session 分层）

- 与 v3 相同：每个交易所分别对所选 universe 的全部 bar 建立 `close_dt` 并集时间轴；每个时刻按 BTC→ETH→BNB 顺序处理。
- 预热：对每个标的取该周期 `close_dt <= slice_start` 的最近 200 根 bar 喂给特征状态（1m 数据从 2026-09-01 开始，足够 200 根；1d 数据从 2026-01-01 开始，切片 1 前有 257 根预热）。不区分美股时段（v6 不使用 session 过滤；1d bar 左开 00:00 UTC 在南半球/美东均属休市，session 分层对 1d 无意义）。
- 切片：沿用 v3/v4/v5 的 7 个切片。每切片区间为 `(slice_start, slice_end]`（UTC，end 不含），前六个结束于命名结束日的次日 00:00，最后一个结束于 2026-12-30 00:00：
  `2026-09-15_2026-09-30` = (9/15 00:00, 10/1 00:00]、`2026-10-01_2026-10-15` = (10/1 00:00, 10/16 00:00]、`2026-10-16_2026-10-31` = (10/16 00:00, 11/1 00:00]、`2026-11-01_2026-11-15` = (11/1 00:00, 11/16 00:00]、`2026-11-16_2026-11-30` = (11/16 00:00, 12/1 00:00]、`2026-12-01_2026-12-15` = (12/1 00:00, 12/16 00:00]、`2026-12-16_2026-12-30` = (12/16 00:00, 12/30 00:00]。每切片初始 5000 USDT、空仓、独立状态；处理 `slice_start < close_dt <= slice_end` 的 bar。

## 3. 冻结策略规则（与 v3/v4/v5 相同部分 + v6 SL/TP 变体）

- 预热 200 根、切片初始权益 5000 USDT、1% 风险、3x 保证金、90% 池、3 连亏冷却 48 bar、maker 2bps/taker 5bps、最大持仓 1/1/2/2、OKX 500 张上限：与 v3 完全一致。
- 打分规则、方向判定、入场模式（m1_existing 0.2ATR / TTL3 bar 级撮合；m2_limit_close ±tick / TTL1；m3_limit_0.1atr 0.1ATR / TTL1；m2/m3 对所有周期均用 10s fine bar 在下一根被处理策略 bar 区间 `[bar.timestamp, bar.timestamp+tf_ms)` 内撮合）、出场检查（从成交后的下一根策略 bar 开始，bar high/low 触 SL/TP 后按该 bar 收盘价 c 出场，taker 5bps）、费用公式 `entry_fee = maker * qty * ct * entry_px`、`exit_fee = taker * qty * ct * exit_px`、`gross = (exit_px-entry_px)*qty*ct*side`、`net = gross - fees`：全部与 v3/v4/v5 一致。
- **唯一改动：SL/TP 变体 `sl_variant`**：
  - `base`：`sl_dist = max(1.5 * ATR14, 0.005 * c)`，`tp_dist = 2.0 * sl_dist`（= 3.0 ATR14 当 1.5×ATR 分支生效）。
  - `sl250`：`sl_dist = max(2.5 * ATR14, 0.005 * c)`，`tp_dist = 2.0 * sl_dist`（= 5.0 ATR14 当 2.5×ATR 分支生效）。
  - SL/TP 价格：long `sl = entry_px - sl_dist`，`tp = entry_px + tp_dist`；short `sl = entry_px + sl_dist`，`tp = entry_px - tp_dist`。
  - 仓位：`sl_dist` 同时用于风险预算仓位 `target = floor_step(risk_budget / (sl_dist * ct), step)`；其余数量/保证金/持仓上限逻辑不变。因此 `sl250` 在同样 1% 风险预算下持仓更小、单笔手续费更低。
  - 两个变体的差异只来自 `sl_dist`（进而影响仓位、SL/TP 价、出场触发、交易数与费用），不影响信号、入场价、TTL、冷却或保证金上限。
  - 注意 `sl250` 的 TP 严格为 2R = 2×sl_dist（≈5 ATR14），不是固定 5 ATR 独立于 sl_dist。

## 4. 矩阵维度（13 个 (timeframe, sl_variant) 单元）

| 维度 | 取值 |
|---|---|
| exchange (2) | `okx`, `bybit` |
| slice (7) | 上列 7 个切片 |
| timeframe (10) | `1m`, `5m`, `10m`, `20m`, `30m`, `45m`, `60m`, `2h`, `4h`, `1d` |
| sl_variant (2) | `base`（SL1.5ATR/TP2R）, `sl250`（SL2.5ATR/TP2R） |
| universe (4) | `BTC`, `ETH`, `BTC+ETH`, `BTC+ETH+BNB`（max_positions 1/1/2/2） |
| min_score (8) | 60, 70, 75, 80, 85, 90, 95, 100 |
| direction (2) | `short_only`, `long_short` |
| entry_mode (3) | `m1_existing`, `m2_limit_close`, `m3_limit_0.1atr` |

**只运行以下 13 个 (timeframe, sl_variant) 单元（Arm A + Arm B，45m/60m 因两组重叠各有两种变体）**：
- Arm A（放宽 SL/TP）：`(1m,sl250) (5m,sl250) (10m,sl250) (15m,sl250) (20m,sl250) (30m,sl250) (45m,sl250) (60m,sl250)`
- Arm B（原 SL/TP）：`(45m,base) (60m,base) (2h,base) (4h,base) (1d,base)`

每个交易所每切片配置数 = 13 × 4 × 8 × 2 × 3 = **2,496**。
每个引擎总行数 = 2 交易所 × 7 切片 × 2,496 = **34,944**（每交易所 17,472；两引擎合计 69,888 行）。
输出摘要中 `sl_variant` 为显式列；`trades` 中同样带 `sl_variant`。

## 5. 输出契约

每个引擎写 `matrix_v6_20260915/results/{engine}/{exchange}/`：
- `summary_{exchange}.parquet`：每交易所 17,472 行（7 切片 × 2,496 配置），列为 v3 列 + `sl_variant`（置于 `timeframe` 之后）：
  `exchange, engine, slice, universe, min_score, timeframe, sl_variant, direction, entry_mode, n_bars, n_signals, n_orders, n_fills, n_trades_closed, n_open_positions, gross_pnl, fees, net_pnl_realized, final_equity, total_net_pnl, return_pct, max_drawdown_pct, win_rate, profit_factor, sharpe_annualized, data_start_utc, data_end_utc, rows_consumed_strategy, rows_consumed_fine`。
  指标定义同 v3：`n_bars`=时间轴点数；`fees`=切片内全部成交手续费（含未平仓入场）；`final_equity=cash+浮动`；`total_net_pnl=final_equity-5000`；`return_pct=total_net_pnl/50`；`sharpe_annualized` 用 `sqrt(365*86400000/tf_ms)` 年化（1d: tf_ms=86,400,000）。
- `trades/{slice}.parquet`：全部已平仓交易，列：`slice, universe, min_score, timeframe, sl_variant, direction, entry_mode, symbol, side, qty, entry_ts, exit_ts, entry_px, exit_px, gross_pnl, fees, net_pnl, reason`；`side` ∈ {`LONG`,`SHORT`}，`symbol` ∈ {`BTC`,`ETH`,`BNB`}，时间戳 UTC ms 整数（m1 为策略 bar 左开；m2/m3 为 10s bar 左开；出场为策略 bar 左开）。
- `provenance_{exchange}.json`：列出本交易所在 v6 读取的 30 个策略数据集（3 标的 × 10 周期）与 3 个 10s 细粒度引用数据集，共 33 条；每条含 path、rows、sha256、governance_status 与每切片消费/喂入行数（rows_consumed/rows_fed 口径同 v4/v5）。

## 6. 校验门槛

1. 数据治理：v6 manifest 66 个策略数据集 PASS；10s 引用 6 个 PASS；warmup_audit 每个 (exchange,symbol,tf,slice) `warmup_bars >= 200` 且 `slice_bars > 0`。
2. 覆盖：每引擎 34,944 行（每交易所 17,472），missing/extra/dups/nulls = 0；13 个 (tf,sl_variant) 单元齐全。
3. 双引擎逐键（含 timeframe 与 sl_variant）一致性：mismatch 0（容差 0.01 USDT / 交易数精确相等）。
4. 并发持仓 ≤ max_positions；同一标的无重叠持仓；exit_px 等于 v6 governed 策略周期 bar 在 exit_ts 的收盘价；trades 与 summary 对账一致；provenance rows/sha256 匹配 manifest。
5. 变体专项独立审计：`net = gross - fees`；`fees = maker*qty*ct*entry_px + taker*qty*ct*exit_px`（±1e-6）；m1 入场价等于 bar 级限价触价（low<=limit / high>=limit）且 `entry_px == limit` 四舍五入到 prec；m2/m3 入场价等于 limit 且 10s 细粒度区间内存在触价 bar、无 partial fill；`sl_dist` 可由参考模拟器重建（base: max(1.5ATR,0.5%c)；sl250: max(2.5ATR,0.5%c)）且 trades 中每笔的 SL/TP 触发方向与 bar high/low 一致（用参考模拟器独立 spot check 覆盖 13 单元中的多个单元与 1d/1m/5m/45m/60m）。
6. rea-quant 归因：对两臂合并的已平仓交易账本（按 exchange × arm 分组，以及按 sl_variant × tf 关键单元分组）运行 `rea-quant dissect`，输出报告并汇总关键归因（方向贡献、top/bottom 交易与集中度、入场/出场/趋势/波动/时段/回撤等 rea-quant 指标），保存到 `matrix_v6_20260915/attribution/`。

## 7. 运行与产物目录

- 数据治理：`matrix_v6_20260915/lake/build_v6_governed.py` → `W:/database/.../smc_matrix_v6/`。
- 引擎：`matrix_v6_20260915/nautilus_engine/` 与 `matrix_v6_20260915/vectorbt_engine/`，各写 `matrix_v6_20260915/results/{engine}/{exchange}/`。
- 独立验证：`matrix_v6_20260915/verify/full_audit.py`、`ref_sim_v6.py`、`ref_spot_checks_v6.py`、`make_final_verification_v6.py`。
- rea-quant 归因：`matrix_v6_20260915/attribution/`。
