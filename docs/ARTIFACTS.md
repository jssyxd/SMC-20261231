# 产物清单与说明（Artifacts）

仓库根：`SMC-20261231/`。原始工作目录为
`strategy-main/001_smc_matrix_v2/matrix_v4_20260915/`；原始数据湖位于
`W:/database/03_governed_lake/v2_parquet_lake/crypto/smc_matrix_v4/`，数据本体
不进仓库。

## 1. 策略代码（可直接运行）

| 路径 | 说明 |
|---|---|
| `strategy/smc_v4_best_strategy.py` | 改写后的策略核心：配置（OKX/Bybit 最佳）、`FeatureState`、`compose_bars`、`is_us_open/session_of`、`SMCV4Strategy` 状态机、`order_requests`、摘要指标 |
| `strategy/run_best_backtest.py` | 读取 governed v4/v3 数据，按 7 切片复现两套最佳配置；`--verify-matrix` 逐切片对比仓库矩阵结果；`--out` 输出 JSON |
| `strategy/__init__.py` | 导出主要类/配置 |
| `strategy/v6_best_recommended.json` | V6 全局第 1 推荐配置（10m/sl250/BTC+ETH/90/short_only/m2_limit_close）的机器可读配置、成绩与证据路径 |
| `tests/test_strategy.py` | 11 个单元测试：session 日历（假日/提前收盘/DST）、45m 合成、特征评分（doji/ATR 种子）、限价公式、floor_step、状态机冒烟 |

运行：

```bash
python -m unittest discover -s tests -v
python strategy/run_best_backtest.py --exchange both --verify-matrix
```

`run_best_backtest.py` 的 `--verify-matrix` 对比使用
`matrix/results/summary_vectorbt_{exchange}.parquet` 中的最佳配置行。

## 2. 矩阵结果（`matrix/results/`）

| 文件 | 行数/大小 | 内容 |
|---|---:|---|
| `summary_combined.parquet` | 26,880 行 / 3.1 MB | 双引擎宽表：每行一对 Nautilus+VectorBT 指标（`*_nautilus`, `*_vectorbt` 后缀），按 7 维键合并 |
| `summary_vectorbt_{okx,bybit}.parquet` | 各 13,440 行 / ~800 KB | VectorBT 完整 summary（29 列，含 `session`） |
| `summary_nautilus_{okx,bybit}.parquet` | 各 13,440 行 / ~778 KB | NautilusTrader 完整 summary（29 列，含 `session`） |
| `rankings/ranking_{okx,bybit}_1920.csv` | 各 1,920 行 / ~0.5 MB | 每行一个 7 维配置（不含 slice）× 7 切片聚合：total/mean/median/std、min/max slice net、positive_slices、trades/signals/orders/fees/gross、avg win rate/sharpe，按 total_net 降序，含 rank |
| `marginals/marginals_{okx,bybit}.csv` | 各 ~30 行 | 按 session/timeframe/direction/entry_mode/universe/min_score 的边际统计：n_rows、mean/median/total net、positive_config_slices、positive_rate、avg_trades |
| `marginals/by_slice_{okx,bybit}.csv` | 各 7 行 | 每切片 total/mean/median net、正收益配置数、configs 数、总交易数 |
| `best_config/best_slices_{vectorbt,nautilus}_{okx,bybit}.csv` | 各 7 行 | 最佳配置的 7 个切片完整 summary 行 |
| `best_config/best_config_slices_all_engines.csv` | 28 行 | 两交易所 × 两引擎 × 7 切片汇总 |
| `best_config/best_trades_{vectorbt,nautilus}_{okx,bybit}.parquet` | OKX 225 行 / Bybit 210 行（各引擎） | 最佳配置的已平仓交易台账（18 列，与 v4 trades schema 一致） |
| `trades/{vectorbt,nautilus}/{okx,bybit}/{slice}.parquet` | 28 个文件 / 21 MB | 双引擎全量已平仓交易台账（每引擎 427,194 笔：OKX 212,848 + Bybit 214,346；18 列） |

### 2.1 列说明（summary）

