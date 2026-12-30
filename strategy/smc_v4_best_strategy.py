"""SMC V4 best-config strategy core (event-driven, deterministic).

Rewritten from the frozen v4 matrix contract (matrix_v4_20260915/SPEC_V4.md)
for the two winning configurations of the 1,920-config matrix:

  OKX best : us_closed / 45m / BTC+ETH+BNB / min_score 60 / short_only / m3
             total_net +2,024.45 USDT over 7 slices (225 closed trades, 5/7 positive)
  Bybit best: us_closed / 45m / BTC+ETH+BNB / min_score 70 / short_only / m3
             total_net +3,748.85 USDT over 7 slices (210 closed trades, 5/7 positive)

The module is dependency-light (standard library only) and contains:
  * exact v4 feature scoring (EMA20/50/96, Wilder ATR14/50, volume/CLV/ATR/EMA rules),
  * New York session classifier (holidays, early closes, DST via zoneinfo),
  * 5m -> 45m epoch-aligned bar composer (complete buckets only),
  * event-driven state machine with pending orders, 10s fine-touch fills,
    SL/TP exits, 3-loss/48-bar cooldown and batch risk allocation,
  * exact summary metrics matching the v4 matrix.

Live/paper integration:
  * feed session-filtered 45m bars via ``process_bars()``,
  * supply a ``fine_provider(symbol, w0, w1)`` returning the governed 10s bars
    in the next processed bar's own window [w0, w1) (ts, low, high),
  * ``order_requests`` records every logical limit/market-exit request so a
    broker adapter can mirror it.  The built-in accounting is a deterministic
    fill simulator validated against both v4 engines; for real money, execute
    the emitted requests on the exchange and reconcile fills before relying on
    live PnL.
"""
from __future__ import annotations

from bisect import bisect_left
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple
from zoneinfo import ZoneInfo
import math

NY_TZ = ZoneInfo("America/New_York")
NYSE_HOLIDAYS_2026 = {
    date(2026, 1, 1), date(2026, 1, 19), date(2026, 2, 16), date(2026, 4, 3),
    date(2026, 5, 25), date(2026, 6, 19), date(2026, 7, 3), date(2026, 9, 7),
    date(2026, 11, 26), date(2026, 12, 25),
}
EARLY_CLOSE_2026 = {date(2026, 11, 27), date(2026, 12, 24)}
OPEN_SEC = 9 * 3600 + 30 * 60
CLOSE_SEC = 16 * 3600
EARLY_CLOSE_SEC = 13 * 3600

TF_MS = {"10m": 600_000, "20m": 1_200_000, "25m": 1_500_000,
         "40m": 2_400_000, "45m": 2_700_000, "60m": 3_600_000,
         "2h": 7_200_000, "4h": 14_400_000}
WARMUP_BARS = 200
MAKER_FEE = 0.0002
TAKER_FEE = 0.0005
INITIAL_CASH = 5000.0
LEVERAGE = 3.0
POOL_FRAC = 0.90
RISK_FRAC = 0.01
SL_ATR_MULT = 1.5
SL_CLOSE_FLOOR = 0.005
TP_R_MULT = 2.0
CONSEC_LOSS_LIMIT = 3
COOLDOWN_BARS = 48
OKX_MAX_CONTRACTS = 500.0


@dataclass(frozen=True)
class InstrumentSpec:
    base: str
    exchange_symbol: str
    ct_val: float
    price_precision: int
    tick: float
    qty_step: float
    min_qty: float
    max_qty: Optional[float]
    size_precision: int


