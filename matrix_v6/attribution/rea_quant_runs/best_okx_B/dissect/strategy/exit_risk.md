---
strategymd: 1
part: exit_risk
tokens: 1128
---

# Exit Trigger Tournament, Risk Audit & Faithful vs. Hardened Specs

- **Exit Tournament Status**: `COMPLETED` (train=133, holdout=67, trigger_identified=`False`)

## Purged Holdout Exit Tournament~
| Rule | Calibrated Params | Holdout Triggered | Joint ±1350s & ±1pp | Timing p50 (s) | Return Err p50 (pp) | Holdout Score |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| H7_sl_tp_bracket | `[2.0, 4.0]` | 29/67 | 12 | 900.0 | 0.946 | 0.2247 |
| H2_arm_trail | `[3.5, 0.3]` | 13/67 | 3 | 1800.0 | 0.497 | 0.286 |
| H4_time_decay_tp | `[5.0, 2.0, 60.0]` | 34/67 | 4 | 4500.0 | 1.369 | 0.4194 |
| H6_atr_trail | `[3.0, 2.5, 3.0]` | 49/67 | 11 | 7200.0 | 1.605 | 0.5261 |
| H5_fixed_hold_time | `[30.0]` | 67/67 | 0 | 15300.0 | 1.712 | 0.5698 |
| H3_mean_reversion_ema20 | `[1.0]` | 57/67 | 1 | 12600.0 | 1.693 | 0.5984 |
| H1_fixed_tp | `[1.5]` | 40/67 | 4 | 12150.0 | 1.811 | 0.6573 |

## Stop-Loss Basis Audit
- `{"applicable": true, "total_losses": 116, "loss_count": 116, "winner_count": 84, "best_price_stop_pct": 3.0, "price_stop_losers_caught": 4, "price_stop_winners_killed": 0, "best_equity_stop_pct": 1.5, "max_winner_mae_pct": 2.24, "max_loser_mae_pct": 4.78}`

## Dual Strategy Specification: Faithful vs. Hardened
```yaml
archetype: trend_momentum_breakout
runner_up_archetype: passive_wick_ladder
sizing_law: variable_or_volatility_scaled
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
    sample_pos: 200
    fdr_significant_features: 15
    effective_roc_auc: 0.8809
entry_filters: []
best_inferred_entry_rules: []
best_inferred_entry_rules_by_direction:
  LONG: []
  SHORT: []
best_inferred_anchor_model: null
best_inferred_exit_rule:
  rule: H7_sl_tp_bracket
  calibrated_params:
  - 2.0
  - 4.0
  train_score: 0.2771
  holdout_evaluated: 67
  holdout_triggered: 29
  holdout_joint_60s_1pp: 12
  joint_time_tol_sec: 1350.0
  holdout_timing_err_p50_sec: 900.0
  holdout_return_err_p50_pp: 0.946
  holdout_score: 0.2247
kernel_params:
  passive_wick_ladder:
    near_offset_pct: 1.5
    rung_step_pct: 0.5
    max_rungs: 5
    tp_pct: 2.1167
    max_hold_bars: 63
    exit_order_type: TAKER
  cross_sectional_rotational:
    top_k_long: 2
    top_k_short: 2
    keep_rank: 5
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
    entry_primitive: donchian_breakout
    entry_primitive_audit:
      selected: donchian_breakout
      matched_entries: 200
      primitives:
        donchian_breakout:
          hits: 43
          entries: 200
          hit_rate: 0.215
          base_rate: 0.0433
          lift: 4.953
          score: 2.2965
        ema_trend_pullback:
          hits: 87
          entries: 200
          hit_rate: 0.435
          base_rate: 0.1848
          lift: 2.353
          score: 1.5519
        mean_reversion_zscore:
          hits: 1
          entries: 200
          hit_rate: 0.005
          base_rate: 0.0534
          lift: 0.0
          score: 0.0
        ema_cross:
          hits: 15
          entries: 200
          hit_rate: 0.075
          base_rate: 0.0232
          lift: 3.222
          score: 0.8825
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
  max_gross_leverage: 2.4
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
  max_gross_leverage: 1.92
  daily_drawdown_halt_pct: 5.0
  max_loss_hold_hours: 72.0
  reentry_cooldown_after_stop_min: 360
```
