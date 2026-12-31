# Matrix v7 vectorbt engine - verification report

Generated: 2026-12-31T13:34:56.621055+00:00  
Self-check runtime: 48.7s  
Overall: **PASS** (139/139 checks)

## Run summary

- Governance gate enforced at run time (`check_governance`): v7 manifest 6/6 10m datasets PASS + 6/6 `source_5m_refs` PASS; `warmup_audit.json` 426/426 entries with `warmup_bars >= 200` and `slice_bars > 0`; `audit_report.json` overall PASS.
- Frozen v7 contract: timeframe=10m, sl_variant=sl250 (`sl_dist=max(2.5*ATR14, 0.005*c)`, `tp_dist=2*sl_dist`), universe=BTC+ETH (max_positions=2, BTC->ETH), direction=short_only, entry_mode=m2_limit_close, min_score in {90,95,100}. Slices read from `manifest.slices_by_exchange[venue]` (binance_um 167, okx 23, bybit 23).
- v7 fine fill: pending m2_limit_close is evaluated on the next processed 10m bar; the fill window `[bar.ts, bar.ts+600000)` is scanned over governed 5m sub-bars from `manifest.source_5m_refs`; first touch fills at `limit`, `entry_ts` = that 5m sub-bar timestamp; no 5m touch => no fill (TTL=1 bar); exit checks start on the next processed 10m bar, exit at bar close, taker 5bps.
- Engine files: `spec.py`, `data.py`, `features.py`, `engine.py` (numba state machine), `vbt_exec.py` (vbt.Portfolio reconciliation), `run_vectorbt_matrix.py`, `self_check.py`. Results: `matrix_v7_20260915/results/vectorbt/{venue}/`.
- Precision fix (per SPEC_V7 amendment from 104636): `binance_um` BTCUSDT price_precision=2 / tick=0.01 (was 1 / 0.1); ETHUSDT was already 2 / 0.01; okx/bybit unchanged. `spec.py` updated and binance_um rerun in full (167 slices, log `logs/run_binance_um_precision_fix.log`); okx/bybit outputs carry over unchanged.
- Run log: `matrix_v7_20260915/vectorbt_engine/logs/run_vectorbt_matrix.log` (all venues); `logs/run_binance_um_precision_fix.log` (binance_um rerun after precision fix); self-check log: `matrix_v7_20260915/vectorbt_engine/logs/self_check.log`.

## Per-venue totals

| venue | slices | summary rows | trades closed | signals | orders | fills | open @end | gross pnl | fees | net realized | 5m rows examined | max concurrent (closed) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| binance_um | 167 | 501 | 11289 | 11727 | 11727 | 22761 | 183 | -1986.95 | 44194.48 | -45968.16 | 12081 | 2 |
| okx | 23 | 69 | 1659 | 1728 | 1728 | 3333 | 15 | 12592.15 | 6996.97 | 5612.54 | 1794 | 2 |
| bybit | 23 | 69 | 1740 | 1812 | 1812 | 3498 | 18 | 13800.68 | 7468.02 | 6356.90 | 1887 | 2 |

## vbt.Portfolio reconciliation

| venue | slices | vbt closed trades | ledger closed trades | max \|equity diff\| | max \|gross diff\| | max \|fee diff\| |
|---|---|---|---|---|---|---|
| binance_um | 167 | 11289 | 11289 | 2.30e-07 | 1.73e-12 | 1.78e-15 |
| okx | 23 | 1659 | 1659 | 1.95e-07 | 1.75e-12 | 1.78e-15 |
| bybit | 23 | 1740 | 1740 | 2.01e-07 | 1.66e-12 | 1.78e-15 |

## Spot checks vs independent `verify/ref_sim_v7.py`

Matched 19/19 spots (summary metrics + full trade ledger, order-insensitive).

