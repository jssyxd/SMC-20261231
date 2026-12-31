# Nautilus v7 matrix — verification report

Engine: `matrix_v7_20260915/nautilus_engine/` (independent NautilusTrader 1.231.0
`BacktestEngine` implementation of `SPEC_V7.md` (updated precision fix:
binance_um BTCUSDT `price_precision=2`, `tick=0.01`): 10m V6 best scheme
`sl250`, long history, natural half-month slices, governed 5m fine sub-bars).
Outputs: `matrix_v7_20260915/results/nautilus/{binance_um,okx,bybit}/`.
No vectorbt engine/result was read or modified; governed data, `SPEC_V7.md`,
`verify/`, `attribution/`, `results/vectorbt/`, and all v3–v6 artifacts were
not touched (only `verify/ref_sim_v7.py` was imported read-only by the
self-check; no file in `verify/` was written by this engine).

## Data gate (SPEC_V7 §3 / §7.1) — PASS

Enforced at runtime by `run_nautilus_matrix.check_gate()`; the driver refuses
to run unless it passes. Gate log line (`logs/full_v7.log`):

```
[gate] manifest PASS: 6 10m datasets, 6 5m refs (sha256+rows re-verified), 426 warmup entries ok
(min warmup=2160, min slice=1548), slices={'binance_um': 167, 'okx': 23, 'bybit': 23},
expected rows={'binance_um': 501, 'okx': 69, 'bybit': 69}
```

- `smc_10m_longhist_v7/manifest.json`: `overall_status == PASS`,
  `warmup_failures == 0`; 6/6 10m datasets `governance_status == PASS` and
  6/6 `source_5m_refs` PASS, covering exactly
  `{binance_um,okx,bybit} × {BTC,ETH} × {10m,5m}`.
- On-disk re-verification at gate time: row count (`pq.read_metadata`) and
  sha256 of every one of the 12 files equals the manifest record.
- `audit_report.json`: `overall_status == PASS`, all 6 dataset audits PASS.
- `warmup_audit.json`: exactly 426 entries (`ex/symbol/slice_name` = 2 symbols ×
  (167+23+23) slices), all `warmup_bars >= 200` (min 2160) and
  `slice_bars > 0` (min 1548), no missing/extra keys.

## Run

- Command: `python -u -m nautilus_engine.run_nautilus_matrix --exchange all --workers 8`
  (cwd `matrix_v7_20260915/`), log `nautilus_engine/logs/full_v7.log`.
- Runtime: full 3-venue run **82.0 s** wall, 8 spawn workers, 213 jobs
  (167+23+23 slices) × 3 configs = **639 configs**; slowest job 2.5 s.
  Resume-safe per-slice partials under `results/nautilus/_partials/` (kept, as v6).
- Precision-fix rerun (SPEC update: binance_um BTCUSDT 1/0.1 → 2/0.01; only
  `contract.SPECS[("binance_um","BTC")]` changed; `data.py` rounds from the
  spec, so no other code changed):
  `rm -rf results/nautilus/{_partials/binance_um,binance_um}` then
  `python -u -m nautilus_engine.run_nautilus_matrix --exchange binance_um --workers 8`
  → **38.2 s**, 167 jobs / 501 configs, log `logs/full_v7_binance_um.log`.
  okx/bybit (`price_precision`/`tick` unchanged) were not rerun; their outputs
  are byte-identical to the first full run.
- Gate (sha256 + row verification of 12 files) takes ~4.5 s once before the run.

## Outputs

| venue | summary rows | slices | trades files | closed trades | signals | fills | open at end | gross PnL | fees | net realized | null cells |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| binance_um | 501 | 167 | 167 | 11,289 | 11,727 | 22,761 | 183 | -1,986.95 | 44,194.48 | -45,968.16 | 0 |
| okx | 69 | 23 | 23 | 1,659 | 1,728 | 3,333 | 15 | 12,592.15 | 6,996.97 | 5,612.54 | 0 |
| bybit | 69 | 23 | 23 | 1,740 | 1,812 | 3,498 | 18 | 13,800.68 | 7,468.02 | 6,356.90 | 0 |
| **total** | **639** | 213 | 213 | **14,688** | 15,267 | 29,592 | 216 | 24,405.88 | 58,659.47 | -33,998.72 | 0 |

Per-venue shape: mean slice return binance_um -1.773% / okx +1.573% /
bybit +1.795%; positive slices 32.9% / 56.5% / 52.2%; worst slice max DD
-16.06% / -15.33% / -13.55%. `min_score ∈ {90,95,100}` produce identical trade
sets on every venue (as SPEC_V7 §1 anticipated for this scheme): per-venue
trades/signals/net identical across the 3 scores.

