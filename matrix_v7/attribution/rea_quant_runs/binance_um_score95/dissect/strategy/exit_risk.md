---
strategymd: 1
part: exit_risk
tokens: 1559
---

# Exit Trigger Tournament, Risk Audit & Faithful vs. Hardened Specs

- **Exit Tournament Status**: `COMPLETED` (train=2507, holdout=1255, trigger_identified=`False`)

## Purged Holdout Exit Tournament~
| Rule | Calibrated Params | Holdout Triggered | Joint ±450s & ±1pp | Timing p50 (s) | Return Err p50 (pp) | Holdout Score |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| H7_sl_tp_bracket | `[2.0, 4.0]` | 121/1255 | 59 | 300.0 | 0.556 | 0.2646 |
| H4_time_decay_tp | `[5.0, 2.0, 60.0]` | 195/1255 | 83 | 600.0 | 0.611 | 0.3017 |
| H1_fixed_tp | `[2.5]` | 154/1255 | 57 | 600.0 | 0.541 | 0.3033 |
| H2_arm_trail | `[2.0, 0.3]` | 182/1255 | 37 | 900.0 | 0.411 | 0.3348 |
| H3_mean_reversion_ema20 | `[0.0]` | 1246/1255 | 44 | 9300.0 | 0.597 | 0.4932 |
| H5_fixed_hold_time | `[30.0]` | 1255/1255 | 108 | 8100.0 | 0.715 | 0.5 |
| H6_atr_trail | `[2.5, 2.0, 2.5]` | 1197/1255 | 168 | 6000.0 | 0.62 | 0.5027 |

## Stop-Loss Basis Audit
- `{"applicable": true, "total_losses": 2489, "loss_count": 2489, "winner_count": 1274, "best_price_stop_pct": 3.0, "price_stop_losers_caught": 53, "price_stop_winners_killed": 5, "best_equity_stop_pct": 4.0, "max_winner_mae_pct": 5.03, "max_loser_mae_pct": 6.84}`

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
    sample_pos: 3763
    fdr_significant_features: 13
    effective_roc_auc: 0.9723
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
  dev_tp: 2184
  dev_pos_total: 2628
  dev_recall: 0.8311
  dev_lift: 8.31
  score: 1.9303
- direction: SHORT
  rule: dist_ema20_atr <= -1.4495
  filter_clauses:
  - feature: dist_ema20_atr
    op: <=
    threshold: -1.449497
    direction: SHORT
  clauses: 1
  dev_tp: 2017
  dev_pos_total: 2628
  dev_recall: 0.7675
  dev_lift: 7.675
  score: 1.7854
- direction: SHORT
  rule: donchian40_pos <= 0.16546
  filter_clauses:
  - feature: donchian40_pos
    op: <=
    threshold: 0.165464
    direction: SHORT
  clauses: 1
  dev_tp: 1724
  dev_pos_total: 2628
  dev_recall: 0.656
  dev_lift: 6.56
  score: 1.5235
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
    dev_tp: 2184
    dev_pos_total: 2628
    dev_recall: 0.8311
    dev_lift: 8.31
    score: 1.9303
  - direction: SHORT
    rule: dist_ema20_atr <= -1.4495
    filter_clauses:
    - feature: dist_ema20_atr
      op: <=
      threshold: -1.449497
      direction: SHORT
    clauses: 1
    dev_tp: 2017
    dev_pos_total: 2628
    dev_recall: 0.7675
    dev_lift: 7.675
    score: 1.7854
  - direction: SHORT
    rule: donchian40_pos <= 0.16546
    filter_clauses:
    - feature: donchian40_pos
      op: <=
      threshold: 0.165464
      direction: SHORT
    clauses: 1
    dev_tp: 1724
    dev_pos_total: 2628
    dev_recall: 0.656
    dev_lift: 6.56
    score: 1.5235
best_inferred_anchor_model: null
best_inferred_exit_rule:
  rule: H7_sl_tp_bracket
  calibrated_params:
  - 2.0
  - 4.0
  train_score: 0.2481
  holdout_evaluated: 1255
  holdout_triggered: 121
  holdout_joint_60s_1pp: 59
  joint_time_tol_sec: 450.0
  holdout_timing_err_p50_sec: 300.0
  holdout_return_err_p50_pp: 0.556
  holdout_score: 0.2646
kernel_params:
  passive_wick_ladder:
    near_offset_pct: 1.5
    rung_step_pct: 0.5
    max_rungs: 5
    tp_pct: 1.4912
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
    rebalance_hour_utc: 10
    factor: vol_adj_skip14_2
    weighting: inv_vol
  asymmetric_cta:
    entry_primitive: donchian_breakout
    entry_primitive_audit:
      selected: donchian_breakout
      matched_entries: 3763
      primitives:
        donchian_breakout:
          hits: 2206
          entries: 3763
          hit_rate: 0.5862
          base_rate: 0.0438
          lift: 13.344
          score: 10.2172
        ema_trend_pullback:
          hits: 3037
          entries: 3763
          hit_rate: 0.8071
          base_rate: 0.1823
          lift: 4.425
          score: 3.9754
        mean_reversion_zscore:
          hits: 0
          entries: 3763
          hit_rate: 0.0
          base_rate: 0.0544
          lift: 0.0
          score: 0.0
        ema_cross:
          hits: 384
          entries: 3763
          hit_rate: 0.102
          base_rate: 0.0244
          lift: 4.168
          score: 1.3314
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
  per_position_equity_stop_pct: 4.0
  max_concurrent_positions: 2
  max_gross_leverage: 6.03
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
