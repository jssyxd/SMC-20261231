---
strategymd: 1
part: forensics
tokens: 842
---

# Execution Forensics (Observed Measurements)

## Headline Ledger Metrics
- **Positions**: 158 total (158 closed, 0 partial) | **Fills**: 316 (316 logical orders) | **Symbols**: 2
- **Direction Mix**: 0 LONG / 158 SHORT | **Trading Net PnL**: `$3,075.65` | **Win Rate**: `48.73%` | **PF**: `1.776`
- **Daily Sharpe (ann., calendar-day)**: `4.594` (77 active / 105 calendar days) | **Realized MaxDD**: `-12.664%` | **Carry Share**: `0.0%`
- **Hold Time**: median `10200.0s`, p90 `41940.0s` (wins `12000.0s` vs losses `8400.0s`)
- **PnL Concentration**: Top-1 `0.0789`, Top-2 `0.1426`, PnL ex-Top-2 `$2,637.01`

## Bot-ness Gate & Structural Fingerprints
- **Bot-ness Score**: `72.0 / 100` (`FULL_ORDER_TAPE`) → **`CONFIRMED_SYSTEMATIC_BOT`**
- **Breakdown**: `{"clock_and_batch_timing": 25.0, "passive_execution_discipline": 20.0, "lattice_and_tick_precision": 0.0, "deterministic_sizing_law": 15.0, "exit_slicing_twap": 0.0, "cross_account_or_portfolio_sync": 0.0, "statistical_systematic_signal": 12.0}`
- **Reconciliation Summary**: `{"status": "reconstructed_from_fills"}`
- **Clock Regularity**: boundary=`5m_boundary` (hit `100.0%`, lift `30.0x`), rayleigh=`None` (R=`0.0`, p=`1.0`, phase_hr=`None`), close_1h_rate=`20.9%` (2.51x), REST_burst=`0.0%`, tied_ms=`0.0%`
- **Passive / Limit Mode**: passive share=`100.0%`, median maker ratio=`0.4995`, fills/order=`1.0`, orders/day=`3.05`, median limit lag=`na`
- **Price Lattice & Tick Front-Running**: multi-rung batches=`0`, arithmetic exact=`0`, arithmetic w/ gaps=`0`, geometric=`0`, coarse_tick_walks=`0`, conformity=`0.0%`, 10-tick front-run=`0/0` (`0.0%`)
- **Sizing Law**: `inverse_volatility_risk_budget` (basis=`logical_entry_orders`, median rung `$5770.29`, discrete coverage `30.4%`, eq_frac_cv `0.4088`, inv_vol_r `-0.6694`, ramp `None`)
- **Detected Discrete Notional Tiers**: $5559.37 (n=10), $6690.3 (n=10), $7627.6 (n=9), $9860.15 (n=7), $5246.63 (n=6), $5686.2 (n=6)
- **Exit Slicing (TWAP)**: market close share=`100.0%`, positions w/ ≥3 equal MARKET clips=`0`, div-10 matches=`0`, median adjacent clip gap=`na`
- **Portfolio Waves & Concurrency**: peak concurrent=`2`, peak gross=`$14,643.27`, est peak lev=`2.547x`, simultaneous L/S=`0.0%`, multi-sym waves=`10` (share `12.7%`, within-wave CV `0.070941`), fixed-K mode=`1` (purity `81.2%`)

## Post-Fill Markout Curve (Observed)
| Horizon | Source | All Median % | All IQR % | Pos Rate | Still-Open Median % | Still-Open N |
| ---: | :---: | ---: | :---: | ---: | ---: | ---: |
| +900s | 15m | +0.005% | [-0.16%, +0.17%] | 50.6% | 0.0085 | 156 |
| +3600s | 15m | +0.059% | [-0.25%, +0.45%] | 55.1% | 0.0746 | 124 |

## Tail Stress & Underwater Winners (MAE)
- Enriched positions: `158`, median MAE `0.637%`, median MFE `1.057%`, max MAE `4.85%`, underwater winners (>20% MAE): `0`
  - `BTCUSDT` SHORT @ 2026-12-20T10:20:00Z: MAE `2.5904%`, est eq stress `-2.596%`, net PnL `$-190.68`
  - `BTCUSDT` SHORT @ 2026-11-13T13:00:00Z: MAE `1.4174%`, est eq stress `-2.065%`, net PnL `$-94.08`
  - `ETHUSDT` SHORT @ 2026-09-16T17:40:00Z: MAE `2.2379%`, est eq stress `-2.39%`, net PnL `$-88.30`
  - `BTCUSDT` SHORT @ 2026-09-28T09:10:00Z: MAE `1.0146%`, est eq stress `-1.792%`, net PnL `$-86.80`
  - `ETHUSDT` SHORT @ 2026-10-13T23:10:00Z: MAE `0.8235%`, est eq stress `-1.779%`, net PnL `$-86.72`
