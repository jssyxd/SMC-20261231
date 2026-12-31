---
strategymd: 1
part: exit_risk
tokens: 1125
---

# Exit Trigger Tournament, Risk Audit & Faithful vs. Hardened Specs

- **Exit Tournament Status**: `COMPLETED` (train=104, holdout=53, trigger_identified=`False`)

## Purged Holdout Exit Tournament~
| Rule | Calibrated Params | Holdout Triggered | Joint ±1350s & ±1pp | Timing p50 (s) | Return Err p50 (pp) | Holdout Score |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| H1_fixed_tp | `[1.5]` | 32/53 | 13 | 2100.0 | 0.504 | 0.2195 |
| H6_atr_trail | `[3.0, 2.5, 3.0]` | 38/53 | 10 | 1800.0 | 1.091 | 0.223 |
| H7_sl_tp_bracket | `[2.0, 4.0]` | 15/53 | 5 | 1500.0 | 0.957 | 0.2854 |
| H5_fixed_hold_time | `[1440.0]` | 1/53 | 0 | 2100.0 | 0.694 | 0.3498 |
| H2_arm_trail | `[1.0, 0.3]` | 36/53 | 11 | 5250.0 | 0.953 | 0.3934 |
| H4_time_decay_tp | `[3.0, 1.0, 60.0]` | 36/53 | 10 | 6150.0 | 0.926 | 0.4365 |
| H3_mean_reversion_ema20 | `[1.0]` | 39/53 | 7 | 9900.0 | 1.236 | 0.5894 |

## Stop-Loss Basis Audit
- `{"applicable": true, "total_losses": 81, "loss_count": 81, "winner_count": 77, "best_price_stop_pct": 3.0, "price_stop_losers_caught": 1, "price_stop_winners_killed": 0, "best_equity_stop_pct": 1.5, "max_winner_mae_pct": 2.04, "max_loser_mae_pct": 4.85}`

## Dual Strategy Specification: Faithful vs. Hardened
```yaml
archetype: trend_momentum_breakout
runner_up_archetype: passive_wick_ladder
sizing_law: inverse_volatility_risk_budget
execution_mode: PASSIVE_LIMIT
exit_slicing:
  uses_twap_clips: false
  median_clips: null
  median_clip_gap_sec: null
direction_sleeves:
  LONG:
    status: LOW_CONFIDENCE_DISABLED_IN_HARDENED
    enabled_in_hardened: false
    sample_pos: 0
    fdr_significant_features: 0
    effective_roc_auc: 0.0
  SHORT:
    status: OBSERVABLE_ACTIVE
    enabled_in_hardened: true
    sample_pos: 158
    fdr_significant_features: 12
    effective_roc_auc: 0.8644
entry_filters: []
best_inferred_entry_rules: []
best_inferred_entry_rules_by_direction:
  LONG: []
  SHORT: []
best_inferred_anchor_model: null
best_inferred_exit_rule:
  rule: H1_fixed_tp
  calibrated_params:
  - 1.5
  train_score: 0.1804
  holdout_evaluated: 53
  holdout_triggered: 32
  holdout_joint_60s_1pp: 13
  joint_time_tol_sec: 1350.0
  holdout_timing_err_p50_sec: 2100.0
  holdout_return_err_p50_pp: 0.504
  holdout_score: 0.2195
kernel_params:
  passive_wick_ladder:
    near_offset_pct: 1.5
    rung_step_pct: 0.5
    max_rungs: 5
    tp_pct: 1.5
    max_hold_bars: 34
    exit_order_type: TAKER
  cross_sectional_rotational:
    top_k_long: 1
    top_k_short: 1
    keep_rank: 4
    hysteresis_buffer: 3
    min_history_days: 30
    gross_leverage: 0.5
    per_leg_stop_pct: 25.0
    target_ann_vol_pct: 10.0
    dd_throttle_pct: 5.0
    rebalance_hour_utc: 0
    factor: vol_adj_skip14_2
    weighting: inv_vol
  asymmetric_cta:
    entry_primitive: ema_trend_pullback
    entry_primitive_audit:
      selected: ema_trend_pullback
      matched_entries: 158
      primitives:
        donchian_breakout:
          hits: 12
          entries: 158
          hit_rate: 0.0759
          base_rate: 0.0414
          lift: 1.831
          score: 0.5045
        ema_trend_pullback:
          hits: 111
          entries: 158
          hit_rate: 0.7025
          base_rate: 0.1924
          lift: 3.651
          score: 3.0598
        mean_reversion_zscore:
          hits: 0
          entries: 158
          hit_rate: 0.0
          base_rate: 0.0502
          lift: 0.0
          score: 0.0
        ema_cross:
          hits: 10
          entries: 158
          hit_rate: 0.0633
          base_rate: 0.023
          lift: 2.74
          score: 0.6894
    entry_lookback: 20
    init_sl_atr: 2.0
    trail_arm_atr: 1.5
    trail_dist_atr: 2.5
    risk_budget_pct: 1.0
    enable_pyramiding: true
    forbid_averaging_down: true
faithful_spec:
  description: Replicates observed behavior including loose/absent stops and observed
    leverage.
  enabled_directions:
  - SHORT
  price_stop_pct: 3.0
  per_position_equity_stop_pct: 1.5
  max_concurrent_positions: 2
  max_gross_leverage: 2.55
  daily_drawdown_halt_pct: null
  max_loss_hold_hours: null
hardened_spec:
  description: Production-safe variant enforcing hard stops, daily drawdown circuit
    breaker, and exposure caps.
  enabled_directions:
  - SHORT
  price_stop_pct: 3.0
  per_position_equity_stop_pct: 1.5
  max_concurrent_positions: 2
  max_gross_leverage: 2.04
  daily_drawdown_halt_pct: 5.0
  max_loss_hold_hours: 12.0
  reentry_cooldown_after_stop_min: 360
```
