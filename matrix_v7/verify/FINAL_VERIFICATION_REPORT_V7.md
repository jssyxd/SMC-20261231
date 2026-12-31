# Matrix v7 独立验证与结果报告（10m V6 最佳方案 × 长历史 × 自然月上下半月切片）

## 1. 覆盖与双引擎一致性

| engine | rows | expected | missing | extra | dups | nulls | cap violations | rows/binance_um | rows/okx | rows/bybit |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| nautilus | 639 | 639 | 0 | 0 | 0 | 0 | 0 | 501 | 69 | 69 |
| vectorbt | 639 | 639 | 0 | 0 | 0 | 0 | 0 | 501 | 69 | 69 |

逐键对比（含 exchange/slice/min_score）: compared=639, mismatch_rows=0

| metric | max_abs_diff | within_tol | mismatch |
|---|---:|---:|---:|
| n_trades_closed | 0 | 639 | 0 |
| gross_pnl | 2.27374e-13 | 639 | 0 |
| fees | 1.42109e-14 | 639 | 0 |
| net_pnl_realized | 2.84217e-13 | 639 | 0 |
| final_equity | 0 | 639 | 0 |
| total_net_pnl | 0 | 639 | 0 |

逐笔台账抽样: sampled=32, equal=32, diff=0, order_different=32

## 2. 数据溯源、价格核对与账本不变量

- nautilus/binance_um provenance: datasets=4, covered=4/4, sha_ok=4, rows_ok=4, manifest_file_sha_ok=True, consumed strategy=2,392,152, fine=4,383,510, issues=0
- nautilus/okx provenance: datasets=4, covered=4/4, sha_ok=4, rows_ok=4, manifest_file_sha_ok=True, consumed strategy=328,272, fine=601,344, issues=0
- nautilus/bybit provenance: datasets=4, covered=4/4, sha_ok=4, rows_ok=4, manifest_file_sha_ok=True, consumed strategy=328,272, fine=601,344, issues=0
- nautilus/binance_um exit_px==governed 10m close: 200/200
- nautilus/okx exit_px==governed 10m close: 200/200
- nautilus/bybit exit_px==governed 10m close: 200/200
- nautilus/binance_um trades vs summary: n_mismatch=0, net_max_diff=2.3e-13, gross_max_diff=4.5e-13
- nautilus/okx trades vs summary: n_mismatch=0, net_max_diff=2.3e-13, gross_max_diff=2.3e-13
- nautilus/bybit trades vs summary: n_mismatch=0, net_max_diff=2.3e-13, gross_max_diff=4.5e-13
- nautilus/binance_um trades=11289: fee_viol=0 (max 0), gross_viol=0, net_identity_viol=0, entry_ts_align_viol=0, exit_ts_align_viol=0, fine5_touch={'checked': 11289, 'touched': 11289, 'missing_fine_ts': 0}
- nautilus/okx trades=1659: fee_viol=0 (max 0), gross_viol=0, net_identity_viol=0, entry_ts_align_viol=0, exit_ts_align_viol=0, fine5_touch={'checked': 1659, 'touched': 1659, 'missing_fine_ts': 0}
- nautilus/bybit trades=1740: fee_viol=0 (max 0), gross_viol=0, net_identity_viol=0, entry_ts_align_viol=0, exit_ts_align_viol=0, fine5_touch={'checked': 1740, 'touched': 1740, 'missing_fine_ts': 0}
- vectorbt/binance_um provenance: datasets=4, covered=4/4, sha_ok=4, rows_ok=4, manifest_file_sha_ok=True, consumed strategy=730,584, fine=1,461,170, issues=0
- vectorbt/okx provenance: datasets=4, covered=4/4, sha_ok=4, rows_ok=4, manifest_file_sha_ok=True, consumed strategy=100,224, fine=200,448, issues=0
- vectorbt/bybit provenance: datasets=4, covered=4/4, sha_ok=4, rows_ok=4, manifest_file_sha_ok=True, consumed strategy=100,224, fine=200,448, issues=0
- vectorbt/binance_um exit_px==governed 10m close: 200/200
- vectorbt/okx exit_px==governed 10m close: 200/200
- vectorbt/bybit exit_px==governed 10m close: 200/200
- vectorbt/binance_um trades vs summary: n_mismatch=0, net_max_diff=2.3e-13, gross_max_diff=4.5e-13
- vectorbt/okx trades vs summary: n_mismatch=0, net_max_diff=2.3e-13, gross_max_diff=2.3e-13
- vectorbt/bybit trades vs summary: n_mismatch=0, net_max_diff=2.3e-13, gross_max_diff=4.5e-13
- vectorbt/binance_um trades=11289: fee_viol=0 (max 0), gross_viol=0, net_identity_viol=0, entry_ts_align_viol=0, exit_ts_align_viol=0, fine5_touch={'checked': 11289, 'touched': 11289, 'missing_fine_ts': 0}
- vectorbt/okx trades=1659: fee_viol=0 (max 1.8e-15), gross_viol=0, net_identity_viol=0, entry_ts_align_viol=0, exit_ts_align_viol=0, fine5_touch={'checked': 1659, 'touched': 1659, 'missing_fine_ts': 0}
- vectorbt/bybit trades=1740: fee_viol=0 (max 0), gross_viol=0, net_identity_viol=0, entry_ts_align_viol=0, exit_ts_align_viol=0, fine5_touch={'checked': 1740, 'touched': 1740, 'missing_fine_ts': 0}

