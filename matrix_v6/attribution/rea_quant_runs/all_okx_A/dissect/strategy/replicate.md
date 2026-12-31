---
strategymd: 1
part: replicate
tokens: 670
---

# Replication Readiness, Copy-Decay, HAC-DSR & Lockbox Protocol

## Feasibility, Data Granularity & Infrastructure Barriers
- **Tier**: `MEDIUM_NEEDS_TICK_DATA` (`YELLOW`) | **Requires User Confirmation**: `True`
- **Recommended Next Action**: PAUSE & ASK USER (MISSING_REQUIRED_DATA): Confirm required free market/tick data download (disk & time cost) or latency/tail-risk tolerance before proceeding to replication.
- **Metrics Snapshot**: `{"closed_positions": 19000, "excluded_truncated_positions": 0, "median_hold_sec": 6890.0, "pct_hold_lt_60s": 0.0002, "maker_share": 0.499, "market_coverage_pct": 0.0, "no_ohlcv_data": true, "venue": "canonical", "net_fee_usd": 74748.4856, "total_rebate_usd": 0.0, "rebate_share_of_pnl": 0.0, "microstructure_spread_capture_unreplicable": false, "sub_bar_execution_blind_spot": false, "survivorship_warning": false}`

| Barrier | Severity | Evidence | Free Data Option | Infrastructure Requirement | User Action |
| --- | :---: | --- | --- | --- | --- |
| `MISSING_REQUIRED_DATA` | WARNING | NO_OHLCV_DATA; market_coverage_pct=0.0%<50% | rea-quant fetch-market <ledger_dir> --tf 1m --context-tfs 1h,4h,1d --include-funding --cutoff-utc <ISO> (~20-150 MB) | Complete local OHLCV + funding/mark bars aligned strictly `< cutoff_utc`. | Pause before guessing rules: fetch missing local OHLCV market data via `rea-quant fetch-market`, or ask the user to supply local market bars if venue download is blocked. |

## Deflated Sharpe Ratio (IID + Lo 2002 HAC)
- `{"status": "OK", "T": 106, "rf_annual_pct": 4.0, "sr_native": 0.20712, "sr_ann_365": 3.957, "skewness": 5.0196, "kurtosis_raw": 28.1567, "lag1_autocorr": -0.0007, "n_eff_trials": 1.0, "sr_star_hurdle": 0.0, "dsr_iid": 1.0, "dsr_hac": 1.0, "dsr_conservative": 1.0, "min_trl_iid_periods": 16.9, "min_trl_hac_periods": 16.9, "min_trl_periods": 16.9, "closed_roundtrips": null, "min_roundtrips_required": 10, "insufficient_trades_guard": false, "underpowered_track_record": false}`

## Execution-Lag Copy-Decay Curve (Matched-Subset Denominator)
| Lag | Net PnL (USD) | Matched Base PnL | Retention | Evaluated N |
| ---: | ---: | ---: | ---: | ---: |
| +0s | $-12,960.93 | $-12,960.93 | 100.0% | 19000 |

## Next Lockbox Step
- Freeze specification with SHA-256 before evaluating on a virgin blind window:
  `rea-quant lockbox freeze D:\Users\da\Downloads\strategy-main (1)\strategy-main\001_smc_matrix_v2\matrix_v6_20260915\attribution\rea_quant_runs\all_okx_A\dissect --spec D:\Users\da\Downloads\strategy-main (1)\strategy-main\001_smc_matrix_v2\matrix_v6_20260915\attribution\rea_quant_runs\all_okx_A\dissect\strategy_spec.json`
