"""Frozen v7 contract (SPEC_V7.md): single 10m V6-best-scheme config family,
3 venues, natural half-month slices, governed 5m fine sub-bars.

All venue/symbol/slice/path metadata is read from the governed v7 manifest
(`smc_10m_longhist_v7/manifest.json`); nothing is hard-coded that the manifest
already declares. Never imports from any vectorbt engine.
"""
from __future__ import annotations

import json
from pathlib import Path

GOV_ROOT = "W:/database/03_governed_lake/v2_parquet_lake/crypto/smc_10m_longhist_v7"
MANIFEST_PATH = f"{GOV_ROOT}/manifest.json"
AUDIT_PATH = f"{GOV_ROOT}/audit_report.json"
WARMUP_PATH = f"{GOV_ROOT}/warmup_audit.json"
RESULTS_ROOT = "results/nautilus"

VENUES = ["binance_um", "okx", "bybit"]
LABELS = ["BTC", "ETH"]
SYMBOL_LABEL = {
    "BTC-USDT-SWAP": "BTC",
    "ETH-USDT-SWAP": "ETH",
    "BTCUSDT": "BTC",
    "ETHUSDT": "ETH",
}

# ---------------------------------------------------------------------------
# Frozen v7 config family (SPEC_V7 section 1 / 5)
# ---------------------------------------------------------------------------
TIMEFRAME = "10m"
SL_VARIANT = "sl250"
UNIVERSE = "BTC+ETH"
UNIVERSE_SYMBOLS = {"BTC+ETH": ["BTC", "ETH"]}
SYMBOL_ORDER = ["BTC", "ETH"]
MAX_POSITIONS = 2
DIRECTION = "short_only"
ENTRY_MODE = "m2_limit_close"
SCORES = [90, 95, 100]

TF_MS = {"10m": 600_000, "5m": 300_000}
FINE_TF = "5m"
FINE_TF_MS = 300_000

# ---------------------------------------------------------------------------
# Cost / risk model (v3/v6, unchanged in v7)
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
TTL = {"m2_limit_close": 1}

# ---------------------------------------------------------------------------
# Contract specs (SPEC_V7 section 2)
# ---------------------------------------------------------------------------
SPECS = {
    # v7 precision fix: binance_um BTCUSDT price_precision=2, tick=0.01
    # (2020-2022 historical BTC prices carry 2 decimals; ETH already 2/0.01).
    ("binance_um", "BTC"): dict(base="BTC", symbol="BTCUSDT", ct_val=1.0, price_precision=2, tick=0.01,
                                qty_step=0.001, min_qty=0.001, size_precision=3, size_increment=0.001,
                                max_qty=None),
    ("binance_um", "ETH"): dict(base="ETH", symbol="ETHUSDT", ct_val=1.0, price_precision=2, tick=0.01,
                                qty_step=0.001, min_qty=0.001, size_precision=3, size_increment=0.001,
                                max_qty=None),
    ("okx", "BTC"): dict(base="BTC", symbol="BTC-USDT-SWAP", ct_val=0.01, price_precision=1, tick=0.1,
                         qty_step=1, min_qty=1, size_precision=2, size_increment=0.01, max_qty=500),
    ("okx", "ETH"): dict(base="ETH", symbol="ETH-USDT-SWAP", ct_val=0.1, price_precision=2, tick=0.01,
                         qty_step=1, min_qty=1, size_precision=2, size_increment=0.01, max_qty=500),
    ("bybit", "BTC"): dict(base="BTC", symbol="BTCUSDT", ct_val=1.0, price_precision=1, tick=0.1,
                           qty_step=0.001, min_qty=0.001, size_precision=3, size_increment=0.001,
                           max_qty=None),
    ("bybit", "ETH"): dict(base="ETH", symbol="ETHUSDT", ct_val=1.0, price_precision=2, tick=0.01,
                           qty_step=0.01, min_qty=0.01, size_precision=2, size_increment=0.01,
                           max_qty=None),
}

VENUE_NAME = {"binance_um": "BINANCE_UM", "okx": "OKX", "bybit": "BYBIT"}

_MANIFEST: dict | None = None


def manifest() -> dict:
    global _MANIFEST
    if _MANIFEST is None:
        _MANIFEST = json.loads(Path(MANIFEST_PATH).read_text(encoding="utf-8"))
    return _MANIFEST


def slices_for(venue: str) -> list:
    """[(slice_name, start_ms, end_ms), ...] in manifest order."""
    return [(r["name"], int(r["start_ms"]), int(r["end_ms"]))
            for r in manifest()["slices_by_exchange"][venue]]


def slice_bounds(venue: str, slice_name: str):
    for name, s, e in slices_for(venue):
        if name == slice_name:
            return s, e
    raise KeyError(f"unknown slice {venue}/{slice_name}")


def symbol_for(venue: str, label: str) -> str:
    return manifest()["symbols"][venue][label]


def dataset_record(venue: str, symbol: str) -> dict:
    for rec in manifest()["datasets"]:
        if rec["exchange"] == venue and rec["symbol"] == symbol and rec["tf"] == TIMEFRAME:
            return rec
    raise KeyError(f"missing dataset {venue}/{symbol}/{TIMEFRAME}")


def fine_record(venue: str, symbol: str) -> dict:
    for rec in manifest()["source_5m_refs"]:
        if rec["exchange"] == venue and rec["symbol"] == symbol and rec["tf"] == FINE_TF:
            return rec
    raise KeyError(f"missing 5m source ref {venue}/{symbol}")


def dataset_path(venue: str, symbol: str) -> str:
    return dataset_record(venue, symbol)["path"].replace("\\", "/")


def fine_path(venue: str, symbol: str) -> str:
    return fine_record(venue, symbol)["path"].replace("\\", "/")


def iter_configs():
    """The 3 frozen configs per slice (min_score in {90,95,100})."""
    for sc in SCORES:
        yield dict(universe=UNIVERSE, min_score=sc, timeframe=TIMEFRAME,
                   sl_variant=SL_VARIANT, direction=DIRECTION, entry_mode=ENTRY_MODE)


def expected_rows(venue: str) -> int:
    return len(slices_for(venue)) * len(SCORES)
