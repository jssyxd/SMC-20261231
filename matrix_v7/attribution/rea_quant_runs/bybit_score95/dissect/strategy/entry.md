---
strategymd: 1
part: entry
tokens: 476
---

# Entry Observability Ceiling & Hypothesis Tournament

- **Observability Verdict**: **`OBSERVABLE`** — Strong causal separation (effective ROC-AUC=0.963, PR-Lift=25.62x, Lift@5%=14.86x, fold consistency=100%, FDR hits=13).
- **Best Purged-CV Metrics**: effective ROC-AUC=`0.9625`, PR-Lift=`25.621x`, Lift@5%=`14.862x`, FDR hits=`13`
- **Direction Sleeves Gating**: `{"LONG": {"status": "LOW_CONFIDENCE_DISABLED_IN_HARDENED", "enabled_in_hardened": false, "sample_pos": 0, "fdr_significant_features": 0, "effective_roc_auc": 0.0}, "SHORT": {"status": "OBSERVABLE_ACTIVE", "enabled_in_hardened": true, "sample_pos": 580, "fdr_significant_features": 13, "effective_roc_auc": 0.9625}}`
- **Excluded Low-Coverage Features (<50% Dev)**: `[{"feature": "funding_interval_h", "finite_coverage": 0.0, "reason": "BELOW_50PCT_DEV_COVERAGE_FLOOR"}]`

## Top Causal Entry Features (SHORT, n_pos=580, price_only_AUC=0.9592)
| Feature | Cliff's δ | DCR (IQR ratio) | Entry Median | Flat Median | FDR q |
| --- | ---: | ---: | ---: | ---: | ---: |
| zscore_20 | -0.855 | 0.504 | -2.267391 | 0.064431 | 0.0 |
| dist_ema20_atr | -0.822 | 0.597 | -1.861849 | 0.060851 | 0.0 |
| donchian40_pos | -0.749 | 0.332 | 0.12568 | 0.525058 | 0.0 |
| vol_surge_20 | +0.749 | 2.779 | 2.372593 | 0.712648 | 0.0 |
| bench0_dist_ema20 | -0.734 | 1.145 | -0.003014 | 7.4e-05 | 0.0 |
| ret_5 | -0.717 | 1.320 | -0.003686 | 2.1e-05 | 0.0 |

## Candidate Sparse Entry Rules~ (Dev Set, Laplace-Smoothed)
| Direction | Rule~ | Dev TP / Total | Recall | Smooth Lift | Score |
| :---: | --- | ---: | ---: | ---: | ---: |
| SHORT | `(zscore_20 <= -1.681) AND (vol_surge_20 >= 2.049)` | 225/406 | 55.4% | 15.491x | 2.04 |
| SHORT | `(dist_ema20_atr <= -1.5635) AND (vol_surge_20 >= 2.049)` | 214/406 | 52.7% | 16.259x | 2.0246 |
| SHORT | `zscore_20 <= -1.681` | 313/406 | 77.1% | 7.707x | 1.793 |
