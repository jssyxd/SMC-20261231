"""Governed-parquet data loading + provenance helpers (v4).

Strategy bars: smc_matrix_v4/{exchange}/{symbol}/{tf}/{symbol}_{tf}.parquet.
Fine fills:    smc_matrix_v3/{exchange}/{symbol}/10s/{symbol}_10s.parquet.

Rounding per v3 SPEC 1.1: O/H/L/C -> round(price, price_precision);
volume -> round(volume, size_precision).  Session streams are built from the
bar's LEFT-OPEN timestamp in America/New_York (sessions.py).
"""
import hashlib
import json
import os

import numpy as np
import pyarrow.parquet as pq

from spec import (
    DATA_ROOT, DATA_ROOT_V3, MANIFEST_PATH, EXCHANGE_SPECS, TF_MS, WARMUP_BARS,
)
from sessions import session_mask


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


def load_bars(exchange, symbol, tf):
    """Return dict of numpy arrays: ts(int64 ms), o,h,l,c,v (float64), rounded."""
    p = parquet_path(exchange, symbol, tf)
    spec = EXCHANGE_SPECS[exchange][symbol]
    prec = spec["prec"]
    sprec = spec["size_prec"]
    tbl = pq.read_table(p, columns=["timestamp", "open", "high", "low", "close", "volume"])
    ts = tbl.column("timestamp").to_numpy().astype(np.int64)
    o = _round_np(tbl.column("open").to_numpy().astype(np.float64), prec)
    h = _round_np(tbl.column("high").to_numpy().astype(np.float64), prec)
    l = _round_np(tbl.column("low").to_numpy().astype(np.float64), prec)
    c = _round_np(tbl.column("close").to_numpy().astype(np.float64), prec)
    v = _round_np(tbl.column("volume").to_numpy().astype(np.float64), sprec)
    return dict(ts=ts, o=o, h=h, l=l, c=c, v=v)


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
        self._sess_masks = {}

    def bars(self, exchange, symbol, tf):
        k = (exchange, symbol, tf)
        if k not in self._bars:
            self._bars[k] = load_bars(exchange, symbol, tf)
        return self._bars[k]

    def fine(self, exchange, symbol):
        """Governed 10s bars, loaded once per (exchange, symbol)."""
        k = (exchange, symbol)
        if k not in self._fine:
            self._fine[k] = load_fine_10s(exchange, symbol)
        return self._fine[k]

    def session_mask(self, exchange, symbol, tf, session):
        k = (exchange, symbol, tf)
        if k not in self._sess_masks:
            b = self.bars(exchange, symbol, tf)
            self._sess_masks[k] = {
                "us_open": session_mask(b["ts"], "us_open"),
                "us_closed": session_mask(b["ts"], "us_closed"),
            }
        return self._sess_masks[k][session]


def slice_run(exchange, symbol, tf, session, slice_start_ms, slice_end_ms, cache):
    """Extract session-filtered (warmup 200 same-session bars + slice bars).

    The session is a separate bar stream: bars are first filtered by session
    (left-open timestamp in America/New_York), then warmup is the last 200
    filtered bars with close_dt <= slice_start and slice bars satisfy
    slice_start < close_dt <= slice_end.
    """
    b = cache.bars(exchange, symbol, tf)
    tf_ms = TF_MS[tf]
    ts = b["ts"]
    sm = cache.session_mask(exchange, symbol, tf, session)
    s_idx = np.where(sm)[0]
    s_ts = ts[s_idx]
    close_dt = s_ts + tf_ms
    warm_end = int(np.searchsorted(close_dt, slice_start_ms, side="right"))
    warm_lo = max(0, warm_end - WARMUP_BARS)
    sl_lo = int(np.searchsorted(close_dt, slice_start_ms, side="right"))
    sl_hi = int(np.searchsorted(close_dt, slice_end_ms, side="right"))
    warm_idx = s_idx[warm_lo:warm_end]
    slice_idx = s_idx[sl_lo:sl_hi]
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
    """10s bars with ts in [sl_start, sl_end) (sorted, binary-search slice).

    Any m2/m3 pending fill window is [next processed bar.timestamp,
    next processed bar.timestamp + tf_ms); for a pending created on an earlier
    slice bar the window starts strictly after slice_start and ends at that
    bar's close_dt <= sl_end.
    """
    fb = cache.fine(exchange, symbol)
    ts = fb["ts"]
    lo = int(np.searchsorted(ts, sl_start, side="left"))
    hi = int(np.searchsorted(ts, sl_end, side="left"))
    return ts[lo:hi], fb["low"][lo:hi], fb["high"][lo:hi]
