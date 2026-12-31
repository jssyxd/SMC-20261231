---
strategymd: 1
part: entry
tokens: 466
---

# Entry Observability Ceiling & Hypothesis Tournament

- **Observability Verdict**: **`OBSERVABLE`** — Strong causal separation (effective ROC-AUC=0.974, PR-Lift=26.29x, Lift@5%=15.79x, fold consistency=100%, FDR hits=13).
- **Best Purged-CV Metrics**: effective ROC-AUC=`0.9742`, PR-Lift=`26.291x`, Lift@5%=`15.789x`, FDR hits=`13`
- **Direction Sleeves Gating**: `{"LONG": {"status": "LOW_CONFIDENCE_DISABLED_IN_HARDENED", "enabled_in_hardened": false, "sample_pos": 0, "fdr_significant_features": 0, "effective_roc_auc": 0.0}, "SHORT": {"status": "OBSERVABLE_ACTIVE", "enabled_in_hardened": true, "sample_pos": 1615, "fdr_significant_features": 13, "effective_roc_auc": 0.9742}}`
- **Excluded Low-Coverage Features (<50% Dev)**: `[{"feature": "funding_interval_h", "finite_coverage": 0.0, "reason": "BELOW_50PCT_DEV_COVERAGE_FLOOR"}]`

## Top Causal Entry Features (SHORT, n_pos=1615, price_only_AUC=0.9678)
| Feature | Cliff's δ | DCR (IQR ratio) | Entry Median | Flat Median | FDR q |
| --- | ---: | ---: | ---: | ---: | ---: |
| zscore_20 | -0.893 | 0.463 | -2.358316 | 0.105417 | 0.0 |
| dist_ema20_atr | -0.876 | 0.653 | -1.955827 | 0.090852 | 0.0 |
| donchian40_pos | -0.803 | 0.308 | 0.118576 | 0.547453 | 0.0 |
| vol_surge_20 | +0.799 | 2.675 | 2.25915 | 0.793332 | 0.0 |
| bench0_dist_ema20 | -0.766 | 1.397 | -0.004393 | 0.000164 | 0.0 |
| ret_5 | -0.751 | 1.433 | -0.006171 | 6.3e-05 | 0.0 |

## Candidate Sparse Entry Rules~ (Dev Set, Laplace-Smoothed)
| Direction | Rule~ | Dev TP / Total | Recall | Smooth Lift | Score |
| :---: | --- | ---: | ---: | ---: | ---: |
| SHORT | `zscore_20 <= -1.6525` | 1366/1615 | 84.6% | 8.458x | 1.9636 |
| SHORT | `dist_ema20_atr <= -1.4495` | 1257/1615 | 77.8% | 7.783x | 1.8103 |
| SHORT | `donchian40_pos <= 0.16546` | 1069/1615 | 66.2% | 6.619x | 1.5376 |
