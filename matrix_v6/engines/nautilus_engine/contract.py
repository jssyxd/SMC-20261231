"""Frozen v6 contract constants (SPEC_V6.md + v3/v4/v5 baseline rules).

The ONLY source of truth for the Nautilus v6 engine. Never import from the
vectorbt engine.
"""
from __future__ import annotations

from datetime import datetime, timezone

# ---------------------------------------------------------------------------
# Exchange / symbol / instrument specs (v3 SPEC 1.1, unchanged)
# ---------------------------------------------------------------------------
EXCHANGE_SYMBOLS = {
    "okx": ["BTC-USDT-SWAP", "ETH-USDT-SWAP", "BNB-USDT-SWAP"],
    "bybit": ["BTCUSDT", "ETHUSDT", "BNBUSDT"],
}

SYMBOL_LABEL = {
    "BTC-USDT-SWAP": "BTC",
    "ETH-USDT-SWAP": "ETH",
    "BNB-USDT-SWAP": "BNB",
    "BTCUSDT": "BTC",
    "ETHUSDT": "ETH",
    "BNBUSDT": "BNB",
}

SYMBOL_ORDER = ["BTC", "ETH", "BNB"]

SPECS = {
    ("okx", "BTC"): dict(base="BTC", ct_val=0.01, price_precision=1, tick=0.1, qty_step=1, min_qty=1, size_precision=2, size_increment=0.01, max_qty=500),
    ("okx", "ETH"): dict(base="ETH", ct_val=0.1, price_precision=2, tick=0.01, qty_step=1, min_qty=1, size_precision=2, size_increment=0.01, max_qty=500),
    ("okx", "BNB"): dict(base="BNB", ct_val=0.01, price_precision=2, tick=0.01, qty_step=1, min_qty=1, size_precision=2, size_increment=0.01, max_qty=500),
    ("bybit", "BTC"): dict(base="BTC", ct_val=1.0, price_precision=1, tick=0.1, qty_step=0.001, min_qty=0.001, size_precision=3, size_increment=0.001, max_qty=None),
    ("bybit", "ETH"): dict(base="ETH", ct_val=1.0, price_precision=2, tick=0.01, qty_step=0.01, min_qty=0.01, size_precision=2, size_increment=0.01, max_qty=None),
    ("bybit", "BNB"): dict(base="BNB", ct_val=1.0, price_precision=2, tick=0.01, qty_step=0.01, min_qty=0.01, size_precision=2, size_increment=0.01, max_qty=None),
}

VENUE_NAME = {"okx": "OKX", "bybit": "BYBIT"}

# ---------------------------------------------------------------------------
# Cost / risk model (v3 SPEC 1.4 / 1.5, unchanged in v6)
# ---------------------------------------------------------------------------
MAKER_FEE = 0.0002
TAKER_FEE = 0.0005
LEV = 3
STARTING_EQUITY = 5000.0
WARMUP_BARS = 200
COOLDOWN_BARS = 48
CONSEC_LOSS_LIMIT = 3
POOL_FRAC = 0.90
RISK_FRAC = 0.01
SL_ATR_MULT = {"base": 1.5, "sl250": 2.5}
SL_PRICE_FRAC = 0.005
TP_SL_MULT = 2.0

TTL = {"m1_existing": 3, "m2_limit_close": 1, "m3_limit_0.1atr": 1}
MODE_ATR_OFFSET = {"m1_existing": 0.2, "m2_limit_close": 0.0, "m3_limit_0.1atr": 0.1}

# ---------------------------------------------------------------------------
# Timeframes and fine 10s
# ---------------------------------------------------------------------------
# Governed v6 datasets exist for the 10 GOVERNED_TFS (manifest 60 datasets).
# Arm A also requires the 13th cell (15m, sl250); the v6 governed lake has no
# 15m dataset, so 15m is composed in-engine from the governed v6 5m dataset
# with the exact SPEC_V6 section-1 composition rule (UTC epoch-aligned full
# buckets, k = 900000 / 300000 = 3). No data is written or modified.
TF_MS = {
    "1m": 60_000,
    "5m": 300_000,
    "10m": 600_000,
    "15m": 900_000,
    "20m": 1_200_000,
    "30m": 1_800_000,
    "45m": 2_700_000,
    "60m": 3_600_000,
    "2h": 7_200_000,
    "4h": 14_400_000,
    "1d": 86_400_000,
}
GOV_TFS = ["1m", "5m", "10m", "20m", "30m", "45m", "60m", "2h", "4h", "1d"]
DERIVED_FROM_5M = {"15m": 3}  # tf -> number of 5m bars per bucket
BASE_TF = "5m"
FINE_TF = "10s"
FINE_TF_MS = 10_000

