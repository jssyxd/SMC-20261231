---
strategymd: 1
part: exit_risk
tokens: 1450
---

# Exit Trigger Tournament, Risk Audit & Faithful vs. Hardened Specs

- **Exit Tournament Status**: `COMPLETED` (train=368, holdout=185, trigger_identified=`False`)

## Purged Holdout Exit Tournament~
| Rule | Calibrated Params | Holdout Triggered | Joint ±450s & ±1pp | Timing p50 (s) | Return Err p50 (pp) | Holdout Score |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| H1_fixed_tp | `[1.5]` | 68/185 | 20 | 600.0 | 0.462 | 0.2488 |
| H4_time_decay_tp | `[4.0, 1.5, 30.0]` | 67/185 | 22 | 600.0 | 0.451 | 0.2491 |
| H7_sl_tp_bracket | `[2.0, 4.0]` | 17/185 | 11 | 300.0 | 0.601 | 0.2687 |
| H2_arm_trail | `[3.5, 0.6]` | 13/185 | 4 | 600.0 | 0.135 | 0.2854 |
| H3_mean_reversion_ema20 | `[0.0]` | 184/185 | 8 | 9300.0 | 0.672 | 0.4981 |
| H5_fixed_hold_time | `[30.0]` | 185/185 | 10 | 8100.0 | 0.725 | 0.5008 |
| H6_atr_trail | `[2.5, 2.0, 2.5]` | 175/185 | 28 | 6600.0 | 0.736 | 0.5123 |

## Stop-Loss Basis Audit
- `{"applicable": true, "total_losses": 343, "loss_count": 343, "winner_count": 210, "best_price_stop_pct": 3.0, "price_stop_losers_caught": 3, "price_stop_winners_killed": 0, "best_equity_stop_pct": 1.5, "max_winner_mae_pct": 1.93, "max_loser_mae_pct": 4.13}`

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
    sample_pos: 553
    fdr_significant_features: 13
    effective_roc_auc: 0.9671
entry_filters: []
best_inferred_entry_rules:
- direction: SHORT
  rule: (zscore_20 <= -1.6805) AND (vol_surge_20 >= 1.9652)
  clauses: 2
  dev_tp: 241
  dev_pos_total: 392
  dev_recall: 0.6148
  dev_lift: 16.257
  score: 2.1864
- direction: SHORT
  rule: (dist_ema20_atr <= -1.5872) AND (vol_surge_20 >= 1.9652)
  clauses: 2
  dev_tp: 219
  dev_pos_total: 392
  dev_recall: 0.5587
  dev_lift: 16.244
  score: 2.0837
- direction: SHORT
  rule: zscore_20 <= -1.6805
  filter_clauses:
  - feature: zscore_20
    op: <=
    threshold: -1.68054
    direction: SHORT
  clauses: 1
  dev_tp: 317
  dev_pos_total: 392
  dev_recall: 0.8087
  dev_lift: 8.084
  score: 1.8794
best_inferred_entry_rules_by_direction:
  LONG: []
  SHORT:
  - direction: SHORT
    rule: (zscore_20 <= -1.6805) AND (vol_surge_20 >= 1.9652)
    clauses: 2
    dev_tp: 241
    dev_pos_total: 392
    dev_recall: 0.6148
    dev_lift: 16.257
    score: 2.1864
  - direction: SHORT
    rule: (dist_ema20_atr <= -1.5872) AND (vol_surge_20 >= 1.9652)
    clauses: 2
    dev_tp: 219
    dev_pos_total: 392
    dev_recall: 0.5587
    dev_lift: 16.244
    score: 2.0837
  - direction: SHORT
    rule: zscore_20 <= -1.6805
    filter_clauses:
    - feature: zscore_20
      op: <=
      threshold: -1.68054
      direction: SHORT
    clauses: 1
    dev_tp: 317
    dev_pos_total: 392
    dev_recall: 0.8087
    dev_lift: 8.084
    score: 1.8794
best_inferred_anchor_model: null
best_inferred_exit_rule:
  rule: H1_fixed_tp
  calibrated_params:
  - 1.5
  train_score: 0.2205
  holdout_evaluated: 185
  holdout_triggered: 68
  holdout_joint_60s_1pp: 20
  joint_time_tol_sec: 450.0
  holdout_timing_err_p50_sec: 600.0
  holdout_return_err_p50_pp: 0.462
  holdout_score: 0.2488
kernel_params:
  passive_wick_ladder:
    near_offset_pct: 1.5
    rung_step_pct: 0.5
    max_rungs: 5
    tp_pct: 1.5
    max_hold_bars: 90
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
    rebalance_hour_utc: 2
    factor: vol_adj_skip14_2
    weighting: inv_vol
  asymmetric_cta:
    entry_primitive: donchian_breakout
    entry_primitive_audit:
      selected: donchian_breakout
      matched_entries: 553
      primitives:
        donchian_breakout:
          hits: 333
          entries: 553
          hit_rate: 0.6022
          base_rate: 0.0464
          lift: 12.955
          score: 10.0527
        ema_trend_pullback:
          hits: 441
          entries: 553
          hit_rate: 0.7975
          base_rate: 0.1818
          lift: 4.385
          score: 3.9163
        mean_reversion_zscore:
          hits: 0
          entries: 553
          hit_rate: 0.0
          base_rate: 0.056
          lift: 0.0
          score: 0.0
        ema_cross:
          hits: 48
          entries: 553
          hit_rate: 0.0868
          base_rate: 0.0243
          lift: 3.562
          score: 1.0495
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
  max_gross_leverage: 2.59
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
  max_gross_leverage: 2.07
  daily_drawdown_halt_pct: 5.0
  max_loss_hold_hours: 12.0
  reentry_cooldown_after_stop_min: 360
```
