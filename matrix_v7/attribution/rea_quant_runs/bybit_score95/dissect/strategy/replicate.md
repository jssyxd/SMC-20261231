---
strategymd: 1
part: replicate
tokens: 489
---

# Replication Readiness, Copy-Decay, HAC-DSR & Lockbox Protocol

## Feasibility, Data Granularity & Infrastructure Barriers
- **Tier**: `LOW_RETAIL_VIABLE` (`GREEN`) | **Requires User Confirmation**: `False`
- **Recommended Next Action**: PROCEED: Retail-viable on bar-level OHLCV + funding; run `rea-quant replicate` and `diagnose-gap` on Dev.
- **Metrics Snapshot**: `{"closed_positions": 580, "excluded_truncated_positions": 0, "median_hold_sec": 9600.0, "pct_hold_lt_60s": 0.0, "maker_share": 0.4988, "market_coverage_pct": 1.0, "no_ohlcv_data": false, "venue": "canonical", "net_fee_usd": 2481.2617, "total_rebate_usd": 0.0, "rebate_share_of_pnl": 0.0, "microstructure_spread_capture_unreplicable": false, "sub_bar_execution_blind_spot": false, "survivorship_warning": false}`

## Deflated Sharpe Ratio (IID + Lo 2002 HAC)
- `{"status": "OK", "T": 347, "rf_annual_pct": 4.0, "sr_native": 0.05597, "sr_ann_365": 1.069, "skewness": 0.9, "kurtosis_raw": 4.9688, "lag1_autocorr": -0.0022, "n_eff_trials": 14.0, "sr_star_hurdle": 0.09346, "dsr_iid": 0.2375, "dsr_hac": 0.2387, "dsr_conservative": 0.2375, "min_trl_iid_periods": null, "min_trl_hac_periods": null, "min_trl_periods": null, "closed_roundtrips": null, "min_roundtrips_required": 10, "insufficient_trades_guard": false, "underpowered_track_record": true}`

## Execution-Lag Copy-Decay Curve (Matched-Subset Denominator)
| Lag | Net PnL (USD) | Matched Base PnL | Retention | Evaluated N |
| ---: | ---: | ---: | ---: | ---: |
| +0s | $2,118.97 | $2,118.97 | 100.0% | 580 |
| +300s | $1,251.74 | $2,118.97 | 59.1% | 580 |
| +900s | $734.66 | $2,118.97 | 34.7% | 580 |
| +3600s | $204.08 | $2,118.97 | 9.6% | 580 |

## Next Lockbox Step
- Freeze specification with SHA-256 before evaluating on a virgin blind window:
  `rea-quant lockbox freeze rea_quant_runs\bybit_score95\dissect --spec rea_quant_runs\bybit_score95\dissect\strategy_spec.json`
