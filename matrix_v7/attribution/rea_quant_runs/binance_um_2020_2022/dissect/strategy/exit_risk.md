---
strategymd: 1
part: exit_risk
tokens: 1557
---

# Exit Trigger Tournament, Risk Audit & Faithful vs. Hardened Specs

- **Exit Tournament Status**: `COMPLETED` (train=1076, holdout=539, trigger_identified=`False`)

## Purged Holdout Exit Tournament~
| Rule | Calibrated Params | Holdout Triggered | Joint ±450s & ±1pp | Timing p50 (s) | Return Err p50 (pp) | Holdout Score |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| H7_sl_tp_bracket | `[2.0, 4.0]` | 101/539 | 58 | 300.0 | 0.462 | 0.2399 |
| H4_time_decay_tp | `[5.0, 2.0, 60.0]` | 112/539 | 44 | 600.0 | 0.595 | 0.2901 |
| H2_arm_trail | `[3.5, 0.3]` | 30/539 | 7 | 600.0 | 0.487 | 0.3129 |
| H1_fixed_tp | `[5.0]` | 17/539 | 7 | 300.0 | 1.134 | 0.3181 |
| H3_mean_reversion_ema20 | `[0.0]` | 537/539 | 13 | 9300.0 | 0.686 | 0.4988 |
| H6_atr_trail | `[3.0, 2.5, 3.0]` | 496/539 | 111 | 4800.0 | 0.662 | 0.5123 |
| H5_fixed_hold_time | `[30.0]` | 539/539 | 42 | 8100.0 | 0.923 | 0.5146 |

## Stop-Loss Basis Audit
- `{"applicable": true, "total_losses": 1085, "loss_count": 1085, "winner_count": 530, "best_price_stop_pct": 3.0, "price_stop_losers_caught": 40, "price_stop_winners_killed": 5, "best_equity_stop_pct": 1.5, "max_winner_mae_pct": 5.03, "max_loser_mae_pct": 6.84}`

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
    sample_pos: 1615
    fdr_significant_features: 13
    effective_roc_auc: 0.9742
entry_filters:
- feature: zscore_20
  op: <=
  threshold: -1.652536
  direction: SHORT
best_inferred_entry_rules:
- direction: SHORT
  rule: zscore_20 <= -1.6525
  filter_clauses:
  - feature: zscore_20
    op: <=
    threshold: -1.652536
    direction: SHORT
  clauses: 1
  dev_tp: 1366
  dev_pos_total: 1615
  dev_recall: 0.8458
  dev_lift: 8.458
  score: 1.9636
- direction: SHORT
  rule: dist_ema20_atr <= -1.4495
  filter_clauses:
  - feature: dist_ema20_atr
    op: <=
    threshold: -1.449497
    direction: SHORT
  clauses: 1
  dev_tp: 1257
  dev_pos_total: 1615
  dev_recall: 0.7783
  dev_lift: 7.783
  score: 1.8103
- direction: SHORT
  rule: donchian40_pos <= 0.16546
  filter_clauses:
  - feature: donchian40_pos
    op: <=
    threshold: 0.165464
    direction: SHORT
  clauses: 1
  dev_tp: 1069
  dev_pos_total: 1615
  dev_recall: 0.6619
  dev_lift: 6.619
  score: 1.5376
best_inferred_entry_rules_by_direction:
  LONG: []
  SHORT:
  - direction: SHORT
    rule: zscore_20 <= -1.6525
    filter_clauses:
    - feature: zscore_20
      op: <=
      threshold: -1.652536
      direction: SHORT
    clauses: 1
    dev_tp: 1366
    dev_pos_total: 1615
    dev_recall: 0.8458
    dev_lift: 8.458
    score: 1.9636
  - direction: SHORT
    rule: dist_ema20_atr <= -1.4495
    filter_clauses:
    - feature: dist_ema20_atr
      op: <=
      threshold: -1.449497
      direction: SHORT
    clauses: 1
    dev_tp: 1257
    dev_pos_total: 1615
    dev_recall: 0.7783
    dev_lift: 7.783
    score: 1.8103
  - direction: SHORT
    rule: donchian40_pos <= 0.16546
    filter_clauses:
    - feature: donchian40_pos
      op: <=
      threshold: 0.165464
      direction: SHORT
    clauses: 1
    dev_tp: 1069
    dev_pos_total: 1615
    dev_recall: 0.6619
    dev_lift: 6.619
    score: 1.5376
best_inferred_anchor_model: null
best_inferred_exit_rule:
  rule: H7_sl_tp_bracket
  calibrated_params:
  - 2.0
  - 4.0
  train_score: 0.2308
  holdout_evaluated: 539
  holdout_triggered: 101
  holdout_joint_60s_1pp: 58
  joint_time_tol_sec: 450.0
  holdout_timing_err_p50_sec: 300.0
  holdout_return_err_p50_pp: 0.462
  holdout_score: 0.2399
kernel_params:
  passive_wick_ladder:
    near_offset_pct: 1.5
    rung_step_pct: 0.5
    max_rungs: 5
    tp_pct: 1.9536
    max_hold_bars: 96
    exit_order_type: TAKER
  cross_sectional_rotational:
    top_k_long: 5
    top_k_short: 5
    keep_rank: 8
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
      matched_entries: 1615
      primitives:
        donchian_breakout:
          hits: 967
          entries: 1615
          hit_rate: 0.5988
          base_rate: 0.0438
          lift: 13.629
          score: 10.5464
        ema_trend_pullback:
          hits: 1327
          entries: 1615
          hit_rate: 0.8217
          base_rate: 0.1823
          lift: 4.505
          score: 4.0837
        mean_reversion_zscore:
          hits: 0
          entries: 1615
          hit_rate: 0.0
          base_rate: 0.0544
          lift: 0.0
          score: 0.0
        ema_cross:
          hits: 141
          entries: 1615
          hit_rate: 0.0873
          base_rate: 0.0244
          lift: 3.566
          score: 1.0538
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
  max_gross_leverage: 12.2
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
  max_gross_leverage: 3.5
  daily_drawdown_halt_pct: 5.0
  max_loss_hold_hours: 12.0
  reentry_cooldown_after_stop_min: 360
```
