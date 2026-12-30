"""Single-config runner (v6): builds the all-day context, runs the Nautilus
backtest, and derives the SPEC_V6 section-5 summary metrics.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd
from nautilus_trader.config import StrategyConfig
from nautilus_trader.model.data import Bar, BarAggregation, BarSpecification, BarType
from nautilus_trader.model.enums import AggregationSource, PriceType
from nautilus_trader.model.objects import Price, Quantity

from . import contract as C
from . import data as D
from .engine_core import MatrixPayload, MatrixStrategy, make_engine, make_instrument

NS = 1_000_000
LABELS = ["BTC", "ETH", "BNB"]

# Pre-built governed bars: Nautilus requires sort=True (it still sorts stably
# by ts_event); skip per-bar validation (bars are constructed valid).
ADD_DATA_KW = dict(validate=False, sort=True)


def _label_to_symbol(exchange, label):
    for s in C.EXCHANGE_SYMBOLS[exchange]:
        if C.SYMBOL_LABEL[s] == label:
            return s
    raise KeyError(label)


@dataclass
class SliceContext:
    """All governed data + derived structures for one (exchange, slice, tf)."""

    exchange: str
    slice_name: str
    tf: str
    tf_ms: int
    start_ms: int
    end_ms: int
    labels: list
    iids: dict
    iids_inv: dict
    bar_types: dict
    specs: dict
    warmup: dict
    volumes: dict
    ohlc_orig: dict
    fine: dict
    sym_mask: dict
    axis: list
    expected_by_universe: dict
    bars: list
    bars_match: list
    bars_by_universe: dict
    bars_match_by_universe: dict
    rows_strategy: dict
    rows_fine: dict
    data_start_ms: int
    data_end_ms: int
    fine_tf: str
    fine_rows_loaded: dict


def build_context(exchange, slice_name, tf, start_ms, end_ms, need_fine=True):
    """Load governed data for the slice and pre-build the Nautilus bars."""
    tf_ms = C.TF_MS[tf]
    iids, iids_inv, bar_types, specs = {}, {}, {}, {}
    warmup, volumes, ohlc_orig, fine = {}, {}, {}, {}
    rows_strategy, rows_fine = {}, {}
    bars = []
    bars_match = []
    sym_mask = {}
    data_start = None
    data_end = None

    for label in LABELS:
        sym = _label_to_symbol(exchange, label)
        spec = C.SPECS[(exchange, label)]
        specs[label] = spec
        iid, inst = make_instrument(exchange, label)
        iids[label] = iid
        iids_inv[iid] = label
        # Nautilus BarSpecification only allows MINUTE steps < 60. Bars are
        # external (EXTERNAL aggregation) and carry their true close_dt in
        # ts_event, so the spec step is pure type identity and never used for
        # aggregation/matching.
        spec_step = 1
        bt = BarType(
            iid,
            BarSpecification(spec_step, BarAggregation.MINUTE, PriceType.LAST),
            AggregationSource.EXTERNAL,
        )
        bar_types[label] = bt

        arr = D.load_symbol_data(exchange, sym, tf)
        ts_all = arr["ts"]
        cd_all = arr["cd"]
        o_all = arr["o"]
        h_all = arr["h"]
        l_all = arr["l"]
        c_all = arr["c"]
        v_all = arr["v"]

        n_warm = int(np.searchsorted(cd_all, start_ms, side="right"))
        w0_idx = max(0, n_warm - C.WARMUP_BARS)
        s0_idx = n_warm
        s1_idx = int(np.searchsorted(cd_all, end_ms, side="right"))
        rows_strategy[label] = (n_warm - w0_idx) + (s1_idx - s0_idx)

        warmup[label] = [
            (float(o_all[i]), float(h_all[i]), float(l_all[i]), float(c_all[i]), float(v_all[i]))
            for i in range(w0_idx, n_warm)
        ]

        if need_fine:
            fa = D.load_fine(exchange, sym)
            fts, fl_all, fh_all = fa["ts"], fa["low"], fa["high"]
            fi0 = int(np.searchsorted(fts, start_ms, side="left"))
            fi1 = int(np.searchsorted(fts, end_ms, side="right"))
            rows_fine[label] = fi1 - fi0
            fine[label] = (fts, fl_all, fh_all)
        else:
            fts = fl_all = fh_all = None
            rows_fine[label] = 0
            fine[label] = None

        ohlc_map = {}
        prec = spec["price_precision"]
        sprec = spec["size_precision"]
        for i in range(s0_idx, s1_idx):
            t = int(ts_all[i])
            cd = int(cd_all[i])
            ts_ns = cd * NS
            o, h, l, c = float(o_all[i]), float(h_all[i]), float(l_all[i]), float(c_all[i])
            ohlc_map[cd] = (o, h, l, c)
            # plain strategy bar (m1 bar-level matching, true OHLC)
            bars.append(
                Bar(bt, Price(o, prec), Price(h, prec), Price(l, prec), Price(c, prec),
                    Quantity(1_000_000_000.0, sprec), ts_ns, ts_ns)
            )
            if need_fine:
                wi0 = int(np.searchsorted(fts, t, side="left"))
                wi1 = int(np.searchsorted(fts, t + tf_ms, side="left"))
                if wi1 > wi0:
                    fl_min = float(np.min(fl_all[wi0:wi1]))
                    fh_max = float(np.max(fh_all[wi0:wi1]))
                    lo_m = min(fl_min, c)
                    hi_m = max(fh_max, c)
                else:
                    lo_m = hi_m = c
                bars_match.append(
                    Bar(bt, Price(c, prec), Price(hi_m, prec), Price(lo_m, prec), Price(c, prec),
                        Quantity(1_000_000_000.0, sprec), ts_ns, ts_ns)
                )
            bit = 1 << LABELS.index(label)
            sym_mask[cd] = sym_mask.get(cd, 0) | bit
            if data_start is None or t < data_start:
                data_start = t
            if data_end is None or t > data_end:
                data_end = t
        volumes[label] = {int(cd_all[i]): float(v_all[i]) for i in range(s0_idx, s1_idx)}
        ohlc_orig[label] = ohlc_map

    # Stable sort: equal ts_event keeps BTC -> ETH -> BNB insertion order.
    bars.sort(key=lambda b: int(b.ts_event))
    if need_fine:
        bars_match.sort(key=lambda b: int(b.ts_event))
    else:
        bars_match = bars

    # Per-universe bar lists (stable order preserved): the processed time axis
    # is the event-time union of the selected universe's symbols only.
    bars_by_universe = {}
    bars_match_by_universe = {}
    for uni, labs in C.UNIVERSE_SYMBOLS.items():
        keep = {iids[l] for l in labs}
        bars_by_universe[uni] = [b for b in bars if b.bar_type.instrument_id in keep]
        bars_match_by_universe[uni] = [b for b in bars_match if b.bar_type.instrument_id in keep]

    axis = sorted(sym_mask.keys())
    expected_by_universe = {}
    for uni in C.UNIVERSE_SYMBOLS:
        umask = 0
        for lab in C.UNIVERSE_SYMBOLS[uni]:
            umask |= 1 << LABELS.index(lab)
        em = {}
        for cd in axis:
            m = sym_mask[cd] & umask
            if m:
                em[cd] = m
        expected_by_universe[uni] = em

    return SliceContext(
        exchange=exchange,
        slice_name=slice_name,
        tf=tf,
        tf_ms=tf_ms,
        start_ms=start_ms,
        end_ms=end_ms,
        labels=list(LABELS),
        iids=iids,
        iids_inv=iids_inv,
        bar_types=bar_types,
        specs=specs,
        warmup=warmup,
        volumes=volumes,
        ohlc_orig=ohlc_orig,
        fine=fine,
        sym_mask=sym_mask,
        axis=axis,
        expected_by_universe=expected_by_universe,
        bars=bars,
        bars_match=bars_match,
        bars_by_universe=bars_by_universe,
        bars_match_by_universe=bars_match_by_universe,
        rows_strategy=rows_strategy,
        rows_fine=rows_fine,
        data_start_ms=data_start if data_start is not None else start_ms,
        data_end_ms=data_end if data_end is not None else end_ms,
        fine_tf=C.FINE_TF,
        fine_rows_loaded=rows_fine,
    )


def _iso(ms):
    return str(pd.Timestamp(int(ms), unit="ms", tz="UTC"))


def compute_metrics(rep, ctx, cfg):
    eq = [e[1] for e in rep["equity"]]
    n_bars = len(eq)
    final_equity = eq[-1] if n_bars else C.STARTING_EQUITY
    total_net_pnl = final_equity - C.STARTING_EQUITY
    return_pct = total_net_pnl / 50.0

    peak = None
    mdd = 0.0
    for e in eq:
        if peak is None or e > peak:
            peak = e
        if peak and peak > 0:
            dd = e / peak - 1.0
            if dd < mdd:
                mdd = dd
    max_drawdown_pct = mdd * 100.0

    rets = []
    for i in range(1, len(eq)):
        prev = eq[i - 1]
        if prev != 0:
            rets.append(eq[i] / prev - 1.0)
    sharpe = 0.0
    if len(rets) >= 2:
        mean = sum(rets) / len(rets)
        var = sum((r - mean) ** 2 for r in rets) / (len(rets) - 1)
        std = math.sqrt(var)
        if std > 0:
            sharpe = mean / std * math.sqrt(365.0 * 86_400_000.0 / ctx.tf_ms)

    trades = rep["trades"]
    n_closed = len(trades)
    pos = sum(t["net_pnl"] for t in trades if t["net_pnl"] > 0)
    neg = sum(t["net_pnl"] for t in trades if t["net_pnl"] < 0)
    win_rate = (sum(1 for t in trades if t["net_pnl"] > 0) / n_closed) if n_closed else 0.0
    if neg != 0:
        profit_factor = pos / abs(neg)
    elif pos > 0:
        profit_factor = 999.0
    else:
        profit_factor = 0.0

    use_fine = cfg["entry_mode"] in C.FINE_MODES
    labels = C.UNIVERSE_SYMBOLS[cfg["universe"]]
    rows_strategy = sum(ctx.rows_strategy[l] for l in labels)
    rows_fine = sum(ctx.rows_fine[l] for l in labels) if use_fine else 0

    row = {
        "exchange": ctx.exchange,
        "engine": "nautilus",
        "slice": ctx.slice_name,
        "universe": cfg["universe"],
        "min_score": cfg["min_score"],
        "timeframe": cfg["timeframe"],
        "sl_variant": cfg["sl_variant"],
        "direction": cfg["direction"],
        "entry_mode": cfg["entry_mode"],
        "n_bars": int(n_bars),
        "n_signals": int(rep["n_signals"]),
        "n_orders": int(rep["n_orders"]),
        "n_fills": int(rep["n_fills"]),
        "n_trades_closed": int(n_closed),
        "n_open_positions": int(len(rep["positions"])),
        "gross_pnl": float(rep["gross_total"]),
        "fees": float(rep["fees_total"]),
        "net_pnl_realized": float(rep["realized_net"]),
        "final_equity": float(final_equity),
        "total_net_pnl": float(total_net_pnl),
        "return_pct": float(return_pct),
        "max_drawdown_pct": float(max_drawdown_pct),
        "win_rate": float(win_rate),
        "profit_factor": float(profit_factor),
        "sharpe_annualized": float(sharpe),
        "data_start_utc": _iso(ctx.data_start_ms),
        "data_end_utc": _iso(ctx.data_end_ms),
        "rows_consumed_strategy": int(rows_strategy),
        "rows_consumed_fine": int(rows_fine),
    }
    return row


def run_config(ctx: SliceContext, cfg: dict, keep_strategy=False, add_kwargs=None):
    """Run one (exchange, slice, config) through the Nautilus engine."""
    engine, venue = make_engine(ctx.exchange)
    for label in ctx.labels:
        _, inst = make_instrument(ctx.exchange, label)
        engine.add_instrument(inst)

    labels = C.UNIVERSE_SYMBOLS[cfg["universe"]]
    use_fine = cfg["entry_mode"] in C.FINE_MODES
    if use_fine:
        data = ctx.bars_match_by_universe[cfg["universe"]]
    else:
        data = ctx.bars_by_universe[cfg["universe"]]
    kw = ADD_DATA_KW if add_kwargs is None else add_kwargs
    engine.add_data(data, **kw)

    payload = MatrixPayload(
        exchange=ctx.exchange,
        slice_name=ctx.slice_name,
        universe=cfg["universe"],
        symbols=list(labels),
        max_positions=C.MAX_POSITIONS[cfg["universe"]],
        min_score=cfg["min_score"],
        timeframe=cfg["timeframe"],
        sl_variant=cfg["sl_variant"],
        direction=cfg["direction"],
        entry_mode=cfg["entry_mode"],
        tf_ms=ctx.tf_ms,
        iids={k: ctx.iids[k] for k in labels},
        iids_inv={ctx.iids[k]: k for k in labels},
        bar_types={k: ctx.bar_types[k] for k in labels},
        fine_tf_ms=C.FINE_TF_MS,
        specs={k: ctx.specs[k] for k in labels},
        warmup={k: ctx.warmup[k] for k in labels},
        volumes={k: ctx.volumes[k] for k in labels},
        ohlc_orig={k: ctx.ohlc_orig[k] for k in labels},
        fine={k: ctx.fine[k] for k in labels} if use_fine else {},
        expected_mask=ctx.expected_by_universe[cfg["universe"]],
        label_index={lab: LABELS.index(lab) for lab in labels},
        rows_strategy=0,
        rows_fine=0,
    )
    strat = MatrixStrategy(StrategyConfig(strategy_id="MX-001"), payload)
    engine.add_strategy(strat)
    engine.run()

    rep = strat.report()
    row = compute_metrics(rep, ctx, cfg)
    if keep_strategy:
        return row, rep, strat, engine, venue
    return row, rep