- `summary_{venue}.parquet`: 501 / 69 / 69 rows, 29 columns in exact
  SPEC_V7 §6 order (identical to v6 incl. `timeframe`, `sl_variant`).
- `trades/{slice}.parquet`: 167 / 23 / 23 files, 18 columns in exact SPEC_V7
  §6 order; `entry_ts` = first-touch 5m sub-bar timestamp (all
  `entry_ts % 300000 == 0`), `exit_ts` = 10m bar timestamp (all
  `exit_ts % 600000 == 0`), `side == SHORT`, `reason ∈ {STOP_LOSS, TAKE_PROFIT}`.
- `provenance_{venue}.json`: **4 entries/venue** = 2 strategy 10m datasets
  (`{venue}/{symbol}/10m`) + 2 fine 5m refs (`{venue}/{symbol}/5m`); each has
  `path`, `rows`, `sha256`, `governance_status`, `manifest_*` + `verified_*`
  (actual file row count / sha256 recomputed from disk), per-slice
  `rows_fed_per_slice` / `rows_consumed_*_per_slice` / `by_slice`, and
  `rows_consumed_total`; top-level `manifest_sha256` = sha256 of manifest file.
  Consumed totals: binance_um strategy 2,392,152 / fine 4,383,510; okx and
  bybit strategy 328,272 / fine 601,344 each.

## Verification executed (all PASS)

1. `nautilus_engine/matching_test.py` — 4 Nautilus matching semantics (limit
   fills next bar at limit/maker 2 bps; reduce-only market at bar close/taker
   5 bps; bar-n matching before `on_bar(n)`; m2 limit not filled on submit bar).
   `=== RESULT: PASS ===`.
2. `nautilus_engine/selfcheck.py` (`selfcheck_report.json`, `all_ok: true`;
   log `logs/selfcheck_v7.log`):
   - **6/6 targeted (venue, slice, score) reconciliations** spanning all venues
     and early/late periods: Nautilus trader fills report = ledger fills,
     price/qty multiset equal, commission multiset ≤ 1e-7 (Nautilus reports
     commission as `Money` rounded to 8 decimals; ledger formula checked to
     1e-9 below), open positions, account balance error ≤ 8e-9, equity identity.
     Picks: binance_um 2020-01-16/90, 2023-06-01/100, 2026-12-16/95;
     okx 2026-01-16/95, 2026-12-16/90; bybit 2026-09-01/100.
   - Independent trade re-derivation from governed v7 10m + 5m parquet for those
     configs: `entry_ts % 300000 == 0`; 5m bar at `entry_ts` exists and touches
     the limit directionally (short `high >= limit`); `entry_ts` is the first
     5m touch in the fill window `[bar.timestamp, bar.timestamp+600000)` of a
     strategy bar inside the slice; `entry_px == limit` and on the tick grid;
     exit bar inside slice, strictly after the fill bar, `exit_px == governed
     10m close`; SL/TP geometry (`tp = entry − 2·sl_dist` short); exit high/low
     condition + `STOP_LOSS` priority + reason; qty step/min/max; fee/gross/net
     identities.
   - Full-output integrity for all 3 venues: summary columns/order, row counts
     501/69/69, key set == manifest slices × 3 scores, 0 missing/extra/dup,
     0 null cells, labels, per-slice=3 rows, per-score=len(slices), identities
     (`total_net_pnl == final_equity − 5000`, `return_pct == total_net_pnl/50`,
     profit-factor rule, `max_drawdown_pct <= 0`, `n_open_positions <= 2`,
     `n_fills == 2·n_trades_closed + n_open_positions`, `n_orders <= n_signals`),
     `n_bars == governed BTC∪ETH event-time union`, `rows_consumed_strategy ==
     warmup+slice rows`, `rows_consumed_fine == 5m rows closing in slice`.
   - Trades ↔ summary reconciliation for ALL configs: 0 count mismatches,
     gross/net max diff ≤ 4.5e-13 USDT; fees equality for all rows without an
     open position; concurrency cap violations **0** (max_open 2); same-symbol
     overlap max 1; `exit_px == governed 10m close` for **ALL 14,688 trades**;
     `entry_ts % 300000 == 0`, `entry_ts` first 5m touch + directional touch
     for **ALL 14,688 trades**; fee/gross/net/qty/reason identities for ALL.
   - Provenance for all 3 venues: 4 entries (2×10m + 2×5m), `sha256`,
     `manifest_sha256`, `verified_sha256` all equal manifest; `rows`,
     `manifest_rows`, `verified_rows` equal manifest; status PASS; path exists;
     `rows_consumed_total > 0`; `slices_fed == len(slices)`; `by_slice` covers
     every slice; top-level `manifest_sha256` equals sha256 of manifest file.
   - **Independent reference simulator spot checks (`verify/ref_sim_v7.py`,
     read-only import): 11/11 PASS** — n_trades_closed, final_equity, fees,
     gross, net, n_signals, n_orders all within 0.01 USDT (trades exact):
     binance_um 2020-01-16/95, 2020-03-16/90, 2023-06-01/95, 2024-03-01/100,
     2026-12-16/100; okx 2026-01-16/95, 2026-06-16/90, 2026-12-16/100;
     bybit 2026-01-16/95, 2026-09-01/100, 2026-12-16/90.
