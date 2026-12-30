# 最佳配置策略说明（v4 best configs）

本文件说明如何把 1,920 组合回测矩阵的最佳配置改写为可执行策略，以及
`strategy/smc_v4_best_strategy.py` 与冻结规格 `SPEC_V4.md` 的逐项对应关系。

## 1. 两套最佳配置

由 v4 矩阵 7 个切片聚合结果选出（按 `total_net_pnl` 排序）：

| 配置 | exchange | session | 45m | universe | min_score | direction | entry_mode | 7 切片合计 | 正收益切片 | 交易数 |
|---|---|---|---|---|---:|---|---|---:|---:|---:|
| `OKX_BEST_CONFIG` | okx | us_closed | 45m | BTC+ETH+BNB | 60 | short_only | m3_limit_0.1atr | +2,024.45 | 5/7 | 225 |
| `BYBIT_BEST_CONFIG` | bybit | us_closed | 45m | BTC+ETH+BNB | 70 | short_only | m3_limit_0.1atr | +3,748.85 | 5/7 | 210 |

`OVERALL_BEST_CONFIG = BYBIT_BEST_CONFIG`（全矩阵第一）。

两套配置共享全部执行规则，只有交易所合约规格与 `min_score` 不同：

- OKX 合约规格：BTC `ct_val=0.01, prec=1, tick=0.1, qty_step=1, max_qty=500`；
  ETH `ct_val=0.1, prec=2, tick=0.01, qty_step=1, max_qty=500`；
  BNB `ct_val=0.01, prec=2, tick=0.01, qty_step=1, max_qty=500`。
- Bybit 合约规格：BTC `ct_val=1, prec=1, tick=0.1, qty_step=0.001`；
  ETH/BNB `ct_val=1, prec=2, tick=0.01, qty_step=0.01`；无 500 张上限。

## 2. 与旧生产策略（15m SMC V2 live trader）的差异

旧实现 `smc_live_trader.py` 是 15m、4 标的（含 SOL）、带 Dirichlet u/C 门控、
0.1% 风险、3.2R 止盈的旧版本。v4 最佳配置按冻结矩阵契约重写：

| 项目 | 旧生产 15m | v4 最佳配置 |
|---|---|---|
| 周期 | 15m | **45m（由 5m 合成）** |
| 标的池 | BTC/ETH/SOL/BNB | **BTC/ETH/BNB** |
| 时段 | 全时段 | **仅 `us_closed`**（NYSE 休市时段） |
| 方向 | 多空 | **只做空 `short_only`** |
| 评分门槛 | 70 | OKX 60 / Bybit 70 |
| u/C 狄利克雷门控 | 有 | **删除（v3/v4 契约固定删除）** |
| 风险预算 | 0.1% | **1%**（`RISK_FRAC=0.01`，按权重 batch 分配） |
| 入场限价 | `close ± 0.2884*ATR` | **`m3: close ± 0.1*ATR14`** |
| 挂单 TTL | 3 根 15m | **1 根 45m**（m3） |
| 细粒度成交 | 无/近似 | **10s governed OHLCV 触及限价成交** |
| 止盈 | 3.2R | **2R**（`TP = 2.0 * SL_dist`） |
| 冷却 | 3 连亏 48 根 15m | **3 连亏 48 根过滤后 45m bar** |
| 最大并发持仓 | 4 | **2**（`BTC+ETH+BNB` 的 max_positions=2） |
| 费用 | 旧配置 | **maker 2 bps / taker 5 bps** |

## 3. 策略状态机（与 v4 规格一致）

`SMCV4Strategy.process_bars()` 按时间戳分组，在每个时间戳按 **BTC → ETH → BNB**
顺序处理：

1. **特征更新**：`FeatureState.update(o,h,l,c,v)` 更新 EMA20/50/96、
   Wilder ATR14/50、最近 20 根均量；首根 bar 种子 `EMA=c`、`ATR=h-l`。
2. **在途挂单**：
   - `m1_existing`：在策略 bar 上用 low/high 判定，TTL=3，成交价=limit，
     `entry_ts`=策略 bar 左开时间戳。
   - `m2/m3`（本策略）：在当前处理 bar 的自身窗口 `[cur_ts, cur_ts+tf_ms)` 中
     逐根扫描 10s fine bar；空单第一根 `high >= limit` 即成交，成交价固定
     `limit`，`entry_ts`=该 10s bar 的 `timestamp`；没有 10s bar 或未触及则不成交。
     TTL=1：下一根处理 bar 未成交即撤单，撤单同 bar 可继续评估新信号。
3. **持仓退出**：对 bar 开始时已有持仓（且本 bar 不是刚成交）：
   空单 `high >= SL` → `STOP_LOSS`，否则 `low <= TP` → `TAKE_PROFIT`；
   多单对称。触发时以本 bar 收盘价 `c` 市价平仓，taker 5 bps；
   `exit_ts`=该策略 bar 左开时间戳。
4. **冷却与信号**：空仓、无 pending、且本 bar 未出场时：
   - 连续亏损 `>=3`：`breaker_bars += 1`；`<48` 时跳过信号；`>=48` 时清零恢复。
   - 评分：`score_short >= min_score and score_short > score_long` 才产生空单候选
     （`short_only` 丢弃多头候选）；`score_long/short` 由
     趋势+30 / 放量+25 / CLV+15 / 波动带+15 / EMA回踩+15 组成，满分 100。
