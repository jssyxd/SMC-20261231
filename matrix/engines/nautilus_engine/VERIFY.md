# Nautilus v4 matrix — verification report

Engine: `matrix_v4_20260915/nautilus_engine/` (independent NautilusTrader 1.231.0
`BacktestEngine` implementation of `SPEC_V4.md` + v3 SPEC baseline).
Outputs: `matrix_v4_20260915/results/nautilus/{okx,bybit}/`.

## Data gate (SPEC_V4 §6.1) — PASS

- `smc_matrix_v4/manifest.json`: 30/30 strategy datasets (10m/20m/25m/40m/45m ×
  2 exchanges × 3 symbols) `governance_status == PASS`; 6/6 `fine_ref_v3` 10s
  references `PASS`.
- `session_warmup_audit.json`: 420 entries, 0 problems; min `warmup_bars` = 468
  (>= 200), min `slice_bars` = 68 (> 0).
- Gate is enforced at runtime by `run_nautilus_matrix.check_gate()`; the driver
  refuses to run unless it passes.

## Run

- Command: `python -m nautilus_engine.run_nautilus_matrix --exchange both --workers 4`
- Runtime: **642.6 s** wall (both exchanges, 140 jobs × 192 configs = 26,880
  configs; 4 spawn workers; logs: `nautilus_engine/logs/full_v4.log`).
- Peak concurrency 4; memory stayed healthy (>= 13 GB free during run).

## Outputs

| exchange | summary rows | configs/slice | trades (closed) | null cells |
|---|---:|---:|---:|---:|
| okx | 13,440 | 1,920 (2 sessions × 960) | 212,848 | 0 |
| bybit | 13,440 | 1,920 | 214,346 | 0 |

- `summary_{exchange}.parquet` columns match SPEC_V4 §5 exactly (session column
  between `slice` and `universe`); `trades/{slice}.parquet` columns match §5.
- `provenance_{exchange}.json`: 15 v4 strategy datasets + 3 v3 10s fine
  references per exchange, each with manifest path/rows/sha256/status, per
  `slice|session` fed rows, and per-dataset consumed strategy/fine row counts
  (all > 0).
- Slice distribution per exchange: 2,688 rows per timeframe (7 × 2 × 192) and
  6,720 rows per session.

## Verification executed (all PASS)

1. `nautilus_engine/matching_test.py` — 4 Nautilus matching semantics (limit
   fills next bar at limit/maker 2 bps, reduce-only market at bar close/taker
   5 bps, bar-n matching before `on_bar(n)`, m2 limit not filled on submit bar).
2. `nautilus_engine/selfcheck.py` (`selfcheck_report.json`, result PASS):
   - 6/6 random (exchange, slice, session, config) reconciliations: Nautilus
     trader fills/positions/account report vs strategy ledger; commission
     multiset; balance error <= 3.6e-12.
   - Trade re-derivation from governed parquet for those 6 configs: m1 bar-level
     touch, m2/m3 first-10s-touch timestamp inside the next processed bar's own
     window and limit touch, session membership, SL/TP exit high/low condition +
     reason, exit_px == governed close, fee/gross/net identities.
   - Full-output integrity both exchanges: 13,440 rows, 0 missing/extra/dup
     keys (key includes session), 0 nulls, engine/exchange/session labels,
     `total_net_pnl == final_equity - 5000`, `return_pct == total_net_pnl/50`,
     profit-factor rule, `n_open_positions <= max_positions`.
   - Trades ↔ summary reconciliation: 0 count mismatches, gross/net sum max
     diff 0.0; concurrency cap violations 0; same-symbol overlap max 1.
   - `exit_px == governed v4 strategy bar close at exit_ts` for ALL trades.
   - Per-trade gross/fees/net identities for ALL trades.
   - Provenance rows/sha256/status match `manifest.json` (v4) and v3 manifest
     for the 10s refs; consumed rows > 0.
3. Independent reference simulator spot-check (`verify/ref_sim_v4.py`, read-only
   use, no files written under `verify/`): 12/12 random configs + 6 targeted
   (DST week 2026-11-01, holidays 11-26/12-25, early closes 11-24/11-27, all 5
   timeframes and 3 entry modes, both sessions/exchanges) matched exactly on
   `n_signals, n_orders, n_fills, n_trades_closed, gross_pnl, fees,
   net_pnl_realized, final_equity`; 8/8 final summary parquet rows also matched
   exactly.
4. Rounding check: `np.round` vs Python `round` on every governed v4 strategy
   and v3 10s column = 0 value differences, so price/volume rounding is
   unambiguous.

## Notes / discrepancies

- Nautilus `BarSpecification` rejects MINUTE steps not dividing 60 (25m/40m/45m).
  Bars are `AggregationSource.EXTERNAL` with the true `close_dt` in `ts_event`,
  so 25m/40m/45m bar types use a placeholder MINUTE step 1; the spec step is
  pure type identity and is not used for matching/aggregation. Verified
  behaviorally identical to the reference simulator on all composite timeframes.
- m2/m3 fills: strategy bar fed to Nautilus for matching carries low/high
  refined to the governed 10s extremes inside `[bar.timestamp, bar.timestamp+tf_ms)`
  (close remains the true strategy close); a hard fine-touch gate and first-touch
  `entry_ts` resolution run on the same 10s arrays. On session gaps the window is
  the next processed session bar's own window (matches SPEC_V4 §3).
- No discrepancies found against the frozen spec or the reference simulator.
  No data, SPEC, or v3/vectorbt artifacts were modified.
