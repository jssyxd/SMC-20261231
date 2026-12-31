---
strategymd: 1
part: edge
tokens: 358
---

# 4-Way Edge Decomposition & Kill-Switch Audit

- **Small-Sample Power Tier**: `TIER_2_STANDARD`
- **Entry Alpha~**: `{"evaluated_n": 580, "actual_entry_mech_exit_mean_pct": -0.0277, "stale_shift_null_mean_pct": 0.0139, "entry_alpha_delta_pct": -0.0416, "stale_shift_p_value": 0.8327, "e_ratio": 1.095}`
- **Sizing Alpha~**: `{"evaluated_n": 580, "spearman_size_return_rho": 0.0885, "spearman_p_value": 0.0331, "actual_weighted_return_sum": 0.8887, "equal_notional_return_sum": 1.2418, "sizing_cov_delta": -0.3532, "size_permutation_p_value": 0.9701}`
- **Beta & Carry Attribution**: `{"carry_pnl_share": 0.0, "benchmark_symbol": "BTCUSDT", "market_beta": -0.3255, "alpha_ann_pct": 25.44, "overlap_days": 347, "r_squared": 0.1886, "alpha_daily_pct": 0.0697}`

## Kill-Switch Red-Flag Diagnostics
- None triggered.

## Counterfactual Stop-First Exit Replay (Actual vs. Mechanical)
| Benchmark | N | Actual Mean % | Mechanical Mean % | Exit Alpha Δ% | Wilcoxon p | Mechanical Beats Actual? |
| --- | ---: | ---: | ---: | ---: | ---: | :---: |
| fixed_1R_2R | 580 | +0.186% | -0.004% | +0.190% | 0.0005 | NO |
| fixed_1R_3R | 580 | +0.186% | +0.024% | +0.162% | 0.0018 | NO |
| trailing_2pct | 580 | +0.186% | -0.010% | +0.196% | 0.0018 | NO |
| breakeven_plus_2R | 580 | +0.186% | -0.012% | +0.198% | 0.0011 | NO |
| fixed_median_hold | 580 | +0.186% | -0.078% | +0.264% | 0.0003 | NO |
