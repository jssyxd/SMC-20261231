# Matrix v4 独立验证与结果报告（10m/20m/25m/40m/45m × 美股时段）

## 1. 覆盖与双引擎一致性

| engine | rows | expected | missing | extra | dups | nulls | cap violations |
|---|---:|---:|---:|---:|---:|---:|---:|
| nautilus | 26880 | 26880 | 0 | 0 | 0 | 0 | 0 |
| vectorbt | 26880 | 26880 | 0 | 0 | 0 | 0 | 0 |

逐键对比: compared=26880, mismatch_rows=0

| metric | max_abs_diff | within_tol | mismatch |
|---|---:|---:|---:|
| n_trades_closed | 0 | 26880 | 0 |
| gross_pnl | 9.09495e-13 | 26880 | 0 |
| fees | 1.13687e-13 | 26880 | 0 |
| net_pnl_realized | 1.13687e-12 | 26880 | 0 |
| final_equity | 2.72848e-12 | 26880 | 0 |
| total_net_pnl | 2.72848e-12 | 26880 | 0 |

逐笔台账抽样: sampled=32, equal=32, diff=0

## 2. 数据溯源与价格核对

- nautilus/okx provenance: datasets=18, sha_ok=18, rows_ok=18, consumed strategy=16,870,560, fine=2,014,317,440
- nautilus/bybit provenance: datasets=18, sha_ok=18, rows_ok=18, consumed strategy=16,870,560, fine=1,993,805,120
- nautilus/okx exit_px==governed close: 10m=200/200, 20m=200/200, 25m=200/200, 40m=200/200, 45m=200/200
- nautilus/bybit exit_px==governed close: 10m=200/200, 20m=200/200, 25m=200/200, 40m=200/200, 45m=200/200
- nautilus/okx trades vs summary: n_mismatch=0, max_diff=1.4e-12
- nautilus/bybit trades vs summary: n_mismatch=0, max_diff=1.4e-12
- vectorbt/okx provenance: datasets=18, sha_ok=18, rows_ok=18, consumed strategy=108,630, fine=2,635,458
- vectorbt/bybit provenance: datasets=18, sha_ok=18, rows_ok=18, consumed strategy=108,630, fine=2,577,647
- vectorbt/okx exit_px==governed close: 10m=200/200, 20m=200/200, 25m=200/200, 40m=200/200, 45m=200/200
- vectorbt/bybit exit_px==governed close: 10m=200/200, 20m=200/200, 25m=200/200, 40m=200/200, 45m=200/200
- vectorbt/okx trades vs summary: n_mismatch=0, max_diff=1.1e-12
- vectorbt/bybit trades vs summary: n_mismatch=0, max_diff=1.6e-12

## 3.1 OKX 结果（7 切片 × 1,920 配置）

全部切片-配置合计净盈亏: -481,423.52 USDT；正收益配置（7 切片合计）数: 817 / 1920

Top 12 配置（按 7 切片合计净盈亏）:

| session | timeframe | universe | min_score | direction | entry_mode | total_net | mean_net | positive_slices | trades |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| us_closed | 45m | BTC+ETH+BNB | 60 | short_only | m3_limit_0.1atr | 2,024.45 | 289.21 | 5 | 225 |
| us_closed | 45m | BTC+ETH | 60 | short_only | m3_limit_0.1atr | 2,021.75 | 288.82 | 5 | 179 |
| us_closed | 45m | BTC+ETH+BNB | 70 | short_only | m3_limit_0.1atr | 1,985.72 | 283.67 | 5 | 198 |
| us_closed | 45m | BTC+ETH+BNB | 70 | short_only | m1_existing | 1,969.03 | 281.29 | 4 | 192 |
| us_closed | 45m | BTC+ETH+BNB | 60 | short_only | m1_existing | 1,935.73 | 276.53 | 5 | 214 |
| us_open | 10m | BTC | 60 | short_only | m3_limit_0.1atr | 1,867.98 | 266.85 | 5 | 81 |
| us_closed | 45m | BTC+ETH+BNB | 60 | short_only | m2_limit_close | 1,819.49 | 259.93 | 4 | 234 |
| us_closed | 40m | BTC+ETH | 80 | short_only | m3_limit_0.1atr | 1,727.92 | 246.85 | 4 | 94 |
| us_closed | 40m | BTC+ETH | 85 | short_only | m3_limit_0.1atr | 1,727.92 | 246.85 | 4 | 94 |
| us_closed | 45m | BTC+ETH+BNB | 75 | short_only | m1_existing | 1,713.58 | 244.80 | 5 | 163 |
| us_open | 10m | BTC | 60 | short_only | m2_limit_close | 1,659.13 | 237.02 | 4 | 85 |
| us_closed | 45m | BTC+ETH | 60 | short_only | m1_existing | 1,653.93 | 236.28 | 4 | 169 |

