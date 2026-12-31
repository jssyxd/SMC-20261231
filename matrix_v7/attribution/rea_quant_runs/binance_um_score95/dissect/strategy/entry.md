---
strategymd: 1
part: entry
tokens: 464
---

# Entry Observability Ceiling & Hypothesis Tournament

- **Observability Verdict**: **`OBSERVABLE`** — Strong causal separation (effective ROC-AUC=0.972, PR-Lift=20.31x, Lift@5%=15.06x, fold consistency=100%, FDR hits=13).
- **Best Purged-CV Metrics**: effective ROC-AUC=`0.9723`, PR-Lift=`20.313x`, Lift@5%=`15.056x`, FDR hits=`13`
- **Direction Sleeves Gating**: `{"LONG": {"status": "LOW_CONFIDENCE_DISABLED_IN_HARDENED", "enabled_in_hardened": false, "sample_pos": 0, "fdr_significant_features": 0, "effective_roc_auc": 0.0}, "SHORT": {"status": "OBSERVABLE_ACTIVE", "enabled_in_hardened": true, "sample_pos": 3763, "fdr_significant_features": 13, "effective_roc_auc": 0.9723}}`
- **Excluded Low-Coverage Features (<50% Dev)**: `[{"feature": "funding_interval_h", "finite_coverage": 0.0, "reason": "BELOW_50PCT_DEV_COVERAGE_FLOOR"}]`

## Top Causal Entry Features (SHORT, n_pos=3763, price_only_AUC=0.9669)
| Feature | Cliff's δ | DCR (IQR ratio) | Entry Median | Flat Median | FDR q |
| --- | ---: | ---: | ---: | ---: | ---: |
| zscore_20 | -0.889 | 0.458 | -2.317155 | 0.098035 | 0.0 |
| dist_ema20_atr | -0.862 | 0.606 | -1.936561 | 0.085932 | 0.0 |
| vol_surge_20 | +0.789 | 2.483 | 2.280514 | 0.778307 | 0.0 |
| donchian40_pos | -0.788 | 0.324 | 0.116674 | 0.54169 | 0.0 |
| bench0_dist_ema20 | -0.746 | 1.329 | -0.00329 | 0.00012 | 0.0 |
| ret_5 | -0.736 | 1.470 | -0.004482 | 5.1e-05 | 0.0 |

## Candidate Sparse Entry Rules~ (Dev Set, Laplace-Smoothed)
| Direction | Rule~ | Dev TP / Total | Recall | Smooth Lift | Score |
| :---: | --- | ---: | ---: | ---: | ---: |
| SHORT | `zscore_20 <= -1.6525` | 2184/2628 | 83.1% | 8.31x | 1.9303 |
| SHORT | `dist_ema20_atr <= -1.4495` | 2017/2628 | 76.8% | 7.675x | 1.7854 |
| SHORT | `donchian40_pos <= 0.16546` | 1724/2628 | 65.6% | 6.56x | 1.5235 |
