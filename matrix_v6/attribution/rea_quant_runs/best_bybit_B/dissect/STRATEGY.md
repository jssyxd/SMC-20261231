---
strategymd: 1
name: best_bybit_B
description: '196 closed positions across 3 symbols (Net PnL $2,327.71, Win Rate 42.4%,
  Daily Sharpe 3.035). Bot-ness 51.4/100 (LIKELY_SYSTEMATIC_OR_SEMI_AUTO); inferred
  primary archetype~: trend_momentum_breakout (71.4%).'
subject:
  venue: canonical
  account_id_masked: best_bybit_B
  source_sha256: b87e0e8a20af7ce78b24da4e567710af290fd712dea400ee316ddb1f5f0063e4
  window:
  - '2026-09-15T01:21:10Z'
  - '2026-12-28T23:00:00Z'
  attribution~:
    entity: null
    confidence: 0.0
    source: unattributed
positions: 196
fills: 392
metrics:
  net_pnl_usd: 2327.71
  win_rate: 0.4235
  profit_factor: 1.414
  daily_sharpe_ann: 3.035
  max_drawdown_pct: -16.806
  carry_pnl_share: 0.0
botness:
  score: 51.4
  verdict: LIKELY_SYSTEMATIC_OR_SEMI_AUTO
observability:
  verdict: OBSERVABLE
  best_roc_auc: 0.8906
  best_pr_lift: 6.601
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

# `best_bybit_B` — Quantitative Strategy Reverse-Engineering Card

## Top-Line Verdict
- **Bot-ness Gate**: `51.4/100` → **`LIKELY_SYSTEMATIC_OR_SEMI_AUTO`**
- **Primary Archetype~**: **`trend_momentum_breakout`** (`71.4%`, runner-up `passive_wick_ladder`)
- **Observability Ceiling**: **`OBSERVABLE`** — Strong causal separation (effective ROC-AUC=0.891, PR-Lift=6.60x, Lift@5%=7.14x, fold consistency=100%, FDR hits=18).
- **Feasibility & Barrier Gate**: **`LOW_RETAIL_VIABLE`** (`GREEN`, barriers=`None`) — PROCEED: Retail-viable on bar-level OHLCV + funding; run `rea-quant replicate` and `diagnose-gap` on Dev.
- **Kill-Switches Triggered**: `None`

## Explicitly Unresolved Gaps (Do Not Fabricate)
- Canceled/unfilled resting orders and original submitted limit prices are unobserved in executed-fill exports.
- No tested exit rule reached >=25% joint (±1350s & ±1pp) holdout hit rate; exact parent exit clock/trigger remains unresolved.
- Off-venue/cross-exchange spot or option hedges are unobservable from a single-venue ledger.

## Progressive-Disclosure Map (`strategymd-map`)
```strategymd-map
strategy/forensics.md | 852 | Reconciliation, bot fingerprints, clock/waves/lattice/sizing/TWAP/sibling sync, markout & MAE
strategy/archetype.md | 157 | Multi-family archetype~ probability mix, regime shifts & sub-sleeve attribution
strategy/edge.md | 356 | 4-way edge decomposition (Entry x Exit x Sizing x Beta/Carry) & Kill-Switches
strategy/entry.md | 362 | Causal Purged-CV observability ceiling, sparse entry rules~ & ladder anchor tournament
strategy/exit_risk.md | 1128 | Purged holdout exit tournament (H1-H7), stop-loss audit & Faithful vs. Hardened specs
strategy/replicate.md | 529 | Matched-subset copy-decay latency curve, IID/HAC-DSR & SHA-256 lockbox instructions
strategy/trades.md | 10184 | Compact pipe-delimited position ledger (196 lines)
strategy/positions/*.md | 287 | Flagged/benchmark per-position dossiers (11 files, tokens per file)
forensics.json | 7896 | Full raw deterministic JSON · programs only (do not dump into LLM context)
report.html | - | Self-contained offline interactive HTML dashboard for human inspection
share-card.svg | - | 1200x675 shareable forensic summary card
```