## 3. 参考模拟器抽查（独立 ref_sim_v7）

- nautilus: matched 14/14
- vectorbt: matched 14/14

## 4. 切片与数据口径

- 自然月上下半月切片（UTC）：上半月 `[每月 1 日 00:00, 16 日 00:00)`、下半月 `[16 日 00:00, 下月 1 日 00:00)`，按 `(slice_start, slice_end]` on `close_dt` 处理；每个切片独立 5000 USDT、空仓、200 根预热。
- `binance_um`（Binance USDT-M 永续，governed `futures_um` 5m 合成 10m）：167 个切片，2020-01-16_2020-02-01 至 2026-12-16_2027-01-01（末切片按 10m 数据结束 2026-12-26 18:00 close_dt 截断）；1 月前半月因预热不足剔除。
- `okx` / `bybit`（v5 5m 合成 10m，2026 全年）：各 23 个切片，2026-01-16_2026-02-01 至 2026-12-16_2027-01-01（末切片 10m 数据至 2026-12-30 00:00 close_dt）。
- 策略：10m、sl250（SL=2.5ATR14/0.5% 兜底，TP=2R=5ATR）、BTC+ETH、short_only、m2_limit_close、min_score ∈ {90,95,100}（v6 并列最佳阈值，主口径 95）。m2 细粒度成交用 governed 5m 子 bar（成交价固定 limit，出场从下一根 10m bar 开始；PnL/交易数决定与 10s 细粒度一致，entry_ts 分辨率 5m）。

## 5. 结果（nautilus = vectorbt，逐键一致）

### 5.1 venue × min_score 汇总（自然月上下半月切片）

| exchange | min_score | n_slices | total_net | mean_net_per_slice | median_net_per_slice | positive_slices | positive_slice_share | total_gross | total_fees | trades | mean_return_pct | worst_slice_net | worst_slice_max_dd_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| binance_um | 90 | 167 | -14,805.30 | -88.65 | -123.52 | 55 | 0.3293 | -662.32 | 14,731.49 | 3763 | -1.77 | -778.79 | -16.06 |
| binance_um | 95 | 167 | -14,805.30 | -88.65 | -123.52 | 55 | 0.3293 | -662.32 | 14,731.49 | 3763 | -1.77 | -778.79 | -16.06 |
| binance_um | 100 | 167 | -14,805.30 | -88.65 | -123.52 | 55 | 0.3293 | -662.32 | 14,731.49 | 3763 | -1.77 | -778.79 | -16.06 |
| bybit | 90 | 23 | 2,064.60 | 89.77 | 63.64 | 12 | 0.5217 | 4,600.23 | 2,489.34 | 580 | 1.80 | -567.29 | -13.55 |
| bybit | 95 | 23 | 2,064.60 | 89.77 | 63.64 | 12 | 0.5217 | 4,600.23 | 2,489.34 | 580 | 1.80 | -567.29 | -13.55 |
| bybit | 100 | 23 | 2,064.60 | 89.77 | 63.64 | 12 | 0.5217 | 4,600.23 | 2,489.34 | 580 | 1.80 | -567.29 | -13.55 |
| okx | 90 | 23 | 1,808.75 | 78.64 | 94.20 | 13 | 0.5652 | 4,197.38 | 2,332.32 | 553 | 1.57 | -612.29 | -15.33 |
| okx | 95 | 23 | 1,808.75 | 78.64 | 94.20 | 13 | 0.5652 | 4,197.38 | 2,332.32 | 553 | 1.57 | -612.29 | -15.33 |
| okx | 100 | 23 | 1,808.75 | 78.64 | 94.20 | 13 | 0.5652 | 4,197.38 | 2,332.32 | 553 | 1.57 | -612.29 | -15.33 |

