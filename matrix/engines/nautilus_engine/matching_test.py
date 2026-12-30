#!/usr/bin/env python3
"""NautilusTrader 1.231.0 matching-semantics unit test (SPEC 1.6).

Verifies the four frozen behaviors on a synthetic 20-bar feed:
  1. A non-fillable limit order (buy limit < close) does NOT fill on the submit
     bar, fills on a later bar at the limit price with maker fee 2 bps.
  2. A reduce-only MARKET order submitted inside on_bar fills at the SAME bar's
     close with taker fee 5 bps.
  3. Bar-n matching (and on_order_filled) happens BEFORE on_bar(n).
  4. An m2-style buy limit at `close - tick` does NOT fill immediately.
"""
from __future__ import annotations

import sys
from decimal import Decimal

from nautilus_trader.config import BacktestEngineConfig, LoggingConfig
from nautilus_trader.backtest.engine import BacktestEngine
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
from nautilus_trader.model.currencies import BTC, USDT
from nautilus_trader.trading.strategy import Strategy

TF_MS = 60_000  # 1m
NS = 1_000_000
T0_MS = 1_788_220_800_000  # left-open ts of bar 0 (ms)

SYM = Symbol("BTC-USDT-SWAP")
VENUE = Venue("OKX")
IID = InstrumentId(SYM, VENUE)
BT = BarType(IID, BarSpecification(1, BarAggregation.MINUTE, PriceType.LAST), AggregationSource.EXTERNAL)

# Synthetic 20 bars. Design:
#  bar 5  close=100.0 ; submit BUY limit @ 95.0 (non-fillable).
#  bar 6  low=94.0    -> fills limit @ 95.0 (maker).
#  bar 10 close=101.0 ; submit reduce-only MARKET SELL -> fills @ 101.0 (taker).
#  bar 12 close=100.0 ; submit m2 BUY limit @ 99.9 (close - tick) -> must NOT fill on bar 12.
def make_bars():
    # 20 bars with valid OHLC (low <= open,close <= high).
    opens = [100.0] * 20
    highs = [100.5] * 20
    lows = [99.5] * 20
    closes = [100.0] * 20

    # bar 6: dips to 94.0 -> triggers buy limit @ 95 (maker fill)
    opens[6] = 100.0
    highs[6] = 100.2
    lows[6] = 94.0
    closes[6] = 94.5

    # bar 10: rally to close 101.0 -> reduce-only market sell fills @ 101.0
    opens[10] = 100.5
    highs[10] = 101.5
    lows[10] = 100.5
    closes[10] = 101.0

    # bars 7..9: gentle rise, no accidental touches of 95
    for i in range(7, 10):
        opens[i] = 95.0 + (i - 7)
        highs[i] = 95.5 + (i - 7)
        lows[i] = 94.9 + (i - 7)
        closes[i] = 95.3 + (i - 7)

    # bars 13..19: well above 99.9 (m2 order rests unfilled)
    for i in range(13, 20):
        opens[i] = 102.0 + i
        highs[i] = 102.8 + i
        lows[i] = 101.8 + i
        closes[i] = 102.4 + i

    t0 = 1_788_220_800_000  # arbitrary left-open ts (ms)
    out = []
    for i in range(20):
        cd = t0 + (i + 1) * TF_MS  # close_dt (ms)
        ts_ns = cd * NS
        out.append(
            Bar(
                BT,
                Price(opens[i], 1),
                Price(highs[i], 1),
                Price(lows[i], 1),
                Price(closes[i], 1),
                Quantity(100.0, 2),
                ts_ns,
                ts_ns,
            )
        )
    return out, closes


