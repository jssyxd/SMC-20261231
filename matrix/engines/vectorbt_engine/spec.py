"""Frozen contract constants transcribed from SPEC_V4.md (+ v3 SPEC baseline).

Every numeric/contractual constant the vectorbt engine needs.  Strategy rules,
scoring, fees, sizing and state machine follow the v3 SPEC baseline; the v4 spec
adds synthesized timeframes, US-session stratification, 10s fine fills for all
timeframes and the v4 output contract.
"""
from datetime import datetime, timezone

ENGINE = "vectorbt"
DATA_ROOT = "W:/database/03_governed_lake/v2_parquet_lake/crypto/smc_matrix_v4"
DATA_ROOT_V3 = "W:/database/03_governed_lake/v2_parquet_lake/crypto/smc_matrix_v3"
MANIFEST_PATH = DATA_ROOT + "/manifest.json"
AUDIT_PATH = DATA_ROOT + "/audit_report.json"
FINE_ROOT = DATA_ROOT_V3

MAKER_FEE = 0.0002
TAKER_FEE = 0.0005
INIT_CASH = 5000.0
LEV = 3.0
POOL_FRAC = 0.90
RISK_FRAC = 0.01
SL_ATR_MULT = 1.5
SL_CLOSE_FLOOR = 0.005
TP_R_MULT = 2.0
CONSEC_LOSS_THRESH = 3
BREAKER_BARS_MAX = 48
WARMUP_BARS = 200
OKX_MAX_CONTRACTS = 500.0

# Strategy timeframes (v4 matrix dimension). Fine fills always use governed 10s.
TF_MS = {
    "10m": 600000,
    "20m": 1200000,
    "25m": 1500000,
    "40m": 2400000,
    "45m": 2700000,
}
FINE_TF = {tf: "10s" for tf in TF_MS}
FINE_TF_MS = 10000

# (name, start_dt, end_dt_exclusive)  -- UTC, identical to v3 slices
SLICES = [
    ("2026-09-15_2026-09-30", datetime(2026, 9, 15, 0, 0, tzinfo=timezone.utc), datetime(2026, 10, 1, 0, 0, tzinfo=timezone.utc)),
    ("2026-10-01_2026-10-15", datetime(2026, 10, 1, 0, 0, tzinfo=timezone.utc), datetime(2026, 10, 16, 0, 0, tzinfo=timezone.utc)),
    ("2026-10-16_2026-10-31", datetime(2026, 10, 16, 0, 0, tzinfo=timezone.utc), datetime(2026, 11, 1, 0, 0, tzinfo=timezone.utc)),
    ("2026-11-01_2026-11-15", datetime(2026, 11, 1, 0, 0, tzinfo=timezone.utc), datetime(2026, 11, 16, 0, 0, tzinfo=timezone.utc)),
    ("2026-11-16_2026-11-30", datetime(2026, 11, 16, 0, 0, tzinfo=timezone.utc), datetime(2026, 12, 1, 0, 0, tzinfo=timezone.utc)),
    ("2026-12-01_2026-12-15", datetime(2026, 12, 1, 0, 0, tzinfo=timezone.utc), datetime(2026, 12, 16, 0, 0, tzinfo=timezone.utc)),
    ("2026-12-16_2026-12-30", datetime(2026, 12, 16, 0, 0, tzinfo=timezone.utc), datetime(2026, 12, 30, 0, 0, tzinfo=timezone.utc)),
]


def dt_ms(dt):
    return int(dt.timestamp() * 1000)


SLICE_BOUNDS = [(name, dt_ms(a), dt_ms(b)) for (name, a, b) in SLICES]

