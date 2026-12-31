---
strategymd: 1
name: best_bybit_A
description: '158 closed positions across 2 symbols (Net PnL $3,075.65, Win Rate 48.7%,
  Daily Sharpe 4.594). Bot-ness 72.0/100 (CONFIRMED_SYSTEMATIC_BOT); inferred primary
  archetype~: trend_momentum_breakout (71.4%).'
subject:
  venue: canonical
  account_id_masked: best_bybit_A
  source_sha256: 4d6ad6a11a8491984df2e0154de56ab6f7ac518d826e0504180a67f47ac5cf68
  window:
  - '2026-09-15T13:40:00Z'
  - '2026-12-28T07:20:00Z'
  attribution~:
    entity: null
    confidence: 0.0
    source: unattributed
positions: 158
fills: 316
metrics:
  net_pnl_usd: 3075.65
  win_rate: 0.4873
  profit_factor: 1.776
  daily_sharpe_ann: 4.594
  max_drawdown_pct: -12.664
  carry_pnl_share: 0.0
botness:
  score: 72.0
  verdict: CONFIRMED_SYSTEMATIC_BOT
observability:
  verdict: OBSERVABLE
  best_roc_auc: 0.8644
  best_pr_lift: 5.535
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

# `best_bybit_A` — Quantitative Strategy Reverse-Engineering Card

## Top-Line Verdict
- **Bot-ness Gate**: `72.0/100` → **`CONFIRMED_SYSTEMATIC_BOT`**
- **Primary Archetype~**: **`trend_momentum_breakout`** (`71.4%`, runner-up `passive_wick_ladder`)
- **Observability Ceiling**: **`OBSERVABLE`** — Strong causal separation (effective ROC-AUC=0.864, PR-Lift=5.54x, Lift@5%=5.44x, fold consistency=100%, FDR hits=12).
- **Feasibility & Barrier Gate**: **`LOW_RETAIL_VIABLE`** (`GREEN`, barriers=`None`) — PROCEED: Retail-viable on bar-level OHLCV + funding; run `rea-quant replicate` and `diagnose-gap` on Dev.
- **Kill-Switches Triggered**: `None`

## Explicitly Unresolved Gaps (Do Not Fabricate)
- Canceled/unfilled resting orders and original submitted limit prices are unobserved in executed-fill exports.
- No tested exit rule reached >=25% joint (±1350s & ±1pp) holdout hit rate; exact parent exit clock/trigger remains unresolved.
- Off-venue/cross-exchange spot or option hedges are unobservable from a single-venue ledger.

## Progressive-Disclosure Map (`strategymd-map`)
```strategymd-map
strategy/forensics.md | 842 | Reconciliation, bot fingerprints, clock/waves/lattice/sizing/TWAP/sibling sync, markout & MAE
strategy/archetype.md | 140 | Multi-family archetype~ probability mix, regime shifts & sub-sleeve attribution
strategy/edge.md | 358 | 4-way edge decomposition (Entry x Exit x Sizing x Beta/Carry) & Kill-Switches
strategy/entry.md | 364 | Causal Purged-CV observability ceiling, sparse entry rules~ & ladder anchor tournament
strategy/exit_risk.md | 1125 | Purged holdout exit tournament (H1-H7), stop-loss audit & Faithful vs. Hardened specs
strategy/replicate.md | 531 | Matched-subset copy-decay latency curve, IID/HAC-DSR & SHA-256 lockbox instructions
strategy/trades.md | 8218 | Compact pipe-delimited position ledger (158 lines)
strategy/positions/*.md | 286 | Flagged/benchmark per-position dossiers (11 files, tokens per file)
forensics.json | 7720 | Full raw deterministic JSON · programs only (do not dump into LLM context)
report.html | - | Self-contained offline interactive HTML dashboard for human inspection
share-card.svg | - | 1200x675 shareable forensic summary card
```
