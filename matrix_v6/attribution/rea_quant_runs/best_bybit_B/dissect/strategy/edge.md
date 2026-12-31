---
strategymd: 1
part: edge
tokens: 356
---

# 4-Way Edge Decomposition & Kill-Switch Audit

- **Small-Sample Power Tier**: `TIER_2_STANDARD`
- **Entry Alpha~**: `{"evaluated_n": 196, "actual_entry_mech_exit_mean_pct": 0.1171, "stale_shift_null_mean_pct": 0.047, "entry_alpha_delta_pct": 0.0701, "stale_shift_p_value": 0.2709, "e_ratio": 1.307}`
- **Sizing Alpha~**: `{"evaluated_n": 196, "spearman_size_return_rho": 0.1171, "spearman_p_value": 0.1022, "actual_weighted_return_sum": 0.5156, "equal_notional_return_sum": 0.4926, "sizing_cov_delta": 0.023, "size_permutation_p_value": 0.4232}`
- **Beta & Carry Attribution**: `{"carry_pnl_share": 0.0, "benchmark_symbol": "BTCUSDT", "market_beta": -0.5071, "alpha_ann_pct": 70.36, "overlap_days": 105, "r_squared": 0.3786, "alpha_daily_pct": 0.1928}`

## Kill-Switch Red-Flag Diagnostics
- None triggered.

## Counterfactual Stop-First Exit Replay (Actual vs. Mechanical)
| Benchmark | N | Actual Mean % | Mechanical Mean % | Exit Alpha Δ% | Wilcoxon p | Mechanical Beats Actual? |
| --- | ---: | ---: | ---: | ---: | ---: | :---: |
| fixed_1R_2R | 196 | +0.350% | +0.174% | +0.176% | 0.5663 | NO |
| fixed_1R_3R | 196 | +0.350% | +0.191% | +0.160% | 0.6901 | NO |
| trailing_2pct | 196 | +0.350% | +0.099% | +0.251% | 0.38 | NO |
| breakeven_plus_2R | 196 | +0.350% | +0.137% | +0.213% | 0.6372 | NO |
| fixed_median_hold | 196 | +0.350% | +0.067% | +0.283% | 0.0629 | NO |