OKX_SPECS: Dict[str, InstrumentSpec] = {
    "BTC": InstrumentSpec("BTC", "BTC-USDT-SWAP", 0.01, 1, 0.1, 1.0, 1.0, OKX_MAX_CONTRACTS, 2),
    "ETH": InstrumentSpec("ETH", "ETH-USDT-SWAP", 0.1, 2, 0.01, 1.0, 1.0, OKX_MAX_CONTRACTS, 2),
    "BNB": InstrumentSpec("BNB", "BNB-USDT-SWAP", 0.01, 2, 0.01, 1.0, 1.0, OKX_MAX_CONTRACTS, 2),
}
BYBIT_SPECS: Dict[str, InstrumentSpec] = {
    "BTC": InstrumentSpec("BTC", "BTCUSDT", 1.0, 1, 0.1, 0.001, 0.001, None, 3),
    "ETH": InstrumentSpec("ETH", "ETHUSDT", 1.0, 2, 0.01, 0.01, 0.01, None, 2),
    "BNB": InstrumentSpec("BNB", "BNBUSDT", 1.0, 2, 0.01, 0.01, 0.01, None, 2),
}
EXCHANGE_SPECS = {"okx": OKX_SPECS, "bybit": BYBIT_SPECS}


@dataclass(frozen=True)
class StrategyConfig:
    name: str
    exchange: str
    session: str = "us_closed"
    universe: Tuple[str, ...] = ("BTC", "ETH", "BNB")
    min_score: int = 70
    timeframe: str = "45m"
    direction: str = "short_only"
    entry_mode: str = "m3_limit_0.1atr"
    maker_fee: float = MAKER_FEE
    taker_fee: float = TAKER_FEE
    initial_cash: float = INITIAL_CASH
    leverage: float = LEVERAGE
    pool_frac: float = POOL_FRAC
    risk_frac: float = RISK_FRAC
    sl_atr_mult: float = SL_ATR_MULT
    sl_close_floor: float = SL_CLOSE_FLOOR
    tp_r_mult: float = TP_R_MULT
    consec_loss_limit: int = CONSEC_LOSS_LIMIT
    cooldown_bars: int = COOLDOWN_BARS
    warmup_bars: int = WARMUP_BARS

    @property
    def tf_ms(self) -> int:
        return TF_MS[self.timeframe]

    @property
    def max_positions(self) -> int:
        return {"BTC": 1, "ETH": 1, "BTC+ETH": 2, "BTC+ETH+BNB": 2}[
            "BTC+ETH+BNB" if len(self.universe) == 3 else "+".join(self.universe)
        ]

    @property
    def specs(self) -> Dict[str, InstrumentSpec]:
        return EXCHANGE_SPECS[self.exchange]


OKX_BEST_CONFIG = StrategyConfig(
    name="okx_best_us_closed_45m_btc_eth_bnb_s60_short_m3",
    exchange="okx", session="us_closed", universe=("BTC", "ETH", "BNB"),
    min_score=60, timeframe="45m", direction="short_only", entry_mode="m3_limit_0.1atr",
)
BYBIT_BEST_CONFIG = StrategyConfig(
    name="bybit_best_us_closed_45m_btc_eth_bnb_s70_short_m3",
    exchange="bybit", session="us_closed", universe=("BTC", "ETH", "BNB"),
    min_score=70, timeframe="45m", direction="short_only", entry_mode="m3_limit_0.1atr",
)
BEST_CONFIGS: Dict[str, StrategyConfig] = {
    "okx": OKX_BEST_CONFIG,
    "bybit": BYBIT_BEST_CONFIG,
}
OVERALL_BEST_CONFIG = BYBIT_BEST_CONFIG


# ---------------------------------------------------------------------------
# Session calendar (bar LEFT-OPEN timestamp in America/New_York)
# ---------------------------------------------------------------------------
def _ny_datetime(ts_ms: int) -> datetime:
    return datetime.fromtimestamp(ts_ms / 1000.0, tz=timezone.utc).astimezone(NY_TZ)


