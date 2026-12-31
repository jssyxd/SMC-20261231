---
strategymd: 1
part: edge
tokens: 338
---

# 4-Way Edge Decomposition & Kill-Switch Audit

- **Small-Sample Power Tier**: `TIER_2_STANDARD`
- **Entry Alpha~**: `{"evaluated_n": 200, "actual_entry_mech_exit_mean_pct": 0.0695, "stale_shift_null_mean_pct": 0.0318, "entry_alpha_delta_pct": 0.0377, "stale_shift_p_value": 0.3267, "e_ratio": 1.357}`
- **Sizing Alpha~**: `{"evaluated_n": 200, "spearman_size_return_rho": 0.0381, "spearman_p_value": 0.5924, "actual_weighted_return_sum": 0.5016, "equal_notional_return_sum": 0.642, "sizing_cov_delta": -0.1404, "size_permutation_p_value": 0.9361}`
- **Beta & Carry Attribution**: `{"carry_pnl_share": 0.0, "benchmark_symbol": null, "market_beta": null, "alpha_ann_pct": null}`

## Kill-Switch Red-Flag Diagnostics
- None triggered.

## Counterfactual Stop-First Exit Replay (Actual vs. Mechanical)
| Benchmark | N | Actual Mean % | Mechanical Mean % | Exit Alpha Δ% | Wilcoxon p | Mechanical Beats Actual? |
| --- | ---: | ---: | ---: | ---: | ---: | :---: |
| fixed_1R_2R | 200 | +0.449% | +0.208% | +0.240% | 0.2285 | NO |
| fixed_1R_3R | 200 | +0.449% | +0.127% | +0.322% | 0.045 | NO |
| trailing_2pct | 200 | +0.449% | +0.131% | +0.318% | 0.2053 | NO |
| breakeven_plus_2R | 200 | +0.449% | +0.128% | +0.321% | 0.0958 | NO |
| fixed_median_hold | 200 | +0.449% | +0.019% | +0.429% | 0.0005 | NO |
