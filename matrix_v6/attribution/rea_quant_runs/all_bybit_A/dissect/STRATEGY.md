---
strategymd: 1
name: all_bybit_A
description: '19000 closed positions across 2393 symbols (Net PnL $-4,270.43, Win
  Rate 36.5%, Daily Sharpe 2.824). Bot-ness 55.2/100 (CONFIRMED_SYSTEMATIC_BOT); inferred
  primary archetype~: cross_sectional_stat_arb (51.2%).'
subject:
  venue: canonical
  account_id_masked: all_bybit_A
  source_sha256: e2fa771dc947491f97d2169c9ee31d15000286212e25bf62f0fb522ca0e1a62d
  window:
  - '2026-09-15T00:01:00Z'
  - '2026-12-29T23:01:00Z'
  attribution~:
    entity: null
    confidence: 0.0
    source: unattributed
positions: 19000
fills: 38000
metrics:
  net_pnl_usd: -4270.43
  win_rate: 0.3655
  profit_factor: 0.992
  daily_sharpe_ann: 2.824
  max_drawdown_pct: -100.0
  carry_pnl_share: -0.0
botness:
  score: 55.2
  verdict: CONFIRMED_SYSTEMATIC_BOT
observability:
  verdict: NO_OHLCV_DATA
  best_roc_auc: null
  best_pr_lift: null
feasibility:
  tier: MEDIUM_NEEDS_TICK_DATA
  traffic_light: YELLOW
  requires_user_confirmation: true
  barrier_codes:
  - MISSING_REQUIRED_DATA
inferred:
  primary_archetype: cross_sectional_stat_arb
  runner_up_archetype: trend_momentum_breakout
  archetype_mix:
    cross_sectional_stat_arb: 0.512
    trend_momentum_breakout: 0.315
    passive_wick_ladder: 0.155
  confidence: 0.512
  readers:
  - tools
open_questions: 4
disclaimer: Quantitative historical forensics for research/engineering only; not investment
  advice.
generator:
  name: rea-quant
  version: 0.7.0
---

# `all_bybit_A` — Quantitative Strategy Reverse-Engineering Card

## Top-Line Verdict
- **Bot-ness Gate**: `55.2/100` → **`CONFIRMED_SYSTEMATIC_BOT`**
- **Primary Archetype~**: **`cross_sectional_stat_arb`** (`51.2%`, runner-up `trend_momentum_breakout`)
- **Observability Ceiling**: **`NO_OHLCV_DATA`** — No local OHLCV market bars available to evaluate observable feature lift.
- **Feasibility & Barrier Gate**: **`MEDIUM_NEEDS_TICK_DATA`** (`YELLOW`, barriers=`MISSING_REQUIRED_DATA`) — PAUSE & ASK USER (MISSING_REQUIRED_DATA): Confirm required free market/tick data download (disk & time cost) or latency/tail-risk tolerance before proceeding to replication.
- **Kill-Switches Triggered**: `None`

## Explicitly Unresolved Gaps (Do Not Fabricate)
- Canceled/unfilled resting orders and original submitted limit prices are unobserved in executed-fill exports.
- Entry observability ceiling verdict: NO_OHLCV_DATA (No local OHLCV market bars available to evaluate observable feature lift.).
- No local OHLCV market data supplied; MAE/MFE, markouts, and entry/exit tournaments require market bars.
- Off-venue/cross-exchange spot or option hedges are unobservable from a single-venue ledger.

## Progressive-Disclosure Map (`strategymd-map`)
```strategymd-map
strategy/forensics.md | 570 | Reconciliation, bot fingerprints, clock/waves/lattice/sizing/TWAP/sibling sync, markout & MAE
strategy/archetype.md | 177 | Multi-family archetype~ probability mix, regime shifts & sub-sleeve attribution
strategy/edge.md | 192 | 4-way edge decomposition (Entry x Exit x Sizing x Beta/Carry) & Kill-Switches
strategy/entry.md | 82 | Causal Purged-CV observability ceiling, sparse entry rules~ & ladder anchor tournament
strategy/exit_risk.md | 593 | Purged holdout exit tournament (H1-H7), stop-loss audit & Faithful vs. Hardened specs
strategy/replicate.md | 671 | Matched-subset copy-decay latency curve, IID/HAC-DSR & SHA-256 lockbox instructions
strategy/campaigns.md | 1519 | Monthly campaign rollup & shard index (19000 positions)
strategy/trades/*.md | 11584 | Sharded pipe-delimited position ledger (95 shards, tokens per shard)
strategy/positions/*.md | 298 | Flagged/benchmark per-position dossiers (11 files, tokens per file)
forensics.json | 4213 | Full raw deterministic JSON · programs only (do not dump into LLM context)
report.html | - | Self-contained offline interactive HTML dashboard for human inspection
share-card.svg | - | 1200x675 shareable forensic summary card
```
