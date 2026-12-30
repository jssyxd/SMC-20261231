# Matrix v6 vectorbt engine - verification report

Generated: 2026-12-30T19:05:00.761699+00:00  
Self-check runtime: 42.8s  
Overall: **PASS** (126/126 checks)

## Run summary

- Governance gate at run time (SPEC_V6 section 6.1): 60/60 v6 strategy datasets PASS, 6/6 `fine_ref_v3` PASS, `warmup_audit.json` 420/420 entries with `warmup_bars >= 200` (min 257) and `slice_bars > 0` (min 14), `audit_report.json` overall PASS.
- Full matrix: `python run_vectorbt_matrix.py --exchange both --workers 7` -> 34,944 slice-config backtests (17,472 summary rows per exchange; 2,496 configs per exchange per slice; 13 cells x 4 universes x 8 min_scores x 2 directions x 3 entry modes). All-day streams (no session dimension); warmup = last 200 bars with close_dt <= slice_start.
- v6 delta vs v5: only `sl_variant` (base: sl_dist=max(1.5*ATR14, 0.005*c); sl250: max(2.5*ATR14, 0.005*c); tp_dist=2.0*sl_dist; sl_dist drives risk sizing). State machine/features/fees/fine-fill logic copied from v3/v4/v5.
- 15m note: SPEC_V6's frozen 13-cell matrix (Arm A) requires `15m`, but the governed v6 lake contains 10 timeframes (no 15m dataset; provenance = 30 governed strategy = 3 symbols x 10 tf + 3 fine refs = 33 entries). The engine derives 15m in memory from the governed v6 5m base with the identical full-bucket rule (3 x 5m, UTC epoch aligned: open=first, high=max, low=min, close=last, volume=sum; 104,544 5m rows -> 34,848 15m rows) and records the derivation in `provenance_{exchange}.json.derived_datasets` (3 entries).
- In-run `vbt.Portfolio` reconciliation (every config with fills, `vbt_exec.py`): per-slice recon parts under `results/vectorbt/{exchange}/prov_parts/*.recon.json`.
  - okx: n_closed_vbt=567823 vs ledger=567823, max |ledger - vbt final equity| = 5.031e-07 USDT, max per-trade |gross diff| = 1.833e-12, max per-trade |fee diff| = 1.776e-15 (order-insensitive multiset compare).
  - bybit: n_closed_vbt=568736 vs ledger=568736, max |ledger - vbt final equity| = 4.797e-07 USDT, max per-trade |gross diff| = 1.833e-12, max per-trade |fee diff| = 3.553e-15 (order-insensitive multiset compare).
- Trade-level SL/TP variant audit covers every closed trade (1.1M rows both exchanges): signal-bar/limit reconstruction, m1 TTL=3 candidate consistency, m2/m3 fine first-touch sampling, sl_dist=max(mult*ATR14, 0.005*c) with mult 1.5/2.5, TP=2R, exit-bar trigger direction with stop priority, no earlier trigger, fee/gross/net identities.
- Provenance: per exchange 30 governed strategy datasets + 3 v3 10s fine refs = 33 entries with path/rows/sha256/governance_status and per-slice fed/consumed counts matching manifest/files; plus 3 derived 15m entries.
- Checks: 0 violations in all categories below.

## Per-exchange totals

| exchange | summary rows | trades closed | signals | orders | fills | open @end | gross pnl | fees | net realized | 10s rows examined | max concurrent (closed) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| okx | 17472 | 567823 | 1390305 | 653607 | 1146637 | 10991 | 1833627.73 | 2161271.56 | -320232.29 | 6550195 | 2 |
| bybit | 17472 | 568736 | 1386580 | 649912 | 1148125 | 10653 | 1962855.52 | 2273949.15 | -303199.05 | 5989692 | 2 |

## Checks