3. External verifier outputs observed (produced by the verifier process, read
   only): `verify/ref_spot_nautilus.json` 14/14 matched;
   `verify/full_audit_report.json` nautilus: coverage 639/639, missing 0,
   extra 0, dups 0, nulls 0; cap_violations 0 on all venues; trade_vs_summary
   0 mismatches; ledger invariants 0 fee/gross/net violations, 0 entry/exit
   alignment violations, fine5_touch checked == touched == n_trades;
   provenance 4/4 datasets sha/rows ok, manifest file sha ok, issues [].

### Precision fix: binance_um BTCUSDT `price_precision=2`, `tick=0.01`

- Earlier run used `1 / 0.1` for binance_um BTCUSDT, which left 93,064/367,452
  BTC 10m closes (all pre-2023, raw 0.01 precision) off the 0.1 tick grid after
  `round(close, 1)`; the external `full_audit.price_checks` raw-close sample
  then read 185/200.
- With the updated SPEC (`2 / 0.01`, same as ETH): binance_um raw-close sample
  check now **200/200**; all 14,688 trades still satisfy `exit_px ==
  governed rounded 10m close` and `entry_px` on the tick grid (0.01); all 5m
  first-touch checks, ledger identities and `ref_sim_v7` spot checks PASS
  (ref_sim updated identically by 104636).
- Effect on binance_um results vs the 1/0.1 run: 11,298 → 11,289 closed trades,
  net realized -46,012.37 → -45,968.16 (BTC `limit = round(c,2) ± 0.01`
  changes entry price / SL-TP levels slightly, and ETH/BTC sizing pool
  arithmetic shifts by a few micro-units); okx/bybit unaffected.

## Implementation notes

- v7 engine = v6 engine adapted: `contract.py` reads venues/symbols/slices/
  paths from the v7 manifest; `data.py` loads the manifest 10m dataset and the
  manifest 5m source ref; `features.py` unchanged from v6/v3.
- v7 fine-fill delta: matching bars fed to Nautilus carry the 10m window's
  5m-refined high/low (`min(low5m, close)`, `max(high5m, close)`), so a
  passive m2 limit fills on the next processed 10m bar iff a governed 5m
  sub-bar in `[bar.timestamp, bar.timestamp+600000)` touches `limit`; fill
  price is fixed at `limit` (maker 2 bps); `entry_ts` = first touching 5m
  sub-bar timestamp (`_first_touch_ts`, `np.searchsorted` + bounded scan).
  No 5m touch ⇒ no fill (TTL = 1 bar). Exits start on the next processed 10m
  bar (fill bar never exits) at that bar's rounded close (taker 5 bps).
  PnL/trade decisions are identical to a 10s fine grid; only `entry_ts`
  resolution is 5m.
- Scoring/ATR/EMA/CLV/vol_ratio, `sl250` (`sl_dist = max(2.5·ATR14, 0.005·c)`,
  `tp_dist = 2·sl_dist`, `sl_dist` drives risk sizing), 200-bar warmup, 5000
  USDT start, 1% risk, 3x, 90% pool, score-weighted batch allocation, 3-loss
  /48-bar cooldown, caps (max_positions 2, OKX 500 contracts), BTC→ETH order,
  Sharpe annualization `sqrt(365·86400000/600000)` — all identical to v6/v3.
- `binance_um` instrument: `ct_val=1`, **BTC prec 2/tick 0.01** (precision
  fix), ETH prec 2/tick 0.01, qty step 0.001, min 0.001, sprec 3, no max_qty;
  Nautilus venue id `BINANCE_UM` (output `exchange` column stays `binance_um`).
- Nautilus `BarSpecification` uses placeholder step 1 min with
  `AggregationSource.EXTERNAL`; true `close_dt` in `ts_event`;
  `add_data(validate=False, sort=True)`, `run_analysis=False`.
