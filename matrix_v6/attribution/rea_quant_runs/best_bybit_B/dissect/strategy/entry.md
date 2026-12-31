---
strategymd: 1
part: entry
tokens: 362
---

# Entry Observability Ceiling & Hypothesis Tournament

- **Observability Verdict**: **`OBSERVABLE`** — Strong causal separation (effective ROC-AUC=0.891, PR-Lift=6.60x, Lift@5%=7.14x, fold consistency=100%, FDR hits=18).
- **Best Purged-CV Metrics**: effective ROC-AUC=`0.8906`, PR-Lift=`6.601x`, Lift@5%=`7.14x`, FDR hits=`18`
- **Direction Sleeves Gating**: `{"LONG": {"status": "LOW_CONFIDENCE_DISABLED_IN_HARDENED", "enabled_in_hardened": false, "sample_pos": 0, "fdr_significant_features": 0, "effective_roc_auc": 0.0}, "SHORT": {"status": "OBSERVABLE_ACTIVE", "enabled_in_hardened": true, "sample_pos": 196, "fdr_significant_features": 18, "effective_roc_auc": 0.8906}}`
- **Excluded Low-Coverage Features (<50% Dev)**: `[{"feature": "funding_interval_h", "finite_coverage": 0.0, "reason": "BELOW_50PCT_DEV_COVERAGE_FLOOR"}]`

## Top Causal Entry Features (SHORT, n_pos=196, price_only_AUC=0.8889)
| Feature | Cliff's δ | DCR (IQR ratio) | Entry Median | Flat Median | FDR q |
| --- | ---: | ---: | ---: | ---: | ---: |
| ret_5 | -0.687 | 1.351 | -0.006127 | 0.000111 | 0.0 |
| dist_ema20_atr | -0.663 | 0.821 | -1.583634 | 0.133557 | 0.0 |
| bench0_dist_ema20 | -0.628 | 1.568 | -0.005685 | 0.000282 | 0.0 |
| zscore_20 | -0.617 | 0.573 | -1.557799 | 0.159912 | 0.0 |
| donchian40_pos | -0.591 | 0.601 | 0.186123 | 0.557992 | 0.0 |
| ret_60 | -0.580 | 1.262 | -0.01732 | 0.002432 | 0.0 |
