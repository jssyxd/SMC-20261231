---
strategymd: 1
name: binance_um_2023_2026
description: '2148 closed positions across 2 symbols (Net PnL $-7,998.00, Win Rate
  34.6%, Daily Sharpe 1.65). Bot-ness 60.0/100 (CONFIRMED_SYSTEMATIC_BOT); inferred
  primary archetype~: trend_momentum_breakout (71.4%).'
subject:
  venue: canonical
  account_id_masked: binanc...2026
  source_sha256: ab3b11e6f61713f53e9a0731847967c0c52b370dbd98d1cad991ab60b1b42e41
  window:
  - '2023-01-01T03:10:00Z'
  - '2026-12-26T10:50:00Z'
  attribution~:
    entity: null
    confidence: 0.0
    source: unattributed
positions: 2148
fills: 4296
metrics:
  net_pnl_usd: -7998.0
  win_rate: 0.3464
  profit_factor: 0.881
  daily_sharpe_ann: 1.65
  max_drawdown_pct: -100.0
  carry_pnl_share: -0.0
botness:
  score: 60.0
  verdict: CONFIRMED_SYSTEMATIC_BOT
observability:
  verdict: OBSERVABLE
  best_roc_auc: 0.972
  best_pr_lift: 25.371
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

# `binance_um_2023_2026` — Quantitative Strategy Reverse-Engineering Card

## Top-Line Verdict
- **Bot-ness Gate**: `60.0/100` → **`CONFIRMED_SYSTEMATIC_BOT`**
- **Primary Archetype~**: **`trend_momentum_breakout`** (`71.4%`, runner-up `passive_wick_ladder`)
- **Observability Ceiling**: **`OBSERVABLE`** — Strong causal separation (effective ROC-AUC=0.972, PR-Lift=25.37x, Lift@5%=15.87x, fold consistency=100%, FDR hits=13).
- **Feasibility & Barrier Gate**: **`LOW_RETAIL_VIABLE`** (`GREEN`, barriers=`None`) — PROCEED: Retail-viable on bar-level OHLCV + funding; run `rea-quant replicate` and `diagnose-gap` on Dev.
- **Kill-Switches Triggered**: `None`

## Explicitly Unresolved Gaps (Do Not Fabricate)
- Canceled/unfilled resting orders and original submitted limit prices are unobserved in executed-fill exports.
- No tested exit rule reached >=25% joint (±450s & ±1pp) holdout hit rate; exact parent exit clock/trigger remains unresolved.
- Off-venue/cross-exchange spot or option hedges are unobservable from a single-venue ledger.

## Progressive-Disclosure Map (`strategymd-map`)
```strategymd-map
strategy/forensics.md | 870 | Reconciliation, bot fingerprints, clock/waves/lattice/sizing/TWAP/sibling sync, markout & MAE
strategy/archetype.md | 142 | Multi-family archetype~ probability mix, regime shifts & sub-sleeve attribution
strategy/edge.md | 361 | 4-way edge decomposition (Entry x Exit x Sizing x Beta/Carry) & Kill-Switches
strategy/entry.md | 463 | Causal Purged-CV observability ceiling, sparse entry rules~ & ladder anchor tournament
strategy/exit_risk.md | 1550 | Purged holdout exit tournament (H1-H7), stop-loss audit & Faithful vs. Hardened specs
strategy/replicate.md | 552 | Matched-subset copy-decay latency curve, IID/HAC-DSR & SHA-256 lockbox instructions
strategy/campaigns.md | 765 | Monthly campaign rollup & shard index (2148 positions)
strategy/trades/*.md | 10181 | Sharded pipe-delimited position ledger (11 shards, tokens per shard)
strategy/positions/*.md | 289 | Flagged/benchmark per-position dossiers (11 files, tokens per file)
forensics.json | 8951 | Full raw deterministic JSON · programs only (do not dump into LLM context)
report.html | - | Self-contained offline interactive HTML dashboard for human inspection
share-card.svg | - | 1200x675 shareable forensic summary card
```
