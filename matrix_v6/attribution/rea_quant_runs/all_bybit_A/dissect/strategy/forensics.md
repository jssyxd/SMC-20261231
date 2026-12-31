---
strategymd: 1
part: forensics
tokens: 570
---

# Execution Forensics (Observed Measurements)

## Headline Ledger Metrics
- **Positions**: 19000 total (19000 closed, 0 partial) | **Fills**: 38000 (38000 logical orders) | **Symbols**: 2393
- **Direction Mix**: 5266 LONG / 13734 SHORT | **Trading Net PnL**: `$-4,270.43` | **Win Rate**: `36.55%` | **PF**: `0.992`
- **Daily Sharpe (ann., calendar-day)**: `2.824` (106 active / 106 calendar days) | **Realized MaxDD**: `-100.0%` | **Carry Share**: `-0.0%`
- **Hold Time**: median `7065.0s`, p90 `45000.0s` (wins `9600.0s` vs losses `5760.0s`)
- **PnL Concentration**: Top-1 `None`, Top-2 `None`, PnL ex-Top-2 `$-5,122.28`

## Bot-ness Gate & Structural Fingerprints
- **Bot-ness Score**: `55.2 / 100` (`FULL_ORDER_TAPE`) → **`CONFIRMED_SYSTEMATIC_BOT`**
- **Breakdown**: `{"clock_and_batch_timing": 21.2, "passive_execution_discipline": 20.0, "lattice_and_tick_precision": 0.0, "deterministic_sizing_law": 0.0, "exit_slicing_twap": 0.0, "cross_account_or_portfolio_sync": 14.0, "statistical_systematic_signal": 0.0}`
- **Reconciliation Summary**: `{"status": "reconstructed_from_fills"}`
- **Clock Regularity**: boundary=`5m_boundary` (hit `45.7%`, lift `13.71x`), rayleigh=`24h_utc_phase` (R=`0.0713`, p=`1.0103818313701331e-42`, phase_hr=`14.248`), close_1h_rate=`21.5%` (2.58x), REST_burst=`0.0%`, tied_ms=`0.0%`
- **Passive / Limit Mode**: passive share=`100.0%`, median maker ratio=`0.499`, fills/order=`1.0`, orders/day=`358.63`, median limit lag=`na`
- **Price Lattice & Tick Front-Running**: multi-rung batches=`0`, arithmetic exact=`0`, arithmetic w/ gaps=`0`, geometric=`0`, coarse_tick_walks=`0`, conformity=`0.0%`, 10-tick front-run=`0/0` (`0.0%`)
- **Sizing Law**: `variable_or_volatility_scaled` (basis=`logical_entry_orders`, median rung `$5719.02`, discrete coverage `0.0%`, eq_frac_cv `2.156`, inv_vol_r `None`, ramp `None`)
- **Exit Slicing (TWAP)**: market close share=`100.0%`, positions w/ ≥3 equal MARKET clips=`0`, div-10 matches=`0`, median adjacent clip gap=`na`
- **Portfolio Waves & Concurrency**: peak concurrent=`91`, peak gross=`$518,096.42`, est peak lev=`35.662x`, simultaneous L/S=`73.5%`, multi-sym waves=`3981` (share `80.3%`, within-wave CV `0.225652`), fixed-K mode=`39` (purity `4.7%`)
