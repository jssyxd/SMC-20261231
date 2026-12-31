---
strategymd: 1
part: forensics
tokens: 852
---

# Execution Forensics (Observed Measurements)

## Headline Ledger Metrics
- **Positions**: 196 total (196 closed, 0 partial) | **Fills**: 392 (392 logical orders) | **Symbols**: 3
- **Direction Mix**: 0 LONG / 196 SHORT | **Trading Net PnL**: `$2,327.71` | **Win Rate**: `42.35%` | **PF**: `1.414`
- **Daily Sharpe (ann., calendar-day)**: `3.035` (73 active / 105 calendar days) | **Realized MaxDD**: `-16.806%` | **Carry Share**: `0.0%`
- **Hold Time**: median `28610.0s`, p90 `125835.0s` (wins `38610.0s` vs losses `21500.0s`)
- **PnL Concentration**: Top-1 `0.1811`, Top-2 `0.3057`, PnL ex-Top-2 `$1,616.17`

## Bot-ness Gate & Structural Fingerprints
- **Bot-ness Score**: `51.4 / 100` (`FULL_ORDER_TAPE`) → **`LIKELY_SYSTEMATIC_OR_SEMI_AUTO`**
- **Breakdown**: `{"clock_and_batch_timing": 22.4, "passive_execution_discipline": 20.0, "lattice_and_tick_precision": 0.0, "deterministic_sizing_law": 0.0, "exit_slicing_twap": 0.0, "cross_account_or_portfolio_sync": 0.0, "statistical_systematic_signal": 9.0}`
- **Reconciliation Summary**: `{"status": "reconstructed_from_fills"}`
- **Clock Regularity**: boundary=`1h_boundary` (hit `59.7%`, lift `14.33x`), rayleigh=`1h_phase` (R=`0.8033`, p=`1.1799146481002824e-55`, phase_hr=`0.044`), close_1h_rate=`100.0%` (12.0x), REST_burst=`0.0%`, tied_ms=`0.0%`
- **Passive / Limit Mode**: passive share=`100.0%`, median maker ratio=`0.4984`, fills/order=`1.0`, orders/day=`3.74`, median limit lag=`na`
- **Price Lattice & Tick Front-Running**: multi-rung batches=`0`, arithmetic exact=`0`, arithmetic w/ gaps=`0`, geometric=`0`, coarse_tick_walks=`0`, conformity=`0.0%`, 10-tick front-run=`0/0` (`0.0%`)
- **Sizing Law**: `variable_or_volatility_scaled` (basis=`logical_entry_orders`, median rung `$3665.68`, discrete coverage `31.1%`, eq_frac_cv `0.4193`, inv_vol_r `-0.7123`, ramp `None`)
- **Detected Discrete Notional Tiers**: $2558.02 (n=9), $4418.51 (n=9), $3791.76 (n=8), $3495.82 (n=7), $3570.96 (n=7), $3916.53 (n=7)
- **Exit Slicing (TWAP)**: market close share=`100.0%`, positions w/ ≥3 equal MARKET clips=`0`, div-10 matches=`0`, median adjacent clip gap=`na`
- **Portfolio Waves & Concurrency**: peak concurrent=`2`, peak gross=`$12,149.81`, est peak lev=`2.485x`, simultaneous L/S=`0.0%`, multi-sym waves=`23` (share `23.5%`, within-wave CV `0.106048`), fixed-K mode=`2` (purity `71.4%`)

## Post-Fill Markout Curve (Observed)
| Horizon | Source | All Median % | All IQR % | Pos Rate | Still-Open Median % | Still-Open N |
| ---: | :---: | ---: | :---: | ---: | ---: | ---: |
| +900s | 15m | +0.011% | [-0.19%, +0.25%] | 51.0% | 0.0113 | 196 |
| +3600s | 15m | +0.004% | [-0.33%, +0.35%] | 50.5% | 0.0036 | 174 |

## Tail Stress & Underwater Winners (MAE)
- Enriched positions: `196`, median MAE `0.86%`, median MFE `1.302%`, max MAE `4.602%`, underwater winners (>20% MAE): `0`
  - `ETHUSDT` SHORT @ 2026-10-19T18:00:00Z: MAE `2.9506%`, est eq stress `-2.677%`, net PnL `$-133.02`
  - `BNBUSDT` SHORT @ 2026-11-01T02:01:40Z: MAE `0.5603%`, est eq stress `-0.797%`, net PnL `$-120.95`
  - `BNBUSDT` SHORT @ 2026-10-11T11:03:40Z: MAE `0.4256%`, est eq stress `-0.965%`, net PnL `$-116.71`
  - `BTCUSDT` SHORT @ 2026-12-21T03:01:10Z: MAE `0.8838%`, est eq stress `-0.444%`, net PnL `$-116.70`
  - `ETHUSDT` SHORT @ 2026-10-15T04:00:50Z: MAE `2.848%`, est eq stress `-1.905%`, net PnL `$-107.75`
