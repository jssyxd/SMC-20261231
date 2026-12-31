# 验证与审计结果（Verification）

## 1. 最终裁决

**v4 矩阵与改写策略：PASS。**

独立审计在最终合并输出上执行，产物为 `matrix/verify/`：

- `FINAL_VERIFICATION_REPORT_V4.md`
- `full_audit_report.json`
- `STATUS_REPORT_V4.md`
- `ref_spot_nautilus.json` / `ref_spot_vectorbt.json`
- `session_calendar_audit.json`

## 2. 覆盖与一致性（26,880 配置对）

| 检查 | 结果 |
|---|---|
| Nautilus 行数 | 26,880（每交易所 13,440） |
| VectorBT 行数 | 26,880（每交易所 13,440） |
| 每交易所每切片配置 | 1,920（2 session × 4 universe × 8 score × 5 tf × 2 direction × 3 mode） |
| session 分布 | 每交易所 `us_open` 6,720 / `us_closed` 6,720 |
| timeframe 分布 | 每交易所每周期 2,688 行 |
| missing / extra / dups / nulls | 0 / 0 / 0 / 0 |
| 逐键对比 | `compared=26,880`, `mismatch_rows=0` |
| `n_trades_closed` 最大差 | 0 |
| `gross_pnl` / `fees` / `net_pnl_realized` | 最大差 ≤ 2.73e-12 |
| `final_equity` / `total_net_pnl` | 最大差 2.73e-12 |
| 台账抽样对账 | 32 / 32 一致 |

## 3. 策略/执行恒等式

- 逐笔 `gross_pnl = (exit_px - entry_px) × qty × ct_val × side`：0 违规
- `net_pnl = gross_pnl - fees`，maker 2 bps / taker 5 bps：0 违规
- `final_equity = 5000 + total_net_pnl`：0 违规
- `qty` 满足 qty_step、min_qty、max_qty 上限（OKX 500 张）：0 违规
- `n_open_positions <= max_positions`：0 违规（最大 2）
- 同一标的不重叠持仓：0 违规
- 交易与 summary 对账：`n_mismatch=0`，gross/net/fees 最大差 ≤ 6e-12
- `exit_px == governed 策略 bar 在 exit_ts 的收盘价`：每周期每交易所抽查 200/200
  全部一致
- `n_bars` 等于独立计算的 session 过滤后时间轴 union 点数：0 mismatch

## 4. 数据治理与 provenance

- 30 个 v4 策略数据集 `governance_status == PASS`（合成校验、哈希、行数）
- 6 个 v3 10s fine 引用 PASS
- 420 个 `session_warmup_audit` 条目：0 problems；最小暖机 468 根 ≥ 200；
  最小切片 bar 68 > 0
- 每引擎每交易所 18 个数据集的 path/rows/sha256/status 与 manifest 一致；
  切片喂入/消费行数重算一致
- 未通过 manifest 门禁时引擎拒绝运行

## 5. 独立参考模拟器与日历

- 独立参考模拟器 `ref_sim_v4.py` 抽查：
  - Nautilus：8/8（seed 909）
  - VectorBT：8/8（seed 555）
  - 覆盖两个 session、5 个周期、3 个入场模式、两个交易所；8 项指标完全一致
- session 日历审计：与 `pandas_market_calendars` NYSE 日历对照 0 mismatch
  （假日、提前收盘、DST 切换 2026-11-01）
- Nautilus `matching_test.py`：4 项撮合语义测试全部 PASS
- 引擎自检：VectorBT 90/90 PASS（`matrix/engines/vectorbt_engine/VERIFY.md`）；
  Nautilus 自检 PASS（`matrix/engines/nautilus_engine/VERIFY.md`）

## 6. 改写策略复现验证

- `strategy/run_best_backtest.py --exchange both --verify-matrix`：
  - OKX 7 切片合计 **+2,024.45 USDT**，14/14 指标行与矩阵完全一致
  - Bybit 7 切片合计 **+3,748.85 USDT**，14/14 指标行与矩阵完全一致
- `python -m unittest discover -s tests -v`：**11/11 PASS**
- 策略输出字段与 v4 summary/trades schema 对齐；单元测试覆盖：
  session 日历（假日/提前收盘/DST）、45m 合成（必须 9 根 5m）、特征评分
  （ATR 首根种子、doji 非阳线短分支）、m1/m2/m3 限价、floor_step、状态机冒烟

