"""Governed-parquet data loading + provenance helpers (v6, all-day streams).

Strategy bars: smc_matrix_v6/{exchange}/{symbol}/{tf}/{symbol}_{tf}.parquet for
tf in {1m,5m,10m,20m,30m,45m,60m,2h,4h,1d}.
Fine fills:    smc_matrix_v3/{exchange}/{symbol}/10s/{symbol}_10s.parquet.

15m is required by the frozen 13-cell matrix (Arm A) but is not present in the
governed v6 lake (10 tfs only).  It is derived IN MEMORY from the governed v6 5m
base with the exact SPEC_V6 full-bucket composition rule (3 x 5m bars per UTC
epoch bucket; open=first, high=max, low=min, close=last, volume=sum).  The lake
is never modified.

Rounding per v3 SPEC 1.1: O/H/L/C -> round(price, price_precision);
volume -> round(volume, size_precision).
"""
import hashlib
import json
import os

import numpy as np
import pyarrow.parquet as pq

from spec import (
    DATA_ROOT, DATA_ROOT_V3, MANIFEST_PATH, EXCHANGE_SPECS, TF_MS, WARMUP_BARS,
    DERIVED_TIMEFRAMES,
)


def _round_np(a, ndigits):
    """Banker's rounding (round-half-to-even) matching Python's built-in round."""
    if ndigits == 0:
        return np.round(a).astype(np.float64)
    f = 10.0 ** ndigits
    return np.round(a * f) / f


def parquet_path(exchange, symbol, tf):
    return os.path.join(DATA_ROOT, exchange, symbol, tf, f"{symbol}_{tf}.parquet")


def fine_parquet_path(exchange, symbol):
    return os.path.join(DATA_ROOT_V3, exchange, symbol, "10s", f"{symbol}_10s.parquet")


def _read_raw_5m(exchange, symbol):
    p = parquet_path(exchange, symbol, "5m")
    tbl = pq.read_table(p, columns=["timestamp", "open", "high", "low", "close", "volume"])
    return dict(
        ts=tbl.column("timestamp").to_numpy().astype(np.int64),
        o=tbl.column("open").to_numpy().astype(np.float64),
        h=tbl.column("high").to_numpy().astype(np.float64),
        l=tbl.column("low").to_numpy().astype(np.float64),
        c=tbl.column("close").to_numpy().astype(np.float64),
        v=tbl.column("volume").to_numpy().astype(np.float64),
    )


def _compose_15m(raw5):
    """3 x 5m full-bucket UTC-epoch composition (mirrors lake compose())."""
    ms = TF_MS["15m"]
    k = ms // TF_MS["5m"]  # 3
    ts = raw5["ts"]
    if len(ts) % k != 0:
        raise ValueError(f"15m derive: 5m rows {len(ts)} not divisible by {k}")
    tgrp = ts.reshape(-1, k)
    if not (np.diff(tgrp, axis=1) == TF_MS["5m"]).all():
        raise ValueError("15m derive: 5m timestamps not contiguous")
    if not (tgrp[:, 0] % ms == 0).all():
        raise ValueError("15m derive: 5m timestamps not epoch-aligned")
    n = len(ts) // k
    return dict(
        ts=tgrp[:, 0].copy(),
        o=raw5["o"][0::k].copy(),
        h=raw5["h"].reshape(n, k).max(axis=1),
        l=raw5["l"].reshape(n, k).min(axis=1),
        c=raw5["c"][k - 1::k].copy(),
        v=raw5["v"].reshape(n, k).sum(axis=1),
    )