class MatchingProbe(Strategy):
    """Single-instrument probe that exercises the four behaviors and logs events."""

    def __init__(self, cfg):
        super().__init__(cfg)
        self.event_log: list[str] = []
        self.limit_qty = Quantity(0.10, 2)  # 0.10 BTC (ct_val 0.01 -> 10 contracts notional)

    def on_start(self):
        self.event_log.append("on_start")
        self.subscribe_bars(BT)

    def on_bar(self, bar):
        idx = int((bar.ts_event // NS - T0_MS) // TF_MS) - 1
        self.event_log.append(f"on_bar[{idx}]")

        if idx == 5:
            # Behavior 1 + 3: non-fillable BUY limit @ 95 (close=100) -> rest
            order = self.order_factory.limit(
                instrument_id=IID,
                order_side=OrderSide.BUY,
                quantity=self.limit_qty,
                price=Price(95.0, 1),
                time_in_force=TimeInForce.GTC,
            )
            self.submit_order(order)
            self.event_log.append(f"submit_limit[5]@95")

        if idx == 10:
            # Behavior 2: reduce-only market sell while long
            order = self.order_factory.market(
                instrument_id=IID,
                order_side=OrderSide.SELL,
                quantity=self.limit_qty,
                reduce_only=True,
            )
            self.submit_order(order)
            self.event_log.append("submit_market[10]")

        if idx == 12:
            # Behavior 4: m2 buy limit @ close - tick (99.9)
            order = self.order_factory.limit(
                instrument_id=IID,
                order_side=OrderSide.BUY,
                quantity=self.limit_qty,
                price=Price(99.9, 1),
                time_in_force=TimeInForce.GTC,
            )
            self.submit_order(order)
            self.event_log.append("submit_limit[12]@99.9")

    def on_order_filled(self, event):
        idx = int((event.ts_event // NS - T0_MS) // TF_MS) - 1
        self.event_log.append(
            f"FILL[{idx}] side={event.order_side.name} px={event.last_px} "
            f"qty={event.last_qty} comm={event.commission} liq={event.liquidity_side.name}"
        )


def build_engine():
    cfg = BacktestEngineConfig(
        trader_id=TraderId("NAU-001"),
        logging=LoggingConfig(log_level="ERROR"),
    )
    engine = BacktestEngine(config=cfg)
    engine.add_venue(
        venue=VENUE,
        oms_type=OmsType.NETTING,
        account_type=AccountType.MARGIN,
        starting_balances=[Money(5_000.0, USDT)],
        base_currency=USDT,
        default_leverage=Decimal("20"),
        bar_execution=True,
        trade_execution=False,
    )
    inst = CryptoPerpetual(
        instrument_id=IID,
        raw_symbol=SYM,
        base_currency=BTC,
        quote_currency=USDT,
        settlement_currency=USDT,
        is_inverse=False,
        price_precision=1,
        size_precision=2,
        price_increment=Price(0.1, 1),
        size_increment=Quantity(0.01, 2),
        multiplier=Quantity(0.01, 2),
        lot_size=Quantity(0.01, 2),
        ts_event=0,
        ts_init=0,
        margin_init=Decimal("1"),
        margin_maint=Decimal("1"),
        maker_fee=Decimal("0.0002"),
        taker_fee=Decimal("0.0005"),
    )
    engine.add_instrument(inst)
    return engine, inst


def main() -> int:
    engine, inst = build_engine()
    bars, closes = make_bars()
    engine.add_data(bars)

    from nautilus_trader.config import StrategyConfig

    scfg = StrategyConfig(strategy_id="PROBE")
    strat = MatchingProbe(scfg)
    engine.add_strategy(strat)

    engine.run()

    print("\n=== Event log ===")
    for line in strat.event_log:
        print("  ", line)

    fills = [l for l in strat.event_log if l.startswith("FILL")]
    print(f"\nTotal fills: {len(fills)}")

    # ---- Behavior 1: limit fills next bar at limit, maker 2bps ----
    b1_ok = False
    b1_px = None
    b1_comm = None
    b1_liq = None
    for l in fills:
        if "px=95.0" in l and "side=BUY" in l:
            b1_ok = True
            import re

            m = re.search(r"comm=([0-9.]+)", l)
            b1_comm = float(m.group(1)) if m else None
            b1_liq = "MAKER" if "MAKER" in l else "TAKER"
            break
    # expected commission: maker 0.0002 * qty(0.10) * ct_val(0.01) * px(95) = 0.000019
    exp_comm = 0.0002 * 0.10 * 0.01 * 95.0
    print(f"[B1] limit@95 filled: {b1_ok}; commission={b1_comm} (expected {exp_comm:.8f}); liquidity={b1_liq}")
    b1_ok = b1_ok and b1_liq == "MAKER" and b1_comm is not None and abs(b1_comm - exp_comm) < 1e-9

    # ---- Behavior 2: reduce-only market fills at bar-10 close, taker 5bps ----
    b2_ok = False
    b2_comm = None
    for l in fills:
        if "side=SELL" in l:
            import re

            m = re.search(r"px=([0-9.]+)", l)
            px = float(m.group(1))
            m2 = re.search(r"comm=([0-9.]+)", l)
            b2_comm = float(m2.group(1)) if m2 else None
            b2_ok = abs(px - 101.0) < 1e-9 and "TAKER" in l
            break
    exp_comm2 = 0.0005 * 0.10 * 0.01 * 101.0
    print(f"[B2] market sell px=101.0 taker: {b2_ok}; commission={b2_comm} (expected {exp_comm2:.8f})")
    b2_ok = b2_ok and b2_comm is not None and abs(b2_comm - exp_comm2) < 1e-9

    # ---- Behavior 3: bar-6 fill fired BEFORE on_bar[6] ----
    seq = strat.event_log
    fill6_idx = next((i for i, l in enumerate(seq) if l.startswith("FILL[6]")), None)
    bar6_idx = next((i for i, l in enumerate(seq) if l == "on_bar[6]"), None)
    b3_ok = fill6_idx is not None and bar6_idx is not None and fill6_idx < bar6_idx
    print(f"[B3] FILL[6] ({fill6_idx}) before on_bar[6] ({bar6_idx}): {b3_ok}")

    # ---- Behavior 4: m2 limit@99.9 did NOT fill on bar 12 ----
    filled_99_9 = any("px=99.9" in l for l in fills)
    b4_ok = not filled_99_9
    print(f"[B4] m2 limit@99.9 not filled on bar12: {b4_ok} (any 99.9 fill = {filled_99_9})")

    all_ok = b1_ok and b2_ok and b3_ok and b4_ok
    print("\n=== RESULT:", "PASS" if all_ok else "FAIL", "===")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