## 7. 验证命令

```bash
# 1) 策略单元测试（不需要数据湖）
python -m unittest discover -s tests -v

# 2) 最佳配置复现 + 与仓库矩阵逐行对比（需要 governed 数据）
python strategy/run_best_backtest.py --exchange both --verify-matrix

# 3) 独立审计（需要原数据湖；脚本在 matrix/verify/）
python matrix/verify/full_audit.py
```

## 7-bis. v5 验证结果（60m/2h/4h）

**v5：PASS。**

- 每引擎 16,128 行（每交易所 8,064；60m/2h/4h 各 2,688）；missing/extra/dups/nulls 0。
- 双引擎逐键：compared=16,128, mismatch_rows=0；`n_trades_closed` 最大差 0；
  `final_equity` 最大差 9.09e-13。
- 台账抽样 32/32；cap 违规 0；`exit_px==governed close` 每周期 200/200；
  trades vs summary 0 mismatch。
- provenance 每引擎/交易所 12/12（9 strategy + 3 fine）；v5 manifest 24/24 PASS；
  6 fine_ref PASS；252/252 session_warmup 条目 OK。
- 参考模拟器：Nautilus 6/6（seed 101）、VectorBT 6/6（seed 202）。
- 报告：`matrix_v5/verify/FINAL_VERIFICATION_REPORT_V5.md`、`full_audit_report.json`。
- 跨周期分析：`matrix_v5/compare/` + `docs/V5_MATRIX_AND_ANALYSIS.md`。

## 7-ter. v6 验证结果（SL/TF 等价性矩阵）

**v6：PASS。**

- 每引擎 34,944 行（每交易所 17,472；13 单元各 1,344 行/交易所）；missing/extra/dups/nulls 0。
- 双引擎逐键：compared=34,944, mismatch_rows=0；`n_trades_closed` 最大差 0；
  `final_equity` 最大差 3.64e-12；台账 32/32（多重集合）一致。
- 全部 ~568k 笔/交易所/引擎：fee/gross/net 恒等式、入场时间戳、触价、exit_px、
  trades↔summary 均 0 违规；provenance 36/36（30 governed + 3 derived 15m + 3 fine）。
- ref_sim_v6：Nautilus 16/16、VectorBT 16/16；15m 派生与 governed 15m 逐值一致。
- rea-quant：8 个 ledger（4 best + 4 arm 抽样）全部 dissect OK。
- 报告：`matrix_v6/verify/FINAL_VERIFICATION_REPORT_V6.md`、
  `matrix_v6/attribution/ATTRIBUTION_V6.md`。

## 7-quater. v7 验证结果（10m 长历史半月切片）

**v7：PASS。**

- 每引擎 639 行（binance_um 501 / okx 69 / bybit 69 = 3 scores × 213 切片）；
  missing/extra/dups/nulls 0；双引擎逐键 compared=639, mismatch_rows=0；
  `n_trades_closed` 最大差 0；`final_equity` 最大差 0.0。
- 逐笔恒等式/手续费/entry_ts 5m 网格/5m 触价/exit_px==governed 10m close 全部 0 违规；
  provenance 每 venue 4/4（2×10m + 2×5m）；ref_sim_v7 Nautilus 14/14、VectorBT 14/14。
- 修正 binance_um BTCUSDT 历史精度（prec=2/tick=0.01）后重跑；audit exit_px 200/200。
- rea-quant 5 个 ledger 归因（binance 2020-2022/2023-2026/全期、bybit、okx）。
- 报告：`matrix_v7/verify/FINAL_VERIFICATION_REPORT_V7.md`、
  `matrix_v7/attribution/`。

## 8. 未验证/限制（必须如实披露）

- 没有真实交易所下单/成交回报集成：策略核心只输出逻辑订单请求
  `order_requests`，并内置与矩阵一致的成交仿真；真实资金上线前必须接入
  broker adapter 并模拟盘验证。
- 没有包含资金费率、滑点、部分成交与交易所手续费分档；回测结果可能偏乐观。
- 最佳配置是样本内选择（7 切片、约 3.5 个月），且 7 切片中 2 个亏损；全矩阵
  整体为负；不能保证样本外表现。
- 原始 5m/10s 数据不在仓库中，重跑全矩阵需要本地数据湖。
