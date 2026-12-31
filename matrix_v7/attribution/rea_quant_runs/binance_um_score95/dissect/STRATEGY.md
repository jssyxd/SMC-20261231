---
strategymd: 1
name: binance_um_score95
description: '3763 closed positions across 2 symbols (Net PnL $-15,322.72, Win Rate
  33.9%, Daily Sharpe 1.849). Bot-ness 60.0/100 (CONFIRMED_SYSTEMATIC_BOT); inferred
  primary archetype~: trend_momentum_breakout (71.4%).'
subject:
  venue: canonical
  account_id_masked: binanc...re95
  source_sha256: 4ddda82298641431e9acd96153cc6a76e71aca9fab212c367ac575f0318260d2
  window:
  - '2020-01-16T07:30:00Z'
  - '2026-12-26T10:50:00Z'
  attribution~:
    entity: null
    confidence: 0.0
    source: unattributed
positions: 3763
fills: 7526
metrics:
  net_pnl_usd: -15322.72
  win_rate: 0.3386
  profit_factor: 0.873
  daily_sharpe_ann: 1.849
  max_drawdown_pct: -100.0
  carry_pnl_share: -0.0
botness:
  score: 60.0
  verdict: CONFIRMED_SYSTEMATIC_BOT
observability:
  verdict: OBSERVABLE
  best_roc_auc: 0.9723
  best_pr_lift: 20.313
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

# `binance_um_score95` — Quantitative Strategy Reverse-Engineering Card

## Top-Line Verdict
- **Bot-ness Gate**: `60.0/100` → **`CONFIRMED_SYSTEMATIC_BOT`**
- **Primary Archetype~**: **`trend_momentum_breakout`** (`71.4%`, runner-up `passive_wick_ladder`)
- **Observability Ceiling**: **`OBSERVABLE`** — Strong causal separation (effective ROC-AUC=0.972, PR-Lift=20.31x, Lift@5%=15.06x, fold consistency=100%, FDR hits=13).
- **Feasibility & Barrier Gate**: **`LOW_RETAIL_VIABLE`** (`GREEN`, barriers=`None`) — PROCEED: Retail-viable on bar-level OHLCV + funding; run `rea-quant replicate` and `diagnose-gap` on Dev.
- **Kill-Switches Triggered**: `None`

## Explicitly Unresolved Gaps (Do Not Fabricate)
- Canceled/unfilled resting orders and original submitted limit prices are unobserved in executed-fill exports.
- No tested exit rule reached >=25% joint (±450s & ±1pp) holdout hit rate; exact parent exit clock/trigger remains unresolved.
- Off-venue/cross-exchange spot or option hedges are unobservable from a single-venue ledger.

## Progressive-Disclosure Map (`strategymd-map`)
```strategymd-map
strategy/forensics.md | 856 | Reconciliation, bot fingerprints, clock/waves/lattice/sizing/TWAP/sibling sync, markout & MAE
strategy/archetype.md | 142 | Multi-family archetype~ probability mix, regime shifts & sub-sleeve attribution
strategy/edge.md | 360 | 4-way edge decomposition (Entry x Exit x Sizing x Beta/Carry) & Kill-Switches
strategy/entry.md | 464 | Causal Purged-CV observability ceiling, sparse entry rules~ & ladder anchor tournament
strategy/exit_risk.md | 1559 | Purged holdout exit tournament (H1-H7), stop-loss audit & Faithful vs. Hardened specs
strategy/replicate.md | 552 | Matched-subset copy-decay latency curve, IID/HAC-DSR & SHA-256 lockbox instructions
strategy/campaigns.md | 1266 | Monthly campaign rollup & shard index (3763 positions)
strategy/trades/*.md | 10335 | Sharded pipe-delimited position ledger (19 shards, tokens per shard)
strategy/positions/*.md | 288 | Flagged/benchmark per-position dossiers (11 files, tokens per file)
forensics.json | 8840 | Full raw deterministic JSON · programs only (do not dump into LLM context)
report.html | - | Self-contained offline interactive HTML dashboard for human inspection
share-card.svg | - | 1200x675 shareable forensic summary card
```
