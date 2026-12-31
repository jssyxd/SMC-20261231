---
strategymd: 1
part: edge
tokens: 337
---

# 4-Way Edge Decomposition & Kill-Switch Audit

- **Small-Sample Power Tier**: `TIER_2_STANDARD`
- **Entry Alpha~**: `{"evaluated_n": 553, "actual_entry_mech_exit_mean_pct": 0.029, "stale_shift_null_mean_pct": 0.0111, "entry_alpha_delta_pct": 0.018, "stale_shift_p_value": 0.2869, "e_ratio": 1.153}`
- **Sizing Alpha~**: `{"evaluated_n": 553, "spearman_size_return_rho": 0.0549, "spearman_p_value": 0.1973, "actual_weighted_return_sum": 0.8549, "equal_notional_return_sum": 1.3134, "sizing_cov_delta": -0.4585, "size_permutation_p_value": 0.992}`
- **Beta & Carry Attribution**: `{"carry_pnl_share": 0.0, "benchmark_symbol": null, "market_beta": null, "alpha_ann_pct": null}`

## Kill-Switch Red-Flag Diagnostics
- None triggered.

## Counterfactual Stop-First Exit Replay (Actual vs. Mechanical)
| Benchmark | N | Actual Mean % | Mechanical Mean % | Exit Alpha Δ% | Wilcoxon p | Mechanical Beats Actual? |
| --- | ---: | ---: | ---: | ---: | ---: | :---: |
| fixed_1R_2R | 553 | +0.196% | +0.028% | +0.169% | 0.0071 | NO |
| fixed_1R_3R | 553 | +0.196% | +0.074% | +0.122% | 0.04 | NO |
| trailing_2pct | 553 | +0.196% | +0.014% | +0.182% | 0.004 | NO |
| breakeven_plus_2R | 553 | +0.196% | +0.012% | +0.184% | 0.0064 | NO |
| fixed_median_hold | 553 | +0.196% | -0.021% | +0.217% | 0.0017 | NO |
