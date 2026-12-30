# Matrix v6 rea-quant 归因摘要

说明：账本由矩阵 v6 的 vectorbt 结果重建（与 nautilus 已逐键/逐笔多重集合一致）为 canonical fills（maker 2bps 入场 + taker 5bps 出场），用 `rea-quant dissect` 分析。
- best_{ex}_{arm}：各交易所各臂 7 切片合计净盈亏最高的单一配置（原始模拟交易流 + market-dir=v6 governed 15m OHLCV，可计算 entry_alpha/exit counterfactual/MAE/MFE）。
- all_{ex}_{arm}：该臂全部配置已平仓交易按 19,000 笔等概率抽样（每配置/标的用独立合成 symbol 防重叠；无 market-dir，headline 回撤/并发不可作实盘组合解读，仅用于成交结构/execution/regime/exit 等取证）。

## 1. rea-quant 取证 headline

| ledger | closed | net_usd | win_rate | PF | sharpe_ann | mdd% | med_hold_s | bot_score | archetype | feasibility | sizing_rho | sizing_cov_delta | peak_conc | regime_shift |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---|
| all_bybit_A | 19000 | -4,270.43 | 0.365 | 0.992 | 2.82 | -100.0 | 7065 | 55.2 | cross_sectional_stat_arb | YELLOW | 0.0780 | -120.56 | 91 | False |
| all_bybit_B | 19000 | 94,375.57 | 0.386 | 1.156 | 2.12 | -100.0 | 27000 | 56.1 | cross_sectional_stat_arb | YELLOW | 0.1490 | -190.22 | 342 | False |
| all_okx_A | 19000 | -12,960.93 | 0.363 | 0.974 | 3.96 | -100.0 | 6890 | 55.3 | cross_sectional_stat_arb | YELLOW | 0.0862 | -86.68 | 90 | False |
| all_okx_B | 19000 | 91,345.64 | 0.389 | 1.163 | 1.99 | -100.0 | 26990 | 56.0 | cross_sectional_stat_arb | YELLOW | 0.1554 | -231.46 | 341 | False |
| best_bybit_A | 158 | 3,075.65 | 0.487 | 1.776 | 4.59 | -12.7 | 10200 | 72.0 | trend_momentum_breakout | GREEN | -0.0925 | -0.24 | 2 | False |
| best_bybit_B | 196 | 2,327.71 | 0.423 | 1.414 | 3.04 | -16.8 | 28610 | 51.4 | trend_momentum_breakout | GREEN | 0.1171 | 0.02 | 2 | False |
| best_okx_A | 158 | 2,957.93 | 0.475 | 1.802 | 4.69 | -14.6 | 9000 | 72.0 | trend_momentum_breakout | GREEN | -0.0612 | -0.21 | 2 | False |
| best_okx_B | 200 | 2,298.96 | 0.420 | 1.498 | 3.16 | -12.7 | 18900 | 54.0 | trend_momentum_breakout | GREEN | 0.0381 | -0.14 | 2 | False |

## 2. best 配置的 entry alpha / exit counterfactual / MAE-MFE（market-dir 上下文）

### best_okx_A

- entry alpha: evaluated_n=158, actual_entry_mech_exit_mean%=0.224, stale_shift_null%=0.0128, delta%=0.2113, p=0.004
- exit winner: H6_atr_trail holdout_score=0.1906; params=[2.5, 2.0, 2.5]
- MAE/MFE median: mae%=0.686, mfe%=1.058; sizing rho=-0.0612, cov_delta=-0.2116

