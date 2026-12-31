---
strategymd: 1
part: replicate
tokens: 552
---

# Replication Readiness, Copy-Decay, HAC-DSR & Lockbox Protocol

## Feasibility, Data Granularity & Infrastructure Barriers
- **Tier**: `LOW_RETAIL_VIABLE` (`GREEN`) | **Requires User Confirmation**: `False`
- **Recommended Next Action**: PROCEED: Retail-viable on bar-level OHLCV + funding; run `rea-quant replicate` and `diagnose-gap` on Dev.
- **Metrics Snapshot**: `{"closed_positions": 2148, "excluded_truncated_positions": 0, "median_hold_sec": 9600.0, "pct_hold_lt_60s": 0.0, "maker_share": 0.4988, "market_coverage_pct": 1.0, "no_ohlcv_data": false, "venue": "canonical", "net_fee_usd": 9478.8693, "total_rebate_usd": 0.0, "rebate_share_of_pnl": 0.0, "microstructure_spread_capture_unreplicable": false, "sub_bar_execution_blind_spot": false, "survivorship_warning": false}`

## Deflated Sharpe Ratio (IID + Lo 2002 HAC)
- `{"status": "OK", "T": 1456, "rf_annual_pct": 4.0, "sr_native": 0.08602, "sr_ann_365": 1.643, "skewness": 3.1792, "kurtosis_raw": 19.7784, "lag1_autocorr": -0.023, "n_eff_trials": 14.0, "sr_star_hurdle": 0.04558, "dsr_iid": 0.9615, "dsr_hac": 0.976, "dsr_conservative": 0.9615, "min_trl_iid_periods": 1260.1, "min_trl_hac_periods": 1260.1, "min_trl_periods": 1260.1, "closed_roundtrips": null, "min_roundtrips_required": 10, "insufficient_trades_guard": false, "underpowered_track_record": false}`

## Execution-Lag Copy-Decay Curve (Matched-Subset Denominator)
| Lag | Net PnL (USD) | Matched Base PnL | Retention | Evaluated N |
| ---: | ---: | ---: | ---: | ---: |
| +0s | $-7,998.00 | $-7,998.00 | 100.0% | 2148 |
| +300s | $-9,492.27 | $-7,998.00 | 118.7% | 2148 |
| +900s | $-11,790.27 | $-7,998.00 | 147.4% | 2148 |
| +3600s | $-14,300.36 | $-7,998.00 | 178.8% | 2148 |

## Next Lockbox Step
- Freeze specification with SHA-256 before evaluating on a virgin blind window:
  `rea-quant lockbox freeze D:\Users\da\Downloads\strategy-main (1)\strategy-main\001_smc_matrix_v2\matrix_v7_20260915\attribution\rea_quant_runs\binance_um_2023_2026\dissect --spec D:\Users\da\Downloads\strategy-main (1)\strategy-main\001_smc_matrix_v2\matrix_v7_20260915\attribution\rea_quant_runs\binance_um_2023_2026\dissect\strategy_spec.json`