- 维度键：`exchange, slice, session, universe, min_score, timeframe, direction, entry_mode`
- 计数：`n_bars, n_signals, n_orders, n_fills, n_trades_closed, n_open_positions`
- 盈亏：`gross_pnl, fees, net_pnl_realized, final_equity, total_net_pnl, return_pct`
- 风险/指标：`max_drawdown_pct, win_rate, profit_factor, sharpe_annualized`
- 数据：`data_start_utc, data_end_utc, rows_consumed_strategy, rows_consumed_fine`
- 引擎/标签：`engine`（`nautilus`/`vectorbt`）

关键定义：

- `total_net_pnl = final_equity - 5000`（含切片末未平仓浮动盈亏）
- `net_pnl_realized` = 已平仓净收益之和（不含未平仓）
- `fees` = 切片内所有成交手续费（含未平仓入场费）
- `return_pct = total_net_pnl / 50`
- `win_rate = 盈利已平仓交易数 / 已平仓交易数`
- `profit_factor = Σ盈利net / |Σ亏损net|`（无亏损且有盈利时取 999）
- `sharpe_annualized = mean(equity ret)/std(ret,ddof=1) * sqrt(365*86400000/tf_ms)`

### 2.2 列说明（trades）

```
slice, session, universe, min_score, timeframe, direction, entry_mode, symbol,
side, qty, entry_ts, exit_ts, entry_px, exit_px, gross_pnl, fees, net_pnl, reason
```

- `side`: `LONG` / `SHORT`；`symbol`: `BTC` / `ETH` / `BNB`
- `entry_ts`/`exit_ts`: UTC ms 左开时间戳；m1 入场为策略 bar 左开；m2/m3 入场为
  第一根触及限价的 10s bar 左开；`exit_ts` 为触发止损/止盈的策略 bar 左开
- `fees = entry_fee + exit_fee`；`net_pnl = gross_pnl - fees`
- `reason`: `STOP_LOSS` / `TAKE_PROFIT`

## 3. 规格与数据溯源

| 路径 | 说明 |
|---|---|
| `matrix/spec/SPEC_V4.md` | v4 冻结规格副本 |
| `matrix/data_provenance/manifest.json` | governed v4 清单：30 个策略数据集 + 6 个 5m 基础数据集 + fine_ref_v3 6 个 10s 引用，含 path/rows/sha256/status |
| `matrix/data_provenance/audit_report.json` | 数据治理审计（合成校验、seam、哈希、窗口覆盖、缺口披露等） |
| `matrix/data_provenance/session_warmup_audit.json` | 420 个 (exchange,symbol,tf,session,slice) 的 warmup_bars/slice_bars 审计 |

## 4. 引擎源码（`matrix/engines/`）

| 目录 | 关键文件 | 说明 |
|---|---|---|
| `nautilus_engine/` | `contract.py, data.py, features.py, engine_core.py, runner.py, run_nautilus_matrix.py, matching_test.py, selfcheck.py` | NautilusTrader 1.231.0 独立实现；`VERIFY.md` 为自检报告 |
| `vectorbt_engine/` | `spec.py, sessions.py, data.py, features.py, engine.py, vbt_exec.py, run_vectorbt_matrix.py, self_check.py` | VectorBT + Numba 独立实现；`VERIFY.md`、`verify_summary.json` 为自检报告 |

两个引擎都直接读取 governed parquet（不互读脚本/结果），由独立审计侧最终交叉比对。

## 5. 独立验证产物（`matrix/verify/`）

| 文件 | 内容 |
|---|---|
| `FINAL_VERIFICATION_REPORT_V4.md` | 独立终检报告（覆盖、一致性、凭据、逐笔、session 日历、最优结果） |
| `full_audit_report.json` | 机器可读最终审计结果（覆盖/一致性/恒等式/provenance/参考模拟器） |
| `STATUS_REPORT_V4.md` | v4 验收状态摘要 |
| `ref_spot_nautilus.json`, `ref_spot_vectorbt.json` | 参考模拟器抽查结果 |
| `session_calendar_audit.json` | 与 NYSE 日历对照结果 |
| `full_audit.py`, `ref_sim_v4.py`, `ref_spot_checks_v4.py`, `make_final_verification_v4.py` | 独立审计与参考模拟器脚本（数据湖路径默认 W:/，可按需改参数） |

## 6. 原始工作目录对应关系

