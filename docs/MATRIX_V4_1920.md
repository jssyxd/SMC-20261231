# Matrix V4 — 1,920 组合回测矩阵说明

## 1. 矩阵设计

| 维度 | 取值 | 数量 |
|---|---|---:|
| exchange | `okx`, `bybit` | 2 |
| slice | `2026-09-15_2026-09-30`, `2026-10-01_2026-10-15`, `2026-10-16_2026-10-31`, `2026-11-01_2026-11-15`, `2026-11-16_2026-11-30`, `2026-12-01_2026-12-15`, `2026-12-16_2026-12-30` | 7 |
| session | `us_open`, `us_closed` | 2 |
| universe | `BTC`, `ETH`, `BTC+ETH`, `BTC+ETH+BNB` | 4 |
| min_score | 60, 70, 75, 80, 85, 90, 95, 100 | 8 |
| timeframe | `10m`, `20m`, `25m`, `40m`, `45m` | 5 |
| direction | `short_only`, `long_short` | 2 |
| entry_mode | `m1_existing`, `m2_limit_close`, `m3_limit_0.1atr` | 3 |

**每交易所每切片配置数 = 2×4×8×5×2×3 = 1,920。**
每引擎输出：

- 每交易所 `summary_{exchange}.parquet`：7 × 1,920 = **13,440 行**
- 每引擎总计：2 × 13,440 = **26,880 行**
- 双引擎宽表 `summary_combined.parquet`：26,880 行（每行同时含 Nautilus 与 VectorBT 两套列）
- 两引擎输出合计：53,760 条引擎行

## 2. 时间周期与数据

- 策略周期 `10m/20m/25m/40m/45m` 由 5m OHLCV 合成：
  `bucket = floor(timestamp / tf_ms) * tf_ms`，必须凑满 `tf_ms/300000` 根 5m bar；
  OHLCV 为桶内首/最大/最小/末/求和；**无前向填充**。
- 5m 扩展数据覆盖 2026-07-01 00:00 至 2026-12-30 00:00 UTC；暖机取每个
  `(exchange, symbol, tf, session, slice)` 的最近 200 根同 session、`close_dt <= slice_start`
  bar。
- 细粒度成交数据为 v3 governed **10s OHLCV**，用于所有周期的 `m2/m3` 成交判定。
- 数据治理：30 个 v4 策略数据集 + 6 个 v3 10s 引用全部 PASS；
  `session_warmup_audit.json` 420 个条目 0 problems，最小暖机 468 根（45m us_open），
  最小切片 bar 68。
- 详见 `matrix/spec/SPEC_V4.md`、`matrix/data_provenance/`。

## 3. 执行规则（v4 与 v3 的差异）

- 除本文件明确改动外，策略规则继承 v3：评分（趋势30/放量25/CLV15/波动带15/EMA回踩15，
  满分100）、doji `c==o` 归入场回踩短分支、ATR 首根 `TR=h-l`、删除 u/C 门控、
  SL `max(1.5*ATR14, 0.005*close)`、TP=2R、1% 风险、3x 杠杆、90% pool、
  3 连亏 48 bar 冷却、maker 2bps/taker 5bps、caps 1/1/2/2、OKX 500 张上限。
- **v4 改动 1：session 分层**。按 bar 左开时间戳在 `America/New_York` 判定
  `us_open`/`us_closed`（NYSE 假日与 2026-11-27、2026-12-24 13:00 提前收盘；
  DST 自动处理）。每个 session 独立过滤流、独立 200 根暖机、独立特征状态、
  TTL/冷却按过滤后 bar 计数。
- **v4 改动 2：所有周期 m2/m3 均用 10s 成交**。成交窗口为下一根被处理策略 bar
  自身区间 `[w0, w1)`（`w0=bar.timestamp`, `w1=w0+tf_ms`）；第一根触及限价的
  10s bar 记 `entry_ts`，成交价固定 `limit`；无 10s bar 或未触及不成交；
  TTL=1。m1 为 bar 级 TTL=3。
- 每个切片初始权益 5,000 USDT、空仓、独立状态。

## 4. 输出 Schema

### 4.1 `summary_{exchange}.parquet`（29 列）

```
exchange, engine, slice, session, universe, min_score, timeframe, direction,
entry_mode, n_bars, n_signals, n_orders, n_fills, n_trades_closed,
n_open_positions, gross_pnl, fees, net_pnl_realized, final_equity,
total_net_pnl, return_pct, max_drawdown_pct, win_rate, profit_factor,
sharpe_annualized, data_start_utc, data_end_utc, rows_consumed_strategy,
rows_consumed_fine
```

