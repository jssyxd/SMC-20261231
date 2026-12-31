---
strategymd: 1
part: forensics
tokens: 848
---

# Execution Forensics (Observed Measurements)

## Headline Ledger Metrics
- **Positions**: 158 total (158 closed, 0 partial) | **Fills**: 316 (316 logical orders) | **Symbols**: 2
- **Direction Mix**: 0 LONG / 158 SHORT | **Trading Net PnL**: `$2,957.93` | **Win Rate**: `47.47%` | **PF**: `1.802`
- **Daily Sharpe (ann., calendar-day)**: `4.688` (77 active / 105 calendar days) | **Realized MaxDD**: `-14.646%` | **Carry Share**: `0.0%`
- **Hold Time**: median `9000.0s`, p90 `47104.0s` (wins `14980.0s` vs losses `8400.0s`)
- **PnL Concentration**: Top-1 `0.0714`, Top-2 `0.1369`, PnL ex-Top-2 `$2,552.85`

## Bot-ness Gate & Structural Fingerprints
- **Bot-ness Score**: `72.0 / 100` (`FULL_ORDER_TAPE`) → **`CONFIRMED_SYSTEMATIC_BOT`**
- **Breakdown**: `{"clock_and_batch_timing": 25.0, "passive_execution_discipline": 20.0, "lattice_and_tick_precision": 0.0, "deterministic_sizing_law": 15.0, "exit_slicing_twap": 0.0, "cross_account_or_portfolio_sync": 0.0, "statistical_systematic_signal": 12.0}`
- **Reconciliation Summary**: `{"status": "reconstructed_from_fills"}`
- **Clock Regularity**: boundary=`5m_boundary` (hit `85.4%`, lift `25.63x`), rayleigh=`None` (R=`0.0`, p=`1.0`, phase_hr=`None`), close_1h_rate=`19.6%` (2.35x), REST_burst=`0.0%`, tied_ms=`0.0%`
- **Passive / Limit Mode**: passive share=`100.0%`, median maker ratio=`0.4992`, fills/order=`1.0`, orders/day=`3.04`, median limit lag=`na`
- **Price Lattice & Tick Front-Running**: multi-rung batches=`0`, arithmetic exact=`0`, arithmetic w/ gaps=`0`, geometric=`0`, coarse_tick_walks=`0`, conformity=`0.0%`, 10-tick front-run=`0/0` (`0.0%`)
- **Sizing Law**: `inverse_volatility_risk_budget` (basis=`logical_entry_orders`, median rung `$5535.4`, discrete coverage `29.1%`, eq_frac_cv `0.4341`, inv_vol_r `-0.6625`, ramp `None`)
- **Detected Discrete Notional Tiers**: $6073.93 (n=10), $9248.16 (n=10), $5115.88 (n=8), $4563.05 (n=6), $5759.61 (n=6), $6486.57 (n=6)
- **Exit Slicing (TWAP)**: market close share=`100.0%`, positions w/ ≥3 equal MARKET clips=`0`, div-10 matches=`0`, median adjacent clip gap=`na`
- **Portfolio Waves & Concurrency**: peak concurrent=`2`, peak gross=`$15,193.19`, est peak lev=`2.185x`, simultaneous L/S=`0.0%`, multi-sym waves=`12` (share `15.2%`, within-wave CV `0.057219`), fixed-K mode=`1` (purity `74.1%`)

## Post-Fill Markout Curve (Observed)
| Horizon | Source | All Median % | All IQR % | Pos Rate | Still-Open Median % | Still-Open N |
| ---: | :---: | ---: | :---: | ---: | ---: | ---: |
| +900s | 15m | -0.052% | [-0.19%, +0.13%] | 41.8% | -0.0393 | 150 |
| +3600s | 15m | -0.013% | [-0.28%, +0.38%] | 48.1% | 0.0188 | 124 |

## Tail Stress & Underwater Winners (MAE)
- Enriched positions: `158`, median MAE `0.686%`, median MFE `1.058%`, max MAE `2.807%`, underwater winners (>20% MAE): `0`
  - `ETHUSDTSWAP` SHORT @ 2026-09-16T17:40:00Z: MAE `2.2829%`, est eq stress `-2.42%`, net PnL `$-92.19`
  - `BTCUSDTSWAP` SHORT @ 2026-11-16T12:10:00Z: MAE `2.3336%`, est eq stress `-1.716%`, net PnL `$-87.45`
  - `BTCUSDTSWAP` SHORT @ 2026-12-22T01:11:10Z: MAE `1.2177%`, est eq stress `-1.096%`, net PnL `$-81.91`
  - `ETHUSDTSWAP` SHORT @ 2026-12-07T01:10:00Z: MAE `2.1662%`, est eq stress `-0.988%`, net PnL `$-69.04`
  - `BTCUSDTSWAP` SHORT @ 2026-09-25T06:30:00Z: MAE `0.7451%`, est eq stress `-1.404%`, net PnL `$-66.03`
