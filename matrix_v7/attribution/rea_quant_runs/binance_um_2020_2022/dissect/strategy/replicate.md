---
strategymd: 1
part: replicate
tokens: 551
---

# Replication Readiness, Copy-Decay, HAC-DSR & Lockbox Protocol

## Feasibility, Data Granularity & Infrastructure Barriers
- **Tier**: `LOW_RETAIL_VIABLE` (`GREEN`) | **Requires User Confirmation**: `False`
- **Recommended Next Action**: PROCEED: Retail-viable on bar-level OHLCV + funding; run `rea-quant replicate` and `diagnose-gap` on Dev.
- **Metrics Snapshot**: `{"closed_positions": 1615, "excluded_truncated_positions": 0, "median_hold_sec": 9600.0, "pct_hold_lt_60s": 0.0, "maker_share": 0.4982, "market_coverage_pct": 1.0, "no_ohlcv_data": false, "venue": "canonical", "net_fee_usd": 5181.5332, "total_rebate_usd": 0.0, "rebate_share_of_pnl": 0.0, "microstructure_spread_capture_unreplicable": false, "sub_bar_execution_blind_spot": false, "survivorship_warning": false}`

## Deflated Sharpe Ratio (IID + Lo 2002 HAC)
- `{"status": "OK", "T": 1080, "rf_annual_pct": 4.0, "sr_native": 0.03534, "sr_ann_365": 0.675, "skewness": 8.9652, "kurtosis_raw": 145.3159, "lag1_autocorr": -0.024, "n_eff_trials": 14.0, "sr_star_hurdle": 0.05292, "dsr_iid": 0.2493, "dsr_hac": 0.2464, "dsr_conservative": 0.2464, "min_trl_iid_periods": null, "min_trl_hac_periods": null, "min_trl_periods": null, "closed_roundtrips": null, "min_roundtrips_required": 10, "insufficient_trades_guard": false, "underpowered_track_record": true}`

## Execution-Lag Copy-Decay Curve (Matched-Subset Denominator)
| Lag | Net PnL (USD) | Matched Base PnL | Retention | Evaluated N |
| ---: | ---: | ---: | ---: | ---: |
| +0s | $-7,324.73 | $-7,324.73 | 100.0% | 1615 |
| +300s | $-9,292.95 | $-7,324.73 | 126.9% | 1615 |
| +900s | $-10,673.96 | $-7,324.73 | 145.7% | 1615 |
| +3600s | $-10,218.84 | $-7,324.73 | 139.5% | 1615 |

## Next Lockbox Step
- Freeze specification with SHA-256 before evaluating on a virgin blind window:
  `rea-quant lockbox freeze D:\Users\da\Downloads\strategy-main (1)\strategy-main\001_smc_matrix_v2\matrix_v7_20260915\attribution\rea_quant_runs\binance_um_2020_2022\dissect --spec D:\Users\da\Downloads\strategy-main (1)\strategy-main\001_smc_matrix_v2\matrix_v7_20260915\attribution\rea_quant_runs\binance_um_2020_2022\dissect\strategy_spec.json`