| benchmark | n | actual_mean% | cf_mean% | exit_alpha_pp | wilcoxon_p | mechanical_beats_actual |
|---|---:|---:|---:|---:|---:|---|
| fixed_1R_2R | 158 | 0.4975 | 0.1329 | 0.3646 | 0.0018 | False |
| fixed_1R_3R | 158 | 0.4975 | 0.2005 | 0.297 | 0.0198 | False |
| trailing_2pct | 158 | 0.4975 | 0.0656 | 0.432 | 0.0001 | False |
| breakeven_plus_2R | 158 | 0.4975 | 0.13 | 0.3675 | 0.0106 | False |
| fixed_median_hold | 158 | 0.4975 | 0.1741 | 0.3234 | 0.0035 | False |

### best_okx_B

- entry alpha: evaluated_n=200, actual_entry_mech_exit_mean%=0.0695, stale_shift_null%=0.0318, delta%=0.0377, p=0.3267
- exit winner: H7_sl_tp_bracket holdout_score=0.2247; params=[2.0, 4.0]
- MAE/MFE median: mae%=0.722, mfe%=1.141; sizing rho=0.0381, cov_delta=-0.1404

| benchmark | n | actual_mean% | cf_mean% | exit_alpha_pp | wilcoxon_p | mechanical_beats_actual |
|---|---:|---:|---:|---:|---:|---|
| fixed_1R_2R | 200 | 0.4488 | 0.2085 | 0.2403 | 0.2285 | False |
| fixed_1R_3R | 200 | 0.4488 | 0.1272 | 0.3217 | 0.045 | False |
| trailing_2pct | 200 | 0.4488 | 0.1313 | 0.3176 | 0.2053 | False |
| breakeven_plus_2R | 200 | 0.4488 | 0.128 | 0.3208 | 0.0958 | False |
| fixed_median_hold | 200 | 0.4488 | 0.0195 | 0.4293 | 0.0005 | False |

### best_bybit_A

- entry alpha: evaluated_n=158, actual_entry_mech_exit_mean%=0.3268, stale_shift_null%=0.0144, delta%=0.3124, p=0.004
- exit winner: H1_fixed_tp holdout_score=0.2195; params=[1.5]
- MAE/MFE median: mae%=0.637, mfe%=1.057; sizing rho=-0.0925, cov_delta=-0.2403

| benchmark | n | actual_mean% | cf_mean% | exit_alpha_pp | wilcoxon_p | mechanical_beats_actual |
|---|---:|---:|---:|---:|---:|---|
| fixed_1R_2R | 158 | 0.508 | 0.3282 | 0.1799 | 0.1652 | False |
| fixed_1R_3R | 158 | 0.508 | 0.2757 | 0.2324 | 0.0975 | False |
| trailing_2pct | 158 | 0.508 | 0.1724 | 0.3357 | 0.0023 | False |
| breakeven_plus_2R | 158 | 0.508 | 0.2914 | 0.2166 | 0.1403 | False |
| fixed_median_hold | 158 | 0.508 | 0.2769 | 0.2311 | 0.0543 | False |

### best_bybit_B

- entry alpha: evaluated_n=196, actual_entry_mech_exit_mean%=0.1171, stale_shift_null%=0.047, delta%=0.0701, p=0.2709
- exit winner: H7_sl_tp_bracket holdout_score=0.2287; params=[2.0, 4.0]
- MAE/MFE median: mae%=0.86, mfe%=1.302; sizing rho=0.1171, cov_delta=0.023

| benchmark | n | actual_mean% | cf_mean% | exit_alpha_pp | wilcoxon_p | mechanical_beats_actual |
|---|---:|---:|---:|---:|---:|---|
| fixed_1R_2R | 196 | 0.3501 | 0.1744 | 0.1757 | 0.5663 | False |
| fixed_1R_3R | 196 | 0.3501 | 0.1906 | 0.1595 | 0.6901 | False |
| trailing_2pct | 196 | 0.3501 | 0.0988 | 0.2513 | 0.38 | False |
| breakeven_plus_2R | 196 | 0.3501 | 0.1371 | 0.213 | 0.6372 | False |
| fixed_median_hold | 196 | 0.3501 | 0.0671 | 0.283 | 0.0629 | False |
