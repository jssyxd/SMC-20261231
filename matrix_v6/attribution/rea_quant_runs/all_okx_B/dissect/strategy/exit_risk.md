---
strategymd: 1
part: exit_risk
tokens: 594
---

# Exit Trigger Tournament, Risk Audit & Faithful vs. Hardened Specs

- **Exit Tournament Status**: `NO_OR_LIMITED_OHLCV` (train=0, holdout=0, trigger_identified=`None`)

## Stop-Loss Basis Audit
- `{"applicable": false, "total_losses": 11605, "loss_count": 0}`

## Dual Strategy Specification: Faithful vs. Hardened
```yaml
archetype: cross_sectional_stat_arb
runner_up_archetype: trend_momentum_breakout
sizing_law: variable_or_volatility_scaled
execution_mode: PASSIVE_LIMIT
exit_slicing:
  uses_twap_clips: false
  median_clips: null
  median_clip_gap_sec: null
direction_sleeves: {}
entry_filters: []
best_inferred_entry_rules: []
best_inferred_entry_rules_by_direction:
  LONG: []
  SHORT: []
best_inferred_anchor_model: null
best_inferred_exit_rule: null
kernel_params:
  passive_wick_ladder:
    near_offset_pct: 1.5
    rung_step_pct: 0.5
    max_rungs: 5
    tp_pct: 2.3879
    max_hold_bars: 1350
    exit_order_type: TAKER
  cross_sectional_rotational:
    top_k_long: 179
    top_k_short: 179
    keep_rank: 286
    hysteresis_buffer: 107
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
      matched_entries: 0
      primitives: {}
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
  - LONG
  - SHORT
  price_stop_pct: 30.0
  per_position_equity_stop_pct: 15.0
  max_concurrent_positions: 341
  max_gross_leverage: 74.32
  daily_drawdown_halt_pct: null
  max_loss_hold_hours: null
hardened_spec:
  description: Production-safe variant enforcing hard stops, daily drawdown circuit
    breaker, and exposure caps.
  enabled_directions:
  - LONG
  - SHORT
  price_stop_pct: 16.5
  per_position_equity_stop_pct: 4.0
  max_concurrent_positions: 15
  max_gross_leverage: 3.5
  daily_drawdown_halt_pct: 5.0
  max_loss_hold_hours: 72.0
  reentry_cooldown_after_stop_min: 360
```