### 5.2 主口径 min_score=95 逐 venue 汇总

| exchange | n_slices | total_net | mean_net_per_slice | median_net_per_slice | std_net_per_slice | positive_slices | positive_slice_share | total_gross | total_fees | trades | mean_return_pct | worst_slice_net | worst_slice_return_pct | worst_slice_max_dd_pct | mean_slice_max_dd_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| binance_um | 167 | -14,805.30 | -88.65 | -123.52 | 355.06 | 55 | 0.3293 | -662.32 | 14,731.49 | 3763 | -1.77 | -778.79 | -15.58 | -16.06 | -8.44 |
| bybit | 23 | 2,064.60 | 89.77 | 63.64 | 461.54 | 12 | 0.5217 | 4,600.23 | 2,489.34 | 580 | 1.80 | -567.29 | -11.35 | -13.55 | -7.41 |
| okx | 23 | 1,808.75 | 78.64 | 94.20 | 461.46 | 13 | 0.5652 | 4,197.38 | 2,332.32 | 553 | 1.57 | -612.29 | -12.25 | -15.33 | -7.65 |

### 5.3 按年份（min_score=95）

| exchange | year | n_slices | total_net | mean_net_per_slice | positive_slices | positive_slice_share | total_gross | total_fees | trades | worst_slice_net | worst_slice_max_dd_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| binance_um | 2020 | 23 | -2,340.53 | -101.76 | 7 | 0.3043 | -787.46 | 1,709.87 | 474 | -642.85 | -14.57 |
| binance_um | 2021 | 24 | -3,312.08 | -138.00 | 7 | 0.2917 | -1,934.46 | 1,415.74 | 550 | -778.79 | -16.06 |
| binance_um | 2022 | 24 | -1,472.28 | -61.35 | 10 | 0.4167 | 578.73 | 2,075.44 | 591 | -668.67 | -15.31 |
| binance_um | 2023 | 24 | -3,717.02 | -154.88 | 6 | 0.2500 | -1,320.49 | 2,561.40 | 513 | -707.14 | -14.34 |
| binance_um | 2024 | 24 | -4,093.01 | -170.54 | 4 | 0.1667 | -1,741.10 | 2,398.33 | 565 | -579.23 | -15.16 |
| binance_um | 2025 | 24 | -1,930.70 | -80.45 | 9 | 0.3750 | -3.30 | 2,116.41 | 515 | -575.79 | -14.22 |
| binance_um | 2026 | 24 | 2,060.32 | 85.85 | 12 | 0.5000 | 4,545.76 | 2,454.31 | 555 | -469.46 | -12.27 |
| bybit | 2026 | 23 | 2,064.60 | 89.77 | 12 | 0.5217 | 4,600.23 | 2,489.34 | 580 | -567.29 | -13.55 |
| okx | 2026 | 23 | 1,808.75 | 78.64 | 13 | 0.5652 | 4,197.38 | 2,332.32 | 553 | -612.29 | -15.33 |

### 5.4 按上半月/下半月（min_score=95）