| venue | slice | min_score | trades (eng/ref) | final eq (eng/ref) | fees (eng/ref) | signals (eng/ref) | match |
|---|---|---|---|---|---|---|---|
| binance_um | 2020-01-16_2020-02-01 | 95 | 15/15 | 4996.8007/4996.8007 | 58.7356/58.7356 | 15/15 | PASS |
| binance_um | 2020-03-16_2020-04-01 | 90 | 22/22 | 5289.5867/5289.5867 | 45.8352/45.8352 | 22/22 | PASS |
| binance_um | 2021-11-16_2021-12-01 | 100 | 27/27 | 4668.3913/4668.3913 | 81.0793/81.0793 | 27/27 | PASS |
| binance_um | 2023-06-01_2023-06-16 | 95 | 24/24 | 4863.1727/4863.1727 | 128.9293/128.9293 | 25/25 | PASS |
| binance_um | 2024-03-01_2024-03-16 | 100 | 16/16 | 4749.2300/4749.2300 | 61.0737/61.0737 | 16/16 | PASS |
| binance_um | 2025-01-16_2025-02-01 | 90 | 15/15 | 4530.4223/4530.4223 | 46.3916/46.3916 | 18/18 | PASS |
| binance_um | 2026-11-16_2026-12-01 | 95 | 28/28 | 5846.7619/5846.7619 | 116.5238/116.5238 | 29/29 | PASS |
| binance_um | 2026-12-16_2027-01-01 | 100 | 10/10 | 5007.5979/5007.5979 | 43.0147/43.0147 | 10/10 | PASS |
| okx | 2026-01-16_2026-02-01 | 95 | 34/34 | 5586.3904/5586.3904 | 154.6356/154.6356 | 35/35 | PASS |
| okx | 2026-03-01_2026-03-16 | 100 | 27/27 | 4543.4672/4543.4672 | 97.5588/97.5588 | 27/27 | PASS |
| okx | 2026-06-16_2026-07-01 | 90 | 25/25 | 5142.1798/5142.1798 | 112.2572/112.2572 | 26/26 | PASS |
| okx | 2026-09-01_2026-09-16 | 90 | 27/27 | 4549.9455/4549.9455 | 123.9585/123.9585 | 29/29 | PASS |
| okx | 2026-12-16_2027-01-01 | 100 | 15/15 | 5342.5285/5342.5285 | 69.6145/69.6145 | 15/15 | PASS |
| bybit | 2026-01-16_2026-02-01 | 95 | 30/30 | 5820.3958/5820.3958 | 137.9789/137.9789 | 30/30 | PASS |
| bybit | 2026-03-16_2026-04-01 | 90 | 37/37 | 5093.9443/5093.9443 | 152.7001/152.7001 | 37/37 | PASS |
| bybit | 2026-06-16_2026-07-01 | 95 | 27/27 | 5298.8108/5298.8108 | 124.4949/124.4949 | 27/27 | PASS |
| bybit | 2026-09-01_2026-09-16 | 100 | 28/28 | 4685.4651/4685.4651 | 124.7695/124.7695 | 28/28 | PASS |
| bybit | 2026-11-16_2026-12-01 | 100 | 32/32 | 5987.9101/5987.9101 | 116.3833/116.3833 | 33/33 | PASS |
| bybit | 2026-12-16_2027-01-01 | 90 | 15/15 | 5171.2928/5171.2928 | 65.9938/65.9938 | 15/15 | PASS |

## Checks