def load_bars(exchange, symbol, tf):
    """Return dict of numpy arrays: ts(int64 ms), o,h,l,c,v (float64), rounded."""
    spec = EXCHANGE_SPECS[exchange][symbol]
    prec = spec["prec"]
    sprec = spec["size_prec"]
    if tf in DERIVED_TIMEFRAMES:
        if tf != "15m":
            raise ValueError(f"no derive rule for {tf}")
        raw = _compose_15m(_read_raw_5m(exchange, symbol))
        ts = raw["ts"]
        o, h, l, c = raw["o"], raw["h"], raw["l"], raw["c"]
        v = raw["v"]
    else:
        p = parquet_path(exchange, symbol, tf)
        tbl = pq.read_table(p, columns=["timestamp", "open", "high", "low", "close", "volume"])
        ts = tbl.column("timestamp").to_numpy().astype(np.int64)
        o = tbl.column("open").to_numpy().astype(np.float64)
        h = tbl.column("high").to_numpy().astype(np.float64)
        l = tbl.column("low").to_numpy().astype(np.float64)
        c = tbl.column("close").to_numpy().astype(np.float64)
        v = tbl.column("volume").to_numpy().astype(np.float64)
    return dict(
        ts=ts,
        o=_round_np(o, prec), h=_round_np(h, prec), l=_round_np(l, prec),
        c=_round_np(c, prec), v=_round_np(v, sprec),
    )


def load_fine_10s(exchange, symbol):
    """Governed 10s bars for entry_ts resolution: ts/low/high (rounded)."""
    p = fine_parquet_path(exchange, symbol)
    spec = EXCHANGE_SPECS[exchange][symbol]
    prec = spec["prec"]
    tbl = pq.read_table(p, columns=["timestamp", "low", "high"])
    ts = tbl.column("timestamp").to_numpy().astype(np.int64)
    l = _round_np(tbl.column("low").to_numpy().astype(np.float64), prec)
    h = _round_np(tbl.column("high").to_numpy().astype(np.float64), prec)
    return dict(ts=ts, low=l, high=h)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_manifest():
    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


class DataCache:
    """Per-process cache of loaded bars keyed by (exchange, symbol, tf)."""

    def __init__(self):
        self._bars = {}
        self._fine = {}

    def bars(self, exchange, symbol, tf):
        k = (exchange, symbol, tf)
        if k not in self._bars:
            self._bars[k] = load_bars(exchange, symbol, tf)
        return self._bars[k]

    def fine(self, exchange, symbol):
        k = (exchange, symbol)
        if k not in self._fine:
            self._fine[k] = load_fine_10s(exchange, symbol)
        return self._fine[k]


def slice_run(exchange, symbol, tf, slice_start_ms, slice_end_ms, cache):
    """All-day stream: last 200 warmup bars (close_dt <= slice_start) + slice bars.

    Slice bars satisfy slice_start < close_dt <= slice_end (close_dt = ts + tf_ms).
    """
    b = cache.bars(exchange, symbol, tf)
    tf_ms = TF_MS[tf]
    ts = b["ts"]
    close_dt = ts + tf_ms
    warm_end = int(np.searchsorted(close_dt, slice_start_ms, side="right"))
    warm_lo = max(0, warm_end - WARMUP_BARS)
    sl_lo = int(np.searchsorted(close_dt, slice_start_ms, side="right"))
    sl_hi = int(np.searchsorted(close_dt, slice_end_ms, side="right"))
    warm_idx = np.arange(warm_lo, warm_end, dtype=np.int64)
    slice_idx = np.arange(sl_lo, sl_hi, dtype=np.int64)
    run_idx = np.concatenate([warm_idx, slice_idx])
    return dict(
        slice_idx=slice_idx, run_idx=run_idx,
        warmup_bars=int(len(warm_idx)), slice_bars=int(len(slice_idx)),
        ts=b["ts"][slice_idx], o=b["o"][slice_idx], h=b["h"][slice_idx],
        l=b["l"][slice_idx], c=b["c"][slice_idx], v=b["v"][slice_idx],
        run_ts=b["ts"][run_idx], run_o=b["o"][run_idx], run_h=b["h"][run_idx],
        run_l=b["l"][run_idx], run_c=b["c"][run_idx], run_v=b["v"][run_idx],
    )


def fine_slice_window(cache, exchange, symbol, sl_start, sl_end):
    """10s bars with ts in [sl_start, sl_end) (sorted, binary-search slice)."""
    fb = cache.fine(exchange, symbol)
    ts = fb["ts"]
    lo = int(np.searchsorted(ts, sl_start, side="left"))
    hi = int(np.searchsorted(ts, sl_end, side="left"))
    return ts[lo:hi], fb["low"][lo:hi], fb["high"][lo:hi]
