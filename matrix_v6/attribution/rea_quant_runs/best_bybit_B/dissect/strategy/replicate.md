---
strategymd: 1
part: replicate
tokens: 529
---

# Replication Readiness, Copy-Decay, HAC-DSR & Lockbox Protocol

## Feasibility, Data Granularity & Infrastructure Barriers
- **Tier**: `LOW_RETAIL_VIABLE` (`GREEN`) | **Requires User Confirmation**: `False`
- **Recommended Next Action**: PROCEED: Retail-viable on bar-level OHLCV + funding; run `rea-quant replicate` and `diagnose-gap` on Dev.
- **Metrics Snapshot**: `{"closed_positions": 196, "excluded_truncated_positions": 0, "median_hold_sec": 28610.0, "pct_hold_lt_60s": 0.0, "maker_share": 0.4984, "market_coverage_pct": 1.0, "no_ohlcv_data": false, "venue": "canonical", "net_fee_usd": 528.9504, "total_rebate_usd": 0.0, "rebate_share_of_pnl": 0.0, "microstructure_spread_capture_unreplicable": false, "sub_bar_execution_blind_spot": false, "survivorship_warning": false}`

## Deflated Sharpe Ratio (IID + Lo 2002 HAC)
- `{"status": "OK", "T": 105, "rf_annual_pct": 4.0, "sr_native": 0.15452, "sr_ann_365": 2.952, "skewness": 1.3817, "kurtosis_raw": 4.8147, "lag1_autocorr": 0.225, "n_eff_trials": 11.0, "sr_star_hurdle": 0.15907, "dsr_iid": 0.4794, "dsr_hac": 0.4794, "dsr_conservative": 0.4794, "min_trl_iid_periods": null, "min_trl_hac_periods": null, "min_trl_periods": null, "closed_roundtrips": null, "min_roundtrips_required": 10, "insufficient_trades_guard": false, "underpowered_track_record": true}`

## Execution-Lag Copy-Decay Curve (Matched-Subset Denominator)
| Lag | Net PnL (USD) | Matched Base PnL | Retention | Evaluated N |
| ---: | ---: | ---: | ---: | ---: |
| +0s | $2,327.71 | $2,327.71 | 100.0% | 196 |
| +900s | $630.67 | $2,327.71 | 27.1% | 196 |
| +3600s | $1,208.87 | $2,327.71 | 51.9% | 196 |

## Next Lockbox Step
- Freeze specification with SHA-256 before evaluating on a virgin blind window:
  `rea-quant lockbox freeze D:\Users\da\Downloads\strategy-main (1)\strategy-main\001_smc_matrix_v2\matrix_v6_20260915\attribution\rea_quant_runs\best_bybit_B\dissect --spec D:\Users\da\Downloads\strategy-main (1)\strategy-main\001_smc_matrix_v2\matrix_v6_20260915\attribution\rea_quant_runs\best_bybit_B\dissect\strategy_spec.json`
