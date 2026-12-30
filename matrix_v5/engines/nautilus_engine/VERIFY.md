# Nautilus v5 matrix — verification report

Engine: `matrix_v5_20260915/nautilus_engine/` (independent NautilusTrader 1.231.0
`BacktestEngine` implementation of `SPEC_V5.md` on the v4/v3 SPEC baseline).
Outputs: `matrix_v5_20260915/results/nautilus/{okx,bybit}/`.

## Data gate (SPEC_V5 §6.1) — PASS

- `smc_matrix_v5/manifest.json`: 24/24 datasets
  (2 ex × 3 sym × {5m,60m,2h,4h}) `governance_status == PASS`; 6/6
  `fine_ref_v3` 10s references `PASS`. Manifest created 2026-12-30T18:37:16 UTC.
- `session_warmup_audit.json`: 252 entries
  (2 ex × 3 sym × 3 tf × 2 session × 7 slices), 0 problems;
  min `warmup_bars` = 219 (>= 200), min `slice_bars` = 11 (> 0).
- Gate is enforced at runtime by `run_nautilus_matrix.check_gate()` (verifies all
  24 manifest datasets including the 6 5m base sets, 6 fine refs, and all 252
  warmup entries); the driver refuses to run unless it passes.

## Run

- Command: `python -m nautilus_engine.run_nautilus_matrix --exchange both --workers 4`
- Runtime: **93.9 s** wall (both exchanges, 84 jobs × 192 configs = 16,128
  configs; 4 spawn workers; log: `nautilus_engine/logs/full_v5.log`).
- One partial job file per (exchange, slice, session, tf) under
  `results/nautilus/_partials/`; merged deterministically into the final
  summaries/trades.

## Outputs

| exchange | summary rows | configs/slice | closed trades | null cells |
|---|---:|---:|---:|---:|
| okx | 8,064 | 1,152 (2 sessions × 576) | 32,480 | 0 |
| bybit | 8,064 | 1,152 (2 sessions × 576) | 32,016 | 0 |

- `summary_{exchange}.parquet`: 8,064 rows each; columns match SPEC_V5 §5
  exactly (`exchange, engine, slice, session, universe, min_score, timeframe,
  direction, entry_mode, n_bars, n_signals, n_orders, n_fills,
  n_trades_closed, n_open_positions, gross_pnl, fees, net_pnl_realized,
  final_equity, total_net_pnl, return_pct, max_drawdown_pct, win_rate,
  profit_factor, sharpe_annualized, data_start_utc, data_end_utc,
  rows_consumed_strategy, rows_consumed_fine`). `sharpe_annualized` uses
  `sqrt(365*86400000/tf_ms)` with 60m/2h/4h ms.
- Distribution per exchange: 2,688 rows per timeframe (60m/2h/4h), 4,032 rows
  per session (us_open/us_closed), 1,152 rows per slice (7 slices).
- `trades/{slice}.parquet`: 18 columns per SPEC_V5 §5; 7 files per exchange;
  timestamps UTC ms int64; `side ∈ {LONG,SHORT}`, `symbol ∈ {BTC,ETH,BNB}`.
- `provenance_{exchange}.json`: 12 datasets per exchange = 9 v5 strategy
  datasets (3 symbols × 60m/2h/4h) + 3 v3 10s fine refs, each with
  path/rows/sha256/governance_status matching the manifest and per-slice fed
  rows + consumed strategy/fine row counts (all > 0; min consumed 164,928 per
  dataset). Across both exchanges the provenance covers all 18 strategy + 6
  fine manifest datasets; the 6 5m base datasets are synthesis inputs and are
  not consumed by the engine.

## Verification executed (all PASS)

1. `nautilus_engine/matching_test.py` — 4 Nautilus matching semantics (limit
   fills next bar at limit/maker 2 bps, reduce-only market at bar close/taker
   5 bps, bar-n matching before `on_bar(n)`, m2 limit not filled on submit bar).