- `n_bars`：session 过滤后时间轴（universe 各标的 union）点数
- `n_fills`：入场+出场成交笔数（含未平仓入场）
- `fees`：切片内全部成交手续费（含未平仓入场）
- `final_equity = cash + 浮动`；`total_net_pnl = final_equity - 5000`
- `return_pct = total_net_pnl / 50`
- `profit_factor = sum(win net) / |sum(loss net)|`（无亏损且有盈利取 999）
- `sharpe_annualized = mean(ret)/std(ret,ddof=1) * sqrt(365*86400000/tf_ms)`
- `max_drawdown_pct = min(equity/cummax - 1) * 100`
- `rows_consumed_strategy`：universe 内各标的本切片 `200 暖机 + 切片 bar` 数之和
- `rows_consumed_fine`：m2/m3 pending 窗口内实际扫描的 10s bar 数

### 4.2 `trades/{slice}.parquet`（18 列）

```
slice, session, universe, min_score, timeframe, direction, entry_mode, symbol,
side, qty, entry_ts, exit_ts, entry_px, exit_px, gross_pnl, fees, net_pnl, reason
```

`entry_ts/exit_ts` 为 UTC ms 左开时间戳；m1 为策略 bar 左开；m2/m3 入场为 10s
bar 左开；`exit_ts` 为策略 bar 左开；`reason` ∈ {`STOP_LOSS`, `TAKE_PROFIT`}。

### 4.3 `provenance_{exchange}.json`

记录 15 个 v4 策略数据集 + 3 个 v3 10s 引用的 path/rows/sha256/governance_status、
各切片喂入/消费行数；与 governed manifest 匹配。

## 5. 结果概览

### 5.1 最佳配置（按 7 切片 total_net_pnl）

| rank | exchange | session | universe | min_score | timeframe | direction | entry_mode | total_net | 正收益切片 | trades |
|---:|---|---|---|---:|---|---|---|---:|---:|---:|
| 1 | bybit | us_closed | BTC+ETH+BNB | 70 | 45m | short_only | m3_limit_0.1atr | **+3,748.85** | 5/7 | 210 |
| 2 | bybit | us_closed | BTC+ETH+BNB | 70 | 45m | short_only | m1_existing | +3,518.48 | 5/7 | 197 |
| 3 | bybit | us_closed | BTC+ETH+BNB | 70 | 45m | short_only | m2_limit_close | +2,749.93 | 5/7 | 216 |
| 1(okx) | okx | us_closed | BTC+ETH+BNB | 60 | 45m | short_only | m3_limit_0.1atr | **+2,024.45** | 5/7 | 225 |
| 2(okx) | okx | us_closed | BTC+ETH | 60 | 45m | short_only | m3_limit_0.1atr | +2,021.75 | 5/7 | 179 |
| 3(okx) | okx | us_closed | BTC+ETH+BNB | 70 | 45m | short_only | m3_limit_0.1atr | +1,985.72 | 5/7 | 198 |

完整 1,920 配置排序见 `matrix/results/rankings/ranking_{okx,bybit}_1920.csv`。

### 5.2 维度边际（每配置切片均值，来自 `marginals/`）

| 维度 | OKX | Bybit |
|---|---:|---:|
| session `us_open` | -14.61 | -4.53 |
| session `us_closed` | -57.03 | -70.21 |
| timeframe `10m` | -76.02 | -63.82 |
| timeframe `20m` | -106.67 | -91.77 |
| timeframe `25m` | -37.59 | -56.30 |
| timeframe `40m` | +16.59 | -2.29 |
| timeframe `45m` | +24.59 | +27.34 |
| direction `short_only` | +5.26 | +7.95 |
| direction `long_short` | -76.90 | -82.69 |

正收益配置数：OKX 817/1,920（`us_open` 487、`us_closed` 330）；Bybit 790/1,920
（`us_open` 510、`us_closed` 280）。全矩阵总净收益为负（OKX -481,423.52、
Bybit -502,236.00 USDT across 13,440 config-slices），说明正收益高度集中在少数
配置上，不能把最佳配置外推为普遍规律。

### 5.3 切片汇总（最佳配置）

见 `matrix/results/best_config/best_slices_vectorbt_{exchange}.csv`：

- OKX：首切片 -636.72、末切片 -438.41，中间 5 个切片为正，最大切片回撤 -15.25%。
- Bybit：首切片 -720.04、末切片 -191.19，中间 5 个切片为正，最大切片回撤 -17.20%。

## 6. 如何读取矩阵

```python
import pandas as pd

summary = pd.read_parquet("matrix/results/summary_vectorbt_okx.parquet")
rank = pd.read_csv("matrix/results/rankings/ranking_okx_1920.csv")
best = pd.read_csv("matrix/results/best_config/best_slices_vectorbt_okx.csv")

# 任意 1920 配置筛选例：us_closed / 45m / short_only
sub = rank[(rank.session == "us_closed") &
           (rank.timeframe == "45m") &
           (rank.direction == "short_only")]
print(sub.head(10))
```

双引擎一致性请查看 `matrix/results/summary_combined.parquet`：带 `_nautilus` 与
`_vectorbt` 后缀的列应逐键相等（浮点容差 0.01 USDT，交易数精确相等）。
