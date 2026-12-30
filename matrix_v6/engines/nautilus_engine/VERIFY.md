# Nautilus v6 matrix — verification report

Engine: `matrix_v6_20260915/nautilus_engine/` (independent NautilusTrader 1.231.0
`BacktestEngine` implementation of `SPEC_V6.md` on the v3/v4/v5 baseline rules).
Outputs: `matrix_v6_20260915/results/nautilus/{okx,bybit}/`.
No v3/v4/v5/vectorbt engine or result was read or modified; governed data,
`SPEC_V6.md`, `verify/`, `attribution/`, `results/vectorbt/` were not touched.

## Data gate (SPEC_V6 §6.1) — PASS

- `smc_matrix_v6/manifest.json`: 60/60 strategy datasets `governance_status == PASS`,
  6/6 `fine_ref_v3` 10s references PASS, `overall_status == PASS`,
  `warmup_failures == 0`.
- `warmup_audit.json`: 420 entries (2 ex × 3 sym × 10 governed tf × 7 slices),
  every entry `warmup_bars >= 200` and `slice_bars > 0`.
- Enforced at runtime by `run_nautilus_matrix.check_gate()`; the driver refuses
  to run unless it passes. Gate log line: `[gate] manifest PASS: 60 strategy
  datasets, 6 fine refs, warmup audit ok`.

### Spec/lake discrepancy handled (15m cell)

- `SPEC_V6.md` §4 requires 13 cells including `(15m, sl250)` (2,496 configs/slice,
  17,472 rows/exchange), while the governed v6 lake/manifest/warmup_audit cover
  only the 10 timeframes `{1m,5m,10m,20m,30m,45m,60m,2h,4h,1d}` (no 15m
  dataset; 60 = 2×3×10 datasets, 420 = 2×3×10×7 warmup entries).
- Resolution without touching data: `15m` is composed in-engine from the
  governed v6 `5m` dataset with the exact SPEC_V6 §1 composition rule
  (UTC epoch-aligned buckets, full buckets only, k = 900000/300000 = 3:
  open=first, high=max, low=min, close=last, volume=sum), cached per
  (exchange, symbol); 34,848 derived 15m bars per symbol, aligned and
  contiguous (asserted in `data.load_symbol_data`).
- Provenance keeps exactly 33 entries/exchange as required (30 governed
  strategy datasets + 3 v3 10s fine refs); derived 15m fed/consumed rows are
  recorded under the separate `derived_timeframes` block of
  `provenance_{exchange}.json` (source dataset key `{exchange}/{symbol}/5m`).
- Secondary lake-audit note: `warmup_audit.json` slice ends use the end-date
  00:00 UTC (e.g. 2026-09-30 00:00) whereas SPEC_V6 §2 / v3-v5 slice bounds are
  `slice_start < close_dt <= slice_end` with end = exclusive next-day 00:00
  (e.g. 2026-10-01 00:00). The gate criteria (`warmup_bars >= 200`,
  `slice_bars > 0`) hold; the engine uses the frozen SPEC v3/v4/v5 slice
  bounds from `contract.SLICES`.

## Run

- Command: `python -u -m nautilus_engine.run_nautilus_matrix --exchange both --workers 6`
- Runtime: **2,059.5 s** wall (~34.3 min), 6 spawn workers, 182 jobs
  (91/exchange = 7 slices × 13 cells) × 192 configs = 34,944 configs.
  Sum of job wall-times 12,269.2 s; slowest job 633.0 s (`1m` slice).
  Log: `nautilus_engine/logs/full_v6.log`.
- Memory: peak ~1.8–1.9 GB RSS per `1m` worker (~12 GB total across 6 workers +
  a concurrently running external verify process; ≥3.5 GB system memory
  remained available throughout, no OOM). Jobs are long-processing-time-first
  (shortest tf first) and resume-safe via per-cell partials + config hash.

## Outputs

| exchange | summary rows | cells × rows | closed trades | signals | fills | null cells |
|---|---:|---|---:|---:|---:|---:|
| okx | 17,472 | 13 × 1,344 | 567,823 | 1,390,305 | 1,146,637 | 0 |
| bybit | 17,472 | 13 × 1,344 | 568,736 | 1,386,580 | 1,148,125 | 0 |

- `summary_{exchange}.parquet`: 17,472 rows each, 29 columns in exact SPEC_V6
  §5 order (`sl_variant` immediately after `timeframe`, no `session` column);
  2,496 rows/slice, 1,344 rows per (tf, sl_variant) cell, 13 cells present on
  each exchange: `(1m,sl250) (5m,sl250) (10m,sl250) (15m,sl250) (20m,sl250)
  (30m,sl250) (45m,sl250) (60m,sl250) (45m,base) (60m,base) (2h,base)
  (4h,base) (1d,base)`.
