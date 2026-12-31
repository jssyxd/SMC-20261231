---
strategymd: 1
part: forensics
tokens: 836
---

# Execution Forensics (Observed Measurements)

## Headline Ledger Metrics
- **Positions**: 1615 total (1615 closed, 0 partial) | **Fills**: 3230 (3230 logical orders) | **Symbols**: 2
- **Direction Mix**: 0 LONG / 1615 SHORT | **Trading Net PnL**: `$-7,324.73` | **Win Rate**: `32.82%` | **PF**: `0.862`
- **Daily Sharpe (ann., calendar-day)**: `0.683` (808 active / 1080 calendar days) | **Realized MaxDD**: `-100.0%` | **Carry Share**: `-0.0%`
- **Hold Time**: median `9600.0s`, p90 `42600.0s` (wins `11400.0s` vs losses `9000.0s`)
- **PnL Concentration**: Top-1 `None`, Top-2 `None`, PnL ex-Top-2 `$-8,165.81`

## Bot-ness Gate & Structural Fingerprints
- **Bot-ness Score**: `60.0 / 100` (`FULL_ORDER_TAPE`) → **`CONFIRMED_SYSTEMATIC_BOT`**
- **Breakdown**: `{"clock_and_batch_timing": 25.0, "passive_execution_discipline": 20.0, "lattice_and_tick_precision": 0.0, "deterministic_sizing_law": 15.0, "exit_slicing_twap": 0.0, "cross_account_or_portfolio_sync": 0.0, "statistical_systematic_signal": 0.0}`
- **Reconciliation Summary**: `{"status": "reconstructed_from_fills"}`
- **Clock Regularity**: boundary=`5m_boundary` (hit `100.0%`, lift `30.0x`), rayleigh=`1h_phase` (R=`0.1132`, p=`1.030252324031163e-09`, phase_hr=`0.197`), close_1h_rate=`20.5%` (2.46x), REST_burst=`0.0%`, tied_ms=`0.0%`
- **Passive / Limit Mode**: passive share=`100.0%`, median maker ratio=`0.4982`, fills/order=`1.0`, orders/day=`2.99`, median limit lag=`na`
- **Price Lattice & Tick Front-Running**: multi-rung batches=`0`, arithmetic exact=`0`, arithmetic w/ gaps=`0`, geometric=`0`, coarse_tick_walks=`0`, conformity=`0.0%`, 10-tick front-run=`0/0` (`0.0%`)
- **Sizing Law**: `inverse_volatility_risk_budget` (basis=`logical_entry_orders`, median rung `$4201.66`, discrete coverage `0.0%`, eq_frac_cv `1.1471`, inv_vol_r `-0.8332`, ramp `None`)
- **Exit Slicing (TWAP)**: market close share=`100.0%`, positions w/ ≥3 equal MARKET clips=`0`, div-10 matches=`0`, median adjacent clip gap=`na`
- **Portfolio Waves & Concurrency**: peak concurrent=`2`, peak gross=`$14,179.60`, est peak lev=`12.201x`, simultaneous L/S=`0.0%`, multi-sym waves=`172` (share `21.3%`, within-wave CV `0.108994`), fixed-K mode=`None` (purity `0.0%`)

## Post-Fill Markout Curve (Observed)
| Horizon | Source | All Median % | All IQR % | Pos Rate | Still-Open Median % | Still-Open N |
| ---: | :---: | ---: | :---: | ---: | ---: | ---: |
| +300s | 5m | -0.027% | [-0.14%, +0.13%] | 44.2% | -0.0268 | 1615 |
| +900s | 5m | -0.044% | [-0.23%, +0.22%] | 44.1% | -0.0376 | 1540 |
| +3600s | 5m | -0.095% | [-0.50%, +0.41%] | 44.0% | -0.0353 | 1302 |

## Tail Stress & Underwater Winners (MAE)
- Enriched positions: `1615`, median MAE `0.879%`, median MFE `1.008%`, max MAE `6.842%`, underwater winners (>20% MAE): `0`
  - `BTCUSDT` SHORT @ 2021-11-22T13:20:00Z: MAE `2.3338%`, est eq stress `-15.226%`, net PnL `$-181.72`
  - `BTCUSDT` SHORT @ 2021-01-29T08:20:00Z: MAE `3.6341%`, est eq stress `-3.119%`, net PnL `$-171.61`
  - `ETHUSDT` SHORT @ 2022-08-29T11:10:00Z: MAE `0.8094%`, est eq stress `-3.559%`, net PnL `$-160.09`
  - `BTCUSDT` SHORT @ 2021-10-15T00:10:00Z: MAE `2.0022%`, est eq stress `-7.291%`, net PnL `$-158.07`
  - `ETHUSDT` SHORT @ 2020-11-04T14:20:00Z: MAE `1.2938%`, est eq stress `-2.882%`, net PnL `$-142.57`