| 原始路径（本机） | 本仓库路径 |
|---|---|
| `strategy-main/001_smc_matrix_v2/matrix_v4_20260915/SPEC_V4.md` | `matrix/spec/SPEC_V4.md` |
| `.../matrix_v4_20260915/nautilus_engine/` | `matrix/engines/nautilus_engine/` |
| `.../matrix_v4_20260915/vectorbt_engine/` | `matrix/engines/vectorbt_engine/` |
| `.../matrix_v4_20260915/results/vectorbt/{okx,bybit}/summary_*.parquet` | `matrix/results/summary_vectorbt_{okx,bybit}.parquet` |
| `.../matrix_v4_20260915/results/nautilus/{okx,bybit}/summary_*.parquet` | `matrix/results/summary_nautilus_{okx,bybit}.parquet` |
| `.../matrix_v4_20260915/compare/summary_combined.parquet` | `matrix/results/summary_combined.parquet` |
| `.../matrix_v4_20260915/verify/*` | `matrix/verify/*` |
| `W:/database/.../smc_matrix_v4/{manifest,audit_report,session_warmup_audit}.json` | `matrix/data_provenance/*` |
| `.../matrix_v4_20260915/results/{nautilus,vectorbt}/{exchange}/trades/{slice}.parquet` | `matrix/results/trades/{nautilus,vectorbt}/{exchange}/{slice}.parquet`（28 个文件，21 MB） |

## 7. 如何重建/校验

1. **策略复现**：`python strategy/run_best_backtest.py --exchange both --verify-matrix`
2. **单元测试**：`python -m unittest discover -s tests -v`
3. **重跑矩阵**（需数据湖）：
   - Nautilus：`cd matrix/engines/nautilus_engine && python -m nautilus_engine.run_nautilus_matrix --exchange both --workers 4`
   - VectorBT：`cd matrix/engines/vectorbt_engine && python run_vectorbt_matrix.py --exchange both --workers 7`
   - 注意两引擎默认输出/数据根为原始 `W:/` 路径；请先阅读各自 `VERIFY.md` 并确认 manifest PASS。
4. **读取 1920 排名**：
   ```python
   import pandas as pd
   r = pd.read_csv("matrix/results/rankings/ranking_bybit_1920.csv")
   print(r[(r.session == "us_closed") & (r.timeframe == "45m")].head(10))
   ```
5. **双引擎对账**：读取 `summary_combined.parquet`，比较
   `total_net_pnl_nautilus` 与 `total_net_pnl_vectorbt`、`n_trades_closed_*` 等。

## 7-bis. v5 产物（`matrix_v5/`）

| 路径 | 内容 |
|---|---|
| `matrix_v5/spec/SPEC_V5.md` | v5 冻结规格（60m/2h/4h，1,152 配置/交易所/切片） |
| `matrix_v5/results/summary_{nautilus,vectorbt}_{okx,bybit}.parquet` | 各 8,064 行；双引擎各 16,128 行 |
| `matrix_v5/results/rankings/ranking_{okx,bybit}_1152.csv` | 每交易所 1,152 配置的 7 切片聚合排名 |
| `matrix_v5/results/marginals/` | v5 边际统计与切片汇总 |
| `matrix_v5/results/trades/{nautilus,vectorbt}/{okx,bybit}/*.parquet` | v5 双引擎全量已平仓交易台账 |
| `matrix_v5/compare/summary_combined.parquet` | v5 双引擎宽表 16,128 行 |
| `matrix_v5/compare/trade_frequency*.csv`、`trade_quartile_by_timeframe.csv`、`trades_vs_return_relation.csv`、`cross_timeframe_summary.csv` | 跨周期（v3 15m/30m + v4 45m + v5 60m/2h/4h）交易频率 vs 期望收益分析数据 |
| `matrix_v5/verify/` | v5 独立审计报告（PASS）、参考模拟器与 `trade_freq_analysis.py` |
| `matrix_v5/engines/` | v5 双引擎源码 |
| `matrix_v5/data_provenance/` | v5 manifest/audit/session_warmup 快照 |

## 7-ter. v6 产物（`matrix_v6/`）