- `trades/{slice}.parquet`: 7 files/exchange, 18 columns in exact SPEC_V6 §5
  order (includes `sl_variant` after `timeframe`, no `session`); timestamps UTC
  ms int64; `side ∈ {LONG,SHORT}`, `symbol ∈ {BTC,ETH,BNB}`.
- `provenance_{exchange}.json`: 33 entries/exchange = 30 strategy datasets
  (3 symbols × 10 governed timeframes) + 3 v3 10s fine refs, each with
  path/rows/sha256/governance_status matching `manifest.json` plus per-slice
  fed and consumed rows; plus `derived_timeframes` metadata for the 15m cell.
  All 30 strategy and 3 fine consumed counts > 0 (min strategy consumed 214,
  min fine consumed > 120k).

## Verification executed (all PASS)

1. `nautilus_engine/matching_test.py` — 4 Nautilus matching semantics (limit
   fills next bar at limit/maker 2 bps, reduce-only market at bar close/taker
   5 bps, bar-n matching before `on_bar(n)`, m2 limit not filled on submit bar).
2. `nautilus_engine/selfcheck.py` (`selfcheck_report.json`, result PASS;
   log `nautilus_engine/logs/selfcheck_v6.log`):
   - 8/8 targeted (exchange, slice, config) reconciliations spanning both
     exchanges, both sl variants, all 13-cell tf families sampled
     (`1m/5m/15m/45m/60m/1d`), all 3 entry modes: Nautilus trader fills /
     positions / account report vs strategy ledger; commission multiset;
     balance error ≤ 3.2e-12.
   - Independent trade re-derivation from governed v6 parquet + governed v3
     10s parquet for those 8 configs: m1 bar-level limit touch, m2/m3 first
     10s touch timestamp inside the next processed strategy bar's own window
     `[bar.timestamp, bar.timestamp+tf_ms)` and limit touch, SL/TP price
     geometry (`tp_dist == 2*sl_dist`), SL/TP exit high/low condition + reason,
     exit_px == governed close, fee/gross/net identities.
   - Full-output integrity both exchanges: 17,472 rows, exact column order,
     0 missing/extra/dup keys (key includes `sl_variant`), 0 nulls, exchange/
     engine/sl_variant/slice labels, 13 cells × 1,344 rows, 2,496 rows/slice,
     `total_net_pnl == final_equity - 5000`, `return_pct == total_net_pnl/50`,
     profit-factor rule, `n_open_positions <= max_positions`, `n_bars` equals
     the governed event-time union size for every (slice, tf, sl_variant,
     universe).
   - Trades ↔ summary reconciliation: 0 count mismatches, gross/net sums max
     diff 0.0; concurrency cap violations 0; same-symbol overlap max 1;
     `exit_px == governed v6 strategy close at exit_ts` for ALL 1,136,559
     trades; per-trade gross/fees/net identities for ALL trades.
   - Provenance rows/sha256/status match v6 manifest for all 33 entries per
     exchange; derived 15m provenance present and consumed > 0.
3. Variant sanity on governed data (`60m` `BTC` `short_only` `m1_existing`):
   identical first signal entry price across variants, `sl250` `sl_dist` =
   2.5/1.5 × base `sl_dist`, qty reduced by `floor_step` risk sizing, TP
   strictly `2 × sl_dist` in both variants.

## Implementation notes

- v6 changes vs v5: no session dimension (all-day stream, no `session_of_ms`),
  13 `(timeframe, sl_variant)` cells, `sl_variant` changes only
  `sl_dist = max(mult*ATR14, 0.005*c)` with mult 1.5 (`base`) / 2.5 (`sl250`);
  `tp_dist = 2.0*sl_dist`; `sl_dist` drives risk sizing; data root
  `smc_matrix_v6`; 15m derived from governed 5m as documented above. Scoring,
  entry modes/TTL, fine 10s matching, exits, costs, cooldown, caps, Sharpe
  annualization (`sqrt(365*86400000/tf_ms)`, 1d tf_ms=86,400,000) unchanged.
- Processed time axis is the event-time union of the selected universe's
  symbols; per-universe bar lists isolate universes (no non-universe bars fed).
- m2/m3 first-touch lookup uses `np.searchsorted` on sorted 10s timestamps then
  a bounded slice scan of the strategy bar window (1m: 6 bars, 1d: up to 8,640
  bars); never scans the full 10s array per config.
- Nautilus `BarSpecification` rejects minute steps ≥ 60, so all bar types use
  placeholder step 1 with `AggregationSource.EXTERNAL` and true governed
  `close_dt` in `ts_event` (same as v5, verified behaviorally).
- `engine.add_data(data, validate=False, sort=True)` and `run_analysis=False`
  are used for speed; bars are pre-built valid and sorted stably by ts_event
  (BTC→ETH→BNB for equal timestamps); trader reports used by selfcheck remain
  available and identical.
