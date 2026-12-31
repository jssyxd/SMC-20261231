---
strategymd: 1
part: entry
tokens: 463
---

# Entry Observability Ceiling & Hypothesis Tournament

- **Observability Verdict**: **`OBSERVABLE`** — Strong causal separation (effective ROC-AUC=0.972, PR-Lift=25.37x, Lift@5%=15.87x, fold consistency=100%, FDR hits=13).
- **Best Purged-CV Metrics**: effective ROC-AUC=`0.972`, PR-Lift=`25.371x`, Lift@5%=`15.874x`, FDR hits=`13`
- **Direction Sleeves Gating**: `{"LONG": {"status": "LOW_CONFIDENCE_DISABLED_IN_HARDENED", "enabled_in_hardened": false, "sample_pos": 0, "fdr_significant_features": 0, "effective_roc_auc": 0.0}, "SHORT": {"status": "OBSERVABLE_ACTIVE", "enabled_in_hardened": true, "sample_pos": 2148, "fdr_significant_features": 13, "effective_roc_auc": 0.972}}`
- **Excluded Low-Coverage Features (<50% Dev)**: `[{"feature": "funding_interval_h", "finite_coverage": 0.0, "reason": "BELOW_50PCT_DEV_COVERAGE_FLOOR"}]`

## Top Causal Entry Features (SHORT, n_pos=2148, price_only_AUC=0.9702)
| Feature | Cliff's δ | DCR (IQR ratio) | Entry Median | Flat Median | FDR q |
| --- | ---: | ---: | ---: | ---: | ---: |
| zscore_20 | -0.886 | 0.451 | -2.2833 | 0.09234 | 0.0 |
| dist_ema20_atr | -0.852 | 0.587 | -1.913144 | 0.083627 | 0.0 |
| vol_surge_20 | +0.781 | 2.381 | 2.301808 | 0.766086 | 0.0 |
| donchian40_pos | -0.776 | 0.335 | 0.115702 | 0.537273 | 0.0 |
| bench0_dist_ema20 | -0.737 | 1.149 | -0.002683 | 0.0001 | 0.0 |
| ret_5 | -0.734 | 1.263 | -0.003628 | 4.3e-05 | 0.0 |

## Candidate Sparse Entry Rules~ (Dev Set, Laplace-Smoothed)
| Direction | Rule~ | Dev TP / Total | Recall | Smooth Lift | Score |
| :---: | --- | ---: | ---: | ---: | ---: |
| SHORT | `zscore_20 <= -1.6525` | 818/1013 | 80.8% | 8.075x | 1.877 |
| SHORT | `dist_ema20_atr <= -1.4495` | 760/1013 | 75.0% | 7.502x | 1.7455 |
| SHORT | `donchian40_pos <= 0.16546` | 655/1013 | 64.7% | 6.466x | 1.5009 |
