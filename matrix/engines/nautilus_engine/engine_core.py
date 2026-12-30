"""NautilusTrader matrix v4 strategy + engine setup (SPEC_V4 + v3 SPEC 1.2-1.6).

The strategy owns a deterministic ledger (cash / positions / pending / cooldown /
equity) while Nautilus performs the actual order matching, so the reported
metrics are produced by a real event-driven matching engine.

v4 differences vs v3:
  * session-filtered bar stream (us_open / us_closed) with its own 200-bar
    warmup and independent feature state;
  * x10 timeframes (10m/20m/25m/40m/45m);
  * m2/m3 fills always use the governed 10s fine bars inside the next processed
    strategy bar's own left-open window [timestamp, timestamp+tf_ms).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from decimal import Decimal

import numpy as np
from nautilus_trader.backtest.engine import BacktestEngine
from nautilus_trader.config import BacktestEngineConfig, LoggingConfig, StrategyConfig
from nautilus_trader.model.currencies import BNB, BTC, ETH, USDT
from nautilus_trader.model.data import Bar, BarAggregation, BarSpecification, BarType
from nautilus_trader.model.enums import (
    AccountType,
    AggregationSource,
    OmsType,
    OrderSide,
    PriceType,
    TimeInForce,
)
from nautilus_trader.model.identifiers import InstrumentId, Symbol, TraderId, Venue
from nautilus_trader.model.instruments import CryptoPerpetual
from nautilus_trader.model.objects import Money, Price, Quantity
from nautilus_trader.trading.strategy import Strategy

from . import contract as C
from .features import FeatureState, decide_signal

NS = 1_000_000


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def floor_step(x: float, step: float) -> float:
    """Floor `x` to a multiple of `step` (SPEC 1.4 target_qty / max_qty_margin)."""
    if x <= 0.0:
        return 0.0
    q = math.floor(x / step + 1e-9)
    return q * step


@dataclass
class MatrixPayload:
    """Everything the strategy needs for one (exchange, slice, session, config) run."""

    exchange: str
    slice_name: str
    session: str
    universe: str
    symbols: list
    max_positions: int
    min_score: int
    timeframe: str
    direction: str
    entry_mode: str
    tf_ms: int
    iids: dict
    iids_inv: dict
    bar_types: dict
    fine_bar_types: dict
    fine_tf_ms: int
    specs: dict
    warmup: dict
    volumes: dict
    ohlc_orig: dict
    fine: dict
    expected_mask: dict
    label_index: dict
    rows_strategy: int
    rows_fine: int


# ---------------------------------------------------------------------------
# strategy
# ---------------------------------------------------------------------------
class MatrixStrategy(Strategy):
    """SMC v4 frozen state machine driven by Nautilus bar matching."""

    def __init__(self, config, mx: MatrixPayload):
        super().__init__(config)
        self.mx = mx
        self._entry_orders = {}
        self._exit_orders = {}
        self._order_objs = {}
        self.fs = {}
        self.cash = C.STARTING_EQUITY
        self.positions = {}
        self.pending = {}
        self.consec_losses = {}
        self.breaker_bars = {}
        self.last_px = {}
        self.trades = []
        self.equity = []
        self.n_signals = 0
        self.n_orders = 0
        self.n_fills = 0
        self.fees_total = 0.0
        self.gross_total = 0.0
        self.realized_net = 0.0
        self._batch = []
        self._arrived = 0
        self._just_filled = 0
        self.comm_check = []
        self._strategy_bar_types = set(mx.bar_types.values())

    # -- lifecycle ---------------------------------------------------------
    def on_start(self):
        mx = self.mx
        for label in mx.symbols:
            st = FeatureState()
            for o, h, l, c, v in mx.warmup[label]:
                st.update(o, h, l, c, v)
            self.fs[label] = st
            self.consec_losses[label] = 0
            self.breaker_bars[label] = 0
            self.last_px[label] = 0.0
            self.subscribe_bars(mx.bar_types[label])

    # -- helpers -----------------------------------------------------------
    def _spec(self, label):
        return self.mx.specs[label]

    def _submit_entry(self, label, side, qty, limit, sl_dist, signal_ts, ttl, mode):
        mx = self.mx
        spec = self._spec(label)
        iid = mx.iids[label]
        order = self.order_factory.limit(
            instrument_id=iid,
            order_side=OrderSide.BUY if side > 0 else OrderSide.SELL,
            quantity=Quantity(qty, spec["size_precision"]),
            price=Price(limit, spec["price_precision"]),
            time_in_force=TimeInForce.GTC,
        )
        coid = str(order.client_order_id)
        self._entry_orders[coid] = label
        self._order_objs[coid] = order
        self.pending[label] = dict(
            side=side,
            qty=qty,
            limit=limit,
            sl_dist=sl_dist,
            signal_ts=signal_ts,
            t0=signal_ts + mx.tf_ms,
            ttl=ttl,
            age=0,
            mode=mode,
            client_order_id=coid,
        )
        self.submit_order(order)
        self.n_orders += 1

    def _cancel_pending(self, label):
        pend = self.pending.pop(label, None)
        if pend is None:
            return
        coid = pend["client_order_id"]
        self._entry_orders.pop(coid, None)
        order = self._order_objs.pop(coid, None)
        if order is not None:
            try:
                self.cancel_order(order)
            except Exception:
                pass

    def _submit_exit(self, label, reason, close_px):
        mx = self.mx
        pos = self.positions[label]
        spec = self._spec(label)
        iid = mx.iids[label]
        order = self.order_factory.market(
            instrument_id=iid,
            order_side=OrderSide.SELL if pos["side"] > 0 else OrderSide.BUY,
            quantity=Quantity(pos["qty"], spec["size_precision"]),
            reduce_only=True,
        )
        coid = str(order.client_order_id)
        self._exit_orders[coid] = (label, reason)
        self._order_objs[coid] = order
        self.submit_order(order)

    def _book_exit(self, label, reason, close_px, exit_ts_ms):
        """Book the exit synchronously at bar close before _finalize (SPEC 1.4)."""
        mx = self.mx
        spec = self._spec(label)
        ct = spec["ct_val"]
        pos = self.positions.pop(label, None)
        if pos is None:
            return
        px = float(close_px)
        qty = pos["qty"]
        gross = (px - pos["entry_px"]) * qty * ct * pos["side"]
        exit_fee = C.TAKER_FEE * qty * ct * px
        self.cash += gross - exit_fee
        self.fees_total += exit_fee
        self.gross_total += gross
        fees = pos["entry_fee"] + exit_fee
        net = gross - fees
        self.realized_net += net
        self.n_fills += 1
        self.trades.append(
            dict(
                slice=mx.slice_name,
                session=mx.session,
                universe=mx.universe,
                min_score=mx.min_score,
                timeframe=mx.timeframe,
                direction=mx.direction,
                entry_mode=mx.entry_mode,
                symbol=label,
                side="LONG" if pos["side"] > 0 else "SHORT",
                qty=qty,
                entry_ts=pos["entry_ts"],
                exit_ts=int(exit_ts_ms),
                entry_px=pos["entry_px"],
                exit_px=px,
                gross_pnl=gross,
                fees=fees,
                net_pnl=net,
                reason=reason,
                limit=pos["limit"],
                sl=pos["sl"],
                tp=pos["tp"],
                sl_dist=pos["sl_dist"],
                entry_fee=pos["entry_fee"],
                exit_fee=exit_fee,
                mode=pos["mode"],
                t0=pos["t0"],
            )
        )
        if gross > 0:
            self.consec_losses[label] = 0
            self.breaker_bars[label] = 0
        else:
            self.consec_losses[label] += 1

    def _resolve_entry_ts(self, label, pend, w0, w1):
        """m2/m3 fine-grained entry timestamp: first 10s bar in [w0, w1) touching limit."""
        mx = self.mx
        fine = mx.fine.get(label)
        if fine is None:
            return w0
        ts, low, high = fine
        i = int(np.searchsorted(ts, w0, side="left"))
        j = int(np.searchsorted(ts, w1, side="left"))
        if j <= i:
            return w0
        if pend["side"] > 0:
            hit = np.nonzero(low[i:j] <= pend["limit"])[0]
        else:
            hit = np.nonzero(high[i:j] >= pend["limit"])[0]
        if hit.size == 0:
            return w0
        return int(ts[i + int(hit[0])])

    # -- event handlers ----------------------------------------------------
    def on_order_filled(self, event):
        coid = str(event.client_order_id)
        label = self._entry_orders.get(coid)
        if label is not None:
            self._on_entry_fill(label, event)
            return
        ex = self._exit_orders.get(coid)
        if ex is not None:
            self._on_exit_fill(ex[0], ex[1], event)

    def _on_entry_fill(self, label, event):
        mx = self.mx
        spec = self._spec(label)
        ct = spec["ct_val"]
        pend = self.pending.pop(label, None)
        self._entry_orders.pop(str(event.client_order_id), None)
        self._order_objs.pop(str(event.client_order_id), None)
        if pend is None:
            return
        fill_close_dt_ms = int(event.ts_event) // NS
        # The processed matching bar's own window [timestamp, timestamp+tf):
        w0 = fill_close_dt_ms - mx.tf_ms
        w1 = fill_close_dt_ms
        if pend["mode"] != "m1_existing":
            px = float(pend["limit"])
            qty = float(pend["qty"])
        else:
            px = float(event.last_px)
            qty = float(event.last_qty)

        # SPEC_V4 3: m2/m3 fills only when a governed 10s bar inside [w0, w1)
        # actually touches the limit. Matching bars are already refined to the
        # 10s extrema; this gate is a hard safety net.
        if pend["mode"] != "m1_existing":
            fine = mx.fine.get(label)
            valid_touch = False
            if fine is not None:
                fts, fl, fh = fine
                i0 = int(np.searchsorted(fts, w0, side="left"))
                i1 = int(np.searchsorted(fts, w1, side="left"))
                if i1 > i0:
                    if pend["side"] > 0:
                        valid_touch = bool(np.any(fl[i0:i1] <= pend["limit"]))
                    else:
                        valid_touch = bool(np.any(fh[i0:i1] >= pend["limit"]))
            if not valid_touch:
                self._entry_orders.pop(str(event.client_order_id), None)
                self._order_objs.pop(str(event.client_order_id), None)
                self.pending.pop(label, None)
                try:
                    flat = self.order_factory.market(
                        instrument_id=mx.iids[label],
                        order_side=OrderSide.SELL if pend["side"] > 0 else OrderSide.BUY,
                        quantity=Quantity(qty, spec["size_precision"]),
                        reduce_only=True,
                    )
                    self.submit_order(flat)
                except Exception:
                    pass
                return

        entry_fee = C.MAKER_FEE * qty * ct * px
        self.cash -= entry_fee
        self.fees_total += entry_fee
        self.n_fills += 1

        if pend["mode"] == "m1_existing":
            entry_ts = fill_close_dt_ms - mx.tf_ms
        else:
            entry_ts = self._resolve_entry_ts(label, pend, w0, w1)

        sl_dist = pend["sl_dist"]
        side = pend["side"]
        if side > 0:
            sl = px - sl_dist
            tp = px + C.TP_SL_MULT * sl_dist
        else:
            sl = px + sl_dist
            tp = px - C.TP_SL_MULT * sl_dist
        self.positions[label] = dict(
            side=side,
            qty=qty,
            entry_px=px,
            entry_ts=entry_ts,
            sl=sl,
            tp=tp,
            sl_dist=sl_dist,
            entry_fee=entry_fee,
            limit=pend["limit"],
            mode=pend["mode"],
            t0=pend["t0"],
        )
        self._just_filled |= 1 << mx.label_index[label]
        self.comm_check.append(("entry", label, float(event.commission), entry_fee))

    def _on_exit_fill(self, label, reason, event):
        mx = self.mx
        spec = self._spec(label)
        ct = spec["ct_val"]
        self._exit_orders.pop(str(event.client_order_id), None)
        self._order_objs.pop(str(event.client_order_id), None)
        pos = self.positions.pop(label, None)
        if pos is None:
            return
        px = float(event.last_px)
        qty = pos["qty"]
        gross = (px - pos["entry_px"]) * qty * ct * pos["side"]
        exit_fee = C.TAKER_FEE * qty * ct * px
        self.cash += gross - exit_fee
        self.fees_total += exit_fee
        self.gross_total += gross
        fees = pos["entry_fee"] + exit_fee
        net = gross - fees
        self.realized_net += net
        self.n_fills += 1
        exit_ts = int(event.ts_event) // NS - mx.tf_ms
        self.trades.append(
            dict(
                slice=mx.slice_name,
                session=mx.session,
                universe=mx.universe,
                min_score=mx.min_score,
                timeframe=mx.timeframe,
                direction=mx.direction,
                entry_mode=mx.entry_mode,
                symbol=label,
                side="LONG" if pos["side"] > 0 else "SHORT",
                qty=qty,
                entry_ts=pos["entry_ts"],
                exit_ts=exit_ts,
                entry_px=pos["entry_px"],
                exit_px=px,
                gross_pnl=gross,
                fees=fees,
                net_pnl=net,
                reason=reason,
                limit=pos["limit"],
                sl=pos["sl"],
                tp=pos["tp"],
                sl_dist=pos["sl_dist"],
                entry_fee=pos["entry_fee"],
                exit_fee=exit_fee,
                mode=pos["mode"],
                t0=pos["t0"],
            )
        )
        if gross > 0:
            self.consec_losses[label] = 0
            self.breaker_bars[label] = 0
        else:
            self.consec_losses[label] += 1
        self.comm_check.append(("exit", label, float(event.commission), exit_fee))

    def on_bar(self, bar):
        mx = self.mx
        if bar.bar_type not in self._strategy_bar_types:
            return
        label = self.mx.iids_inv[bar.bar_type.instrument_id]
        close_dt_ms = int(bar.ts_event) // NS
        left_open_ms = close_dt_ms - mx.tf_ms
        # Matching bars may carry 10s-refined low/high; scoring, exits and
        # ledger always use the original governed strategy OHLC + volume.
        o, h, l, c = mx.ohlc_orig[label].get(
            close_dt_ms, (float(bar.open), float(bar.high), float(bar.low), float(bar.close)))
        v = float(mx.volumes[label].get(close_dt_ms, 0.0))

        fs = self.fs[label]
        fs.update(o, h, l, c, v)
        self.last_px[label] = c

        bit = 1 << mx.label_index[label]
        just_filled = bool(self._just_filled & bit)
        self._just_filled &= ~bit

        # 1.b pending TTL (Nautilus already matched this bar before on_bar)
        if label in self.pending:
            pend = self.pending[label]
            pend["age"] += 1
            if pend["age"] >= pend["ttl"]:
                self._cancel_pending(label)

        # 1.c exit check on this bar's high/low
        exited_this = False
        pos = self.positions.get(label)
        if pos is not None and not just_filled:
            reason = None
            if pos["side"] > 0:
                if l <= pos["sl"]:
                    reason = "STOP_LOSS"
                elif h >= pos["tp"]:
                    reason = "TAKE_PROFIT"
            else:
                if h >= pos["sl"]:
                    reason = "STOP_LOSS"
                elif l <= pos["tp"]:
                    reason = "TAKE_PROFIT"
            if reason is not None:
                self._submit_exit(label, reason, c)
                self._book_exit(label, reason, c, left_open_ms)
                exited_this = True

        # 1.d signal (flat, no pending, not cooling down)
        if (not exited_this) and label not in self.positions and label not in self.pending:
            blocked = False
            if self.consec_losses[label] >= C.CONSEC_LOSS_LIMIT:
                self.breaker_bars[label] += 1
                if self.breaker_bars[label] < C.COOLDOWN_BARS:
                    blocked = True
                else:
                    self.consec_losses[label] = 0
                    self.breaker_bars[label] = 0
            if not blocked:
                sc_l, sc_s = fs.score(o, h, l, c)
                sig = decide_signal(sc_l, sc_s, mx.min_score, mx.direction)
                if sig is not None:
                    score = sc_l if sig == "LONG" else sc_s
                    self.n_signals += 1
                    self._batch.append((label, sig, score, fs.atr14, c))

        # arrival bookkeeping
        self._arrived |= bit
        exp = mx.expected_mask.get(close_dt_ms, bit)
        if self._arrived == exp:
            self._finalize(close_dt_ms, left_open_ms)
            self._arrived = 0

    # -- batch allocation + equity (SPEC 1.4 step 2 / 3) -------------------
    def _finalize(self, close_dt_ms, left_open_ms):
        mx = self.mx
        batch = self._batch
        self._batch = []
        if batch:
            n = len(batch)
            sum_score = sum(b[2] for b in batch)
            locked = 0.0
            for label, pos in self.positions.items():
                ct = self._spec(label)["ct_val"]
                locked += pos["qty"] * ct * self.last_px[label] / C.LEV
            for label, pend in self.pending.items():
                ct = self._spec(label)["ct_val"]
                locked += pend["qty"] * ct * pend["limit"] / C.LEV
            free = self.cash - locked
            pool = max(0.0, free) * C.POOL_FRAC
            occupied = len(self.positions) + len(self.pending)
            for (label, sig, score, atr14, c) in batch:
                if occupied >= mx.max_positions:
                    continue
                spec = self._spec(label)
                ct = spec["ct_val"]
                step = spec["qty_step"]
                w = score / sum_score
                alloc = pool * w
                risk_budget = max(0.0, free) * C.RISK_FRAC * (w * n)
                sl_dist = max(C.SL_ATR_MULT * atr14, C.SL_PRICE_FRAC * c)
                target_qty = floor_step(risk_budget / (sl_dist * ct), step)
                max_qty_margin = floor_step(alloc * C.LEV / (c * ct), step)
                qty = min(target_qty, max_qty_margin)
                if spec.get("max_qty") is not None:
                    qty = min(qty, float(spec["max_qty"]))
                if qty < spec["min_qty"]:
                    continue
                side = 1 if sig == "LONG" else -1
                prec = spec["price_precision"]
                tick = spec["tick"]
                if mx.entry_mode == "m1_existing":
                    off = C.MODE_ATR_OFFSET["m1_existing"] * atr14
                    limit = round(c - off, prec) if side > 0 else round(c + off, prec)
                elif mx.entry_mode == "m2_limit_close":
                    base = round(c, prec)
                    limit = round(base - tick, prec) if side > 0 else round(base + tick, prec)
                else:
                    off = C.MODE_ATR_OFFSET["m3_limit_0.1atr"] * atr14
                    limit = round(c - off, prec) if side > 0 else round(c + off, prec)
                self._submit_entry(label, side, qty, limit, sl_dist, left_open_ms,
                                   C.TTL[mx.entry_mode], mx.entry_mode)
                occupied += 1

        eq = self.cash
        for label, pos in self.positions.items():
            ct = self._spec(label)["ct_val"]
            eq += (self.last_px[label] - pos["entry_px"]) * pos["qty"] * ct * pos["side"]
        self.equity.append((close_dt_ms, eq))

    # -- final report ------------------------------------------------------
    def report(self):
        return dict(
            cash=self.cash,
            positions={k: dict(v) for k, v in self.positions.items()},
            pending={k: dict(v) for k, v in self.pending.items()},
            trades=list(self.trades),
            equity=list(self.equity),
            n_signals=self.n_signals,
            n_orders=self.n_orders,
            n_fills=self.n_fills,
            fees_total=self.fees_total,
            gross_total=self.gross_total,
            realized_net=self.realized_net,
            consec_losses=self.consec_losses,
            breaker_bars=self.breaker_bars,
            comm_check=list(self.comm_check),
        )


# ---------------------------------------------------------------------------
# engine construction
# ---------------------------------------------------------------------------
def make_instrument(exchange, symbol_label):
    spec = C.SPECS[(exchange, symbol_label)]
    sym = [s for s in C.EXCHANGE_SYMBOLS[exchange] if C.SYMBOL_LABEL[s] == symbol_label][0]
    venue = Venue(C.VENUE_NAME[exchange])
    iid = InstrumentId(Symbol(sym), venue)
    base = {"BTC": BTC, "ETH": ETH, "BNB": BNB}[spec["base"]]
    inst = CryptoPerpetual(
        instrument_id=iid,
        raw_symbol=Symbol(sym),
        base_currency=base,
        quote_currency=USDT,
        settlement_currency=USDT,
        is_inverse=False,
        price_precision=spec["price_precision"],
        size_precision=spec["size_precision"],
        price_increment=Price(spec["tick"], spec["price_precision"]),
        size_increment=Quantity(spec["size_increment"], spec["size_precision"]),
        multiplier=Quantity(spec["ct_val"], spec["size_precision"]),
        lot_size=Quantity(spec["size_increment"], spec["size_precision"]),
        ts_event=0,
        ts_init=0,
        margin_init=Decimal("1"),
        margin_maint=Decimal("1"),
        maker_fee=Decimal(str(C.MAKER_FEE)),
        taker_fee=Decimal(str(C.TAKER_FEE)),
    )
    return iid, inst


def make_engine(exchange):
    cfg = BacktestEngineConfig(
        trader_id=TraderId("NAU-001"),
        logging=LoggingConfig(log_level="ERROR"),
    )
    engine = BacktestEngine(config=cfg)
    venue = Venue(C.VENUE_NAME[exchange])
    engine.add_venue(
        venue=venue,
        oms_type=OmsType.NETTING,
        account_type=AccountType.MARGIN,
        starting_balances=[Money(C.STARTING_EQUITY, USDT)],
        base_currency=USDT,
        default_leverage=Decimal("20"),
        bar_execution=True,
        trade_execution=False,
    )
    return engine, venue