| exchange | half | n_slices | total_net | mean_net_per_slice | positive_slices | positive_slice_share | total_gross | total_fees | trades |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| binance_um | H1 | 83 | -8,914.46 | -107.40 | 23 | 0.2771 | -1,872.75 | 7,152.78 | 1840 |
| binance_um | H2 | 84 | -5,890.84 | -70.13 | 32 | 0.3810 | 1,210.43 | 7,578.72 | 1923 |
| bybit | H1 | 11 | 543.34 | 49.39 | 5 | 0.4545 | 1,738.36 | 1,162.49 | 285 |
| bybit | H2 | 12 | 1,521.26 | 126.77 | 7 | 0.5833 | 2,861.86 | 1,326.85 | 295 |
| okx | H1 | 11 | 504.64 | 45.88 | 5 | 0.4545 | 1,642.69 | 1,107.05 | 274 |
| okx | H2 | 12 | 1,304.11 | 108.68 | 8 | 0.6667 | 2,554.69 | 1,225.28 | 279 |

### 5.5 逐笔交易统计（nautilus）

| exchange | grouping | key | n | gross_mean | fees_mean | net_mean | win_rate_net | tp_rate | median_hold_min | mean_notional |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| binance_um | score | 90 | 3763 | -0.1760 | 3.90 | -4.07 | 0.3386 | 0.3383 | 160.00 | 5,565.50 |
| binance_um | score | 95 | 3763 | -0.1760 | 3.90 | -4.07 | 0.3386 | 0.3383 | 160.00 | 5,565.50 |
| binance_um | score | 100 | 3763 | -0.1760 | 3.90 | -4.07 | 0.3386 | 0.3383 | 160.00 | 5,565.50 |
| binance_um | year | 2020 | 474 | -1.66 | 3.59 | -5.25 | 0.3291 | 0.3291 | 170.00 | 5,124.01 |
| binance_um | year | 2021 | 550 | -3.52 | 2.57 | -6.09 | 0.3218 | 0.3255 | 160.00 | 3,665.89 |
| binance_um | year | 2022 | 591 | 0.9792 | 3.50 | -2.52 | 0.3333 | 0.3333 | 160.00 | 5,001.08 |
| binance_um | year | 2023 | 513 | -2.57 | 4.97 | -7.54 | 0.3294 | 0.3275 | 190.00 | 7,099.34 |
| binance_um | year | 2024 | 565 | -3.08 | 4.23 | -7.31 | 0.3239 | 0.3239 | 150.00 | 6,037.17 |
| binance_um | year | 2025 | 515 | -0.0064 | 4.07 | -4.08 | 0.3437 | 0.3417 | 160.00 | 5,812.58 |
| binance_um | year | 2026 | 555 | 8.19 | 4.41 | 3.79 | 0.3874 | 0.3856 | 140.00 | 6,298.85 |
| okx | score | 90 | 553 | 7.59 | 4.21 | 3.38 | 0.3797 | 0.3779 | 150.00 | 6,015.59 |
| okx | score | 95 | 553 | 7.59 | 4.21 | 3.38 | 0.3797 | 0.3779 | 150.00 | 6,015.59 |
| okx | score | 100 | 553 | 7.59 | 4.21 | 3.38 | 0.3797 | 0.3779 | 150.00 | 6,015.59 |
| okx | year | 2026 | 553 | 7.59 | 4.21 | 3.38 | 0.3797 | 0.3779 | 150.00 | 6,015.59 |
| bybit | score | 90 | 580 | 7.93 | 4.28 | 3.65 | 0.3828 | 0.3793 | 160.00 | 6,117.15 |
| bybit | score | 95 | 580 | 7.93 | 4.28 | 3.65 | 0.3828 | 0.3793 | 160.00 | 6,117.15 |
| bybit | score | 100 | 580 | 7.93 | 4.28 | 3.65 | 0.3828 | 0.3793 | 160.00 | 6,117.15 |
| bybit | year | 2026 | 580 | 7.93 | 4.28 | 3.65 | 0.3828 | 0.3793 | 160.00 | 6,117.15 |

### 5.6 min_score=95 最好 / 最差 5 个切片

**binance_um 最好 5 切片**

| slice | net | trades | return_pct | max_drawdown_pct |
| --- | --- | --- | --- | --- |
| 2021-09-16_2021-10-01 | 1,058.62 | 31 | 21.17 | -6.19 |
| 2026-11-01_2026-11-16 | 966.64 | 21 | 19.33 | -3.83 |
| 2024-07-01_2024-07-16 | 932.19 | 22 | 18.64 | -2.97 |
| 2026-12-01_2026-12-16 | 911.47 | 28 | 18.23 | -4.48 |
| 2026-11-16_2026-12-01 | 846.76 | 28 | 16.94 | -7.17 |

