---
strategymd: 1
part: exit_risk
tokens: 1452
---

# Exit Trigger Tournament, Risk Audit & Faithful vs. Hardened Specs

- **Exit Tournament Status**: `COMPLETED` (train=385, holdout=194, trigger_identified=`False`)

## Purged Holdout Exit Tournament~
| Rule | Calibrated Params | Holdout Triggered | Joint ±450s & ±1pp | Timing p50 (s) | Return Err p50 (pp) | Holdout Score |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| H4_time_decay_tp | `[4.0, 1.5, 30.0]` | 78/194 | 32 | 450.0 | 0.477 | 0.2205 |
| H1_fixed_tp | `[1.5]` | 78/194 | 30 | 600.0 | 0.477 | 0.243 |
| H7_sl_tp_bracket | `[2.0, 4.0]` | 20/194 | 11 | 300.0 | 0.725 | 0.2751 |
| H2_arm_trail | `[3.5, 1.2]` | 9/194 | 0 | 600.0 | 1.474 | 0.3839 |
| H3_mean_reversion_ema20 | `[0.0]` | 194/194 | 6 | 9300.0 | 0.748 | 0.5024 |
| H5_fixed_hold_time | `[30.0]` | 194/194 | 15 | 8100.0 | 0.763 | 0.5034 |
| H6_atr_trail | `[2.5, 2.0, 2.5]` | 181/194 | 31 | 6000.0 | 0.697 | 0.5122 |

## Stop-Loss Basis Audit
- `{"applicable": true, "total_losses": 358, "loss_count": 358, "winner_count": 222, "best_price_stop_pct": 3.0, "price_stop_losers_caught": 4, "price_stop_winners_killed": 0, "best_equity_stop_pct": 1.5, "max_winner_mae_pct": 1.53, "max_loser_mae_pct": 3.66}`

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
    sample_pos: 580
    fdr_significant_features: 13
    effective_roc_auc: 0.9625
entry_filters: []
best_inferred_entry_rules:
- direction: SHORT
  rule: (zscore_20 <= -1.681) AND (vol_surge_20 >= 2.049)
  clauses: 2
  dev_tp: 225
  dev_pos_total: 406
  dev_recall: 0.5542
  dev_lift: 15.491
  score: 2.04
- direction: SHORT
  rule: (dist_ema20_atr <= -1.5635) AND (vol_surge_20 >= 2.049)
  clauses: 2
  dev_tp: 214
  dev_pos_total: 406
  dev_recall: 0.5271
  dev_lift: 16.259
  score: 2.0246
- direction: SHORT
  rule: zscore_20 <= -1.681
  filter_clauses:
  - feature: zscore_20
    op: <=
    threshold: -1.680972
    direction: SHORT
  clauses: 1
  dev_tp: 313
  dev_pos_total: 406
  dev_recall: 0.7709
  dev_lift: 7.707
  score: 1.793
best_inferred_entry_rules_by_direction:
  LONG: []
  SHORT:
  - direction: SHORT
    rule: (zscore_20 <= -1.681) AND (vol_surge_20 >= 2.049)
    clauses: 2
    dev_tp: 225
    dev_pos_total: 406
    dev_recall: 0.5542
    dev_lift: 15.491
    score: 2.04
  - direction: SHORT
    rule: (dist_ema20_atr <= -1.5635) AND (vol_surge_20 >= 2.049)
    clauses: 2
    dev_tp: 214
    dev_pos_total: 406
    dev_recall: 0.5271
    dev_lift: 16.259
    score: 2.0246
  - direction: SHORT
    rule: zscore_20 <= -1.681
    filter_clauses:
    - feature: zscore_20
      op: <=
      threshold: -1.680972
      direction: SHORT
    clauses: 1
    dev_tp: 313
    dev_pos_total: 406
    dev_recall: 0.7709
    dev_lift: 7.707
    score: 1.793
best_inferred_anchor_model: null
best_inferred_exit_rule:
  rule: H4_time_decay_tp
  calibrated_params:
  - 4.0
  - 1.5
  - 30.0
  train_score: 0.2172
  holdout_evaluated: 194
  holdout_triggered: 78
  holdout_joint_60s_1pp: 32
  joint_time_tol_sec: 450.0
  holdout_timing_err_p50_sec: 450.0
  holdout_return_err_p50_pp: 0.477
  holdout_score: 0.2205
kernel_params:
  passive_wick_ladder:
    near_offset_pct: 1.5
    rung_step_pct: 0.5
    max_rungs: 5
    tp_pct: 1.4456
    max_hold_bars: 96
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
    entry_primitive: donchian_breakout
    entry_primitive_audit:
      selected: donchian_breakout
      matched_entries: 580
      primitives:
        donchian_breakout:
          hits: 315
          entries: 580
          hit_rate: 0.5431
          base_rate: 0.0461
          lift: 11.759
          score: 8.6659
        ema_trend_pullback:
          hits: 454
          entries: 580
          hit_rate: 0.7828
          base_rate: 0.1837
          lift: 4.26
          score: 3.769
        mean_reversion_zscore:
          hits: 0
          entries: 580
          hit_rate: 0.0
          base_rate: 0.0541
          lift: 0.0
          score: 0.0
        ema_cross:
          hits: 65
          entries: 580
          hit_rate: 0.1121
          base_rate: 0.0243
          lift: 4.596
          score: 1.5385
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
  max_gross_leverage: 2.45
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
  max_gross_leverage: 1.96
  daily_drawdown_halt_pct: 5.0
  max_loss_hold_hours: 12.0
  reentry_cooldown_after_stop_min: 360
```
