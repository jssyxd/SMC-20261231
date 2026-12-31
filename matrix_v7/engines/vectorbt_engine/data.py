"""Governed-parquet data loading + provenance helpers (v7).

Strategy bars: smc_10m_longhist_v7/{venue}/{symbol}/10m/{symbol}_10m.parquet
Fine fills:    v7 manifest `source_5m_refs` governed 5m parquets
               (binance_um: futures_um/{symbol}/5m/{symbol}_5m_consolidated.parquet;
                okx/bybit: smc_matrix_v5/{venue}/{symbol}/5m/{symbol}_5m.parquet).

Rounding per v3 SPEC 1.1 (inherited): O/H/L/C -> round(price, price_precision);
volume -> round(volume, size_precision).
"""
import hashlib
import json
import os

import numpy as np
import pyarrow.parquet as pq

from spec import (
    DATA_ROOT, MANIFEST_PATH, EXCHANGE_SPECS, TF_MS, WARMUP_BARS, TIMEFRAME,
    FINE_TF,
)


def _round_np(a, ndigits):
    """Banker's rounding (round-half-to-even) matching Python's built-in round."""
    if ndigits == 0:
        return np.round(a).astype(np.float64)
    f = 10.0 ** ndigits
    return np.round(a * f) / f


def parquet_path(exchange, symbol, tf=TIMEFRAME):
    return os.path.join(DATA_ROOT, exchange, symbol, tf, f"{symbol}_{tf}.parquet")


_MANIFEST_CACHE = None


def _manifest():
    global _MANIFEST_CACHE
    if _MANIFEST_CACHE is None:
        with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
            _MANIFEST_CACHE = json.load(f)
    return _MANIFEST_CACHE


def fine_parquet_path(exchange, symbol):
    for r in _manifest()["source_5m_refs"]:
        if r["exchange"] == exchange and r["symbol"] == symbol:
            return r["path"]
    raise KeyError(f"no source_5m_refs entry for {exchange}/{symbol}")


def load_bars(exchange, symbol, tf=TIMEFRAME):
    """Return dict of numpy arrays: ts(int64 ms), o,h,l,c,v (float64), rounded."""
    spec = EXCHANGE_SPECS[exchange][symbol]
    prec = spec["prec"]
    sprec = spec["size_prec"]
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


def load_fine_5m(exchange, symbol):
    """Governed 5m sub-bars for entry_ts resolution: ts/low/high (rounded)."""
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
    return _manifest()


class DataCache:
    """Per-process cache of loaded bars keyed by (exchange, symbol, tf)."""

    def __init__(self):
        self._bars = {}
        self._fine = {}

    def bars(self, exchange, symbol, tf=TIMEFRAME):
        k = (exchange, symbol, tf)
        if k not in self._bars:
            self._bars[k] = load_bars(exchange, symbol, tf)
        return self._bars[k]

    def fine(self, exchange, symbol):
        k = (exchange, symbol)
        if k not in self._fine:
            self._fine[k] = load_fine_5m(exchange, symbol)
        return self._fine[k]


def slice_run(exchange, symbol, slice_start_ms, slice_end_ms, cache, tf=TIMEFRAME):
    """Last 200 warmup bars (close_dt <= slice_start) + slice bars.

    Slice bars satisfy slice_start < close_dt <= slice_end (close_dt = ts + tf_ms).
    """
    b = cache.bars(exchange, symbol, tf)
    tf_ms = TF_MS[tf]
    ts = b["ts"]
    close_dt = ts + tf_ms
    warm_end = int(np.searchsorted(close_dt, slice_start_ms, side="right"))
    warm_lo = max(0, warm_end - WARMUP_BARS)
    sl_lo = warm_end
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
    """5m sub-bars with ts in [sl_start, sl_end) (sorted, binary-search slice)."""
    fb = cache.fine(exchange, symbol)
    ts = fb["ts"]
    lo = int(np.searchsorted(ts, sl_start, side="left"))
    hi = int(np.searchsorted(ts, sl_end, side="left"))
    return ts[lo:hi], fb["low"][lo:hi], fb["high"][lo:hi]
