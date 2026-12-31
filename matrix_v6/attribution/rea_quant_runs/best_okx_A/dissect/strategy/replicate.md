---
strategymd: 1
part: replicate
tokens: 532
---

# Replication Readiness, Copy-Decay, HAC-DSR & Lockbox Protocol

## Feasibility, Data Granularity & Infrastructure Barriers
- **Tier**: `LOW_RETAIL_VIABLE` (`GREEN`) | **Requires User Confirmation**: `False`
- **Recommended Next Action**: PROCEED: Retail-viable on bar-level OHLCV + funding; run `rea-quant replicate` and `diagnose-gap` on Dev.
- **Metrics Snapshot**: `{"closed_positions": 158, "excluded_truncated_positions": 0, "median_hold_sec": 9000.0, "pct_hold_lt_60s": 0.0, "maker_share": 0.4992, "market_coverage_pct": 1.0, "no_ohlcv_data": false, "venue": "canonical", "net_fee_usd": 637.0003, "total_rebate_usd": 0.0, "rebate_share_of_pnl": 0.0, "microstructure_spread_capture_unreplicable": false, "sub_bar_execution_blind_spot": false, "survivorship_warning": false}`

## Deflated Sharpe Ratio (IID + Lo 2002 HAC)
- `{"status": "OK", "T": 105, "rf_annual_pct": 4.0, "sr_native": 0.23965, "sr_ann_365": 4.579, "skewness": 0.6049, "kurtosis_raw": 3.4079, "lag1_autocorr": -0.0147, "n_eff_trials": 11.0, "sr_star_hurdle": 0.15907, "dsr_iid": 0.8082, "dsr_hac": 0.8177, "dsr_conservative": 0.8082, "min_trl_iid_periods": 371.6, "min_trl_hac_periods": 371.6, "min_trl_periods": 371.6, "closed_roundtrips": null, "min_roundtrips_required": 10, "insufficient_trades_guard": false, "underpowered_track_record": true}`

## Execution-Lag Copy-Decay Curve (Matched-Subset Denominator)
| Lag | Net PnL (USD) | Matched Base PnL | Retention | Evaluated N |
| ---: | ---: | ---: | ---: | ---: |
| +0s | $2,957.93 | $2,957.93 | 100.0% | 158 |
| +900s | $159,197.69 | $2,957.93 | 5382.1% | 158 |
| +3600s | $153,593.97 | $2,957.93 | 5192.6% | 158 |

## Next Lockbox Step
- Freeze specification with SHA-256 before evaluating on a virgin blind window:
  `rea-quant lockbox freeze D:\Users\da\Downloads\strategy-main (1)\strategy-main\001_smc_matrix_v2\matrix_v6_20260915\attribution\rea_quant_runs\best_okx_A\dissect --spec D:\Users\da\Downloads\strategy-main (1)\strategy-main\001_smc_matrix_v2\matrix_v6_20260915\attribution\rea_quant_runs\best_okx_A\dissect\strategy_spec.json`
