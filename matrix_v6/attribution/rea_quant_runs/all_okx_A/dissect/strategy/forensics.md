---
strategymd: 1
part: forensics
tokens: 570
---

# Execution Forensics (Observed Measurements)

## Headline Ledger Metrics
- **Positions**: 19000 total (19000 closed, 0 partial) | **Fills**: 38000 (38000 logical orders) | **Symbols**: 2399
- **Direction Mix**: 5254 LONG / 13746 SHORT | **Trading Net PnL**: `$-12,960.93` | **Win Rate**: `36.35%` | **PF**: `0.974`
- **Daily Sharpe (ann., calendar-day)**: `3.958` (106 active / 106 calendar days) | **Realized MaxDD**: `-100.0%` | **Carry Share**: `-0.0%`
- **Hold Time**: median `6890.0s`, p90 `45600.0s` (wins `9555.0s` vs losses `5460.0s`)
- **PnL Concentration**: Top-1 `None`, Top-2 `None`, PnL ex-Top-2 `$-13,512.40`

## Bot-ness Gate & Structural Fingerprints
- **Bot-ness Score**: `55.3 / 100` (`FULL_ORDER_TAPE`) → **`CONFIRMED_SYSTEMATIC_BOT`**
- **Breakdown**: `{"clock_and_batch_timing": 21.3, "passive_execution_discipline": 20.0, "lattice_and_tick_precision": 0.0, "deterministic_sizing_law": 0.0, "exit_slicing_twap": 0.0, "cross_account_or_portfolio_sync": 14.0, "statistical_systematic_signal": 0.0}`
- **Reconciliation Summary**: `{"status": "reconstructed_from_fills"}`
- **Clock Regularity**: boundary=`5m_boundary` (hit `45.7%`, lift `13.71x`), rayleigh=`24h_utc_phase` (R=`0.0646`, p=`3.9453959302828726e-35`, phase_hr=`14.447`), close_1h_rate=`21.5%` (2.57x), REST_burst=`0.0%`, tied_ms=`0.0%`
- **Passive / Limit Mode**: passive share=`100.0%`, median maker ratio=`0.499`, fills/order=`1.0`, orders/day=`358.63`, median limit lag=`na`
- **Price Lattice & Tick Front-Running**: multi-rung batches=`0`, arithmetic exact=`0`, arithmetic w/ gaps=`0`, geometric=`0`, coarse_tick_walks=`0`, conformity=`0.0%`, 10-tick front-run=`0/0` (`0.0%`)
- **Sizing Law**: `variable_or_volatility_scaled` (basis=`logical_entry_orders`, median rung `$5216.2`, discrete coverage `0.0%`, eq_frac_cv `2.0578`, inv_vol_r `None`, ramp `None`)
- **Exit Slicing (TWAP)**: market close share=`100.0%`, positions w/ ≥3 equal MARKET clips=`0`, div-10 matches=`0`, median adjacent clip gap=`na`
- **Portfolio Waves & Concurrency**: peak concurrent=`90`, peak gross=`$464,710.77`, est peak lev=`40.361x`, simultaneous L/S=`74.8%`, multi-sym waves=`4007` (share `80.6%`, within-wave CV `0.222552`), fixed-K mode=`38` (purity `5.7%`)