2. `nautilus_engine/selfcheck.py` (`selfcheck_report.json`, result PASS):
   - 6/6 random (exchange, slice, session, config) reconciliations spanning
     both exchanges, both sessions, all 3 timeframes and all 3 entry modes:
     Nautilus trader fills/positions/account report vs strategy ledger;
     commission multiset; balance error 0.0 (<= 3e-12).
   - Trade re-derivation from governed v5 strategy parquet + governed v3 10s
     parquet for those 6 configs: m1 bar-level touch, m2/m3 first-10s-touch
     timestamp inside the next processed session bar's own window
     `[bar.timestamp, bar.timestamp+tf_ms)` and limit touch, session
     membership, SL/TP exit high/low condition + reason, exit_px == governed
     close, fee/gross/net identities.
   - Full-output integrity both exchanges: 8,064 rows, 0 missing/extra/dup
     keys (key includes session), 0 nulls, engine/exchange/session labels,
     `total_net_pnl == final_equity - 5000`, `return_pct == total_net_pnl/50`,
     profit-factor rule, `n_open_positions <= max_positions`.
   - Trades ↔ summary reconciliation: 0 count mismatches, gross/net sum max
     diff 0.0; concurrency cap violations 0; same-symbol overlap max 1.
   - `exit_px == governed v5 strategy bar close at exit_ts` for ALL trades.
   - Per-trade gross/fees/net identities for ALL trades.
   - Provenance rows/sha256/status match `manifest.json` (v5) and v3 manifest
     for the 10s refs; consumed rows > 0; 9 strategy + 3 fine datasets per
     exchange.
3. Real-data smoke config before the full run:
   `okx 2026-09-15_2026-09-30 us_open 60m BTC/70/long_short/m2_limit_close`
   (72 session bars, 3 signals, 3 trades, rows_consumed_fine 138,149) matched
   the full-run value for the same config.
4. Synthetic-lake smoke (independent temporary governed-style parquet outside
   the repo, deleted afterwards): 6 configs covering 60m/2h/4h, us_open and
   us_closed, m1/m2/m3, both exchanges passed the same reconciliation +
   trade re-derivation checks, confirming negative paths (m2/m3 no-touch → no
   fill, TTL expiry, session-filtered windows of 60m/2h/4h bars).
5. Session classification unit spot-checks: DST boundary (2026-09-15 13:30 UTC
   = 09:30 EDT us_open; 2026-12-15 14:30 UTC = 09:30 EST us_open), early
   closes 2026-11-27 / 2026-12-24 cutoff 13:00 local, holidays 2026-01-01 and
   2026-07-03 (from the full SPEC_V5 §2 holiday set) classified us_closed;
   `iter_matrix()` yields 1,152 configs.

## Implementation notes

- v5 changes vs v4 baseline are constants/session-only: `TF_MS = {60m 3600000,
  2h 7200000, 4h 14400000}`, `TFS = [60m,2h,4h]`, full 2026 NYSE holiday set
  per SPEC_V5 §2, `GOV_ROOT = .../smc_matrix_v5`, and gate coverage extended to
  the 6 5m base datasets. Strategy scoring, state machine, sizing, costs,
  cooldown, exit logic, 10s fine matching, and output schemas are unchanged
  from v4 (which matched the reference simulator).
- Nautilus `BarSpecification` rejects MINUTE steps >= 60, so 60m/2h/4h bar
  types use placeholder MINUTE step 1. Bars are `AggregationSource.EXTERNAL`
  and carry the true governed `close_dt` in `ts_event`; the spec step is pure
  type identity and is not used for matching/aggregation. Verified
  behaviorally identical to the reference checks above on all 3 timeframes.
- m2/m3 fills: strategy bar fed to Nautilus for matching carries low/high
  refined to the governed 10s extremes inside
  `[bar.timestamp, bar.timestamp+tf_ms)` (close remains the true strategy
  close); a hard fine-touch gate and first-touch `entry_ts` resolution run on
  the same 10s arrays. On session gaps the window is the next processed
  session bar's own window (matches SPEC_V5 §3).
- No discrepancies found against the frozen spec. Files written are confined to
  `matrix_v5_20260915/nautilus_engine/` and
  `matrix_v5_20260915/results/nautilus/`; data, SPEC, verify, v3/v4 and
  vectorbt artifacts were not modified, and no vectorbt engine/result was read.
