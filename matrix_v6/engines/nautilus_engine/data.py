"""Governed parquet loading + rounding (SPEC_V6 section 1 + v3 SPEC 1.1/1.3/1.5).

Reads only from the governed lake; never writes there. Prices rounded to
price_precision, volume to size_precision before entering features/matching.
Caches loaded arrays per process: strategy datasets are small and the 10s
fine dataset is loaded ONCE per (exchange, symbol) and reused by every slice
and config via sorted-timestamp searchsorted lookups.

15m (Arm A cell (15m, sl250)) has no governed v6 dataset; it is composed
in-engine from the governed v6 5m dataset with the SPEC_V6 section-1 rule
(UTC epoch-aligned full buckets, k = 3 x 5m).
"""
from __future__ import annotations

import numpy as np
import pyarrow.parquet as pq

from . import contract as C

_RAW_CACHE: dict = {}
_STRAT_CACHE: dict = {}
_FINE_CACHE: dict = {}


def _prec(exchange, symbol):
    spec = C.SPECS[(exchange, C.SYMBOL_LABEL[symbol])]
    return spec["price_precision"], spec["size_precision"]


def _load_raw(exchange, symbol, tf):
    """Read governed parquet columns as raw numpy arrays (cached)."""
    key = (exchange, symbol, tf)
    cached = _RAW_CACHE.get(key)
    if cached is not None:
        return cached
    path = C.gov_path(exchange, symbol, tf)
    tbl = pq.read_table(path, columns=["timestamp", "open", "high", "low", "close", "volume"])
    out = dict(
        ts=tbl["timestamp"].to_numpy().astype("int64"),
        o=tbl["open"].to_numpy().astype("float64"),
        h=tbl["high"].to_numpy().astype("float64"),
        l=tbl["low"].to_numpy().astype("float64"),
        c=tbl["close"].to_numpy().astype("float64"),
        v=tbl["volume"].to_numpy().astype("float64"),
    )
    _RAW_CACHE[key] = out
    return out


def _compose_from_5m(raw, k):
    """UTC epoch-aligned full-bucket composition of k 5m bars (SPEC_V6 1)."""
    ts = raw["ts"]
    ms = 300_000 * k
    n = ts.size
    assert n % k == 0, (k, n)
    tgrp = ts.reshape(-1, k)
    bucket = (tgrp[:, 0] // ms) * ms
    assert (tgrp[:, 0] % ms == 0).all(), "5m base not aligned to bucket"
    assert (np.diff(tgrp, axis=1) == 300_000).all(), "5m base has gaps inside bucket"
    assert (tgrp // ms * ms == bucket[:, None]).all(), "5m bars spill across bucket"
    return dict(
        ts=tgrp[:, 0].copy(),
        o=raw["o"].reshape(-1, k)[:, 0].copy(),
        h=raw["h"].reshape(-1, k).max(axis=1),
        l=raw["l"].reshape(-1, k).min(axis=1),
        c=raw["c"].reshape(-1, k)[:, -1].copy(),
        v=raw["v"].reshape(-1, k).sum(axis=1),
    )


def load_symbol_data(exchange, symbol, tf):
    """Load one governed v6 strategy dataset -> dict of rounded numpy arrays.

    Returns timestamp (left-open ms), close_dt, open/high/low/close/volume.
    """
    key = (exchange, symbol, tf)
    cached = _STRAT_CACHE.get(key)
    if cached is not None:
        return cached

    prec, sprec = _prec(exchange, symbol)
    k = C.DERIVED_FROM_5M.get(tf)
    if k is not None:
        raw = _compose_from_5m(_load_raw(exchange, symbol, C.BASE_TF), k)
    else:
        raw = _load_raw(exchange, symbol, tf)
    ts = raw["ts"]
    out = dict(
        ts=ts,
        cd=ts + C.TF_MS[tf],
        o=np.round(raw["o"], prec),
        h=np.round(raw["h"], prec),
        l=np.round(raw["l"], prec),
        c=np.round(raw["c"], prec),
        v=np.round(raw["v"], sprec),
    )
    _STRAT_CACHE[key] = out
    return out


def load_fine(exchange, symbol):
    """Load the governed v3 10s fine dataset ONCE -> dict(ts, low, high)."""
    key = (exchange, symbol)
    cached = _FINE_CACHE.get(key)
    if cached is not None:
        return cached
    prec, _ = _prec(exchange, symbol)
    path = C.fine_path(exchange, symbol)
    tbl = pq.read_table(path, columns=["timestamp", "high", "low"])
    ts = tbl["timestamp"].to_numpy().astype("int64")
    high = np.round(tbl["high"].to_numpy().astype("float64"), prec)
    low = np.round(tbl["low"].to_numpy().astype("float64"), prec)
    out = dict(ts=ts, low=low, high=high)
    _FINE_CACHE[key] = out
    return out