# ---------------------------------------------------------------------------
# Matrix dimensions (SPEC_V6 section 4): 13 (timeframe, sl_variant) cells
# ---------------------------------------------------------------------------
UNIVERSES = ["BTC", "ETH", "BTC+ETH", "BTC+ETH+BNB"]
UNIVERSE_SYMBOLS = {
    "BTC": ["BTC"],
    "ETH": ["ETH"],
    "BTC+ETH": ["BTC", "ETH"],
    "BTC+ETH+BNB": ["BTC", "ETH", "BNB"],
}
MAX_POSITIONS = {"BTC": 1, "ETH": 1, "BTC+ETH": 2, "BTC+ETH+BNB": 2}
SCORES = [60, 70, 75, 80, 85, 90, 95, 100]
DIRECTIONS = ["short_only", "long_short"]
ENTRY_MODES = ["m1_existing", "m2_limit_close", "m3_limit_0.1atr"]
FINE_MODES = ("m2_limit_close", "m3_limit_0.1atr")

ARM_A_SL250_TFS = ["1m", "5m", "10m", "15m", "20m", "30m", "45m", "60m"]
ARM_B_BASE_TFS = ["45m", "60m", "2h", "4h", "1d"]
CELLS = [(tf, "sl250") for tf in ARM_A_SL250_TFS] + [(tf, "base") for tf in ARM_B_BASE_TFS]
assert len(CELLS) == 13
CELL_SET = set(CELLS)


def _ms(y, mo, d, h=0, mi=0):
    return int(datetime(y, mo, d, h, mi, tzinfo=timezone.utc).timestamp() * 1000)


SLICES = [
    ("2026-09-15_2026-09-30", _ms(2026, 9, 15), _ms(2026, 10, 1)),
    ("2026-10-01_2026-10-15", _ms(2026, 10, 1), _ms(2026, 10, 16)),
    ("2026-10-16_2026-10-31", _ms(2026, 10, 16), _ms(2026, 11, 1)),
    ("2026-11-01_2026-11-15", _ms(2026, 11, 1), _ms(2026, 11, 16)),
    ("2026-11-16_2026-11-30", _ms(2026, 11, 16), _ms(2026, 12, 1)),
    ("2026-12-01_2026-12-15", _ms(2026, 12, 1), _ms(2026, 12, 16)),
    ("2026-12-16_2026-12-30", _ms(2026, 12, 16), _ms(2026, 12, 30)),
]

GOV_ROOT = "W:/database/03_governed_lake/v2_parquet_lake/crypto/smc_matrix_v6"
GOV_V3_ROOT = "W:/database/03_governed_lake/v2_parquet_lake/crypto/smc_matrix_v3"
RESULTS_ROOT = "results/nautilus"


def iter_matrix(cells=None):
    """Yield all 2,496 configs for the 13 cells (192 per cell)."""
    use_cells = list(cells) if cells is not None else list(CELLS)
    for tf, slv in use_cells:
        for u in UNIVERSES:
            for sc in SCORES:
                for d in DIRECTIONS:
                    for m in ENTRY_MODES:
                        yield dict(universe=u, min_score=sc, timeframe=tf,
                                   sl_variant=slv, direction=d, entry_mode=m)


def gov_path(exchange, symbol, tf):
    return f"{GOV_ROOT}/{exchange}/{symbol}/{tf}/{symbol}_{tf}.parquet"


def fine_path(exchange, symbol):
    return f"{GOV_V3_ROOT}/{exchange}/{symbol}/{FINE_TF}/{symbol}_{FINE_TF}.parquet"
