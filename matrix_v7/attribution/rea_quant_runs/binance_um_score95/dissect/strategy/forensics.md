---
strategymd: 1
part: forensics
tokens: 856
---

# Execution Forensics (Observed Measurements)

## Headline Ledger Metrics
- **Positions**: 3763 total (3763 closed, 0 partial) | **Fills**: 7526 (7526 logical orders) | **Symbols**: 2
- **Direction Mix**: 0 LONG / 3763 SHORT | **Trading Net PnL**: `$-15,322.72` | **Win Rate**: `33.86%` | **PF**: `0.873`
- **Daily Sharpe (ann., calendar-day)**: `1.849` (1884 active / 2537 calendar days) | **Realized MaxDD**: `-100.0%` | **Carry Share**: `-0.0%`
- **Hold Time**: median `9600.0s`, p90 `43200.0s` (wins `11400.0s` vs losses `9000.0s`)
- **PnL Concentration**: Top-1 `None`, Top-2 `None`, PnL ex-Top-2 `$-16,169.81`

## Bot-ness Gate & Structural Fingerprints
- **Bot-ness Score**: `60.0 / 100` (`FULL_ORDER_TAPE`) → **`CONFIRMED_SYSTEMATIC_BOT`**
- **Breakdown**: `{"clock_and_batch_timing": 25.0, "passive_execution_discipline": 20.0, "lattice_and_tick_precision": 0.0, "deterministic_sizing_law": 15.0, "exit_slicing_twap": 0.0, "cross_account_or_portfolio_sync": 0.0, "statistical_systematic_signal": 0.0}`
- **Reconciliation Summary**: `{"status": "reconstructed_from_fills"}`
- **Clock Regularity**: boundary=`5m_boundary` (hit `100.0%`, lift `30.0x`), rayleigh=`24h_utc_phase` (R=`0.0831`, p=`5.140652137101733e-12`, phase_hr=`10.004`), close_1h_rate=`18.6%` (2.24x), REST_burst=`0.0%`, tied_ms=`0.0%`
- **Passive / Limit Mode**: passive share=`100.0%`, median maker ratio=`0.4987`, fills/order=`1.0`, orders/day=`2.97`, median limit lag=`na`
- **Price Lattice & Tick Front-Running**: multi-rung batches=`0`, arithmetic exact=`0`, arithmetic w/ gaps=`0`, geometric=`0`, coarse_tick_walks=`0`, conformity=`0.0%`, 10-tick front-run=`0/0` (`0.0%`)
- **Sizing Law**: `inverse_volatility_risk_budget` (basis=`logical_entry_orders`, median rung `$5203.38`, discrete coverage `8.1%`, eq_frac_cv `1.0469`, inv_vol_r `-0.7397`, ramp `None`)
- **Detected Discrete Notional Tiers**: $9927.1 (n=153), $6628.96 (n=150)
- **Exit Slicing (TWAP)**: market close share=`100.0%`, positions w/ ≥3 equal MARKET clips=`0`, div-10 matches=`0`, median adjacent clip gap=`na`
- **Portfolio Waves & Concurrency**: peak concurrent=`2`, peak gross=`$15,627.59`, est peak lev=`6.029x`, simultaneous L/S=`0.0%`, multi-sym waves=`360` (share `19.1%`, within-wave CV `0.082064`), fixed-K mode=`None` (purity `0.0%`)

## Post-Fill Markout Curve (Observed)
| Horizon | Source | All Median % | All IQR % | Pos Rate | Still-Open Median % | Still-Open N |
| ---: | :---: | ---: | :---: | ---: | ---: | ---: |
| +300s | 5m | -0.024% | [-0.12%, +0.09%] | 42.8% | -0.0235 | 3763 |
| +900s | 5m | -0.033% | [-0.20%, +0.15%] | 44.0% | -0.0289 | 3590 |
| +3600s | 5m | -0.064% | [-0.40%, +0.31%] | 44.3% | -0.0213 | 3012 |

## Tail Stress & Underwater Winners (MAE)
- Enriched positions: `3763`, median MAE `0.643%`, median MFE `0.81%`, max MAE `6.842%`, underwater winners (>20% MAE): `0`
  - `ETHUSDT` SHORT @ 2026-03-23T06:40:00Z: MAE `0.9866%`, est eq stress `-3.779%`, net PnL `$-305.04`
  - `BTCUSDT` SHORT @ 2021-11-22T13:20:00Z: MAE `2.3338%`, est eq stress `-15.226%`, net PnL `$-181.72`
  - `BTCUSDT` SHORT @ 2021-01-29T08:20:00Z: MAE `3.6341%`, est eq stress `-3.119%`, net PnL `$-171.61`
  - `ETHUSDT` SHORT @ 2022-08-29T11:10:00Z: MAE `0.8094%`, est eq stress `-3.559%`, net PnL `$-160.09`
  - `BTCUSDT` SHORT @ 2021-10-15T00:10:00Z: MAE `2.0022%`, est eq stress `-7.291%`, net PnL `$-158.07`
