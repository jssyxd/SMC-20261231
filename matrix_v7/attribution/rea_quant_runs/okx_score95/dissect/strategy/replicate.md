---
strategymd: 1
part: replicate
tokens: 492
---

# Replication Readiness, Copy-Decay, HAC-DSR & Lockbox Protocol

## Feasibility, Data Granularity & Infrastructure Barriers
- **Tier**: `LOW_RETAIL_VIABLE` (`GREEN`) | **Requires User Confirmation**: `False`
- **Recommended Next Action**: PROCEED: Retail-viable on bar-level OHLCV + funding; run `rea-quant replicate` and `diagnose-gap` on Dev.
- **Metrics Snapshot**: `{"closed_positions": 553, "excluded_truncated_positions": 0, "median_hold_sec": 9000.0, "pct_hold_lt_60s": 0.0, "maker_share": 0.4988, "market_coverage_pct": 1.0, "no_ohlcv_data": false, "venue": "canonical", "net_fee_usd": 2326.538, "total_rebate_usd": 0.0, "rebate_share_of_pnl": 0.0, "microstructure_spread_capture_unreplicable": false, "sub_bar_execution_blind_spot": false, "survivorship_warning": false}`

## Deflated Sharpe Ratio (IID + Lo 2002 HAC)
- `{"status": "OK", "T": 347, "rf_annual_pct": 4.0, "sr_native": 0.05031, "sr_ann_365": 0.961, "skewness": 0.9106, "kurtosis_raw": 5.0755, "lag1_autocorr": 0.0086, "n_eff_trials": 14.0, "sr_star_hurdle": 0.09346, "dsr_iid": 0.206, "dsr_hac": 0.2238, "dsr_conservative": 0.206, "min_trl_iid_periods": null, "min_trl_hac_periods": null, "min_trl_periods": null, "closed_roundtrips": null, "min_roundtrips_required": 10, "insufficient_trades_guard": false, "underpowered_track_record": true}`

## Execution-Lag Copy-Decay Curve (Matched-Subset Denominator)
| Lag | Net PnL (USD) | Matched Base PnL | Retention | Evaluated N |
| ---: | ---: | ---: | ---: | ---: |
| +0s | $1,870.85 | $1,870.85 | 100.0% | 553 |
| +300s | $35,860.38 | $1,870.85 | 1916.8% | 553 |
| +900s | $-1,457.49 | $1,870.85 | -77.9% | 553 |
| +3600s | $-28,390.68 | $1,870.85 | -1517.5% | 553 |

## Next Lockbox Step
- Freeze specification with SHA-256 before evaluating on a virgin blind window:
  `rea-quant lockbox freeze rea_quant_runs\okx_score95\dissect --spec rea_quant_runs\okx_score95\dissect\strategy_spec.json`
