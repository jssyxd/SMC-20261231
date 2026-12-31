---
strategymd: 1
part: forensics
tokens: 870
---

# Execution Forensics (Observed Measurements)

## Headline Ledger Metrics
- **Positions**: 2148 total (2148 closed, 0 partial) | **Fills**: 4296 (4296 logical orders) | **Symbols**: 2
- **Direction Mix**: 0 LONG / 2148 SHORT | **Trading Net PnL**: `$-7,998.00` | **Win Rate**: `34.64%` | **PF**: `0.881`
- **Daily Sharpe (ann., calendar-day)**: `1.65` (1076 active / 1456 calendar days) | **Realized MaxDD**: `-100.0%` | **Carry Share**: `-0.0%`
- **Hold Time**: median `9600.0s`, p90 `44400.0s` (wins `11400.0s` vs losses `8400.0s`)
- **PnL Concentration**: Top-1 `None`, Top-2 `None`, PnL ex-Top-2 `$-8,528.29`

## Bot-ness Gate & Structural Fingerprints
- **Bot-ness Score**: `60.0 / 100` (`FULL_ORDER_TAPE`) → **`CONFIRMED_SYSTEMATIC_BOT`**
- **Breakdown**: `{"clock_and_batch_timing": 25.0, "passive_execution_discipline": 20.0, "lattice_and_tick_precision": 0.0, "deterministic_sizing_law": 15.0, "exit_slicing_twap": 0.0, "cross_account_or_portfolio_sync": 0.0, "statistical_systematic_signal": 0.0}`
- **Reconciliation Summary**: `{"status": "reconstructed_from_fills"}`
- **Clock Regularity**: boundary=`5m_boundary` (hit `100.0%`, lift `30.0x`), rayleigh=`24h_utc_phase` (R=`0.0971`, p=`1.6217297516968153e-09`, phase_hr=`9.954`), close_1h_rate=`17.2%` (2.07x), REST_burst=`0.0%`, tied_ms=`0.0%`
- **Passive / Limit Mode**: passive share=`100.0%`, median maker ratio=`0.4988`, fills/order=`1.0`, orders/day=`2.95`, median limit lag=`na`
- **Price Lattice & Tick Front-Running**: multi-rung batches=`0`, arithmetic exact=`0`, arithmetic w/ gaps=`0`, geometric=`0`, coarse_tick_walks=`0`, conformity=`0.0%`, 10-tick front-run=`0/0` (`0.0%`)
- **Sizing Law**: `inverse_volatility_risk_budget` (basis=`logical_entry_orders`, median rung `$6412.21`, discrete coverage `22.1%`, eq_frac_cv `1.0064`, inv_vol_r `-0.6029`, ramp `None`)
- **Detected Discrete Notional Tiers**: $9819.85 (n=117), $10000.0 (n=96), $6676.71 (n=90), $9582.07 (n=87), $6545.12 (n=85)
- **Exit Slicing (TWAP)**: market close share=`100.0%`, positions w/ ≥3 equal MARKET clips=`0`, div-10 matches=`0`, median adjacent clip gap=`na`
- **Portfolio Waves & Concurrency**: peak concurrent=`2`, peak gross=`$15,627.59`, est peak lev=`6.029x`, simultaneous L/S=`0.0%`, multi-sym waves=`188` (share `17.5%`, within-wave CV `0.029557`), fixed-K mode=`None` (purity `0.0%`)

## Post-Fill Markout Curve (Observed)
| Horizon | Source | All Median % | All IQR % | Pos Rate | Still-Open Median % | Still-Open N |
| ---: | :---: | ---: | :---: | ---: | ---: | ---: |
| +300s | 5m | -0.022% | [-0.11%, +0.07%] | 41.7% | -0.0216 | 2148 |
| +900s | 5m | -0.029% | [-0.17%, +0.11%] | 43.9% | -0.0249 | 2050 |
| +3600s | 5m | -0.053% | [-0.32%, +0.27%] | 44.5% | -0.0156 | 1710 |

## Tail Stress & Underwater Winners (MAE)
- Enriched positions: `2148`, median MAE `0.557%`, median MFE `0.697%`, max MAE `5.984%`, underwater winners (>20% MAE): `0`
  - `ETHUSDT` SHORT @ 2026-03-23T06:40:00Z: MAE `0.9866%`, est eq stress `-3.779%`, net PnL `$-305.04`
  - `BTCUSDT` SHORT @ 2026-01-09T14:50:00Z: MAE `1.0334%`, est eq stress `-15.891%`, net PnL `$-149.23`
  - `BTCUSDT` SHORT @ 2023-04-12T09:00:00Z: MAE `1.8304%`, est eq stress `-5.067%`, net PnL `$-147.48`
  - `BTCUSDT` SHORT @ 2025-12-25T22:50:00Z: MAE `0.9476%`, est eq stress `-20.673%`, net PnL `$-140.28`
  - `BTCUSDT` SHORT @ 2024-08-28T06:30:00Z: MAE `1.2546%`, est eq stress `-30.178%`, net PnL `$-135.57`
