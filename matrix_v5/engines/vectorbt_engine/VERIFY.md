# Matrix v5 vectorbt engine - verification report

Generated: 2026-12-30T18:38:54.079893+00:00  
Self-check runtime: 3.1s  
Overall: **PASS** (90/90 checks)

## Run summary

- Governance gate at run time: 24/24 v5 datasets PASS (2 exchange x 3 symbol x {5m base, 60m, 2h, 4h}), 6/6 `fine_ref_v3` PASS, `session_warmup_audit.json` 252/252 entries with `warmup_bars >= 200` (min 219) and `slice_bars > 0` (0 problems).
- Full matrix run: `python run_vectorbt_matrix.py --exchange both --workers 7` -> 16,128 slice-config backtests (8,064 rows per exchange), 45.6s wall total (okx 18.5s, bybit 18.2s, 7 workers). Resumable parts under `results/vectorbt/{exchange}/summary_parts/` and `trades/`.
- Self-check: `python self_check.py` -> 3.1s, 90/90 PASS (writes this report and `verify_summary.json`).
- In-run `vbt.Portfolio` reconciliation (every config with fills, `vbt_exec.py`): max |ledger final_equity - vbt final_equity| <= 4.92e-7 USDT across all 14 slices; per-trade vbt gross PnL/fees matched the ledger.
- Implementation notes: v4 state machine/feature/fees/10s fill logic copied unchanged; v5 changes only the timeframe set to {60m, 2h, 4h} (`TF_MS` 3,600,000 / 7,200,000 / 14,400,000; sharpe annualization uses the same tf_ms), the data root (`smc_matrix_v5`), and the full 2026 NYSE holiday set (10 dates, superseding v4's 4) in `sessions.py` and `self_check.py`. 1,152 configs per exchange per slice.
- Provenance: per exchange 9 v5 strategy datasets (3 symbols x 3 timeframes) + 3 v3 10s fine refs = 12 entries; across both exchanges all 24 manifest datasets (18 strategy + 6 fine) are covered, with path/rows/sha256/governance_status and per-slice fed/consumed counts matching the manifest and files.
- Discrepancies: none. All checks in the table below passed; 0 cap violations, 0 exit_px mismatches, 0 nulls/dups/missing keys, 0 cross-session warmup violations.

## Per-exchange totals

| exchange | summary rows | trades closed | signals | orders | fills | open @end | gross pnl | fees | net realized | 10s rows examined | max concurrent (closed) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| okx | 8064 | 32480 | 49584 | 41454 | 67708 | 2748 | 134665.83 | 71073.91 | 64706.55 | 3477673 | 2 |
| bybit | 8064 | 32016 | 48610 | 40620 | 66600 | 2568 | 217661.04 | 75950.13 | 142808.04 | 3463190 | 2 |

## Checks

| check | result | detail |
|---|---|---|
| okx: summary columns exact | PASS | 29 cols |
| okx: summary rows == 8064 | PASS | 8064 |
| okx: exchange/engine labels | PASS | ok |
| okx: no duplicate keys | PASS | unique=True |
| okx: complete cartesian coverage | PASS | 8064/8064 |
| okx: summary nulls == 0 | PASS | 0 |
| okx: min_score/int/timeframe domains | PASS | ok |
| okx: trades columns exact | PASS | 18 cols |
| okx: trades nulls == 0 | PASS | 0 |
| okx: trade side/reason/symbol domains | PASS | ok |
| okx: trades keys subset of summary keys | PASS | ok |
| okx: n_trades_closed == trades count | PASS | max diff 0.0 |
| okx: gross_pnl == sum(trades.gross_pnl) | PASS | max diff 3.411e-13 |
| okx: net_pnl_realized == sum(trades.net_pnl) | PASS | max diff 2.274e-13 |
| okx: fees == closed fees + open entry fees (>=0) | PASS | negative residuals=0; min=-4.263e-14 |
| okx: n_open==0 => fees == trades fees | PASS | violations=0 |
| okx: n_fills == 2*closed + open | PASS | violations=0 |
| okx: n_orders >= entries (closed+open) | PASS | violations=0 |
| okx: n_signals >= n_orders | PASS | violations=0 |
| okx: n_open_positions <= max_positions | PASS | violations=0 |
| okx: total_net_pnl == final_equity-5000 | PASS | max 0.000e+00 |
| okx: return_pct == total_net_pnl/50 | PASS | max 0.000e+00 |
| okx: max_drawdown_pct <= 0 | PASS | max=0.000000 |
| okx: win_rate recompute | PASS | max 0.000e+00 |
| okx: profit_factor recompute | PASS | max 1.776e-15 |
| okx: concurrent closed positions <= max_positions | PASS | violations=0; max_concurrent_seen=2 |
| okx: same-symbol positions non-overlapping | PASS | violations=0 |
| okx: exit_ts > entry_ts | PASS | violations=0 |
| okx: reason matches side (SL/TP sanity) | PASS | ok |
| okx: entry_px/exit_px on tick grid | PASS | entry 1.16e-10, exit 1.16e-10 |
| okx: qty on step grid & >= min & <= cap | PASS | grid 0.00e+00, max_qty=500.0 |
| okx: exit_ts exists in strategy dataset | PASS | missing=0 |
| okx: exit_px == strategy close at exit_ts | PASS | mismatches=0 |
| okx: m1 entry_ts on strategy bar ts | PASS | violations=0 |
| okx: m2/m3 entry_ts on governed 10s ts | PASS | missing=0 |
| okx: session_warmup_audit slice_bars match recompute | PASS | checked=126, mismatches=0 |
| okx: n_bars == independent session-filter union count | PASS | mismatches=0 |
| okx: data_start_utc/data_end_utc match recompute | PASS | mismatches=0 |
| okx: rows_consumed_strategy == warmup+slice per universe | PASS | mismatches=0 |
| okx: provenance strategy datasets == 9 | PASS | 9/9 |
| okx: provenance fine refs == 3 | PASS | 3/3 |
| okx: provenance sha/rows/status match manifest & files | PASS | ok |
| okx: provenance per-slice fed/consumed match recompute | PASS | ok |
| okx: provenance fine 10s rows in slice window match | PASS | ok |
| okx: summary rows_consumed_fine totals == provenance | PASS | mismatches=0 |
| bybit: summary columns exact | PASS | 29 cols |
| bybit: summary rows == 8064 | PASS | 8064 |
| bybit: exchange/engine labels | PASS | ok |
| bybit: no duplicate keys | PASS | unique=True |
| bybit: complete cartesian coverage | PASS | 8064/8064 |
| bybit: summary nulls == 0 | PASS | 0 |
| bybit: min_score/int/timeframe domains | PASS | ok |
| bybit: trades columns exact | PASS | 18 cols |
| bybit: trades nulls == 0 | PASS | 0 |
| bybit: trade side/reason/symbol domains | PASS | ok |
| bybit: trades keys subset of summary keys | PASS | ok |
| bybit: n_trades_closed == trades count | PASS | max diff 0.0 |
| bybit: gross_pnl == sum(trades.gross_pnl) | PASS | max diff 4.547e-13 |
| bybit: net_pnl_realized == sum(trades.net_pnl) | PASS | max diff 4.547e-13 |
| bybit: fees == closed fees + open entry fees (>=0) | PASS | negative residuals=0; min=-5.684e-14 |
| bybit: n_open==0 => fees == trades fees | PASS | violations=0 |
| bybit: n_fills == 2*closed + open | PASS | violations=0 |
| bybit: n_orders >= entries (closed+open) | PASS | violations=0 |
| bybit: n_signals >= n_orders | PASS | violations=0 |
| bybit: n_open_positions <= max_positions | PASS | violations=0 |
| bybit: total_net_pnl == final_equity-5000 | PASS | max 0.000e+00 |
| bybit: return_pct == total_net_pnl/50 | PASS | max 0.000e+00 |
| bybit: max_drawdown_pct <= 0 | PASS | max=0.000000 |
| bybit: win_rate recompute | PASS | max 0.000e+00 |
| bybit: profit_factor recompute | PASS | max 8.882e-16 |
| bybit: concurrent closed positions <= max_positions | PASS | violations=0; max_concurrent_seen=2 |
| bybit: same-symbol positions non-overlapping | PASS | violations=0 |
| bybit: exit_ts > entry_ts | PASS | violations=0 |
| bybit: reason matches side (SL/TP sanity) | PASS | ok |
| bybit: entry_px/exit_px on tick grid | PASS | entry 1.16e-10, exit 1.16e-10 |
| bybit: qty on step grid & >= min & <= cap | PASS | grid 1.14e-13, max_qty=15.15 |
| bybit: exit_ts exists in strategy dataset | PASS | missing=0 |
| bybit: exit_px == strategy close at exit_ts | PASS | mismatches=0 |
| bybit: m1 entry_ts on strategy bar ts | PASS | violations=0 |
| bybit: m2/m3 entry_ts on governed 10s ts | PASS | missing=0 |
| bybit: session_warmup_audit slice_bars match recompute | PASS | checked=126, mismatches=0 |
| bybit: n_bars == independent session-filter union count | PASS | mismatches=0 |
| bybit: data_start_utc/data_end_utc match recompute | PASS | mismatches=0 |
| bybit: rows_consumed_strategy == warmup+slice per universe | PASS | mismatches=0 |
| bybit: provenance strategy datasets == 9 | PASS | 9/9 |
| bybit: provenance fine refs == 3 | PASS | 3/3 |
| bybit: provenance sha/rows/status match manifest & files | PASS | ok |
| bybit: provenance per-slice fed/consumed match recompute | PASS | ok |
| bybit: provenance fine 10s rows in slice window match | PASS | ok |
| bybit: summary rows_consumed_fine totals == provenance | PASS | mismatches=0 |