| check | result | detail |
|---|---|---|
| warmup_audit 426 entries PASS (warmup>=200, slice>0) | PASS | checked=426, bad=0 |
| warmup_audit matches independent recompute (manifest bounds) | PASS | mismatches=0 |
| governed v7 manifest: 6 10m + 6 5m refs PASS | PASS | 10m 6/6, 5m 6/6 |
| audit_report overall PASS | PASS | PASS |
| frozen contract specs match SPEC_V7 section 2 (binance_um BTC prec=2/tick=0.01) | PASS | ok |
| manifest slice_counts 167/23/23 | PASS | {'binance_um': 167, 'okx': 23, 'bybit': 23} |
| binance_um: trades slice files == manifest slices | PASS | 167 files |
| binance_um: summary columns exact | PASS | 29 cols |
| binance_um: summary rows == 501 | PASS | 501 |
| binance_um: summary nulls == 0 | PASS | 0 |
| binance_um: no duplicate keys | PASS | 0 |
| binance_um: complete cartesian coverage (slices x min_score) | PASS | 501/501 missing=0 extra=0 |
| binance_um: slice set == manifest slices | PASS | 167 slices |
| binance_um: labels/domains | PASS | ok |
| binance_um: total_net_pnl == final_equity-5000 | PASS | max 0.000e+00 |
| binance_um: return_pct == total_net_pnl/50 | PASS | max 0.000e+00 |
| binance_um: max_drawdown_pct <= 0 | PASS | max=-2.969412 |
| binance_um: sharpe_annualized finite | PASS | ok |
| binance_um: n_open_positions <= 2 | PASS | max=2 |
| binance_um: n_fills == 2*closed + open | PASS | violations=0 |
| binance_um: n_orders >= entries | PASS | violations=0 |
| binance_um: n_signals >= n_orders | PASS | violations=0 |
| binance_um: n_bars == independent union count | PASS | mismatches=0 |
| binance_um: data_start_utc/data_end_utc match recompute | PASS | start_bad=0 end_bad=0 |
| binance_um: rows_consumed_strategy == warmup+slice per universe | PASS | mismatches=0 |
| binance_um: trades columns exact | PASS | 18 cols |
| binance_um: trades nulls == 0 | PASS | 0 |
| binance_um: trade symbol domain (base symbols BTC/ETH) | PASS | ['BTC', 'ETH'] |
| binance_um: trade side domain (short_only => all SHORT) | PASS | ['SHORT'] |
| binance_um: trade reason domain | PASS | ['STOP_LOSS', 'TAKE_PROFIT'] |
| binance_um: trade labels/domains | PASS | ok |
| binance_um: trades keys subset of summary keys | PASS | orphan=0 |
| binance_um: n_trades_closed == trades count | PASS | mismatches=0 |
| binance_um: gross_pnl == sum(trades.gross_pnl) | PASS | max diff 4.547e-13 |
| binance_um: net_pnl_realized == sum(trades.net_pnl) | PASS | max diff 2.274e-13 |
| binance_um: fees == closed fees + open entry fees (>=0) | PASS | min residual=-4.263e-14 |
| binance_um: n_open==0 => fees == trades fees | PASS | violations=0 |
| binance_um: win_rate recompute | PASS | mismatches=0 |
| binance_um: profit_factor recompute | PASS | mismatches=0 |
| binance_um: concurrent closed positions <= max_positions | PASS | violations=0; max_seen=2 |
| binance_um: same-symbol positions non-overlapping | PASS | violations=0 |
| binance_um: exit_ts > entry_ts | PASS | violations=0 |
| binance_um: provenance entries = 2 strategy + 2 fine = 4 | PASS | 2+2 |
| binance_um: provenance manifest_sha256 matches manifest file | PASS | 1b073151fcc76958580202b58d4db2197aa8f99e74c646c768e6b367ed601e89 |
| binance_um: provenance sha/rows/status match manifest & files | PASS | ok |
| binance_um: provenance per-slice strategy fed/consumed match recompute | PASS | bad=0 |
| binance_um: provenance per-slice fine 5m rows in slice window match | PASS | bad=0 |
| binance_um: summary rows_consumed_fine totals == provenance | PASS | mismatches=0 |
| binance_um: vbt.Portfolio reconciliation (all slices) | PASS | slices=167 closed vbt=11289 ledger=11289 max_eq=2.30e-07 max_gross=1.73e-12 max_fee=1.78e-15 |
| binance_um: trade-level ledger audit (11289 trades) | PASS | 0 violations |
| okx: trades slice files == manifest slices | PASS | 23 files |
| okx: summary columns exact | PASS | 29 cols |
| okx: summary rows == 69 | PASS | 69 |
| okx: summary nulls == 0 | PASS | 0 |
| okx: no duplicate keys | PASS | 0 |
| okx: complete cartesian coverage (slices x min_score) | PASS | 69/69 missing=0 extra=0 |
| okx: slice set == manifest slices | PASS | 23 slices |
| okx: labels/domains | PASS | ok |
| okx: total_net_pnl == final_equity-5000 | PASS | max 0.000e+00 |
| okx: return_pct == total_net_pnl/50 | PASS | max 0.000e+00 |
| okx: max_drawdown_pct <= 0 | PASS | max=-2.622966 |
| okx: sharpe_annualized finite | PASS | ok |
| okx: n_open_positions <= 2 | PASS | max=2 |
| okx: n_fills == 2*closed + open | PASS | violations=0 |
| okx: n_orders >= entries | PASS | violations=0 |
| okx: n_signals >= n_orders | PASS | violations=0 |
| okx: n_bars == independent union count | PASS | mismatches=0 |
| okx: data_start_utc/data_end_utc match recompute | PASS | start_bad=0 end_bad=0 |
| okx: rows_consumed_strategy == warmup+slice per universe | PASS | mismatches=0 |
| okx: trades columns exact | PASS | 18 cols |
| okx: trades nulls == 0 | PASS | 0 |
| okx: trade symbol domain (base symbols BTC/ETH) | PASS | ['BTC', 'ETH'] |
| okx: trade side domain (short_only => all SHORT) | PASS | ['SHORT'] |
| okx: trade reason domain | PASS | ['STOP_LOSS', 'TAKE_PROFIT'] |
| okx: trade labels/domains | PASS | ok |
| okx: trades keys subset of summary keys | PASS | orphan=0 |
| okx: n_trades_closed == trades count | PASS | mismatches=0 |
| okx: gross_pnl == sum(trades.gross_pnl) | PASS | max diff 2.274e-13 |
| okx: net_pnl_realized == sum(trades.net_pnl) | PASS | max diff 2.274e-13 |
| okx: fees == closed fees + open entry fees (>=0) | PASS | min residual=-5.684e-14 |
| okx: n_open==0 => fees == trades fees | PASS | violations=0 |
| okx: win_rate recompute | PASS | mismatches=0 |
| okx: profit_factor recompute | PASS | mismatches=0 |
| okx: concurrent closed positions <= max_positions | PASS | violations=0; max_seen=2 |
| okx: same-symbol positions non-overlapping | PASS | violations=0 |
| okx: exit_ts > entry_ts | PASS | violations=0 |
| okx: provenance entries = 2 strategy + 2 fine = 4 | PASS | 2+2 |
| okx: provenance manifest_sha256 matches manifest file | PASS | 1b073151fcc76958580202b58d4db2197aa8f99e74c646c768e6b367ed601e89 |
| okx: provenance sha/rows/status match manifest & files | PASS | ok |
| okx: provenance per-slice strategy fed/consumed match recompute | PASS | bad=0 |
| okx: provenance per-slice fine 5m rows in slice window match | PASS | bad=0 |
| okx: summary rows_consumed_fine totals == provenance | PASS | mismatches=0 |
| okx: vbt.Portfolio reconciliation (all slices) | PASS | slices=23 closed vbt=1659 ledger=1659 max_eq=1.95e-07 max_gross=1.75e-12 max_fee=1.78e-15 |
| okx: trade-level ledger audit (1659 trades) | PASS | 0 violations |
| bybit: trades slice files == manifest slices | PASS | 23 files |
| bybit: summary columns exact | PASS | 29 cols |
| bybit: summary rows == 69 | PASS | 69 |
| bybit: summary nulls == 0 | PASS | 0 |
| bybit: no duplicate keys | PASS | 0 |
| bybit: complete cartesian coverage (slices x min_score) | PASS | 69/69 missing=0 extra=0 |
| bybit: slice set == manifest slices | PASS | 23 slices |
| bybit: labels/domains | PASS | ok |
| bybit: total_net_pnl == final_equity-5000 | PASS | max 0.000e+00 |
| bybit: return_pct == total_net_pnl/50 | PASS | max 0.000e+00 |
| bybit: max_drawdown_pct <= 0 | PASS | max=-3.996191 |
| bybit: sharpe_annualized finite | PASS | ok |
| bybit: n_open_positions <= 2 | PASS | max=2 |
| bybit: n_fills == 2*closed + open | PASS | violations=0 |
| bybit: n_orders >= entries | PASS | violations=0 |
| bybit: n_signals >= n_orders | PASS | violations=0 |
| bybit: n_bars == independent union count | PASS | mismatches=0 |
| bybit: data_start_utc/data_end_utc match recompute | PASS | start_bad=0 end_bad=0 |
| bybit: rows_consumed_strategy == warmup+slice per universe | PASS | mismatches=0 |
| bybit: trades columns exact | PASS | 18 cols |
| bybit: trades nulls == 0 | PASS | 0 |
| bybit: trade symbol domain (base symbols BTC/ETH) | PASS | ['BTC', 'ETH'] |
| bybit: trade side domain (short_only => all SHORT) | PASS | ['SHORT'] |
| bybit: trade reason domain | PASS | ['STOP_LOSS', 'TAKE_PROFIT'] |
| bybit: trade labels/domains | PASS | ok |
| bybit: trades keys subset of summary keys | PASS | orphan=0 |
| bybit: n_trades_closed == trades count | PASS | mismatches=0 |
| bybit: gross_pnl == sum(trades.gross_pnl) | PASS | max diff 4.547e-13 |
| bybit: net_pnl_realized == sum(trades.net_pnl) | PASS | max diff 2.274e-13 |
| bybit: fees == closed fees + open entry fees (>=0) | PASS | min residual=-2.842e-14 |
| bybit: n_open==0 => fees == trades fees | PASS | violations=0 |
| bybit: win_rate recompute | PASS | mismatches=0 |
| bybit: profit_factor recompute | PASS | mismatches=0 |
| bybit: concurrent closed positions <= max_positions | PASS | violations=0; max_seen=2 |
| bybit: same-symbol positions non-overlapping | PASS | violations=0 |
| bybit: exit_ts > entry_ts | PASS | violations=0 |
| bybit: provenance entries = 2 strategy + 2 fine = 4 | PASS | 2+2 |
| bybit: provenance manifest_sha256 matches manifest file | PASS | 1b073151fcc76958580202b58d4db2197aa8f99e74c646c768e6b367ed601e89 |
| bybit: provenance sha/rows/status match manifest & files | PASS | ok |
| bybit: provenance per-slice strategy fed/consumed match recompute | PASS | bad=0 |
| bybit: provenance per-slice fine 5m rows in slice window match | PASS | bad=0 |
| bybit: summary rows_consumed_fine totals == provenance | PASS | mismatches=0 |
| bybit: vbt.Portfolio reconciliation (all slices) | PASS | slices=23 closed vbt=1740 ledger=1740 max_eq=2.01e-07 max_gross=1.66e-12 max_fee=1.78e-15 |
| bybit: trade-level ledger audit (1740 trades) | PASS | 0 violations |
| spot checks vs verify/ref_sim_v7 (19 spots: summary+trades) | PASS | matched 19/19 |

