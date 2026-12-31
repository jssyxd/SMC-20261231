---
strategymd: 1
part: edge
tokens: 360
---

# 4-Way Edge Decomposition & Kill-Switch Audit

- **Small-Sample Power Tier**: `TIER_2_STANDARD`
- **Entry Alpha~**: `{"evaluated_n": 3763, "actual_entry_mech_exit_mean_pct": -0.0213, "stale_shift_null_mean_pct": -0.0168, "entry_alpha_delta_pct": -0.0044, "stale_shift_p_value": 0.5737, "e_ratio": 1.188}`
- **Sizing Alpha~**: `{"evaluated_n": 3763, "spearman_size_return_rho": 0.1725, "spearman_p_value": 0.0, "actual_weighted_return_sum": 3.4754, "equal_notional_return_sum": -5.3348, "sizing_cov_delta": 8.8102, "size_permutation_p_value": 0.3273}`
- **Beta & Carry Attribution**: `{"carry_pnl_share": -0.0, "benchmark_symbol": "BTCUSDT", "market_beta": -2.5344, "alpha_ann_pct": 1229.6, "overlap_days": 2537, "r_squared": 0.0638, "alpha_daily_pct": 3.3688}`

## Kill-Switch Red-Flag Diagnostics
- None triggered.

## Counterfactual Stop-First Exit Replay (Actual vs. Mechanical)
| Benchmark | N | Actual Mean % | Mechanical Mean % | Exit Alpha Δ% | Wilcoxon p | Mechanical Beats Actual? |
| --- | ---: | ---: | ---: | ---: | ---: | :---: |
| fixed_1R_2R | 3763 | -0.008% | -0.023% | +0.015% | 0.6568 | NO |
| fixed_1R_3R | 3763 | -0.008% | -0.017% | +0.009% | 0.1206 | NO |
| trailing_2pct | 3763 | -0.008% | -0.041% | +0.033% | 0.0056 | NO |
| breakeven_plus_2R | 3763 | -0.008% | -0.019% | +0.011% | 0.0598 | NO |
| fixed_median_hold | 3763 | -0.008% | -0.071% | +0.063% | 0.9529 | NO |
