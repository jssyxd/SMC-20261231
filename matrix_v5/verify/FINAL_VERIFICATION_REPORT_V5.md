# Matrix v5 独立验证与结果报告（60m/2h/4h × 美股时段）

## 1. 覆盖与双引擎一致性

| engine | rows | expected | missing | extra | dups | nulls | cap violations |
|---|---:|---:|---:|---:|---:|---:|---:|
| nautilus | 16128 | 16128 | 0 | 0 | 0 | 0 | 0 |
| vectorbt | 16128 | 16128 | 0 | 0 | 0 | 0 | 0 |

逐键对比: compared=16128, mismatch_rows=0

| metric | max_abs_diff | within_tol | mismatch |
|---|---:|---:|---:|
| n_trades_closed | 0 | 16128 | 0 |
| gross_pnl | 2.27374e-13 | 16128 | 0 |
| fees | 1.42109e-14 | 16128 | 0 |
| net_pnl_realized | 2.84217e-13 | 16128 | 0 |
| final_equity | 9.09495e-13 | 16128 | 0 |
| total_net_pnl | 9.09495e-13 | 16128 | 0 |

逐笔台账抽样: sampled=32, equal=32, diff=0

## 2. 数据溯源与价格核对

- nautilus/okx provenance: datasets=12, sha_ok=12, rows_ok=12, consumed strategy=4,318,272, fine=1,208,590,464
- nautilus/bybit provenance: datasets=12, sha_ok=12, rows_ok=12, consumed strategy=4,318,272, fine=1,196,283,072
- nautilus/okx exit_px==governed close: 60m=200/200, 2h=200/200, 4h=200/200
- nautilus/bybit exit_px==governed close: 60m=200/200, 2h=200/200, 4h=200/200
- nautilus/okx trades vs summary: n_mismatch=0, max_diff=3.4e-13
- nautilus/bybit trades vs summary: n_mismatch=0, max_diff=3.4e-13
- vectorbt/okx provenance: datasets=12, sha_ok=12, rows_ok=12, consumed strategy=13,356, fine=2,635,458
- vectorbt/bybit provenance: datasets=12, sha_ok=12, rows_ok=12, consumed strategy=13,356, fine=2,577,647
- vectorbt/okx exit_px==governed close: 60m=200/200, 2h=200/200, 4h=200/200
- vectorbt/bybit exit_px==governed close: 60m=200/200, 2h=200/200, 4h=200/200
- vectorbt/okx trades vs summary: n_mismatch=0, max_diff=2.3e-13
- vectorbt/bybit trades vs summary: n_mismatch=0, max_diff=4.5e-13

## 3.1 OKX 结果（7 切片 × 1,152 配置）

全部切片-配置合计净盈亏: 98,937.63 USDT；正收益配置（7 切片合计）数: 697 / 1152

Top 12 配置（按 7 切片合计净盈亏）:

| session | timeframe | universe | min_score | direction | entry_mode | total_net | mean_net | positive_slices | trades |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| us_closed | 60m | BTC+ETH+BNB | 60 | short_only | m3_limit_0.1atr | 1,413.97 | 202.00 | 5 | 162 |
| us_closed | 60m | BTC+ETH | 70 | short_only | m3_limit_0.1atr | 1,409.58 | 201.37 | 4 | 114 |
| us_closed | 60m | BTC+ETH+BNB | 60 | short_only | m2_limit_close | 1,249.21 | 178.46 | 5 | 168 |
| us_closed | 2h | BTC+ETH | 60 | short_only | m2_limit_close | 1,193.49 | 170.50 | 5 | 81 |
| us_closed | 60m | BTC+ETH+BNB | 70 | short_only | m3_limit_0.1atr | 1,139.11 | 162.73 | 5 | 145 |
| us_closed | 60m | BTC+ETH+BNB | 70 | short_only | m2_limit_close | 1,136.49 | 162.36 | 5 | 149 |
| us_closed | 60m | BTC+ETH | 75 | long_short | m1_existing | 1,124.02 | 160.57 | 5 | 135 |
| us_closed | 60m | BTC+ETH | 70 | short_only | m1_existing | 1,117.49 | 159.64 | 4 | 110 |
| us_closed | 2h | BTC+ETH | 60 | short_only | m3_limit_0.1atr | 1,104.71 | 157.82 | 5 | 86 |
| us_closed | 60m | BTC+ETH | 75 | short_only | m1_existing | 1,079.63 | 154.23 | 4 | 85 |
| us_closed | 60m | BTC+ETH+BNB | 70 | short_only | m1_existing | 1,064.87 | 152.12 | 5 | 136 |
| us_closed | 4h | BTC+ETH+BNB | 75 | short_only | m3_limit_0.1atr | 1,034.00 | 147.71 | 5 | 43 |