def is_us_open(ts_ms: int) -> bool:
    """True iff left-open UTC ms is Mon-Fri, not a 2026 NYSE holiday, and
    local NY time is in [09:30, close); close 16:00, early close 13:00 on
    2026-11-27 / 2026-12-24.  zoneinfo handles the 2026-11-01 DST change."""
    dt = _ny_datetime(int(ts_ms))
    d = dt.date()
    if dt.weekday() >= 5 or d in NYSE_HOLIDAYS_2026:
        return False
    sec = (dt.hour * 3600 + dt.minute * 60 + dt.second
           + dt.microsecond / 1e6)
    close = EARLY_CLOSE_SEC if d in EARLY_CLOSE_2026 else CLOSE_SEC
    return OPEN_SEC <= sec < close


def session_of(ts_ms: int) -> str:
    return "us_open" if is_us_open(ts_ms) else "us_closed"


# ---------------------------------------------------------------------------
# 5m -> epoch-aligned synthesized timeframe
# ---------------------------------------------------------------------------
def compose_bars(bars: Iterable[Dict[str, Any]], timeframe: str = "45m") -> List[Dict[str, Any]]:
    """Compose epoch-aligned bars from 5m bars.

    A bucket is emitted only when it contains exactly tf_ms/300000 5m bars
    (no forward fill).  Input dicts need timestamp (left-open UTC ms), open,
    high, low, close, volume.  Output dicts carry timestamp (bucket start,
    left-open), close_dt, o/h/l/c/v and n_source_bars.
    """
    if timeframe not in TF_MS:
        raise ValueError(f"unsupported timeframe: {timeframe}")
    tf_ms = TF_MS[timeframe]
    need = tf_ms // 300_000
    buckets: Dict[int, List[Dict[str, Any]]] = {}
    for b in bars:
        ts = int(b["timestamp"])
        bucket = (ts // tf_ms) * tf_ms
        buckets.setdefault(bucket, []).append(b)
    out = []
    for bucket in sorted(buckets):
        rows = sorted(buckets[bucket], key=lambda x: int(x["timestamp"]))
        if len(rows) != need:
            continue
        out.append(dict(
            timestamp=bucket,
            close_dt=bucket + tf_ms,
            open=float(rows[0]["open"]),
            high=max(float(r["high"]) for r in rows),
            low=min(float(r["low"]) for r in rows),
            close=float(rows[-1]["close"]),
            volume=sum(float(r["volume"]) for r in rows),
            n_source_bars=len(rows),
        ))
    return out


# ---------------------------------------------------------------------------
# Features and scoring (SPEC v4 / v3 baseline)
# ---------------------------------------------------------------------------
@dataclass
class FeatureSnapshot:
    close: float
    high: float
    low: float
    atr14: float
    atr50: float
    atr_ratio: float
    ema20: float
    ema50: float
    ema96: float
    vol_ratio: float
    clv: float
    body: float
    range: float
    is_bull: bool
    score_long: int
    score_short: int


class FeatureState:
    """Online causal features; first bar seeds EMA=c and ATR=high-low."""

    def __init__(self) -> None:
        self.ema20: Optional[float] = None
        self.ema50: Optional[float] = None
        self.ema96: Optional[float] = None
        self.atr14: Optional[float] = None
        self.atr50: Optional[float] = None
        self.prev_close: Optional[float] = None
        self.volumes: List[float] = []
        self.last_bar: Optional[Tuple[float, float, float, float, float]] = None
        self.bars_seen = 0

    def update(self, o: float, h: float, l: float, c: float, v: float) -> None:
        o, h, l, c, v = float(o), float(h), float(l), float(c), float(v)
        if self.ema20 is None:
            self.ema20 = c
            self.ema50 = c
            self.ema96 = c
            tr = h - l
            self.atr14 = tr
            self.atr50 = tr
        else:
            self.ema20 = (2.0 / 21.0) * c + (19.0 / 21.0) * self.ema20
            self.ema50 = (2.0 / 51.0) * c + (49.0 / 51.0) * self.ema50
            self.ema96 = (2.0 / 97.0) * c + (95.0 / 97.0) * self.ema96
            pc = self.prev_close if self.prev_close is not None else c
            tr = max(h - l, abs(h - pc), abs(l - pc))
            self.atr14 = tr / 14.0 + (13.0 / 14.0) * self.atr14
            self.atr50 = tr / 50.0 + (49.0 / 50.0) * self.atr50
        self.prev_close = c
        self.volumes.append(v)
        if len(self.volumes) > 20:
            self.volumes.pop(0)
        self.last_bar = (o, h, l, c, v)
        self.bars_seen += 1

    def snapshot(self) -> FeatureSnapshot:
        if self.last_bar is None:
            raise RuntimeError("feature state not warmed up")
        o, h, l, c, v = self.last_bar
        assert self.ema20 is not None and self.ema50 is not None and self.ema96 is not None
        assert self.atr14 is not None and self.atr50 is not None
        meanv = sum(self.volumes) / len(self.volumes) if self.volumes else 0.0
        volr = v / meanv if meanv > 0.0 else 0.0
        rng = max(h - l, 1e-9)
        body = abs(c - o)
        clv = ((c - l) - (h - c)) / rng
        is_bull = c > o
        sl = 0
        ss = 0
        # +30 trend
        if c > self.ema20 and self.ema20 > self.ema50 and c > self.ema96:
            sl += 30
        if c < self.ema20 and self.ema20 < self.ema50 and c < self.ema96:
            ss += 30
        # +25 volume expansion
        if volr > 1.30 and body > 0.30 * rng:
            if is_bull:
                sl += 25
            else:
                ss += 25
        # +15 CLV pressure
        if clv > 0.35:
            sl += 15
        if clv < -0.35:
            ss += 15
        # +15 volatility band (both)
        atr_ratio = self.atr14 / self.atr50 if self.atr50 > 0.0 else 0.0
        if self.atr50 > 0.0 and 0.45 <= atr_ratio <= 2.0:
            sl += 15
            ss += 15
        # +15 EMA pullback (doji c==o is non-bull -> short branch)
        if self.atr14 > 0.0:
            if is_bull and abs(l - self.ema20) / self.atr14 < 0.5:
                sl += 15
            elif (not is_bull) and abs(h - self.ema20) / self.atr14 < 0.5:
                ss += 15
        return FeatureSnapshot(
            close=c, high=h, low=l, atr14=self.atr14, atr50=self.atr50,
            atr_ratio=atr_ratio, ema20=self.ema20, ema50=self.ema50,
            ema96=self.ema96, vol_ratio=volr, clv=clv, body=body, range=rng,
            is_bull=is_bull, score_long=sl, score_short=ss,
        )


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def _py_round(x: float, prec: int) -> float:
    return round(float(x), prec)


def floor_step(x: float, step: float) -> float:
    if step <= 0.0:
        return x
    return math.floor(x / step) * step


def compute_limit(side: int, mode: str, c: float, atr: float,
                  prec: int, tick: float) -> float:
    if mode == "m1_existing":
        px = c - 0.2 * atr if side > 0 else c + 0.2 * atr
        return _py_round(px, prec)
    if mode == "m2_limit_close":
        base = _py_round(c, prec)
        return _py_round(base - tick if side > 0 else base + tick, prec)
    if mode == "m3_limit_0.1atr":
        px = c - 0.1 * atr if side > 0 else c + 0.1 * atr
        return _py_round(px, prec)
    raise ValueError(f"unknown entry_mode: {mode}")


@dataclass
class PendingOrder:
    side: int                 # +1 long, -1 short
    qty: float
    limit: float
    sl_dist: float
    tp_dist: float
    ttl: int
    age: int = 0
    signal_ts: int = 0
    signal_close_dt: int = 0


@dataclass
class Position:
    side: int
    qty: float
    entry_px: float
    entry_ts: int
    sl: float
    tp: float
    entry_fee: float
    limit: float
    sl_dist: float


@dataclass
class SymbolState:
    feature: FeatureState = field(default_factory=FeatureState)
    pending: Optional[PendingOrder] = None
    position: Optional[Position] = None
    consec_losses: int = 0
    breaker_bars: int = 0
    last_px: float = 0.0


# ---------------------------------------------------------------------------
# Strategy engine
# ---------------------------------------------------------------------------
class SMCV4Strategy:
    """Event-driven v4 strategy for a single matrix configuration."""

    def __init__(self, config: StrategyConfig = OVERALL_BEST_CONFIG,
                 account_cash: Optional[float] = None) -> None:
        self.config = config
        self.symbols = list(config.universe)
        self.specs = config.specs
        self.cash = float(config.initial_cash if account_cash is None else account_cash)
        self.initial_cash = float(config.initial_cash if account_cash is None else account_cash)
        self.states: Dict[str, SymbolState] = {s: SymbolState() for s in self.symbols}
        self.trades: List[Dict[str, Any]] = []
        self.equity_curve: List[Tuple[int, float]] = []
        self.order_requests: List[Dict[str, Any]] = []
        self._current_slice: Optional[str] = None
        self.n_bars = 0
        self.n_signals = 0
        self.n_orders = 0
        self.n_fills = 0
        self.gross_pnl = 0.0
        self.fees_total = 0.0
        self.net_realized = 0.0
        self.rows_consumed_fine = 0
        self._warmup_done: Dict[str, bool] = {s: False for s in self.symbols}

    # -- warmup (same-session, no signals) ---------------------------------
    def warmup(self, symbol: str, bars: Sequence[Dict[str, Any]]) -> int:
        """Feed the last 200 same-session warmup bars through features only."""
        st = self.states[symbol]
        for b in bars:
            st.feature.update(float(b["open"]), float(b["high"]),
                              float(b["low"]), float(b["close"]),
                              float(b["volume"]))
            st.last_px = float(b["close"])
        self._warmup_done[symbol] = True
        return len(bars)

    # -- helpers -----------------------------------------------------------
    def _get_fine(self, fine_provider: Optional[Callable], symbol: str,
                  w0: int, w1: int, side: int, limit: float) -> Tuple[Optional[int], int]:
        """Return (first_touch_ts, examined_rows) inside [w0, w1)."""
        if fine_provider is None:
            return None, 0
        res = fine_provider(symbol, w0, w1)
        if res is None:
            return None, 0
        ts_arr, low_arr, high_arr = res
        # provider returns sorted arrays for the window; still binary-search
        ts = list(ts_arr)
        lo = list(low_arr)
        hi = list(high_arr)
        i0 = bisect_left(ts, w0)
        i1 = bisect_left(ts, w1)
        examined = 0
        for i in range(i0, i1):
            examined += 1
            if side > 0:
                if lo[i] <= limit:
                    return int(ts[i]), examined
            else:
                if hi[i] >= limit:
                    return int(ts[i]), examined
        return None, examined

    def _book_entry(self, symbol: str, pend: PendingOrder, fill_ts: int) -> None:
        cfg = self.config
        spec = self.specs[symbol]
        st = self.states[symbol]
        px = float(pend.limit)
        qty = float(pend.qty)
        mult = qty * spec.ct_val
        entry_fee = cfg.maker_fee * mult * px
        self.cash -= entry_fee
        self.fees_total += entry_fee
        self.n_fills += 1
        if pend.side > 0:
            sl = px - pend.sl_dist
            tp = px + pend.tp_dist
        else:
            sl = px + pend.sl_dist
            tp = px - pend.tp_dist
        st.position = Position(side=pend.side, qty=qty, entry_px=px, entry_ts=fill_ts,
                               sl=sl, tp=tp, entry_fee=entry_fee, limit=px,
                               sl_dist=pend.sl_dist)
        st.pending = None
        st.breaker_bars = 0

    def _book_exit(self, symbol: str, px: float, exit_ts: int, reason: str) -> None:
        cfg = self.config
        spec = self.specs[symbol]
        st = self.states[symbol]
        pos = st.position
        assert pos is not None
        mult = pos.qty * spec.ct_val
        gross = (px - pos.entry_px) * mult * pos.side
        exit_fee = cfg.taker_fee * mult * px
        self.cash += gross - exit_fee
        self.fees_total += exit_fee
        self.gross_pnl += gross
        net = gross - pos.entry_fee - exit_fee
        self.net_realized += net
        self.n_fills += 1
        self.trades.append(dict(
            slice=self._current_slice, session=cfg.session, universe="+".join(cfg.universe),
            min_score=cfg.min_score, timeframe=cfg.timeframe, direction=cfg.direction,
            entry_mode=cfg.entry_mode, symbol=symbol,
            side="LONG" if pos.side > 0 else "SHORT", qty=pos.qty,
            entry_ts=pos.entry_ts, exit_ts=exit_ts, entry_px=pos.entry_px,
            exit_px=px, gross_pnl=gross, fees=pos.entry_fee + exit_fee,
            net_pnl=net, reason=reason,
        ))
        if gross > 0.0:
            st.consec_losses = 0
            st.breaker_bars = 0
        else:
            st.consec_losses += 1
        st.position = None

    # -- event processing --------------------------------------------------
    def process_bars(self, bars: Iterable[Dict[str, Any]],
                     fine_provider: Optional[Callable] = None,
                     slice_name: Optional[str] = None,
                     data_start_utc: Optional[int] = None,
                     data_end_utc: Optional[int] = None) -> Dict[str, Any]:
        """Process session-filtered strategy bars (any order; grouped by timestamp).

        Each bar dict: timestamp (left-open UTC ms), open, high, low, close, volume.
        Only bars for symbols in config.universe are used.  For m2/m3,
        fine_provider(symbol, w0, w1) returns (ts, low, high) arrays for the
        next processed bar's own window [w0, w1).
        """
        cfg = self.config
        self._current_slice = slice_name
        by_ts: Dict[int, Dict[str, Dict[str, Any]]] = {}
        for b in bars:
            sym = b.get("symbol")
            if sym is None:
                # allow bars without symbol only when universe size == 1
                if len(self.symbols) != 1:
                    raise ValueError("bar dict needs 'symbol' for multi-symbol universe")
                sym = self.symbols[0]
            if sym not in self.states:
                continue
            ts = int(b["timestamp"])
            by_ts.setdefault(ts, {})[sym] = b
        for ts in sorted(by_ts):
            self._process_timestamp(ts, by_ts[ts], fine_provider, slice_name)
        return self.summary(data_start_utc, data_end_utc)

    def _process_timestamp(self, cur_ts: int, bars: Dict[str, Dict[str, Any]],
                           fine_provider: Optional[Callable],
                           slice_name: Optional[str]) -> None:
        cfg = self.config
        tf_ms = cfg.tf_ms
        batch: List[Dict[str, Any]] = []
        # fixed BTC -> ETH -> BNB order
        for sym in self.symbols:
            if sym not in bars:
                continue
            b = bars[sym]
            o, h, l, c = (float(b["open"]), float(b["high"]),
                          float(b["low"]), float(b["close"]))
            v = float(b.get("volume", 0.0))
            st = self.states[sym]
            spec = self.specs[sym]
            st.feature.update(o, h, l, c, v)
            st.last_px = c
            filled_this = False
            exited_this = False

            # 1.b pending order
            if st.pending is not None:
                pend = st.pending
                fill_ts: Optional[int] = None
                examined = 0
                if cfg.entry_mode == "m1_existing":
                    if pend.side > 0:
                        touched = l <= pend.limit
                    else:
                        touched = h >= pend.limit
                    if touched:
                        fill_ts = cur_ts
                else:
                    w0, w1 = cur_ts, cur_ts + tf_ms
                    fill_ts, examined = self._get_fine(
                        fine_provider, sym, w0, w1, pend.side, pend.limit)
                    self.rows_consumed_fine += examined
                if fill_ts is not None:
                    self._book_entry(sym, pend, fill_ts)
                    filled_this = True
                else:
                    pend.age += 1
                    if pend.age >= pend.ttl:
                        st.pending = None

            # 1.c exit check (position existing at bar start, not just filled)
            pos = st.position
            if pos is not None and not filled_this:
                reason = None
                if pos.side > 0:
                    if l <= pos.sl:
                        reason = "STOP_LOSS"
                    elif h >= pos.tp:
                        reason = "TAKE_PROFIT"
                else:
                    if h >= pos.sl:
                        reason = "STOP_LOSS"
                    elif l <= pos.tp:
                        reason = "TAKE_PROFIT"
                if reason is not None:
                    self.order_requests.append(dict(
                        action="submit_market_exit", exchange=cfg.exchange,
                        symbol=sym, side="SELL" if pos.side > 0 else "BUY",
                        qty=pos.qty, timestamp=cur_ts, reason=reason,
                    ))
                    self._book_exit(sym, c, cur_ts, reason)
                    exited_this = True

            # 1.d flat/no-pending/not-exited -> cooldown + signal
            if st.position is None and st.pending is None and not exited_this:
                skip = False
                if st.consec_losses >= cfg.consec_loss_limit:
                    st.breaker_bars += 1
                    if st.breaker_bars < cfg.cooldown_bars:
                        skip = True
                    else:
                        st.consec_losses = 0
                        st.breaker_bars = 0
                if not skip:
                    snap = st.feature.snapshot()
                    is_long = snap.score_long >= cfg.min_score and snap.score_long > snap.score_short
                    is_short = snap.score_short >= cfg.min_score and snap.score_short > snap.score_long
                    sig = 0
                    score = 0
                    if cfg.direction == "long_short":
                        if is_long:
                            sig, score = 1, snap.score_long
                        elif is_short:
                            sig, score = -1, snap.score_short
                    else:  # short_only
                        if is_short:
                            sig, score = -1, snap.score_short
                    if sig != 0:
                        batch.append(dict(symbol=sym, side=sig, score=float(score),
                                          close=c, atr=snap.atr14, timestamp=cur_ts))
                        self.n_signals += 1

        # 2. batch allocation (BTC -> ETH -> BNB order)
        if batch:
            sum_score = sum(x["score"] for x in batch) or 1.0
            locked = 0.0
            occupied = 0
            for s in self.symbols:
                st = self.states[s]
                spec = self.specs[s]
                if st.position is not None:
                    locked += st.position.qty * spec.ct_val * st.last_px / cfg.leverage
                    occupied += 1
                if st.pending is not None:
                    locked += st.pending.qty * spec.ct_val * st.pending.limit / cfg.leverage
                    occupied += 1
            free = self.cash - locked
            pool = free * cfg.pool_frac if free > 0.0 else 0.0
            n = len(batch)
            for cand in batch:
                sym = cand["symbol"]
                if occupied >= cfg.max_positions:
                    continue
                spec = self.specs[sym]
                w = cand["score"] / sum_score
                alloc = pool * w
                risk_budget = (free if free > 0.0 else 0.0) * cfg.risk_frac * (w * n)
                sl_dist = max(cfg.sl_atr_mult * cand["atr"], cfg.sl_close_floor * cand["close"])
                target_qty = floor_step(risk_budget / (sl_dist * spec.ct_val), spec.qty_step)
                max_margin_qty = floor_step(alloc * cfg.leverage / (cand["close"] * spec.ct_val),
                                            spec.qty_step)
                qty = min(target_qty, max_margin_qty)
                if spec.max_qty is not None:
                    qty = min(qty, spec.max_qty)
                if qty < spec.min_qty:
                    continue
                side = int(cand["side"])
                limit = compute_limit(side, cfg.entry_mode, cand["close"], cand["atr"],
                                      spec.price_precision, spec.tick)
                ttl = 3 if cfg.entry_mode == "m1_existing" else 1
                st = self.states[sym]
                st.pending = PendingOrder(
                    side=side, qty=qty, limit=limit, sl_dist=sl_dist,
                    tp_dist=cfg.tp_r_mult * sl_dist, ttl=ttl, age=0,
                    signal_ts=cand["timestamp"], signal_close_dt=cand["timestamp"] + tf_ms,
                )
                occupied += 1
                self.n_orders += 1
                self.order_requests.append(dict(
                    action="submit_limit", exchange=cfg.exchange, symbol=sym,
                    side="BUY" if side > 0 else "SELL", qty=qty,
                    limit=limit, timestamp=cand["timestamp"],
                    ttl_bars=ttl, reason="SIGNAL_SCORE_%d" % int(cand["score"]),
                ))

        # 3. equity mark-to-market
        eq = self.cash
        for s in self.symbols:
            st = self.states[s]
            if st.position is not None:
                spec = self.specs[s]
                pos = st.position
                eq += (st.last_px - pos.entry_px) * pos.qty * spec.ct_val * pos.side
        self.equity_curve.append((cur_ts + tf_ms, eq))
        self.n_bars += 1

    # -- reporting ---------------------------------------------------------
    def summary(self, data_start_utc: Optional[int] = None,
                data_end_utc: Optional[int] = None) -> Dict[str, Any]:
        cfg = self.config
        n_closed = len(self.trades)
        nets = [t["net_pnl"] for t in self.trades]
        wins = sum(1 for x in nets if x > 0)
        pos_sum = sum(x for x in nets if x > 0)
        neg_sum = sum(x for x in nets if x < 0)
        win_rate = wins / n_closed if n_closed else 0.0
        if neg_sum == 0.0:
            pf = 999.0 if pos_sum > 0 else 0.0
        else:
            pf = pos_sum / abs(neg_sum)
        final_equity = self.equity_curve[-1][1] if self.equity_curve else self.cash
        eqs = [e for _, e in self.equity_curve]
        if eqs:
            peak = eqs[0]
            max_dd = 0.0
            for x in eqs:
                if x > peak:
                    peak = x
                dd = x / peak - 1.0
                if dd < max_dd:
                    max_dd = dd
            max_dd_pct = max_dd * 100.0
        else:
            max_dd_pct = 0.0
        sharpe = 0.0
        if len(eqs) >= 2:
            rets = [eqs[i] / eqs[i - 1] - 1.0 for i in range(1, len(eqs))]
            mean = sum(rets) / len(rets)
            var = sum((r - mean) ** 2 for r in rets) / (len(rets) - 1)
            std = math.sqrt(var)
            if std > 0.0:
                ann = math.sqrt(365.0 * 86400000.0 / cfg.tf_ms)
                sharpe = mean / std * ann
        total_net = final_equity - cfg.initial_cash
        n_open = sum(1 for s in self.symbols if self.states[s].position is not None)
        return dict(
            exchange=cfg.exchange, engine="smc_v4_best_strategy", slice=None,
            session=cfg.session, universe="+".join(cfg.universe),
            min_score=cfg.min_score, timeframe=cfg.timeframe, direction=cfg.direction,
            entry_mode=cfg.entry_mode, n_bars=self.n_bars, n_signals=self.n_signals,
            n_orders=self.n_orders, n_fills=self.n_fills,
            n_trades_closed=n_closed, n_open_positions=n_open,
            gross_pnl=self.gross_pnl, fees=self.fees_total,
            net_pnl_realized=self.net_realized, final_equity=final_equity,
            total_net_pnl=total_net, return_pct=total_net / (cfg.initial_cash / 100.0),
            max_drawdown_pct=max_dd_pct, win_rate=win_rate, profit_factor=pf,
            sharpe_annualized=sharpe, data_start_utc=data_start_utc,
            data_end_utc=data_end_utc, rows_consumed_fine=self.rows_consumed_fine,
        )

    def report(self) -> Dict[str, Any]:
        return dict(summary=self.summary(), trades=list(self.trades),
                    equity_curve=list(self.equity_curve),
                    order_requests=list(self.order_requests))
