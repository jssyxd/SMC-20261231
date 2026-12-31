---
strategymd: 1
name: best_okx_B
description: '200 closed positions across 3 symbols (Net PnL $2,298.96, Win Rate 42.0%,
  Daily Sharpe 3.157). Bot-ness 54.0/100 (LIKELY_SYSTEMATIC_OR_SEMI_AUTO); inferred
  primary archetype~: trend_momentum_breakout (71.4%).'
subject:
  venue: canonical
  account_id_masked: best_okx_B
  source_sha256: c8fb96fef0024c9e8e777936fb49ffe5db3dac6053fda846ad9e299ec0e6aea1
  window:
  - '2026-09-15T04:30:00Z'
  - '2026-12-29T18:45:00Z'
  attribution~:
    entity: null
    confidence: 0.0
    source: unattributed
positions: 200
fills: 400
metrics:
  net_pnl_usd: 2298.96
  win_rate: 0.42
  profit_factor: 1.498
  daily_sharpe_ann: 3.157
  max_drawdown_pct: -12.717
  carry_pnl_share: 0.0
botness:
  score: 54.0
  verdict: LIKELY_SYSTEMATIC_OR_SEMI_AUTO
observability:
  verdict: OBSERVABLE
  best_roc_auc: 0.8809
  best_pr_lift: 6.036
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

# `best_okx_B` — Quantitative Strategy Reverse-Engineering Card

## Top-Line Verdict
- **Bot-ness Gate**: `54.0/100` → **`LIKELY_SYSTEMATIC_OR_SEMI_AUTO`**
- **Primary Archetype~**: **`trend_momentum_breakout`** (`71.4%`, runner-up `passive_wick_ladder`)
- **Observability Ceiling**: **`OBSERVABLE`** — Strong causal separation (effective ROC-AUC=0.881, PR-Lift=6.04x, Lift@5%=6.70x, fold consistency=100%, FDR hits=15).
- **Feasibility & Barrier Gate**: **`LOW_RETAIL_VIABLE`** (`GREEN`, barriers=`None`) — PROCEED: Retail-viable on bar-level OHLCV + funding; run `rea-quant replicate` and `diagnose-gap` on Dev.
- **Kill-Switches Triggered**: `None`

## Explicitly Unresolved Gaps (Do Not Fabricate)
- Canceled/unfilled resting orders and original submitted limit prices are unobserved in executed-fill exports.
- No tested exit rule reached >=25% joint (±1350s & ±1pp) holdout hit rate; exact parent exit clock/trigger remains unresolved.
- Off-venue/cross-exchange spot or option hedges are unobservable from a single-venue ledger.

## Progressive-Disclosure Map (`strategymd-map`)
```strategymd-map
strategy/forensics.md | 848 | Reconciliation, bot fingerprints, clock/waves/lattice/sizing/TWAP/sibling sync, markout & MAE
strategy/archetype.md | 142 | Multi-family archetype~ probability mix, regime shifts & sub-sleeve attribution
strategy/edge.md | 338 | 4-way edge decomposition (Entry x Exit x Sizing x Beta/Carry) & Kill-Switches
strategy/entry.md | 362 | Causal Purged-CV observability ceiling, sparse entry rules~ & ladder anchor tournament
strategy/exit_risk.md | 1128 | Purged holdout exit tournament (H1-H7), stop-loss audit & Faithful vs. Hardened specs
strategy/replicate.md | 534 | Matched-subset copy-decay latency curve, IID/HAC-DSR & SHA-256 lockbox instructions
strategy/trades.md | 10586 | Compact pipe-delimited position ledger (200 lines)
strategy/positions/*.md | 288 | Flagged/benchmark per-position dossiers (11 files, tokens per file)
forensics.json | 7725 | Full raw deterministic JSON · programs only (do not dump into LLM context)
report.html | - | Self-contained offline interactive HTML dashboard for human inspection
share-card.svg | - | 1200x675 shareable forensic summary card
```
