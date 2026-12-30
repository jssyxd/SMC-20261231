"""Frozen v5 contract constants (SPEC_V5.md + SPEC_V4.md + v3 SPEC baseline).

The ONLY source of truth for the Nautilus v5 engine. Never import from the
vectorbt engine.
"""
from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

# ---------------------------------------------------------------------------
# Exchange / symbol / instrument specs (v3 SPEC 1.1)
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
# Cost / risk model (v3 SPEC 1.4 / 1.5, unchanged in v5)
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
SL_ATR_MULT = 1.5
SL_PRICE_FRAC = 0.005
TP_SL_MULT = 2.0

TTL = {"m1_existing": 3, "m2_limit_close": 1, "m3_limit_0.1atr": 1}
MODE_ATR_OFFSET = {"m1_existing": 0.2, "m2_limit_close": 0.0, "m3_limit_0.1atr": 0.1}

# ---------------------------------------------------------------------------
# Timeframes (v5 SPEC 1: 60m,2h,4h) and fine 10s (all tfs)
# ---------------------------------------------------------------------------
TF_MS = {
    "60m": 3_600_000,
    "2h": 7_200_000,
    "4h": 14_400_000,
}
TF_MIN = {"60m": 60, "2h": 120, "4h": 240}
BASE_TF = "5m"
FINE_TF = "10s"
FINE_TF_MS = 10_000

# ---------------------------------------------------------------------------
# US session classification (SPEC_V5 section 2)
# ---------------------------------------------------------------------------
NY = ZoneInfo("America/New_York")
US_HOLIDAYS_2026 = {
    "2026-01-01", "2026-01-19", "2026-02-16", "2026-04-03", "2026-05-25",
    "2026-06-19", "2026-07-03", "2026-09-07", "2026-11-26", "2026-12-25",
}
US_EARLY_CLOSE_2026 = {"2026-11-27": 13 * 60, "2026-12-24": 13 * 60}
SESSIONS = ["us_open", "us_closed"]


def session_of_ms(ts_ms: int) -> str:
    """Classify a bar by its LEFT-OPEN timestamp (UTC ms) in America/New_York."""
    loc = datetime.fromtimestamp(ts_ms / 1000, tz=timezone.utc).astimezone(NY)
    if loc.weekday() >= 5:
        return "us_closed"
    ds = loc.strftime("%Y-%m-%d")
    if ds in US_HOLIDAYS_2026:
        return "us_closed"
    mins = loc.hour * 60 + loc.minute
    close_m = US_EARLY_CLOSE_2026.get(ds, 16 * 60)
    return "us_open" if (9 * 60 + 30) <= mins < close_m else "us_closed"


# ---------------------------------------------------------------------------
# Matrix dimensions (SPEC_V5 section 4)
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
TFS = ["60m", "2h", "4h"]
DIRECTIONS = ["short_only", "long_short"]
ENTRY_MODES = ["m1_existing", "m2_limit_close", "m3_limit_0.1atr"]
FINE_MODES = ("m2_limit_close", "m3_limit_0.1atr")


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

GOV_ROOT = "W:/database/03_governed_lake/v2_parquet_lake/crypto/smc_matrix_v5"
GOV_V3_ROOT = "W:/database/03_governed_lake/v2_parquet_lake/crypto/smc_matrix_v3"
RESULTS_ROOT = "results/nautilus"


def iter_matrix(session=None):
    """Yield all 1,152 (session, universe, min_score, timeframe, direction, entry_mode) configs."""
    sessions = [session] if session else SESSIONS
    for s in sessions:
        for u in UNIVERSES:
            for sc in SCORES:
                for tf in TFS:
                    for d in DIRECTIONS:
                        for m in ENTRY_MODES:
                            yield dict(session=s, universe=u, min_score=sc, timeframe=tf,
                                       direction=d, entry_mode=m)


def gov_path(exchange, symbol, tf):
    return f"{GOV_ROOT}/{exchange}/{symbol}/{tf}/{symbol}_{tf}.parquet"


def fine_path(exchange, symbol):
    return f"{GOV_V3_ROOT}/{exchange}/{symbol}/{FINE_TF}/{symbol}_{FINE_TF}.parquet"