**binance_um 最差 5 切片**

| slice | net | trades | return_pct | max_drawdown_pct |
| --- | --- | --- | --- | --- |
| 2021-11-01_2021-11-16 | -778.79 | 24 | -15.58 | -16.06 |
| 2021-12-01_2021-12-16 | -730.34 | 30 | -14.61 | -14.98 |
| 2021-03-16_2021-04-01 | -714.74 | 23 | -14.29 | -15.21 |
| 2023-01-01_2023-01-16 | -707.14 | 18 | -14.14 | -14.34 |
| 2022-03-16_2022-04-01 | -668.67 | 21 | -13.37 | -13.37 |

**okx 最好 5 切片**

| slice | net | trades | return_pct | max_drawdown_pct |
| --- | --- | --- | --- | --- |
| 2026-11-01_2026-11-16 | 1,097.54 | 25 | 21.95 | -4.73 |
| 2026-11-16_2026-12-01 | 911.30 | 30 | 18.23 | -6.91 |
| 2026-01-16_2026-02-01 | 586.39 | 34 | 11.73 | -6.62 |
| 2026-03-16_2026-04-01 | 522.47 | 33 | 10.45 | -9.45 |
| 2026-12-01_2026-12-16 | 505.79 | 28 | 10.12 | -6.02 |

**okx 最差 5 切片**

| slice | net | trades | return_pct | max_drawdown_pct |
| --- | --- | --- | --- | --- |
| 2026-04-16_2026-05-01 | -612.29 | 20 | -12.25 | -15.33 |
| 2026-03-01_2026-03-16 | -456.53 | 27 | -9.13 | -9.91 |
| 2026-09-01_2026-09-16 | -450.05 | 27 | -9.00 | -11.37 |
| 2026-09-16_2026-10-01 | -424.14 | 17 | -8.48 | -8.74 |
| 2026-08-01_2026-08-16 | -423.02 | 22 | -8.46 | -10.39 |

**bybit 最好 5 切片**

| slice | net | trades | return_pct | max_drawdown_pct |
| --- | --- | --- | --- | --- |
| 2026-11-16_2026-12-01 | 987.91 | 32 | 19.76 | -6.91 |
| 2026-12-01_2026-12-16 | 909.05 | 31 | 18.18 | -6.17 |
| 2026-01-16_2026-02-01 | 820.40 | 30 | 16.41 | -4.00 |
| 2026-11-01_2026-11-16 | 771.56 | 31 | 15.43 | -5.88 |
| 2026-02-16_2026-03-01 | 415.67 | 24 | 8.31 | -4.20 |

**bybit 最差 5 切片**

| slice | net | trades | return_pct | max_drawdown_pct |
| --- | --- | --- | --- | --- |
| 2026-08-01_2026-08-16 | -567.29 | 23 | -11.35 | -13.55 |
| 2026-04-16_2026-05-01 | -457.46 | 16 | -9.15 | -11.91 |
| 2026-08-16_2026-09-01 | -425.28 | 21 | -8.51 | -8.91 |
| 2026-03-01_2026-03-16 | -408.44 | 28 | -8.17 | -8.99 |
| 2026-09-16_2026-10-01 | -354.62 | 16 | -7.09 | -8.18 |

## 6. 关键结论

1. **Binance UM 长历史（2020-01..2026-12，167 个半月切片）**：min_score=95 合计净盈亏 -14,805.30 USDT，切片均值 -88.65，正收益切片 55/167（32.9%），中位切片 -123.52，交易 3,763 笔，费用 14,731.49，最差切片 -778.79（最大回撤 -16.1%）。
2. **2026 年 OKX / Bybit（各 23 个半月切片）**：min_score=95 合计净盈亏 OKX 1,808.75（均值 78.64，正收益切片 13/23，交易 553，费用 2,332.32），Bybit 2,064.60（均值 89.77，正收益切片 12/23，交易 580，费用 2,489.34）。与 v6 同方案 7 切片结果（OKX +2,957.9、Bybit +2,784.5）相比，2026 全年半月切片的样本更长，结论以本表全量切片为准。
3. **阈值敏感性**：min_score 90/95/100 的 v6 并列最佳配置在长历史中是否仍等价见 5.1 表；按 venue 与年份的差异见 5.3 表。
4. **上半月 vs 下半月**：见 5.4 表，比较同一 venue 上/下半月的均值、正收益占比与交易数差异。
5. **机制解释**：10m sl250 方案的净结果由交易次数 × 单笔费用与单笔毛收益决定（见 5.5 表：单笔毛均值 vs 单笔费用、TP 率、中位持仓）；费用（2/5 bps）按名义仓位收取，Binance UM 与 OKX/Bybit 的合约规格与最小步长不同会带来仓位舍入差异。