按 session × timeframe 汇总（每配置切片均值 / 正收益切片-配置数）:

| session | timeframe | mean_net | total_net | positive | n |
| --- | --- | --- | --- | --- | --- |
| us_closed | 10m | -77.80 | -104,567.89 | 523 | 1344 |
| us_closed | 20m | -174.45 | -234,460.48 | 424 | 1344 |
| us_closed | 25m | -52.84 | -71,018.96 | 545 | 1344 |
| us_closed | 40m | 1.97 | 2,647.75 | 582 | 1344 |
| us_closed | 45m | 17.96 | 24,134.92 | 625 | 1344 |
| us_open | 10m | -74.23 | -99,765.73 | 528 | 1344 |
| us_open | 20m | -38.89 | -52,262.58 | 446 | 1344 |
| us_open | 25m | -22.35 | -30,033.63 | 519 | 1344 |
| us_open | 40m | 31.21 | 41,939.64 | 567 | 1344 |
| us_open | 45m | 31.22 | 41,963.43 | 585 | 1344 |

session 边际:

| session | mean_net | positive | n |
| --- | --- | --- | --- |
| us_closed | -57.03 | 2699 | 6720 |
| us_open | -14.61 | 2645 | 6720 |

timeframe 边际:

| timeframe | mean_net | positive | n |
| --- | --- | --- | --- |
| 10m | -76.02 | 1051 | 2688 |
| 20m | -106.67 | 870 | 2688 |
| 25m | -37.59 | 1064 | 2688 |
| 40m | 16.59 | 1149 | 2688 |
| 45m | 24.59 | 1210 | 2688 |

direction / entry_mode 边际:

| direction | mean_net | positive | n | entry_mode |
| --- | --- | --- | --- | --- |
| long_short | -76.90 | 2563 | 6720 | nan |
| short_only | 5.26 | 2781 | 6720 | nan |
|  | -31.07 | 1788 | 4480 | m1_existing |
|  | -42.73 | 1783 | 4480 | m2_limit_close |
|  | -33.66 | 1773 | 4480 | m3_limit_0.1atr |

切片汇总:

| slice | total_net | mean_net | positive | n |
| --- | --- | --- | --- | --- |
| 2026-09-15_2026-09-30 | -365,788.01 | -190.51 | 220 | 1920 |
| 2026-10-01_2026-10-15 | -161,899.76 | -84.32 | 732 | 1920 |
| 2026-10-16_2026-10-31 | -141,522.29 | -73.71 | 740 | 1920 |
| 2026-11-01_2026-11-15 | 485,688.56 | 252.96 | 1259 | 1920 |
| 2026-11-16_2026-11-30 | -305,069.95 | -158.89 | 734 | 1920 |
| 2026-12-01_2026-12-15 | 421,706.70 | 219.64 | 1393 | 1920 |
| 2026-12-16_2026-12-30 | -414,538.76 | -215.91 | 266 | 1920 |

## 3.2 BYBIT 结果（7 切片 × 1,920 配置）

全部切片-配置合计净盈亏: -502,236.00 USDT；正收益配置（7 切片合计）数: 790 / 1920

Top 12 配置（按 7 切片合计净盈亏）:

| session | timeframe | universe | min_score | direction | entry_mode | total_net | mean_net | positive_slices | trades |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| us_closed | 45m | BTC+ETH+BNB | 70 | short_only | m3_limit_0.1atr | 3,748.85 | 535.55 | 5 | 210 |
| us_closed | 45m | BTC+ETH+BNB | 70 | short_only | m1_existing | 3,518.48 | 502.64 | 5 | 197 |
| us_closed | 45m | BTC+ETH+BNB | 70 | short_only | m2_limit_close | 2,749.93 | 392.85 | 5 | 216 |
| us_closed | 10m | ETH | 80 | long_short | m1_existing | 2,726.57 | 389.51 | 5 | 238 |
| us_closed | 10m | ETH | 85 | long_short | m1_existing | 2,726.57 | 389.51 | 5 | 238 |
| us_closed | 45m | BTC+ETH+BNB | 75 | short_only | m1_existing | 2,536.97 | 362.42 | 5 | 164 |
| us_closed | 45m | BTC+ETH+BNB | 75 | short_only | m3_limit_0.1atr | 2,476.05 | 353.72 | 5 | 172 |
| us_closed | 10m | BTC+ETH | 85 | long_short | m1_existing | 2,394.87 | 342.12 | 4 | 468 |
| us_closed | 10m | BTC+ETH | 80 | long_short | m1_existing | 2,394.87 | 342.12 | 4 | 468 |
| us_closed | 10m | ETH | 85 | short_only | m1_existing | 2,188.06 | 312.58 | 6 | 149 |
| us_closed | 10m | ETH | 80 | short_only | m1_existing | 2,188.06 | 312.58 | 6 | 149 |
| us_closed | 45m | BTC+ETH+BNB | 60 | short_only | m3_limit_0.1atr | 2,109.95 | 301.42 | 5 | 233 |

