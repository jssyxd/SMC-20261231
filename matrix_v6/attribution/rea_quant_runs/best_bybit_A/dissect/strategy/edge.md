---
strategymd: 1
part: edge
tokens: 358
---

# 4-Way Edge Decomposition & Kill-Switch Audit

- **Small-Sample Power Tier**: `TIER_2_STANDARD`
- **Entry Alpha~**: `{"evaluated_n": 158, "actual_entry_mech_exit_mean_pct": 0.3268, "stale_shift_null_mean_pct": 0.0144, "entry_alpha_delta_pct": 0.3124, "stale_shift_p_value": 0.004, "e_ratio": 1.842}`
- **Sizing Alpha~**: `{"evaluated_n": 158, "spearman_size_return_rho": -0.0925, "spearman_p_value": 0.2479, "actual_weighted_return_sum": 0.6163, "equal_notional_return_sum": 0.8566, "sizing_cov_delta": -0.2403, "size_permutation_p_value": 0.988}`
- **Beta & Carry Attribution**: `{"carry_pnl_share": 0.0, "benchmark_symbol": "BTCUSDT", "market_beta": -0.2528, "alpha_ann_pct": 137.34, "overlap_days": 105, "r_squared": 0.1476, "alpha_daily_pct": 0.3763}`

## Kill-Switch Red-Flag Diagnostics
- None triggered.

## Counterfactual Stop-First Exit Replay (Actual vs. Mechanical)
| Benchmark | N | Actual Mean % | Mechanical Mean % | Exit Alpha Δ% | Wilcoxon p | Mechanical Beats Actual? |
| --- | ---: | ---: | ---: | ---: | ---: | :---: |
| fixed_1R_2R | 158 | +0.508% | +0.328% | +0.180% | 0.1652 | NO |
| fixed_1R_3R | 158 | +0.508% | +0.276% | +0.232% | 0.0975 | NO |
| trailing_2pct | 158 | +0.508% | +0.172% | +0.336% | 0.0023 | NO |
| breakeven_plus_2R | 158 | +0.508% | +0.291% | +0.217% | 0.1403 | NO |
| fixed_median_hold | 158 | +0.508% | +0.277% | +0.231% | 0.0543 | NO |