按 session × timeframe 汇总（每配置切片均值 / 正收益切片-配置数）:

| session | timeframe | mean_net | total_net | positive | n |
| --- | --- | --- | --- | --- | --- |
| us_closed | 2h | 22.68 | 30,487.41 | 620 | 1344 |
| us_closed | 4h | 17.89 | 24,040.81 | 607 | 1344 |
| us_closed | 60m | 3.56 | 4,778.47 | 547 | 1344 |
| us_open | 2h | 6.29 | 8,448.12 | 328 | 1344 |
| us_open | 4h | 16.63 | 22,345.60 | 242 | 1344 |
| us_open | 60m | 6.58 | 8,837.22 | 532 | 1344 |

session 边际:

| session | mean_net | positive | n |
| --- | --- | --- | --- |
| us_closed | 14.71 | 1774 | 4032 |
| us_open | 9.83 | 1102 | 4032 |

timeframe 边际:

| timeframe | mean_net | positive | n |
| --- | --- | --- | --- |
| 2h | 14.48 | 948 | 2688 |
| 4h | 17.26 | 849 | 2688 |
| 60m | 5.07 | 1079 | 2688 |

direction / entry_mode 边际:

| direction | mean_net | positive | n | entry_mode |
| --- | --- | --- | --- | --- |
| long_short | -1.48 | 1389 | 4032 | nan |
| short_only | 26.01 | 1487 | 4032 | nan |
|  | 10.37 | 954 | 2688 | m1_existing |
|  | 12.41 | 977 | 2688 | m2_limit_close |
|  | 14.03 | 945 | 2688 | m3_limit_0.1atr |

切片汇总:

| slice | total_net | mean_net | positive | n |
| --- | --- | --- | --- | --- |
| 2026-09-15_2026-09-30 | -54,243.18 | -47.09 | 158 | 1152 |
| 2026-10-01_2026-10-15 | -28,632.93 | -24.85 | 301 | 1152 |
| 2026-10-16_2026-10-31 | -26,951.16 | -23.40 | 338 | 1152 |
| 2026-11-01_2026-11-15 | 125,621.48 | 109.05 | 617 | 1152 |
| 2026-11-16_2026-11-30 | 39,536.84 | 34.32 | 602 | 1152 |
| 2026-12-01_2026-12-15 | 185,696.64 | 161.19 | 810 | 1152 |
| 2026-12-16_2026-12-30 | -142,090.06 | -123.34 | 50 | 1152 |

## 3.2 BYBIT 结果（7 切片 × 1,152 配置）

全部切片-配置合计净盈亏: 183,005.79 USDT；正收益配置（7 切片合计）数: 734 / 1152

Top 12 配置（按 7 切片合计净盈亏）:

| session | timeframe | universe | min_score | direction | entry_mode | total_net | mean_net | positive_slices | trades |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| us_closed | 60m | BTC+ETH | 75 | long_short | m3_limit_0.1atr | 1,869.99 | 267.14 | 5 | 141 |
| us_closed | 60m | BTC+ETH+BNB | 60 | short_only | m3_limit_0.1atr | 1,794.35 | 256.34 | 5 | 162 |
| us_closed | 60m | BTC+ETH+BNB | 70 | short_only | m3_limit_0.1atr | 1,735.28 | 247.90 | 5 | 140 |
| us_closed | 60m | BTC+ETH+BNB | 70 | short_only | m2_limit_close | 1,689.14 | 241.31 | 5 | 145 |
| us_closed | 60m | BTC+ETH+BNB | 85 | long_short | m3_limit_0.1atr | 1,648.05 | 235.44 | 5 | 150 |
| us_closed | 60m | BTC+ETH+BNB | 80 | long_short | m3_limit_0.1atr | 1,648.05 | 235.44 | 5 | 150 |
| us_closed | 60m | BTC+ETH | 85 | long_short | m3_limit_0.1atr | 1,572.14 | 224.59 | 5 | 111 |
| us_closed | 60m | BTC+ETH | 80 | long_short | m3_limit_0.1atr | 1,572.14 | 224.59 | 5 | 111 |
| us_closed | 60m | BTC+ETH+BNB | 75 | long_short | m1_existing | 1,552.72 | 221.82 | 5 | 184 |
| us_closed | 60m | BTC+ETH+BNB | 70 | short_only | m1_existing | 1,541.94 | 220.28 | 5 | 129 |
| us_closed | 60m | BTC+ETH+BNB | 75 | short_only | m1_existing | 1,462.87 | 208.98 | 5 | 115 |
| us_closed | 60m | BTC+ETH | 70 | short_only | m1_existing | 1,422.58 | 203.23 | 5 | 106 |

按 session × timeframe 汇总（每配置切片均值 / 正收益切片-配置数）:

| session | timeframe | mean_net | total_net | positive | n |
| --- | --- | --- | --- | --- | --- |
| us_closed | 2h | 3.35 | 4,503.99 | 613 | 1344 |
| us_closed | 4h | 32.25 | 43,338.98 | 660 | 1344 |
| us_closed | 60m | 57.73 | 77,586.72 | 691 | 1344 |
| us_open | 2h | 17.76 | 23,871.65 | 356 | 1344 |
| us_open | 4h | 22.19 | 29,824.20 | 246 | 1344 |
| us_open | 60m | 2.89 | 3,880.26 | 528 | 1344 |

session 边际:

| session | mean_net | positive | n |
| --- | --- | --- | --- |
| us_closed | 31.11 | 1964 | 4032 |
| us_open | 14.28 | 1130 | 4032 |

timeframe 边际:

| timeframe | mean_net | positive | n |
| --- | --- | --- | --- |
| 2h | 10.56 | 969 | 2688 |
| 4h | 27.22 | 906 | 2688 |
| 60m | 30.31 | 1219 | 2688 |

direction / entry_mode 边际:

| direction | mean_net | positive | n | entry_mode |
| --- | --- | --- | --- | --- |
| long_short | 9.75 | 1471 | 4032 | nan |
| short_only | 35.64 | 1623 | 4032 | nan |
|  | 19.00 | 1000 | 2688 | m1_existing |
|  | 20.64 | 1040 | 2688 | m2_limit_close |
|  | 28.45 | 1054 | 2688 | m3_limit_0.1atr |

切片汇总:

| slice | total_net | mean_net | positive | n |
| --- | --- | --- | --- | --- |
| 2026-09-15_2026-09-30 | -56,576.84 | -49.11 | 181 | 1152 |
| 2026-10-01_2026-10-15 | -25,140.82 | -21.82 | 318 | 1152 |
| 2026-10-16_2026-10-31 | -17,023.72 | -14.78 | 350 | 1152 |
| 2026-11-01_2026-11-15 | 162,681.49 | 141.22 | 740 | 1152 |
| 2026-11-16_2026-11-30 | 51,744.87 | 44.92 | 613 | 1152 |
| 2026-12-01_2026-12-15 | 215,236.88 | 186.84 | 841 | 1152 |
| 2026-12-16_2026-12-30 | -147,916.07 | -128.40 | 51 | 1152 |

## 4. 方法与限制

- 数据：5m 扩展历史（2026-07-01..2026-12-30）合成 10m/20m/25m/40m/45m（epoch 对齐整桶）；细粒度成交使用 v3 governed 10s（缺口区间按 SPEC 视为未成交）。
- 时段：America/New_York 本地时间，NYSE 假日与提前收盘已按 pandas_market_calendars 复核 0 差异；session 过滤后各自 200-bar 预热（warmup 审计最小 468 根）。
- 冻结策略：u/C 门控删除、TP2=2R（3.0ATR）、SL 1.5ATR+0.5% 兜底、1% 风险、3x 保证金、3 连亏冷却 48 bar、maker 2bps/taker 5bps、持仓 1/1/2/2。
- 资金费率未计入；无滑点/部分成交。
