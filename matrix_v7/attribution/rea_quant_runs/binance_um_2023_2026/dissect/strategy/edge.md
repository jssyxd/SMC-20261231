---
strategymd: 1
part: edge
tokens: 361
---

# 4-Way Edge Decomposition & Kill-Switch Audit

- **Small-Sample Power Tier**: `TIER_2_STANDARD`
- **Entry Alpha~**: `{"evaluated_n": 2148, "actual_entry_mech_exit_mean_pct": -0.0003, "stale_shift_null_mean_pct": -0.0161, "entry_alpha_delta_pct": 0.0158, "stale_shift_p_value": 0.3187, "e_ratio": 1.194}`
- **Sizing Alpha~**: `{"evaluated_n": 2148, "spearman_size_return_rho": 0.0399, "spearman_p_value": 0.0645, "actual_weighted_return_sum": 12.3911, "equal_notional_return_sum": 8.078, "sizing_cov_delta": 4.3131, "size_permutation_p_value": 0.3673}`
- **Beta & Carry Attribution**: `{"carry_pnl_share": -0.0, "benchmark_symbol": "BTCUSDT", "market_beta": -3.3106, "alpha_ann_pct": 1055.97, "overlap_days": 1456, "r_squared": 0.0782, "alpha_daily_pct": 2.8931}`

## Kill-Switch Red-Flag Diagnostics
- None triggered.

## Counterfactual Stop-First Exit Replay (Actual vs. Mechanical)
| Benchmark | N | Actual Mean % | Mechanical Mean % | Exit Alpha Δ% | Wilcoxon p | Mechanical Beats Actual? |
| --- | ---: | ---: | ---: | ---: | ---: | :---: |
| fixed_1R_2R | 2148 | +0.022% | -0.037% | +0.059% | 0.0021 | NO |
| fixed_1R_3R | 2148 | +0.022% | -0.024% | +0.046% | 0.0018 | NO |
| trailing_2pct | 2148 | +0.022% | -0.043% | +0.065% | 0.0441 | NO |
| breakeven_plus_2R | 2148 | +0.022% | -0.027% | +0.049% | 0.0498 | NO |
| fixed_median_hold | 2148 | +0.022% | -0.050% | +0.072% | 0.3822 | NO |
