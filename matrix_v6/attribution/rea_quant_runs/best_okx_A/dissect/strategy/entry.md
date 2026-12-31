---
strategymd: 1
part: entry
tokens: 364
---

# Entry Observability Ceiling & Hypothesis Tournament

- **Observability Verdict**: **`OBSERVABLE`** — Strong causal separation (effective ROC-AUC=0.875, PR-Lift=5.93x, Lift@5%=6.70x, fold consistency=100%, FDR hits=12).
- **Best Purged-CV Metrics**: effective ROC-AUC=`0.8754`, PR-Lift=`5.927x`, Lift@5%=`6.704x`, FDR hits=`12`
- **Direction Sleeves Gating**: `{"LONG": {"status": "LOW_CONFIDENCE_DISABLED_IN_HARDENED", "enabled_in_hardened": false, "sample_pos": 0, "fdr_significant_features": 0, "effective_roc_auc": 0.0}, "SHORT": {"status": "OBSERVABLE_ACTIVE", "enabled_in_hardened": true, "sample_pos": 158, "fdr_significant_features": 12, "effective_roc_auc": 0.8754}}`
- **Excluded Low-Coverage Features (<50% Dev)**: `[{"feature": "funding_interval_h", "finite_coverage": 0.0, "reason": "BELOW_50PCT_DEV_COVERAGE_FLOOR"}]`

## Top Causal Entry Features (SHORT, n_pos=158, price_only_AUC=0.845)
| Feature | Cliff's δ | DCR (IQR ratio) | Entry Median | Flat Median | FDR q |
| --- | ---: | ---: | ---: | ---: | ---: |
| dist_ema20_atr | -0.521 | 0.410 | -0.870105 | 0.139084 | 0.0 |
| zscore_20 | -0.516 | 0.463 | -0.96149 | 0.203298 | 0.0 |
| donchian40_pos | -0.508 | 0.513 | 0.305685 | 0.551537 | 0.0 |
| xs_rank_ret_60 | -0.153 | 0.500 | 0.666667 | 0.666667 | 0.00086 |
| bench0_dist_ema20 | -0.480 | 0.659 | -0.002421 | 0.000281 | 0.0 |
| ret_60 | -0.400 | 1.103 | -0.010443 | 0.001548 | 0.0 |
