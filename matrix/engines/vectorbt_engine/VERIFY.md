# Matrix v4 vectorbt engine - verification report

Generated: 2026-12-30T17:38:21.910729+00:00  
Self-check runtime: 5.6s  
Overall: **PASS** (90/90 checks)

## Run summary

- Governance gate at run time: 30/30 strategy datasets PASS (10m/20m/25m/40m/45m), 6/6 `fine_ref_v3` PASS, `session_warmup_audit.json` 420/420 entries with `warmup_bars >= 200` and `slice_bars > 0` (0 problems). Note: the governed audit stores the session warmup audit in the sibling file `../session_warmup_audit.json`; `audit_report.json` itself carries datasets/compose_check/seam.
- Full matrix run: `python run_vectorbt_matrix.py --exchange both --workers 7` -> 26,880 slice-config backtests (13,440 rows per exchange), 63.9s wall total; okx 27.2s, bybit 28.7s (7 workers). Resumable parts under `results/vectorbt/{exchange}/summary_parts/` and `trades/`.
- Self-check: `python self_check.py` -> 5.6s, 90/90 PASS (writes this report and `verify_summary.json`).
- In-run `vbt.Portfolio` reconciliation (every config with fills, `vbt_exec.py`): max |ledger final_equity - vbt final_equity| <= 5.04e-7 USDT across all 14 slices; per-trade vbt gross PnL/fees matched the ledger.
- Implementation notes: v3 state machine/feature/fees copied unchanged; v4 adds session-filtered bar streams (`sessions.py`, zoneinfo via pandas tz, DST + NYSE holidays + 2026-11-27/2026-12-24 13:00 early close), 200-bar same-session warmup, 10s governed fine fills for all 5 timeframes in the next processed bar window `[bar.timestamp, bar.timestamp+tf_ms)`, and the `session` summary/trades column.
- Discrepancies: none. All checks in the table below passed; no cap violations, 0 exit_px mismatches, 0 nulls/dups/missing keys, provenance SHA-256/rows match manifest and files.

## Per-exchange totals

| exchange | summary rows | trades closed | signals | orders | fills | open @end | gross pnl | fees | net realized | 10s rows examined | max concurrent (closed) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| okx | 13440 | 212848 | 311105 | 247493 | 431408 | 5712 | 301177.19 | 833873.57 | -527665.74 | 3477742 | 2 |
| bybit | 13440 | 214346 | 310663 | 248057 | 434552 | 5860 | 356304.91 | 906894.63 | -545106.30 | 3303385 | 2 |

## Checks

