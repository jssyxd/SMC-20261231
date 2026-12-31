"""Frozen contract constants transcribed from SPEC_V7.md (+ v3/v4/v5/v6 baseline).

v7 = v6 10m best scheme (sl250) on the long-history governed lake, with
natural calendar half-month slices per venue and governed 5m fine sub-bars
(v6 used 10s).  Single cell family (1 config dimension):
  timeframe=10m, sl_variant=sl250, universe=BTC+ETH, direction=short_only,
  entry_mode=m2_limit_close, min_score in {90, 95, 100}.
Rows per engine = 3 * (167 + 23 + 23) = 639.
"""
import json

ENGINE = "vectorbt"
DATA_ROOT = "W:/database/03_governed_lake/v2_parquet_lake/crypto/smc_10m_longhist_v7"
MANIFEST_PATH = DATA_ROOT + "/manifest.json"
AUDIT_PATH = DATA_ROOT + "/audit_report.json"
WARMUP_AUDIT_PATH = DATA_ROOT + "/warmup_audit.json"

MAKER_FEE = 0.0002
TAKER_FEE = 0.0005
INIT_CASH = 5000.0
LEV = 3.0
POOL_FRAC = 0.90
RISK_FRAC = 0.01
SL_CLOSE_FLOOR = 0.005
TP_R_MULT = 2.0
CONSEC_LOSS_THRESH = 3
BREAKER_BARS_MAX = 48
WARMUP_BARS = 200
OKX_MAX_CONTRACTS = 500.0

TF_MS = {"5m": 300000, "10m": 600000}
TIMEFRAME = "10m"
SL_VARIANT = "sl250"
SL_MULT = {"sl250": 2.5}
FINE_TF = "5m"
FINE_TF_MS = 300000

VENUES = ["binance_um", "okx", "bybit"]
VENUE_SLICE_COUNTS = {"binance_um": 167, "okx": 23, "bybit": 23}
VENUE_ROW_COUNTS = {v: c * 3 for v, c in VENUE_SLICE_COUNTS.items()}

# SPEC_V7 section 2.
BINANCE_UM_SPECS = {
    "BTCUSDT": dict(base="BTC", ct_val=1.0, prec=2, tick=0.01, qty_step=0.001,
                    min_qty=0.001, size_prec=3, max_qty=None),
    "ETHUSDT": dict(base="ETH", ct_val=1.0, prec=2, tick=0.01, qty_step=0.001,
                    min_qty=0.001, size_prec=3, max_qty=None),
}
OKX_SPECS = {
    "BTC-USDT-SWAP": dict(base="BTC", ct_val=0.01, prec=1, tick=0.1, qty_step=1.0,
                          min_qty=1.0, size_prec=2, max_qty=OKX_MAX_CONTRACTS),
    "ETH-USDT-SWAP": dict(base="ETH", ct_val=0.1, prec=2, tick=0.01, qty_step=1.0,
                          min_qty=1.0, size_prec=2, max_qty=OKX_MAX_CONTRACTS),
}
BYBIT_SPECS = {
    "BTCUSDT": dict(base="BTC", ct_val=1.0, prec=1, tick=0.1, qty_step=0.001,
                    min_qty=0.001, size_prec=3, max_qty=None),
    "ETHUSDT": dict(base="ETH", ct_val=1.0, prec=2, tick=0.01, qty_step=0.01,
                    min_qty=0.01, size_prec=2, max_qty=None),
}
EXCHANGE_SPECS = {
    "binance_um": BINANCE_UM_SPECS,
    "okx": OKX_SPECS,
    "bybit": BYBIT_SPECS,
}
EXCHANGE_SYM = {
    "binance_um": {"BTC": "BTCUSDT", "ETH": "ETHUSDT"},
    "okx": {"BTC": "BTC-USDT-SWAP", "ETH": "ETH-USDT-SWAP"},
    "bybit": {"BTC": "BTCUSDT", "ETH": "ETHUSDT"},
}

# universe -> (base symbols in fixed order, max_positions)
UNIVERSES = {"BTC+ETH": (["BTC", "ETH"], 2)}
UNIVERSE_NAMES = ["BTC+ETH"]

MIN_SCORES = [90, 95, 100]
DIRECTIONS = ["short_only"]
ENTRY_MODES = ["m2_limit_close"]

MODE_TTL = {"m1_existing": 3, "m2_limit_close": 1, "m3_limit_0.1atr": 1}
MODE_IDX = {"m1_existing": 0, "m2_limit_close": 1, "m3_limit_0.1atr": 2}
DIRECTION_IDX = {"short_only": 0, "long_short": 1}

SUMMARY_COLUMNS = [
    "exchange", "engine", "slice", "universe", "min_score", "timeframe",
    "sl_variant", "direction", "entry_mode", "n_bars", "n_signals",
    "n_orders", "n_fills", "n_trades_closed", "n_open_positions", "gross_pnl",
    "fees", "net_pnl_realized", "final_equity", "total_net_pnl", "return_pct",
    "max_drawdown_pct", "win_rate", "profit_factor", "sharpe_annualized",
    "data_start_utc", "data_end_utc", "rows_consumed_strategy",
    "rows_consumed_fine",
]

TRADES_COLUMNS = [
    "slice", "universe", "min_score", "timeframe", "sl_variant", "direction",
    "entry_mode", "symbol", "side", "qty", "entry_ts", "exit_ts", "entry_px",
    "exit_px", "gross_pnl", "fees", "net_pnl", "reason",
]

CONFIGS_PER_SLICE = len(MIN_SCORES)


def read_manifest():
    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def slices_for_venue(manifest, venue):
    """[(slice_name, start_ms, end_ms)] in manifest order (bounds (start_ms, end_ms])."""
    return [(r["name"], int(r["start_ms"]), int(r["end_ms"]))
            for r in manifest["slices_by_exchange"][venue]]


def gen_configs():
    """Yield the 3 v7 configs per slice in a stable order."""
    for min_score in MIN_SCORES:
        yield dict(timeframe=TIMEFRAME, sl_variant=SL_VARIANT, universe="BTC+ETH",
                   min_score=min_score, direction=DIRECTIONS[0],
                   entry_mode=ENTRY_MODES[0])
