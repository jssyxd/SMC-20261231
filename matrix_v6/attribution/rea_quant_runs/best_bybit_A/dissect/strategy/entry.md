---
strategymd: 1
part: entry
tokens: 364
---

# Entry Observability Ceiling & Hypothesis Tournament

- **Observability Verdict**: **`OBSERVABLE`** — Strong causal separation (effective ROC-AUC=0.864, PR-Lift=5.54x, Lift@5%=5.44x, fold consistency=100%, FDR hits=12).
- **Best Purged-CV Metrics**: effective ROC-AUC=`0.8644`, PR-Lift=`5.535x`, Lift@5%=`5.443x`, FDR hits=`12`
- **Direction Sleeves Gating**: `{"LONG": {"status": "LOW_CONFIDENCE_DISABLED_IN_HARDENED", "enabled_in_hardened": false, "sample_pos": 0, "fdr_significant_features": 0, "effective_roc_auc": 0.0}, "SHORT": {"status": "OBSERVABLE_ACTIVE", "enabled_in_hardened": true, "sample_pos": 158, "fdr_significant_features": 12, "effective_roc_auc": 0.8644}}`
- **Excluded Low-Coverage Features (<50% Dev)**: `[{"feature": "funding_interval_h", "finite_coverage": 0.0, "reason": "BELOW_50PCT_DEV_COVERAGE_FLOOR"}]`

## Top Causal Entry Features (SHORT, n_pos=158, price_only_AUC=0.8461)
| Feature | Cliff's δ | DCR (IQR ratio) | Entry Median | Flat Median | FDR q |
| --- | ---: | ---: | ---: | ---: | ---: |
| dist_ema20_atr | -0.520 | 0.517 | -0.881801 | 0.12024 | 0.0 |
| zscore_20 | -0.514 | 0.481 | -0.979278 | 0.167895 | 0.0 |
| xs_rank_ret_60 | -0.106 | 0.500 | 0.666667 | 0.666667 | 0.02224 |
| donchian40_pos | -0.479 | 0.562 | 0.291477 | 0.546429 | 0.0 |
| bench0_dist_ema20 | -0.468 | 0.661 | -0.002455 | 0.000245 | 0.0 |
| ret_15 | -0.346 | 0.596 | -0.003272 | 0.0006 | 0.0 |