# Contract specs per v3 SPEC 1.1
OKX_SPECS = {
    "BTC-USDT-SWAP": dict(base="BTC", ct_val=0.01, prec=1, tick=0.1, qty_step=1.0, min_qty=1.0, size_prec=2, max_qty=OKX_MAX_CONTRACTS),
    "ETH-USDT-SWAP": dict(base="ETH", ct_val=0.1, prec=2, tick=0.01, qty_step=1.0, min_qty=1.0, size_prec=2, max_qty=OKX_MAX_CONTRACTS),
    "BNB-USDT-SWAP": dict(base="BNB", ct_val=0.01, prec=2, tick=0.01, qty_step=1.0, min_qty=1.0, size_prec=2, max_qty=OKX_MAX_CONTRACTS),
}
BYBIT_SPECS = {
    "BTCUSDT": dict(base="BTC", ct_val=1.0, prec=1, tick=0.1, qty_step=0.001, min_qty=0.001, size_prec=3, max_qty=None),
    "ETHUSDT": dict(base="ETH", ct_val=1.0, prec=2, tick=0.01, qty_step=0.01, min_qty=0.01, size_prec=2, max_qty=None),
    "BNBUSDT": dict(base="BNB", ct_val=1.0, prec=2, tick=0.01, qty_step=0.01, min_qty=0.01, size_prec=2, max_qty=None),
}

EXCHANGE_SPECS = {"okx": OKX_SPECS, "bybit": BYBIT_SPECS}

OKX_SYM = {"BTC": "BTC-USDT-SWAP", "ETH": "ETH-USDT-SWAP", "BNB": "BNB-USDT-SWAP"}
BYBIT_SYM = {"BTC": "BTCUSDT", "ETH": "ETHUSDT", "BNB": "BNBUSDT"}
EXCHANGE_SYM = {"okx": OKX_SYM, "bybit": BYBIT_SYM}

# universe short names -> (base symbols in fixed order, max_positions)
UNIVERSES = {
    "BTC": (["BTC"], 1),
    "ETH": (["ETH"], 1),
    "BTC+ETH": (["BTC", "ETH"], 2),
    "BTC+ETH+BNB": (["BTC", "ETH", "BNB"], 2),
}

SESSIONS = ["us_open", "us_closed"]
MIN_SCORES = [60, 70, 75, 80, 85, 90, 95, 100]
TIMEFRAMES = ["10m", "20m", "25m", "40m", "45m"]
DIRECTIONS = ["short_only", "long_short"]
ENTRY_MODES = ["m1_existing", "m2_limit_close", "m3_limit_0.1atr"]

MODE_TTL = {"m1_existing": 3, "m2_limit_close": 1, "m3_limit_0.1atr": 1}
MODE_IDX = {"m1_existing": 0, "m2_limit_close": 1, "m3_limit_0.1atr": 2}
DIRECTION_IDX = {"short_only": 0, "long_short": 1}

SUMMARY_COLUMNS = [
    "exchange", "engine", "slice", "session", "universe", "min_score",
    "timeframe", "direction", "entry_mode", "n_bars", "n_signals", "n_orders",
    "n_fills", "n_trades_closed", "n_open_positions", "gross_pnl", "fees",
    "net_pnl_realized", "final_equity", "total_net_pnl", "return_pct",
    "max_drawdown_pct", "win_rate", "profit_factor", "sharpe_annualized",
    "data_start_utc", "data_end_utc", "rows_consumed_strategy",
    "rows_consumed_fine",
]

TRADES_COLUMNS = [
    "slice", "session", "universe", "min_score", "timeframe", "direction",
    "entry_mode", "symbol", "side", "qty", "entry_ts", "exit_ts", "entry_px",
    "exit_px", "gross_pnl", "fees", "net_pnl", "reason",
]


def gen_configs():
    """Yield the full 1,920 configs per slice as dicts, in a stable order."""
    for session in SESSIONS:
        for universe in ["BTC", "ETH", "BTC+ETH", "BTC+ETH+BNB"]:
            for min_score in MIN_SCORES:
                for timeframe in TIMEFRAMES:
                    for direction in DIRECTIONS:
                        for entry_mode in ENTRY_MODES:
                            yield dict(session=session, universe=universe,
                                       min_score=min_score, timeframe=timeframe,
                                       direction=direction, entry_mode=entry_mode)