| check | result | detail |
|---|---|---|
| okx: summary columns exact | PASS | 29 cols |
| okx: sl_variant column immediately after timeframe | PASS | ok |
| okx: summary rows == 17472 | PASS | 17472 |
| okx: no session column | PASS | ok |
| okx: exchange/engine labels | PASS | ok |
| okx: no duplicate keys | PASS | unique=True |
| okx: complete cartesian coverage (13 cells) | PASS | 17472/17472 |
| okx: summary nulls == 0 | PASS | 0 |
| okx: 13 (tf,sl_variant) cells complete | PASS | 13 cells |
| okx: every cell has 1344 rows | PASS | min=1344, max=1344 |
| okx: 45m & 60m carry both variants | PASS | ok |
| okx: domains | PASS | ok |
| okx: sl_variant changes outcomes (base vs sl250, 45m/60m) | PASS | keys with differing n_trades=2395/2688 |
| okx: trades columns exact | PASS | 18 cols |
| okx: trades nulls == 0 | PASS | 0 |
| okx: trade side/reason/symbol/variant domains | PASS | ok |
| okx: trades keys subset of summary keys | PASS | ok |
| okx: n_trades_closed == trades count | PASS | max diff 0.0 |
| okx: gross_pnl == sum(trades.gross_pnl) | PASS | max diff 3.638e-12 |
| okx: net_pnl_realized == sum(trades.net_pnl) | PASS | max diff 2.501e-12 |
| okx: fees == closed fees + open entry fees (>=0) | PASS | negative residuals=0; min=-1.251e-12 |
| okx: n_open==0 => fees == trades fees | PASS | violations=0 |
| okx: n_fills == 2*closed + open | PASS | violations=0 |
| okx: n_orders >= entries (closed+open) | PASS | violations=0 |
| okx: n_signals >= n_orders | PASS | violations=0 |
| okx: n_open_positions <= max_positions | PASS | violations=0 |
| okx: total_net_pnl == final_equity-5000 | PASS | max 0.000e+00 |
| okx: return_pct == total_net_pnl/50 | PASS | max 0.000e+00 |
| okx: max_drawdown_pct <= 0 | PASS | max=0.000000 |
| okx: sharpe_annualized finite | PASS | ok |
| okx: win_rate recompute | PASS | max 0.000e+00 |
| okx: profit_factor recompute | PASS | max 1.776e-15 |
| okx: concurrent closed positions <= max_positions | PASS | 0 violations=0; max_concurrent_seen=2 |
| okx: same-symbol positions non-overlapping | PASS | violations=0 |
| okx: exit_ts > entry_ts | PASS | violations=0 |
| okx: entry_px/exit_px on tick grid | PASS | entry 1.16e-10, exit 1.16e-10 |
| okx: qty on step grid & >= min & <= cap | PASS | grid 0.00e+00, max_qty=500.0 |
| okx: provenance entries = 30 strategy + 3 fine = 33 | PASS | 30+3 |
| okx: provenance 15m derived datasets = 3 | PASS | 3 |
| okx: provenance sha/rows/status match manifest & files | PASS | ok |
| okx: provenance per-slice fed/consumed match recompute | PASS | ok |
| okx: provenance derived 15m fed/consumed match recompute | PASS | ok |
| okx: provenance fine 10s rows in slice window match | PASS | ok |
| okx: summary rows_consumed_fine totals == provenance | PASS | mismatches=0 |
| okx: n_bars == independent all-day union count | PASS | mismatches=0 |
| okx: data_start_utc/data_end_utc match recompute | PASS | mismatches=0 |
| okx: rows_consumed_strategy == warmup+slice per universe | PASS | mismatches=0 |
| okx: warmup_audit 210 entries PASS (warmup>=200, slice>0) | PASS | checked=210, bad=0 |
| okx: warmup_audit matches independent recompute (manifest bounds) | PASS | checked=210, mismatches=0 |
| okx: exit_ts exists in strategy dataset | PASS | missing=0 |
| okx: exit_px == governed close at exit_ts | PASS | mismatches=0 |
| okx: m1 entry_ts on strategy bar ts | PASS | violations=0 |
| okx: m2/m3 entry_ts on governed 10s ts | PASS | missing=0 |
| okx: trade-level processing/signal bar mapping | PASS | checked=567823, bad_proc=0, bad_signal=0 |
| okx: trade entry_px == reconstructed limit | PASS | mismatches=0 |
| okx: m1 limit touch at processing bar (low<=limit/high>=limit) | PASS | violations=0 |
| okx: m2/m3 fine first-touch at entry_ts (sampled) | PASS | checked=40647, mismatches=0 |
| okx: exit bar valid & strictly after entry processing bar | PASS | violations=0 |
| okx: SL/TP trigger direction at exit bar matches reason (stop priority) | PASS | violations=0 |
| okx: no earlier SL/TP trigger between entry and exit bar | PASS | violations=0 |
| okx: exit_px == strategy close at exit_ts (trade-level) | PASS | mismatches=0 |
| okx: per-trade gross/fee/net identities | PASS | violations=0 |
| okx: sl_variant coverage in trades (base & sl250 both present) | PASS | variants=['sl250', 'base'] |
| bybit: summary columns exact | PASS | 29 cols |
| bybit: sl_variant column immediately after timeframe | PASS | ok |
| bybit: summary rows == 17472 | PASS | 17472 |
| bybit: no session column | PASS | ok |
| bybit: exchange/engine labels | PASS | ok |
| bybit: no duplicate keys | PASS | unique=True |
| bybit: complete cartesian coverage (13 cells) | PASS | 17472/17472 |
| bybit: summary nulls == 0 | PASS | 0 |
| bybit: 13 (tf,sl_variant) cells complete | PASS | 13 cells |
| bybit: every cell has 1344 rows | PASS | min=1344, max=1344 |
| bybit: 45m & 60m carry both variants | PASS | ok |
| bybit: domains | PASS | ok |
| bybit: sl_variant changes outcomes (base vs sl250, 45m/60m) | PASS | keys with differing n_trades=2394/2688 |
| bybit: trades columns exact | PASS | 18 cols |
| bybit: trades nulls == 0 | PASS | 0 |
| bybit: trade side/reason/symbol/variant domains | PASS | ok |
| bybit: trades keys subset of summary keys | PASS | ok |
| bybit: n_trades_closed == trades count | PASS | max diff 0.0 |
| bybit: gross_pnl == sum(trades.gross_pnl) | PASS | max diff 3.070e-12 |
| bybit: net_pnl_realized == sum(trades.net_pnl) | PASS | max diff 3.638e-12 |
| bybit: fees == closed fees + open entry fees (>=0) | PASS | negative residuals=0; min=-1.137e-12 |
| bybit: n_open==0 => fees == trades fees | PASS | violations=0 |
| bybit: n_fills == 2*closed + open | PASS | violations=0 |
| bybit: n_orders >= entries (closed+open) | PASS | violations=0 |
| bybit: n_signals >= n_orders | PASS | violations=0 |
| bybit: n_open_positions <= max_positions | PASS | violations=0 |
| bybit: total_net_pnl == final_equity-5000 | PASS | max 0.000e+00 |
| bybit: return_pct == total_net_pnl/50 | PASS | max 0.000e+00 |
| bybit: max_drawdown_pct <= 0 | PASS | max=0.000000 |
| bybit: sharpe_annualized finite | PASS | ok |
| bybit: win_rate recompute | PASS | max 0.000e+00 |
| bybit: profit_factor recompute | PASS | max 3.553e-15 |
| bybit: concurrent closed positions <= max_positions | PASS | 0 violations=0; max_concurrent_seen=2 |
| bybit: same-symbol positions non-overlapping | PASS | violations=0 |
| bybit: exit_ts > entry_ts | PASS | violations=0 |
| bybit: entry_px/exit_px on tick grid | PASS | entry 1.16e-10, exit 1.16e-10 |
| bybit: qty on step grid & >= min & <= cap | PASS | grid 4.55e-13, max_qty=32.01 |
| bybit: provenance entries = 30 strategy + 3 fine = 33 | PASS | 30+3 |
| bybit: provenance 15m derived datasets = 3 | PASS | 3 |
| bybit: provenance sha/rows/status match manifest & files | PASS | ok |
| bybit: provenance per-slice fed/consumed match recompute | PASS | ok |
| bybit: provenance derived 15m fed/consumed match recompute | PASS | ok |
| bybit: provenance fine 10s rows in slice window match | PASS | ok |
| bybit: summary rows_consumed_fine totals == provenance | PASS | mismatches=0 |
| bybit: n_bars == independent all-day union count | PASS | mismatches=0 |
| bybit: data_start_utc/data_end_utc match recompute | PASS | mismatches=0 |
| bybit: rows_consumed_strategy == warmup+slice per universe | PASS | mismatches=0 |
| bybit: warmup_audit 210 entries PASS (warmup>=200, slice>0) | PASS | checked=210, bad=0 |
| bybit: warmup_audit matches independent recompute (manifest bounds) | PASS | checked=210, mismatches=0 |
| bybit: exit_ts exists in strategy dataset | PASS | missing=0 |
| bybit: exit_px == governed close at exit_ts | PASS | mismatches=0 |
| bybit: m1 entry_ts on strategy bar ts | PASS | violations=0 |
| bybit: m2/m3 entry_ts on governed 10s ts | PASS | missing=0 |
| bybit: trade-level processing/signal bar mapping | PASS | checked=568736, bad_proc=0, bad_signal=0 |
| bybit: trade entry_px == reconstructed limit | PASS | mismatches=0 |
| bybit: m1 limit touch at processing bar (low<=limit/high>=limit) | PASS | violations=0 |
| bybit: m2/m3 fine first-touch at entry_ts (sampled) | PASS | checked=40626, mismatches=0 |
| bybit: exit bar valid & strictly after entry processing bar | PASS | violations=0 |
| bybit: SL/TP trigger direction at exit bar matches reason (stop priority) | PASS | violations=0 |
| bybit: no earlier SL/TP trigger between entry and exit bar | PASS | violations=0 |
| bybit: exit_px == strategy close at exit_ts (trade-level) | PASS | mismatches=0 |
| bybit: per-trade gross/fee/net identities | PASS | violations=0 |
| bybit: sl_variant coverage in trades (base & sl250 both present) | PASS | variants=['sl250', 'base'] |
