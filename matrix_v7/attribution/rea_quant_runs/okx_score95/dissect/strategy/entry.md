---
strategymd: 1
part: entry
tokens: 477
---

# Entry Observability Ceiling & Hypothesis Tournament

- **Observability Verdict**: **`OBSERVABLE`** — Strong causal separation (effective ROC-AUC=0.967, PR-Lift=27.95x, Lift@5%=15.80x, fold consistency=100%, FDR hits=13).
- **Best Purged-CV Metrics**: effective ROC-AUC=`0.9671`, PR-Lift=`27.945x`, Lift@5%=`15.804x`, FDR hits=`13`
- **Direction Sleeves Gating**: `{"LONG": {"status": "LOW_CONFIDENCE_DISABLED_IN_HARDENED", "enabled_in_hardened": false, "sample_pos": 0, "fdr_significant_features": 0, "effective_roc_auc": 0.0}, "SHORT": {"status": "OBSERVABLE_ACTIVE", "enabled_in_hardened": true, "sample_pos": 553, "fdr_significant_features": 13, "effective_roc_auc": 0.9671}}`
- **Excluded Low-Coverage Features (<50% Dev)**: `[{"feature": "funding_interval_h", "finite_coverage": 0.0, "reason": "BELOW_50PCT_DEV_COVERAGE_FLOOR"}]`

## Top Causal Entry Features (SHORT, n_pos=553, price_only_AUC=0.9659)
| Feature | Cliff's δ | DCR (IQR ratio) | Entry Median | Flat Median | FDR q |
| --- | ---: | ---: | ---: | ---: | ---: |
| zscore_20 | -0.879 | 0.487 | -2.3031 | 0.062102 | 0.0 |
| dist_ema20_atr | -0.841 | 0.602 | -1.945112 | 0.059636 | 0.0 |
| donchian40_pos | -0.782 | 0.287 | 0.110905 | 0.52368 | 0.0 |
| vol_surge_20 | +0.779 | 2.782 | 2.362925 | 0.743607 | 0.0 |
| bench0_dist_ema20 | -0.757 | 1.191 | -0.003141 | 7.2e-05 | 0.0 |
| ret_5 | -0.738 | 1.279 | -0.003853 | 2e-05 | 0.0 |

## Candidate Sparse Entry Rules~ (Dev Set, Laplace-Smoothed)
| Direction | Rule~ | Dev TP / Total | Recall | Smooth Lift | Score |
| :---: | --- | ---: | ---: | ---: | ---: |
| SHORT | `(zscore_20 <= -1.6805) AND (vol_surge_20 >= 1.9652)` | 241/392 | 61.5% | 16.257x | 2.1864 |
| SHORT | `(dist_ema20_atr <= -1.5872) AND (vol_surge_20 >= 1.9652)` | 219/392 | 55.9% | 16.244x | 2.0837 |
| SHORT | `zscore_20 <= -1.6805` | 317/392 | 80.9% | 8.084x | 1.8794 |
