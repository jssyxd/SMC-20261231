---
strategymd: 1
part: forensics
tokens: 855
---

# Execution Forensics (Observed Measurements)

## Headline Ledger Metrics
- **Positions**: 553 total (553 closed, 0 partial) | **Fills**: 1106 (1106 logical orders) | **Symbols**: 2
- **Direction Mix**: 0 LONG / 553 SHORT | **Trading Net PnL**: `$1,870.85` | **Win Rate**: `37.97%` | **PF**: `1.117`
- **Daily Sharpe (ann., calendar-day)**: `1.064` (260 active / 347 calendar days) | **Realized MaxDD**: `-46.25%` | **Carry Share**: `0.0%`
- **Hold Time**: median `9000.0s`, p90 `45360.0s` (wins `13800.0s` vs losses `8400.0s`)
- **PnL Concentration**: Top-1 `0.1652`, Top-2 `0.2782`, PnL ex-Top-2 `$1,350.38`

## Bot-ness Gate & Structural Fingerprints
- **Bot-ness Score**: `60.0 / 100` (`FULL_ORDER_TAPE`) → **`CONFIRMED_SYSTEMATIC_BOT`**
- **Breakdown**: `{"clock_and_batch_timing": 25.0, "passive_execution_discipline": 20.0, "lattice_and_tick_precision": 0.0, "deterministic_sizing_law": 15.0, "exit_slicing_twap": 0.0, "cross_account_or_portfolio_sync": 0.0, "statistical_systematic_signal": 0.0}`
- **Reconciliation Summary**: `{"status": "reconstructed_from_fills"}`
- **Clock Regularity**: boundary=`5m_boundary` (hit `100.0%`, lift `30.0x`), rayleigh=`4h_phase` (R=`0.1179`, p=`0.00046013692754132504`, phase_hr=`1.682`), close_1h_rate=`18.6%` (2.24x), REST_burst=`0.0%`, tied_ms=`0.0%`
- **Passive / Limit Mode**: passive share=`100.0%`, median maker ratio=`0.4988`, fills/order=`1.0`, orders/day=`3.19`, median limit lag=`na`
- **Price Lattice & Tick Front-Running**: multi-rung batches=`0`, arithmetic exact=`0`, arithmetic w/ gaps=`0`, geometric=`0`, coarse_tick_walks=`0`, conformity=`0.0%`, 10-tick front-run=`0/0` (`0.0%`)
- **Sizing Law**: `inverse_volatility_risk_budget` (basis=`logical_entry_orders`, median rung `$6034.3`, discrete coverage `9.4%`, eq_frac_cv `0.3784`, inv_vol_r `-0.6224`, ramp `None`)
- **Detected Discrete Notional Tiers**: $6173.99 (n=28), $9296.35 (n=24)
- **Exit Slicing (TWAP)**: market close share=`100.0%`, positions w/ ≥3 equal MARKET clips=`0`, div-10 matches=`0`, median adjacent clip gap=`na`
- **Portfolio Waves & Concurrency**: peak concurrent=`2`, peak gross=`$15,193.19`, est peak lev=`2.59x`, simultaneous L/S=`0.0%`, multi-sym waves=`53` (share `19.2%`, within-wave CV `0.054373`), fixed-K mode=`1` (purity `72.8%`)

## Post-Fill Markout Curve (Observed)
| Horizon | Source | All Median % | All IQR % | Pos Rate | Still-Open Median % | Still-Open N |
| ---: | :---: | ---: | :---: | ---: | ---: | ---: |
| +300s | 5m | -0.027% | [-0.13%, +0.06%] | 41.9% | -0.0268 | 553 |
| +900s | 5m | -0.044% | [-0.18%, +0.11%] | 40.5% | -0.0398 | 524 |
| +3600s | 5m | -0.052% | [-0.29%, +0.28%] | 44.3% | -0.0168 | 435 |

## Tail Stress & Underwater Winners (MAE)
- Enriched positions: `553`, median MAE `0.559%`, median MFE `0.727%`, max MAE `4.127%`, underwater winners (>20% MAE): `0`
  - `ETHUSDTSWAP` SHORT @ 2026-03-23T06:40:00Z: MAE `0.9566%`, est eq stress `-0.829%`, net PnL `$-303.32`
  - `ETHUSDTSWAP` SHORT @ 2026-02-24T01:40:00Z: MAE `4.127%`, est eq stress `-2.36%`, net PnL `$-122.40`
  - `ETHUSDTSWAP` SHORT @ 2026-06-11T14:20:00Z: MAE `2.5271%`, est eq stress `-2.368%`, net PnL `$-103.76`
  - `BTCUSDTSWAP` SHORT @ 2026-06-14T14:30:00Z: MAE `0.1047%`, est eq stress `-0.198%`, net PnL `$-103.08`
  - `ETHUSDTSWAP` SHORT @ 2026-02-08T07:10:00Z: MAE `1.317%`, est eq stress `-1.33%`, net PnL `$-93.51`
