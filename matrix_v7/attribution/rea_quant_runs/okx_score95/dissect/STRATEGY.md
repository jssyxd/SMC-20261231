---
strategymd: 1
name: okx_score95
description: '553 closed positions across 2 symbols (Net PnL $1,870.85, Win Rate 38.0%,
  Daily Sharpe 1.064). Bot-ness 60.0/100 (CONFIRMED_SYSTEMATIC_BOT); inferred primary
  archetype~: trend_momentum_breakout (71.4%).'
subject:
  venue: canonical
  account_id_masked: okx_score95
  source_sha256: cf576d714c3186e389eb849b9ef21f101efc9d68a0f8b3c8a880544f2d9f316a
  window:
  - '2026-01-16T01:10:00Z'
  - '2026-12-28T13:20:00Z'
  attribution~:
    entity: null
    confidence: 0.0
    source: unattributed
positions: 553
fills: 1106
metrics:
  net_pnl_usd: 1870.85
  win_rate: 0.3797
  profit_factor: 1.117
  daily_sharpe_ann: 1.064
  max_drawdown_pct: -46.25
  carry_pnl_share: 0.0
botness:
  score: 60.0
  verdict: CONFIRMED_SYSTEMATIC_BOT
observability:
  verdict: OBSERVABLE
  best_roc_auc: 0.9671
  best_pr_lift: 27.945
feasibility:
  tier: LOW_RETAIL_VIABLE
  traffic_light: GREEN
  requires_user_confirmation: false
  barrier_codes: []
inferred:
  primary_archetype: trend_momentum_breakout
  runner_up_archetype: passive_wick_ladder
  archetype_mix:
    trend_momentum_breakout: 0.714
    passive_wick_ladder: 0.248
    mean_reversion_oscillator: 0.008
  confidence: 0.714
  readers:
  - tools
open_questions: 3
disclaimer: Quantitative historical forensics for research/engineering only; not investment
  advice.
generator:
  name: rea-quant
  version: 0.7.0
---

# `okx_score95` — Quantitative Strategy Reverse-Engineering Card

## Top-Line Verdict
- **Bot-ness Gate**: `60.0/100` → **`CONFIRMED_SYSTEMATIC_BOT`**
- **Primary Archetype~**: **`trend_momentum_breakout`** (`71.4%`, runner-up `passive_wick_ladder`)
- **Observability Ceiling**: **`OBSERVABLE`** — Strong causal separation (effective ROC-AUC=0.967, PR-Lift=27.95x, Lift@5%=15.80x, fold consistency=100%, FDR hits=13).
- **Feasibility & Barrier Gate**: **`LOW_RETAIL_VIABLE`** (`GREEN`, barriers=`None`) — PROCEED: Retail-viable on bar-level OHLCV + funding; run `rea-quant replicate` and `diagnose-gap` on Dev.
- **Kill-Switches Triggered**: `None`

## Explicitly Unresolved Gaps (Do Not Fabricate)
- Canceled/unfilled resting orders and original submitted limit prices are unobserved in executed-fill exports.
- No tested exit rule reached >=25% joint (±450s & ±1pp) holdout hit rate; exact parent exit clock/trigger remains unresolved.
- Off-venue/cross-exchange spot or option hedges are unobservable from a single-venue ledger.

## Progressive-Disclosure Map (`strategymd-map`)
```strategymd-map
strategy/forensics.md | 855 | Reconciliation, bot fingerprints, clock/waves/lattice/sizing/TWAP/sibling sync, markout & MAE
strategy/archetype.md | 143 | Multi-family archetype~ probability mix, regime shifts & sub-sleeve attribution
strategy/edge.md | 337 | 4-way edge decomposition (Entry x Exit x Sizing x Beta/Carry) & Kill-Switches
strategy/entry.md | 477 | Causal Purged-CV observability ceiling, sparse entry rules~ & ladder anchor tournament
strategy/exit_risk.md | 1450 | Purged holdout exit tournament (H1-H7), stop-loss audit & Faithful vs. Hardened specs
strategy/replicate.md | 492 | Matched-subset copy-decay latency curve, IID/HAC-DSR & SHA-256 lockbox instructions
strategy/campaigns.md | 264 | Monthly campaign rollup & shard index (553 positions)
strategy/trades/*.md | 9772 | Sharded pipe-delimited position ledger (3 shards, tokens per shard)
strategy/positions/*.md | 289 | Flagged/benchmark per-position dossiers (11 files, tokens per file)
forensics.json | 8466 | Full raw deterministic JSON · programs only (do not dump into LLM context)
report.html | - | Self-contained offline interactive HTML dashboard for human inspection
share-card.svg | - | 1200x675 shareable forensic summary card
```
