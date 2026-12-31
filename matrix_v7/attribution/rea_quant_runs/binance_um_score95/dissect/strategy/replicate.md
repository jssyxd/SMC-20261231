---
strategymd: 1
part: replicate
tokens: 552
---

# Replication Readiness, Copy-Decay, HAC-DSR & Lockbox Protocol

## Feasibility, Data Granularity & Infrastructure Barriers
- **Tier**: `LOW_RETAIL_VIABLE` (`GREEN`) | **Requires User Confirmation**: `False`
- **Recommended Next Action**: PROCEED: Retail-viable on bar-level OHLCV + funding; run `rea-quant replicate` and `diagnose-gap` on Dev.
- **Metrics Snapshot**: `{"closed_positions": 3763, "excluded_truncated_positions": 0, "median_hold_sec": 9600.0, "pct_hold_lt_60s": 0.0, "maker_share": 0.4987, "market_coverage_pct": 1.0, "no_ohlcv_data": false, "venue": "canonical", "net_fee_usd": 14660.4025, "total_rebate_usd": 0.0, "rebate_share_of_pnl": 0.0, "microstructure_spread_capture_unreplicable": false, "sub_bar_execution_blind_spot": false, "survivorship_warning": false}`

## Deflated Sharpe Ratio (IID + Lo 2002 HAC)
- `{"status": "OK", "T": 2537, "rf_annual_pct": 4.0, "sr_native": 0.09643, "sr_ann_365": 1.842, "skewness": 4.1276, "kurtosis_raw": 36.8432, "lag1_autocorr": -0.0366, "n_eff_trials": 14.0, "sr_star_hurdle": 0.03452, "dsr_iid": 0.9999, "dsr_hac": 1.0, "dsr_conservative": 0.9999, "min_trl_iid_periods": 484.8, "min_trl_hac_periods": 484.8, "min_trl_periods": 484.8, "closed_roundtrips": null, "min_roundtrips_required": 10, "insufficient_trades_guard": false, "underpowered_track_record": false}`

## Execution-Lag Copy-Decay Curve (Matched-Subset Denominator)
| Lag | Net PnL (USD) | Matched Base PnL | Retention | Evaluated N |
| ---: | ---: | ---: | ---: | ---: |
| +0s | $-15,322.72 | $-15,322.72 | 100.0% | 3763 |
| +300s | $-18,785.22 | $-15,322.72 | 122.6% | 3763 |
| +900s | $-22,464.23 | $-15,322.72 | 146.6% | 3763 |
| +3600s | $-24,519.20 | $-15,322.72 | 160.0% | 3763 |

## Next Lockbox Step
- Freeze specification with SHA-256 before evaluating on a virgin blind window:
  `rea-quant lockbox freeze D:\Users\da\Downloads\strategy-main (1)\strategy-main\001_smc_matrix_v2\matrix_v7_20260915\attribution\rea_quant_runs\binance_um_score95\dissect --spec D:\Users\da\Downloads\strategy-main (1)\strategy-main\001_smc_matrix_v2\matrix_v7_20260915\attribution\rea_quant_runs\binance_um_score95\dissect\strategy_spec.json`