| 路径 | 内容 |
|---|---|
| `matrix_v6/spec/SPEC_V6.md` | v6 规格（13 单元 SL/TF 等价性，全天流，无 session） |
| `matrix_v6/results/summary_{nautilus,vectorbt}_{okx,bybit}.parquet` | 各 17,472 行；每引擎 34,944 行 |
| `matrix_v6/results/trades/{nautilus,vectorbt}/{okx,bybit}/{slice}.parquet` | 28 个文件 / 58 MB；v6 双引擎全量已平仓交易台账（每引擎 1,136,559 笔：OKX 567,823 + Bybit 568,736；18 列含 `sl_variant`） |
| `matrix_v6/results/compare/` | `cell_summary.csv`、`arm_summary.csv`、`arm_summary_excl_1m_5m.csv`、`paired_45m_60m_base_vs_sl250.csv`、`per_slice_cell.csv`、`cell_trade_stats.csv`、`summary_combined.parquet` |
| `matrix_v6/results/rankings/ranking_{okx,bybit,combined}_2496.csv` | 全 2,496 配置 7 切片聚合排名（combined 含两所合计、min_exchange 排名） |
| `matrix_v6/results/best_recommended/` | V6 全局第 1 推荐配置的 `best_config.json`、逐切片 `best_slices_{nautilus,vectorbt}.csv`、`top20_combined.csv` |
| `matrix_v6/verify/` | 独立审计报告（PASS）、`full_audit_report.json`、ref_sim_v6 与抽查结果 |
| `matrix_v6/attribution/` | 完整 rea-quant 归因（137 MB / 614 文件）：`ATTRIBUTION_V6.md`、`rea_quant_summary.{csv,json}`、`run_meta.json`、`ledgers/`（8 个 canonical fill 账本）、`rea_quant_runs/`（8 个 dissect 运行：sqlite/html/json）、`market_{okx,bybit}/`（15m 上下文行情）、归因脚本与日志 |
| `matrix_v6/engines/` | v6 双引擎源码 |
| `matrix_v6/lake/` | v6 governed 数据构建脚本（含 15m 补齐与切片边界修复） |
| `matrix_v6/data_provenance/` | v6 manifest（66 数据集）/audit/warmup_audit（462 条）快照 |
| `docs/V6_BEST_RECOMMENDED.md` | V6 全局最佳推荐配置说明（10m/sl250/BTC+ETH/90/short_only/m2；排名、逐切片、备选与风险） |

## 7-quater. v7 产物（`matrix_v7/`）

| 路径 | 内容 |
|---|---|
| `matrix_v7/spec/SPEC_V7.md` | v7 规格（10m sl250，BTC+ETH，short_only，m2，min_score 90/95/100，5m 子 bar 成交，半月切片） |
| `matrix_v7/results/summary_{nautilus,vectorbt}_{binance_um,okx,bybit}.parquet` | 每引擎 639 行（501/69/69） |
| `matrix_v7/results/trades/{nautilus,vectorbt}/{venue}/{slice}.parquet` | 每引擎 213 个切片交易台账（14,688 笔/引擎 = 3 scores × 4,896） |
| `matrix_v7/results/compare/` | `summary_combined.parquet`、`venue_summary_score95.csv`、`venue_score_summary.csv`、`venue_year_summary_score95.csv`、`half_month_slices.csv`、`venue_half_summary_score95.csv`、`trade_stats.csv` |
| `matrix_v7/verify/` | 独立审计报告（PASS）、full_audit_report、ref_sim_v7 与抽查 |
| `matrix_v7/attribution/` | rea-quant 归因（73 MB / 195 文件）：`rea_quant_summary.{csv,json}`、`run_meta.json`、5 个 ledger、5 个 dissect run（sqlite/html/json）、5m 上下文行情（`market_*`）、脚本；归因摘要亦见 `verify/FINAL_VERIFICATION_REPORT_V7.md` §6.1 |
| `matrix_v7/engines/`、`matrix_v7/lake/`、`matrix_v7/data_provenance/` | 双引擎源码、数据构建脚本、v7 manifest/audit/warmup 快照 |

## 8. 已知非代码产物/限制

- 原始 governed 5m/10s parquet 数据不在仓库中；重跑全矩阵需要数据湖
  `smc_matrix_v4` 与 `smc_matrix_v3/.../10s`。
- 全量交易 parquet 已纳入 `matrix/results/trades/`（21 MB）；原始 5m/10s 数据本体
  不在仓库中。
- Nautilus 的 25m/40m/45m `BarSpecification` 使用 placeholder step（见
  `docs/WORK_PROCESS.md` 第 7 节），不影响成交/时间语义。
