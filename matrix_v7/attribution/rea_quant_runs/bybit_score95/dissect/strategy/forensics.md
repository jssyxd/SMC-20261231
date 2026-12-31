---
strategymd: 1
part: forensics
tokens: 844
---

# Execution Forensics (Observed Measurements)

## Headline Ledger Metrics
- **Positions**: 580 total (580 closed, 0 partial) | **Fills**: 1160 (1160 logical orders) | **Symbols**: 2
- **Direction Mix**: 0 LONG / 580 SHORT | **Trading Net PnL**: `$2,118.97` | **Win Rate**: `38.28%` | **PF**: `1.123`
- **Daily Sharpe (ann., calendar-day)**: `1.174` (262 active / 347 calendar days) | **Realized MaxDD**: `-44.365%` | **Carry Share**: `0.0%`
- **Hold Time**: median `9600.0s`, p90 `43200.0s` (wins `14400.0s` vs losses `7800.0s`)
- **PnL Concentration**: Top-1 `0.1138`, Top-2 `0.2126`, PnL ex-Top-2 `$1,668.50`

## Bot-ness Gate & Structural Fingerprints
- **Bot-ness Score**: `60.0 / 100` (`FULL_ORDER_TAPE`) → **`CONFIRMED_SYSTEMATIC_BOT`**
- **Breakdown**: `{"clock_and_batch_timing": 25.0, "passive_execution_discipline": 20.0, "lattice_and_tick_precision": 0.0, "deterministic_sizing_law": 15.0, "exit_slicing_twap": 0.0, "cross_account_or_portfolio_sync": 0.0, "statistical_systematic_signal": 0.0}`
- **Reconciliation Summary**: `{"status": "reconstructed_from_fills"}`
- **Clock Regularity**: boundary=`5m_boundary` (hit `100.0%`, lift `30.0x`), rayleigh=`None` (R=`0.0`, p=`1.0`, phase_hr=`None`), close_1h_rate=`19.5%` (2.34x), REST_burst=`0.0%`, tied_ms=`0.0%`
- **Passive / Limit Mode**: passive share=`100.0%`, median maker ratio=`0.4988`, fills/order=`1.0`, orders/day=`3.35`, median limit lag=`na`
- **Price Lattice & Tick Front-Running**: multi-rung batches=`0`, arithmetic exact=`0`, arithmetic w/ gaps=`0`, geometric=`0`, coarse_tick_walks=`0`, conformity=`0.0%`, 10-tick front-run=`0/0` (`0.0%`)
- **Sizing Law**: `inverse_volatility_risk_budget` (basis=`logical_entry_orders`, median rung `$6039.19`, discrete coverage `9.1%`, eq_frac_cv `0.3688`, inv_vol_r `-0.5882`, ramp `None`)
- **Detected Discrete Notional Tiers**: $6642.26 (n=29), $9745.98 (n=24)
- **Exit Slicing (TWAP)**: market close share=`100.0%`, positions w/ ≥3 equal MARKET clips=`0`, div-10 matches=`0`, median adjacent clip gap=`na`
- **Portfolio Waves & Concurrency**: peak concurrent=`2`, peak gross=`$14,690.02`, est peak lev=`2.449x`, simultaneous L/S=`0.0%`, multi-sym waves=`46` (share `15.9%`, within-wave CV `0.034508`), fixed-K mode=`1` (purity `69.3%`)

## Post-Fill Markout Curve (Observed)
| Horizon | Source | All Median % | All IQR % | Pos Rate | Still-Open Median % | Still-Open N |
| ---: | :---: | ---: | :---: | ---: | ---: | ---: |
| +300s | 5m | -0.028% | [-0.12%, +0.05%] | 39.7% | -0.0277 | 580 |
| +900s | 5m | -0.028% | [-0.18%, +0.12%] | 42.8% | -0.0228 | 548 |
| +3600s | 5m | -0.037% | [-0.32%, +0.28%] | 45.3% | 0.0081 | 449 |

## Tail Stress & Underwater Winners (MAE)
- Enriched positions: `580`, median MAE `0.572%`, median MFE `0.744%`, max MAE `3.663%`, underwater winners (>20% MAE): `0`
  - `ETHUSDT` SHORT @ 2026-03-23T06:40:00Z: MAE `0.9724%`, est eq stress `-0.765%`, net PnL `$-299.92`
  - `ETHUSDT` SHORT @ 2026-06-11T17:20:00Z: MAE `3.0156%`, est eq stress `-2.577%`, net PnL `$-125.21`
  - `ETHUSDT` SHORT @ 2026-11-16T05:40:00Z: MAE `2.0147%`, est eq stress `-1.878%`, net PnL `$-108.25`
  - `BTCUSDT` SHORT @ 2026-11-13T13:00:00Z: MAE `1.1436%`, est eq stress `-2.027%`, net PnL `$-94.67`
  - `ETHUSDT` SHORT @ 2026-09-16T17:40:00Z: MAE `1.2817%`, est eq stress `-1.592%`, net PnL `$-92.62`
