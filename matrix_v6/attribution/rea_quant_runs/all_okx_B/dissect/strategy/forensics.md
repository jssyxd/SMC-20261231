---
strategymd: 1
part: forensics
tokens: 567
---

# Execution Forensics (Observed Measurements)

## Headline Ledger Metrics
- **Positions**: 19000 total (19000 closed, 0 partial) | **Fills**: 38000 (38000 logical orders) | **Symbols**: 1468
- **Direction Mix**: 4271 LONG / 14729 SHORT | **Trading Net PnL**: `$91,345.64` | **Win Rate**: `38.92%` | **PF**: `1.163`
- **Daily Sharpe (ann., calendar-day)**: `1.992` (105 active / 106 calendar days) | **Realized MaxDD**: `-100.0%` | **Carry Share**: `0.0%`
- **Hold Time**: median `26990.0s`, p90 `129600.0s` (wins `39590.0s` vs losses `18900.0s`)
- **PnL Concentration**: Top-1 `0.0045`, Top-2 `0.0085`, PnL ex-Top-2 `$90,567.69`

## Bot-ness Gate & Structural Fingerprints
- **Bot-ness Score**: `56.0 / 100` (`FULL_ORDER_TAPE`) → **`CONFIRMED_SYSTEMATIC_BOT`**
- **Breakdown**: `{"clock_and_batch_timing": 22.0, "passive_execution_discipline": 20.0, "lattice_and_tick_precision": 0.0, "deterministic_sizing_law": 0.0, "exit_slicing_twap": 0.0, "cross_account_or_portfolio_sync": 14.0, "statistical_systematic_signal": 0.0}`
- **Reconciliation Summary**: `{"status": "reconstructed_from_fills"}`
- **Clock Regularity**: boundary=`15m_boundary` (hit `66.8%`, lift `30.04x`), rayleigh=`1h_phase` (R=`0.5249`, p=`0.0`, phase_hr=`0.012`), close_1h_rate=`70.8%` (8.5x), REST_burst=`0.0%`, tied_ms=`0.0%`
- **Passive / Limit Mode**: passive share=`100.0%`, median maker ratio=`0.4989`, fills/order=`1.0`, orders/day=`359.34`, median limit lag=`na`
- **Price Lattice & Tick Front-Running**: multi-rung batches=`0`, arithmetic exact=`0`, arithmetic w/ gaps=`0`, geometric=`0`, coarse_tick_walks=`0`, conformity=`0.0%`, 10-tick front-run=`0/0` (`0.0%`)
- **Sizing Law**: `variable_or_volatility_scaled` (basis=`logical_entry_orders`, median rung `$3384.02`, discrete coverage `0.0%`, eq_frac_cv `2.3562`, inv_vol_r `None`, ramp `None`)
- **Exit Slicing (TWAP)**: market close share=`100.0%`, positions w/ ≥3 equal MARKET clips=`0`, div-10 matches=`0`, median adjacent clip gap=`na`
- **Portfolio Waves & Concurrency**: peak concurrent=`341`, peak gross=`$1,275,578.41`, est peak lev=`74.316x`, simultaneous L/S=`48.7%`, multi-sym waves=`1747` (share `97.5%`, within-wave CV `0.107143`), fixed-K mode=`179` (purity `2.8%`)