5. **批处理资金分配**（同一时间戳所有候选）：
   - `locked = Σ open qty*ct_val*last_px/3 + Σ pending qty*ct_val*limit/3`
   - `free = cash - locked`，`pool = max(0, free) * 0.90`
   - `w_i = score_i / Σscore`，`alloc_i = pool * w_i`
   - `risk_budget_i = max(0, free) * 0.01 * (w_i * n_candidates)`
   - `SL_dist = max(1.5*ATR14, 0.005*close)`，`TP_dist = 2*SL_dist`
   - `target_qty = floor_step(risk_budget/(SL_dist*ct_val), qty_step)`
   - `margin_qty = floor_step(alloc_i*3/(close*ct_val), qty_step)`
   - `qty = min(target_qty, margin_qty, max_qty)`；`qty < min_qty` 跳过；
     OKX 上限 500 张。
   - 当前已持仓数 + pending 数 + 本批已接受数 `>= max_positions` 时跳过。
6. **入场限价**：
   - m1：`round(close ± 0.2*ATR14, prec)`
   - m2：`round(round(close, prec) ± tick, prec)`
   - **m3（本策略）**：`round(close ± 0.1*ATR14, prec)`，空单取 `+`，多单取 `-`。
7. **权益**：`equity = cash + Σ open (last_px - entry_px)*qty*ct_val*side`；
   最终 `total_net_pnl = final_equity - 5000`。

所有公式在 `strategy/smc_v4_best_strategy.py` 中与
`matrix/engines/vectorbt_engine/engine.py` / `matrix/engines/nautilus_engine/engine_core.py`
逐项一致；`run_best_backtest.py --verify-matrix` 已验证 14/14 个切片行完全一致。

## 4. 时段与 45m 合成

### 4.1 US session 分类

按策略 bar 的**左开时间戳** `timestamp` 转换到 `America/New_York`（`zoneinfo`）：

- NYSE 假日（2026）：`2026-07-03`、`2026-09-07`、`2026-11-26`、`2026-12-25`
- 常规收盘 16:00；提前收盘 13:00：`2026-11-27`、`2026-12-24`
- 周一至周五、非假日、`[09:30, close)` → `us_open`；其余所有时间 → `us_closed`
- `2026-11-01` 自动切换 EDT→EST（`zoneinfo` 处理，无硬编码偏移）

`us_closed` 包含：周末、假日、盘前、盘后、提前收盘日 13:00 之后。
每个 session 是独立的 bar 流，使用各自的 200 根同 session 暖机（`close_dt <= slice_start`
的最近 200 根过滤后 bar）；本策略只跑 `us_closed`。

### 4.2 45m 合成

```python
bucket = (timestamp // 2_700_000) * 2_700_000   # UTC epoch 对齐
```

仅当桶内 5m bar 数恰好等于 `2_700_000 / 300_000 = 9` 时输出一根 45m bar；
`open=首根 open, high=max, low=min, close=末根 close, volume=sum`；缺 bar 的桶丢弃，
不前向填充。`compose_bars(..., "45m")` 提供该函数。

## 5. 运行与验证

```bash
python -m unittest discover -s tests -v
python strategy/run_best_backtest.py --exchange both --verify-matrix
```

实测（本机 governed 数据）：

| 交易所 | 7 切片 total_net_pnl | 与矩阵一致性 |
|---|---:|---|
| OKX | +2,024.45 | 7/7 切片、全部指标在容差内一致 |
| Bybit | +3,748.85 | 7/7 切片、全部指标在容差内一致 |

## 6. 实盘接入说明（重要）

`smc_v4_best_strategy.py` 是**确定性事件驱动策略核心 + 成交仿真**：

- 所有逻辑订单请求都会记录到 `strategy.order_requests`：
  `submit_limit`（含 side/qty/limit/ttl_bars）、`submit_market_exit`（含 side/qty/reason）。
- 实盘运行需要外部 broker adapter：
  1. 订阅 5m bar 并合成 45m 过滤后 bar（或直接使用同样规则的 45m 数据）；
  2. 缓存 10s bar，按 `fine_provider(symbol, w0, w1)` 提供给策略；
  3. 将 `order_requests` 映射为交易所限价/市价单，并用真实成交回报对账；
  4. 用账户真实可用权益更新 `account_cash`，不要用回测 5000 初始值。
- **本仓库没有直接可用的交易所实盘下单客户端**（没有包含 API key、签名、WebSocket
  重连与交易所确认成交逻辑）；使用真实资金前必须完成 broker adapter 与模拟盘验证。
- 回测假设：无滑点、无部分成交、不计资金费率；实盘会有滑点、资金费率、手续费
  分档与流动性差异。

## 7. 风险声明

- 最佳配置从 1,920 个配置中按 7 切片总收益选出，存在**样本内选择偏差**；
  7 切片中 2 个切片亏损，首尾切片回撤明显（OKX 最大切片回撤 -15.25%，
  Bybit -17.20%）。
- 全矩阵 1,920 配置整体平均为负，正收益配置占比约 42.5%（OKX 817/1920）与
  41.1%（Bybit 790/1920）；`us_open` 平均更好于 `us_closed`，说明最佳配置的
  `us_closed` 优势不是单调的时段效应，需谨慎外推。
- 数据窗口仅约 3.5 个月；10s 细粒度存在已披露缺口；不含资金费率。
- 不构成投资建议；先做滚动样本外、参数扰动、成本压力测试与模拟盘验证。