### 6.1 rea-quant 归因摘要（主口径 min_score=95 账本，market-dir=5m 源）

| name | closed_positions | net_pnl_usd | win_rate | profit_factor | daily_sharpe_ann | max_drawdown_pct | median_hold_sec | bot_score | archetype | feasibility | entry_alpha_delta_pct | entry_alpha_p | sizing_rho | sizing_cov_delta | exit_rule_winner | mae_median_pct | mfe_median_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| binance_um_2020_2022 | 1615 | -7,324.73 | 0.3282 | 0.8620 | 0.6830 | -100.00 | 9,600.00 | 45.00 | trend_momentum_breakout | YELLOW | nan | nan | 0.1673 | 3.45 | nan | nan | nan |
| binance_um_2023_2026 | 2148 | -7,998.00 | 0.3464 | 0.8810 | 1.65 | -100.00 | 9,600.00 | 45.00 | trend_momentum_breakout | YELLOW | nan | nan | 0.0399 | 4.31 | nan | nan | nan |
| binance_um_score95 | 3763 | -15,322.72 | 0.3386 | 0.8730 | 1.85 | -100.00 | 9,600.00 | 45.00 | trend_momentum_breakout | YELLOW | nan | nan | 0.1725 | 8.81 | nan | nan | nan |
| bybit_score95 | 580 | 2,118.97 | 0.3828 | 1.12 | 1.17 | -44.37 | 9,600.00 | 45.00 | trend_momentum_breakout | YELLOW | nan | nan | 0.0885 | -0.3532 | nan | nan | nan |
| okx_score95 | 553 | 1,870.85 | 0.3797 | 1.12 | 1.06 | -46.25 | 9,000.00 | 45.00 | trend_momentum_breakout | YELLOW | nan | nan | 0.0549 | -0.4585 | nan | nan | nan |

## 7. 方法与限制

- 数据：`smc_10m_longhist_v7`（6 个 10m 数据集 + 6 个 5m 源引用 PASS；warmup 426/426 PASS）。binance_um 来自 governed `futures_um` 5m consolidated（2020-01-01..2026-12-26，连续 734,905 根/标的）；okx/bybit 来自 `smc_matrix_v5` 5m（2026-01-01..2026-12-29）。
- 10m 合成：UTC epoch 对齐 2×5m 完整桶；okx/bybit 10m 与 v6 governed 10m 逐值一致。
- 执行：m2_limit_close 的细粒度成交使用 governed 5m 子 bar（非 10s）；由于成交价固定 limit 且出场从下一根 10m bar 开始，触价存在性与 PnL/交易数与 10s 细粒度一致，仅 entry_ts 分辨率变为 5m。
- 合约规格：okx/bybit 沿用 v3/v6；binance_um 采用 BTCUSDT/ETHUSDT 永续（ct=1，价格精度 1/2，tick 0.1/0.01，数量步长 0.001，最小 0.001，size_precision 3；最小名义价值 100 USDT 未建模）。
- 风险/成本：1% 风险、3x 保证金、90% 池、3 连亏冷却 48 bar、maker 2bps/taker 5bps；不计资金费率、无滑点/部分成交。
- 切片：每切片独立 5000 USDT；切片末未平仓按收盘价计入 final_equity（total_net_pnl 含浮动，gross_pnl 仅已平仓，fees 含未平仓入场费）。
- Binance UM 是本次唯一同时具备 BTC/ETH 2020-2026 长历史 5m 的 database 数据源；OKX/Bybit 长历史 5m 不可得（仅 2026 年 5m 与 10s/1m 局部覆盖），因此长历史主结果来自 Binance UM，OKX/Bybit 作为 2026 全年同方案对照。
