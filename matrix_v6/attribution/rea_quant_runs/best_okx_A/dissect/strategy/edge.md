---
strategymd: 1
part: edge
tokens: 338
---

# 4-Way Edge Decomposition & Kill-Switch Audit

- **Small-Sample Power Tier**: `TIER_2_STANDARD`
- **Entry Alpha~**: `{"evaluated_n": 158, "actual_entry_mech_exit_mean_pct": 0.224, "stale_shift_null_mean_pct": 0.0128, "entry_alpha_delta_pct": 0.2113, "stale_shift_p_value": 0.004, "e_ratio": 1.507}`
- **Sizing Alpha~**: `{"evaluated_n": 158, "spearman_size_return_rho": -0.0612, "spearman_p_value": 0.445, "actual_weighted_return_sum": 0.5965, "equal_notional_return_sum": 0.8081, "sizing_cov_delta": -0.2116, "size_permutation_p_value": 0.992}`
- **Beta & Carry Attribution**: `{"carry_pnl_share": 0.0, "benchmark_symbol": null, "market_beta": null, "alpha_ann_pct": null}`

## Kill-Switch Red-Flag Diagnostics
- None triggered.

## Counterfactual Stop-First Exit Replay (Actual vs. Mechanical)
| Benchmark | N | Actual Mean % | Mechanical Mean % | Exit Alpha Δ% | Wilcoxon p | Mechanical Beats Actual? |
| --- | ---: | ---: | ---: | ---: | ---: | :---: |
| fixed_1R_2R | 158 | +0.497% | +0.133% | +0.365% | 0.0018 | NO |
| fixed_1R_3R | 158 | +0.497% | +0.201% | +0.297% | 0.0198 | NO |
| trailing_2pct | 158 | +0.497% | +0.066% | +0.432% | 0.0001 | NO |
| breakeven_plus_2R | 158 | +0.497% | +0.130% | +0.367% | 0.0106 | NO |
| fixed_median_hold | 158 | +0.497% | +0.174% | +0.323% | 0.0035 | NO |
