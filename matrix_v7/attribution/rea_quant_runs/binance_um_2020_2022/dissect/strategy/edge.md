---
strategymd: 1
part: edge
tokens: 359
---

# 4-Way Edge Decomposition & Kill-Switch Audit

- **Small-Sample Power Tier**: `TIER_2_STANDARD`
- **Entry Alpha~**: `{"evaluated_n": 1615, "actual_entry_mech_exit_mean_pct": -0.0492, "stale_shift_null_mean_pct": -0.0164, "entry_alpha_delta_pct": -0.0328, "stale_shift_p_value": 0.8367, "e_ratio": 1.183}`
- **Sizing Alpha~**: `{"evaluated_n": 1615, "spearman_size_return_rho": 0.1673, "spearman_p_value": 0.0, "actual_weighted_return_sum": -2.2476, "equal_notional_return_sum": -5.6934, "sizing_cov_delta": 3.4457, "size_permutation_p_value": 0.3752}`
- **Beta & Carry Attribution**: `{"carry_pnl_share": -0.0, "benchmark_symbol": "BTCUSDT", "market_beta": -1.3991, "alpha_ann_pct": 399.27, "overlap_days": 1080, "r_squared": 0.0465, "alpha_daily_pct": 1.0939}`

## Kill-Switch Red-Flag Diagnostics
- None triggered.

## Counterfactual Stop-First Exit Replay (Actual vs. Mechanical)
| Benchmark | N | Actual Mean % | Mechanical Mean % | Exit Alpha Δ% | Wilcoxon p | Mechanical Beats Actual? |
| --- | ---: | ---: | ---: | ---: | ---: | :---: |
| fixed_1R_2R | 1615 | -0.048% | -0.004% | -0.044% | 0.0001 | YES |
| fixed_1R_3R | 1615 | -0.048% | -0.009% | -0.039% | 0.0 | YES |
| trailing_2pct | 1615 | -0.048% | -0.039% | -0.009% | 0.0 | YES |
| breakeven_plus_2R | 1615 | -0.048% | -0.009% | -0.039% | 0.0 | YES |
| fixed_median_hold | 1615 | -0.048% | -0.099% | +0.051% | 0.3859 | NO |
