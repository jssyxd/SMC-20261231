---
strategymd: 1
part: replicate
tokens: 671
---

# Replication Readiness, Copy-Decay, HAC-DSR & Lockbox Protocol

## Feasibility, Data Granularity & Infrastructure Barriers
- **Tier**: `MEDIUM_NEEDS_TICK_DATA` (`YELLOW`) | **Requires User Confirmation**: `True`
- **Recommended Next Action**: PAUSE & ASK USER (MISSING_REQUIRED_DATA): Confirm required free market/tick data download (disk & time cost) or latency/tail-risk tolerance before proceeding to replication.
- **Metrics Snapshot**: `{"closed_positions": 19000, "excluded_truncated_positions": 0, "median_hold_sec": 26990.0, "pct_hold_lt_60s": 0.0, "maker_share": 0.4989, "market_coverage_pct": 0.0, "no_ohlcv_data": true, "venue": "canonical", "net_fee_usd": 48984.347, "total_rebate_usd": 0.0, "rebate_share_of_pnl": 0.0, "microstructure_spread_capture_unreplicable": false, "sub_bar_execution_blind_spot": false, "survivorship_warning": false}`

| Barrier | Severity | Evidence | Free Data Option | Infrastructure Requirement | User Action |
| --- | :---: | --- | --- | --- | --- |
| `MISSING_REQUIRED_DATA` | WARNING | NO_OHLCV_DATA; market_coverage_pct=0.0%<50% | rea-quant fetch-market <ledger_dir> --tf 1m --context-tfs 1h,4h,1d --include-funding --cutoff-utc <ISO> (~20-150 MB) | Complete local OHLCV + funding/mark bars aligned strictly `< cutoff_utc`. | Pause before guessing rules: fetch missing local OHLCV market data via `rea-quant fetch-market`, or ask the user to supply local market bars if venue download is blocked. |

## Deflated Sharpe Ratio (IID + Lo 2002 HAC)
- `{"status": "OK", "T": 106, "rf_annual_pct": 4.0, "sr_native": 0.10427, "sr_ann_365": 1.992, "skewness": 10.2594, "kurtosis_raw": 108.4901, "lag1_autocorr": -0.0061, "n_eff_trials": 1.0, "sr_star_hurdle": 0.0, "dsr_iid": 0.9883, "dsr_hac": 0.9903, "dsr_conservative": 0.9883, "min_trl_iid_periods": 56.4, "min_trl_hac_periods": 56.4, "min_trl_periods": 56.4, "closed_roundtrips": null, "min_roundtrips_required": 10, "insufficient_trades_guard": false, "underpowered_track_record": false}`

## Execution-Lag Copy-Decay Curve (Matched-Subset Denominator)
| Lag | Net PnL (USD) | Matched Base PnL | Retention | Evaluated N |
| ---: | ---: | ---: | ---: | ---: |
| +0s | $91,345.64 | $91,345.64 | 100.0% | 19000 |

## Next Lockbox Step
- Freeze specification with SHA-256 before evaluating on a virgin blind window:
  `rea-quant lockbox freeze D:\Users\da\Downloads\strategy-main (1)\strategy-main\001_smc_matrix_v2\matrix_v6_20260915\attribution\rea_quant_runs\all_okx_B\dissect --spec D:\Users\da\Downloads\strategy-main (1)\strategy-main\001_smc_matrix_v2\matrix_v6_20260915\attribution\rea_quant_runs\all_okx_B\dissect\strategy_spec.json`