| check | result | detail |
|---|---|---|
| okx: summary columns exact | PASS | 29 cols |
| okx: summary rows == 13440 | PASS | 13440 |
| okx: exchange/engine labels | PASS | ok |
| okx: no duplicate keys | PASS | unique=True |
| okx: complete cartesian coverage | PASS | 13440/13440 |
| okx: summary nulls == 0 | PASS | 0 |
| okx: min_score/int/timeframe domains | PASS | ok |
| okx: trades columns exact | PASS | 18 cols |
| okx: trades nulls == 0 | PASS | 0 |
| okx: trade side/reason/symbol domains | PASS | ok |
| okx: trades keys subset of summary keys | PASS | ok |
| okx: n_trades_closed == trades count | PASS | max diff 0.0 |
| okx: gross_pnl == sum(trades.gross_pnl) | PASS | max diff 1.364e-12 |
| okx: net_pnl_realized == sum(trades.net_pnl) | PASS | max diff 1.137e-12 |
| okx: fees == closed fees + open entry fees (>=0) | PASS | negative residuals=0; min=-3.411e-13 |
| okx: n_open==0 => fees == trades fees | PASS | violations=0 |
| okx: n_fills == 2*closed + open | PASS | violations=0 |
| okx: n_orders >= entries (closed+open) | PASS | violations=0 |
| okx: n_signals >= n_orders | PASS | violations=0 |
| okx: n_open_positions <= max_positions | PASS | violations=0 |
| okx: total_net_pnl == final_equity-5000 | PASS | max 0.000e+00 |
| okx: return_pct == total_net_pnl/50 | PASS | max 0.000e+00 |
| okx: max_drawdown_pct <= 0 | PASS | max=0.000000 |
| okx: win_rate recompute | PASS | max 0.000e+00 |
| okx: profit_factor recompute | PASS | max 1.332e-15 |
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
| okx: session_warmup_audit slice_bars match recompute | PASS | checked=210, mismatches=0 |
| okx: n_bars == independent session-filter union count | PASS | mismatches=0 |
| okx: data_start_utc/data_end_utc match recompute | PASS | mismatches=0 |
| okx: rows_consumed_strategy == warmup+slice per universe | PASS | mismatches=0 |
| okx: provenance strategy datasets == 15 | PASS | 15/15 |
| okx: provenance fine refs == 3 | PASS | 3/3 |
| okx: provenance sha/rows/status match manifest & files | PASS | ok |
| okx: provenance per-slice fed/consumed match recompute | PASS | ok |
| okx: provenance fine 10s rows in slice window match | PASS | ok |
| okx: summary rows_consumed_fine totals == provenance | PASS | mismatches=0 |
| bybit: summary columns exact | PASS | 29 cols |
| bybit: summary rows == 13440 | PASS | 13440 |
| bybit: exchange/engine labels | PASS | ok |
| bybit: no duplicate keys | PASS | unique=True |
| bybit: complete cartesian coverage | PASS | 13440/13440 |
| bybit: summary nulls == 0 | PASS | 0 |
| bybit: min_score/int/timeframe domains | PASS | ok |
| bybit: trades columns exact | PASS | 18 cols |
| bybit: trades nulls == 0 | PASS | 0 |
| bybit: trade side/reason/symbol domains | PASS | ok |
| bybit: trades keys subset of summary keys | PASS | ok |
| bybit: n_trades_closed == trades count | PASS | max diff 0.0 |
| bybit: gross_pnl == sum(trades.gross_pnl) | PASS | max diff 1.819e-12 |
| bybit: net_pnl_realized == sum(trades.net_pnl) | PASS | max diff 1.592e-12 |
| bybit: fees == closed fees + open entry fees (>=0) | PASS | negative residuals=0; min=-3.411e-13 |
| bybit: n_open==0 => fees == trades fees | PASS | violations=0 |
| bybit: n_fills == 2*closed + open | PASS | violations=0 |
| bybit: n_orders >= entries (closed+open) | PASS | violations=0 |
| bybit: n_signals >= n_orders | PASS | violations=0 |
| bybit: n_open_positions <= max_positions | PASS | violations=0 |
| bybit: total_net_pnl == final_equity-5000 | PASS | max 0.000e+00 |
| bybit: return_pct == total_net_pnl/50 | PASS | max 0.000e+00 |
| bybit: max_drawdown_pct <= 0 | PASS | max=0.000000 |
| bybit: win_rate recompute | PASS | max 0.000e+00 |
| bybit: profit_factor recompute | PASS | max 1.776e-15 |
| bybit: concurrent closed positions <= max_positions | PASS | violations=0; max_concurrent_seen=2 |
| bybit: same-symbol positions non-overlapping | PASS | violations=0 |
| bybit: exit_ts > entry_ts | PASS | violations=0 |
| bybit: reason matches side (SL/TP sanity) | PASS | ok |
| bybit: entry_px/exit_px on tick grid | PASS | entry 1.16e-10, exit 1.16e-10 |
| bybit: qty on step grid & >= min & <= cap | PASS | grid 2.27e-13, max_qty=27.79 |
| bybit: exit_ts exists in strategy dataset | PASS | missing=0 |
| bybit: exit_px == strategy close at exit_ts | PASS | mismatches=0 |
| bybit: m1 entry_ts on strategy bar ts | PASS | violations=0 |
| bybit: m2/m3 entry_ts on governed 10s ts | PASS | missing=0 |
| bybit: session_warmup_audit slice_bars match recompute | PASS | checked=210, mismatches=0 |
| bybit: n_bars == independent session-filter union count | PASS | mismatches=0 |
| bybit: data_start_utc/data_end_utc match recompute | PASS | mismatches=0 |
| bybit: rows_consumed_strategy == warmup+slice per universe | PASS | mismatches=0 |
| bybit: provenance strategy datasets == 15 | PASS | 15/15 |
| bybit: provenance fine refs == 3 | PASS | 3/3 |
| bybit: provenance sha/rows/status match manifest & files | PASS | ok |
| bybit: provenance per-slice fed/consumed match recompute | PASS | ok |
| bybit: provenance fine 10s rows in slice window match | PASS | ok |
| bybit: summary rows_consumed_fine totals == provenance | PASS | mismatches=0 |
