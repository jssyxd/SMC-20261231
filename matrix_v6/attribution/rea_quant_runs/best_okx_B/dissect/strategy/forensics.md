---
strategymd: 1
part: forensics
tokens: 848
---

# Execution Forensics (Observed Measurements)

## Headline Ledger Metrics
- **Positions**: 200 total (200 closed, 0 partial) | **Fills**: 400 (400 logical orders) | **Symbols**: 3
- **Direction Mix**: 0 LONG / 200 SHORT | **Trading Net PnL**: `$2,298.96` | **Win Rate**: `42.00%` | **PF**: `1.498`
- **Daily Sharpe (ann., calendar-day)**: `3.157` (71 active / 106 calendar days) | **Realized MaxDD**: `-12.717%` | **Carry Share**: `0.0%`
- **Hold Time**: median `18900.0s`, p90 `68580.0s` (wins `31050.0s` vs losses `13500.0s`)
- **PnL Concentration**: Top-1 `0.0921`, Top-2 `0.1824`, PnL ex-Top-2 `$1,879.71`

## Bot-ness Gate & Structural Fingerprints
- **Bot-ness Score**: `54.0 / 100` (`FULL_ORDER_TAPE`) → **`LIKELY_SYSTEMATIC_OR_SEMI_AUTO`**
- **Breakdown**: `{"clock_and_batch_timing": 25.0, "passive_execution_discipline": 20.0, "lattice_and_tick_precision": 0.0, "deterministic_sizing_law": 0.0, "exit_slicing_twap": 0.0, "cross_account_or_portfolio_sync": 0.0, "statistical_systematic_signal": 9.0}`
- **Reconciliation Summary**: `{"status": "reconstructed_from_fills"}`
- **Clock Regularity**: boundary=`15m_boundary` (hit `100.0%`, lift `45.0x`), rayleigh=`None` (R=`0.0`, p=`1.0`, phase_hr=`None`), close_1h_rate=`24.5%` (2.94x), REST_burst=`0.0%`, tied_ms=`0.0%`
- **Passive / Limit Mode**: passive share=`100.0%`, median maker ratio=`0.4989`, fills/order=`1.0`, orders/day=`3.79`, median limit lag=`na`
- **Price Lattice & Tick Front-Running**: multi-rung batches=`0`, arithmetic exact=`0`, arithmetic w/ gaps=`0`, geometric=`0`, coarse_tick_walks=`0`, conformity=`0.0%`, 10-tick front-run=`0/0` (`0.0%`)
- **Sizing Law**: `variable_or_volatility_scaled` (basis=`logical_entry_orders`, median rung `$3553.39`, discrete coverage `26.5%`, eq_frac_cv `0.3652`, inv_vol_r `-0.6177`, ramp `None`)
- **Detected Discrete Notional Tiers**: $3409.5 (n=11), $3852.0 (n=9), $4183.53 (n=9), $2897.11 (n=8), $3591.75 (n=8), $3691.87 (n=8)
- **Exit Slicing (TWAP)**: market close share=`100.0%`, positions w/ ≥3 equal MARKET clips=`0`, div-10 matches=`0`, median adjacent clip gap=`na`
- **Portfolio Waves & Concurrency**: peak concurrent=`2`, peak gross=`$12,055.65`, est peak lev=`2.402x`, simultaneous L/S=`0.0%`, multi-sym waves=`26` (share `26.0%`, within-wave CV `0.102274`), fixed-K mode=`2` (purity `57.4%`)

## Post-Fill Markout Curve (Observed)
| Horizon | Source | All Median % | All IQR % | Pos Rate | Still-Open Median % | Still-Open N |
| ---: | :---: | ---: | :---: | ---: | ---: | ---: |
| +900s | 15m | +0.043% | [-0.07%, +0.21%] | 63.0% | 0.0432 | 200 |
| +3600s | 15m | +0.011% | [-0.28%, +0.34%] | 51.0% | 0.0455 | 175 |

## Tail Stress & Underwater Winners (MAE)
- Enriched positions: `200`, median MAE `0.722%`, median MFE `1.141%`, max MAE `4.78%`, underwater winners (>20% MAE): `0`
  - `ETHUSDTSWAP` SHORT @ 2026-10-20T06:00:00Z: MAE `0.206%`, est eq stress `-0.226%`, net PnL `$-162.18`
  - `BTCUSDTSWAP` SHORT @ 2026-10-20T06:00:00Z: MAE `0.1243%`, est eq stress `-0.162%`, net PnL `$-121.41`
  - `BTCUSDTSWAP` SHORT @ 2026-11-15T01:30:00Z: MAE `3.1165%`, est eq stress `-1.362%`, net PnL `$-88.86`
  - `BTCUSDTSWAP` SHORT @ 2026-10-29T10:30:00Z: MAE `0.4028%`, est eq stress `-0.477%`, net PnL `$-73.07`
  - `ETHUSDTSWAP` SHORT @ 2026-12-11T12:45:00Z: MAE `1.5306%`, est eq stress `-0.932%`, net PnL `$-67.58`