按 session × timeframe 汇总（每配置切片均值 / 正收益切片-配置数）:

| session | timeframe | mean_net | total_net | positive | n |
| --- | --- | --- | --- | --- | --- |
| us_closed | 10m | -88.57 | -119,033.60 | 501 | 1344 |
| us_closed | 20m | -154.75 | -207,989.78 | 427 | 1344 |
| us_closed | 25m | -85.07 | -114,329.43 | 528 | 1344 |
| us_closed | 40m | -26.41 | -35,496.80 | 537 | 1344 |
| us_closed | 45m | 3.75 | 5,045.56 | 620 | 1344 |
| us_open | 10m | -39.08 | -52,521.02 | 551 | 1344 |
| us_open | 20m | -28.78 | -38,684.42 | 447 | 1344 |
| us_open | 25m | -27.54 | -37,018.10 | 476 | 1344 |
| us_open | 40m | 21.83 | 29,340.65 | 482 | 1344 |
| us_open | 45m | 50.93 | 68,450.94 | 643 | 1344 |

session 边际:

| session | mean_net | positive | n |
| --- | --- | --- | --- |
| us_closed | -70.21 | 2613 | 6720 |
| us_open | -4.53 | 2599 | 6720 |

timeframe 边际:

| timeframe | mean_net | positive | n |
| --- | --- | --- | --- |
| 10m | -63.82 | 1052 | 2688 |
| 20m | -91.77 | 874 | 2688 |
| 25m | -56.30 | 1004 | 2688 |
| 40m | -2.29 | 1019 | 2688 |
| 45m | 27.34 | 1263 | 2688 |

direction / entry_mode 边际:

| direction | mean_net | positive | n | entry_mode |
| --- | --- | --- | --- | --- |
| long_short | -82.69 | 2428 | 6720 | nan |
| short_only | 7.95 | 2784 | 6720 | nan |
|  | -31.96 | 1797 | 4480 | m1_existing |
|  | -44.59 | 1701 | 4480 | m2_limit_close |
|  | -35.56 | 1714 | 4480 | m3_limit_0.1atr |

切片汇总:

| slice | total_net | mean_net | positive | n |
| --- | --- | --- | --- | --- |
| 2026-09-15_2026-09-30 | -427,398.77 | -222.60 | 200 | 1920 |
| 2026-10-01_2026-10-15 | -123,831.44 | -64.50 | 749 | 1920 |
| 2026-10-16_2026-10-31 | -147,707.88 | -76.93 | 676 | 1920 |
| 2026-11-01_2026-11-15 | 477,822.19 | 248.87 | 1251 | 1920 |
| 2026-11-16_2026-11-30 | -246,840.46 | -128.56 | 758 | 1920 |
| 2026-12-01_2026-12-15 | 417,865.44 | 217.64 | 1339 | 1920 |
| 2026-12-16_2026-12-30 | -452,145.09 | -235.49 | 239 | 1920 |

## 4. 方法与限制

- 数据：5m 扩展历史（2026-07-01..2026-12-30）合成 10m/20m/25m/40m/45m（epoch 对齐整桶）；细粒度成交使用 v3 governed 10s（缺口区间按 SPEC 视为未成交）。
- 时段：America/New_York 本地时间，NYSE 假日与提前收盘已按 pandas_market_calendars 复核 0 差异；session 过滤后各自 200-bar 预热（warmup 审计最小 468 根）。
- 冻结策略：u/C 门控删除、TP2=2R（3.0ATR）、SL 1.5ATR+0.5% 兜底、1% 风险、3x 保证金、3 连亏冷却 48 bar、maker 2bps/taker 5bps、持仓 1/1/2/2。
- 资金费率未计入；无滑点/部分成交。
