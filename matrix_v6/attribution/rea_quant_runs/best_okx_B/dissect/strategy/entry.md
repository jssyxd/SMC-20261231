---
strategymd: 1
part: entry
tokens: 362
---

# Entry Observability Ceiling & Hypothesis Tournament

- **Observability Verdict**: **`OBSERVABLE`** — Strong causal separation (effective ROC-AUC=0.881, PR-Lift=6.04x, Lift@5%=6.70x, fold consistency=100%, FDR hits=15).
- **Best Purged-CV Metrics**: effective ROC-AUC=`0.8809`, PR-Lift=`6.036x`, Lift@5%=`6.698x`, FDR hits=`15`
- **Direction Sleeves Gating**: `{"LONG": {"status": "LOW_CONFIDENCE_DISABLED_IN_HARDENED", "enabled_in_hardened": false, "sample_pos": 0, "fdr_significant_features": 0, "effective_roc_auc": 0.0}, "SHORT": {"status": "OBSERVABLE_ACTIVE", "enabled_in_hardened": true, "sample_pos": 200, "fdr_significant_features": 15, "effective_roc_auc": 0.8809}}`
- **Excluded Low-Coverage Features (<50% Dev)**: `[{"feature": "funding_interval_h", "finite_coverage": 0.0, "reason": "BELOW_50PCT_DEV_COVERAGE_FLOOR"}]`

## Top Causal Entry Features (SHORT, n_pos=200, price_only_AUC=0.8583)
| Feature | Cliff's δ | DCR (IQR ratio) | Entry Median | Flat Median | FDR q |
| --- | ---: | ---: | ---: | ---: | ---: |
| ret_5 | -0.620 | 1.476 | -0.005405 | 9.2e-05 | 0.0 |
| dist_ema20_atr | -0.615 | 1.003 | -1.280283 | 0.096909 | 0.0 |
| zscore_20 | -0.582 | 0.765 | -1.514581 | 0.131639 | 0.0 |
| bench0_dist_ema20 | -0.566 | 1.571 | -0.004699 | 0.000205 | 0.0 |
| ret_60 | -0.532 | 1.166 | -0.014788 | 0.001396 | 0.0 |
| bench0_ret_24h | -0.526 | 0.987 | -0.018271 | 0.001583 | 0.0 |
