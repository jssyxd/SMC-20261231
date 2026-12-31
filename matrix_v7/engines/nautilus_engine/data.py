"""Governed v7 parquet loading + rounding (SPEC_V7 section 3).

Reads only from the governed lake paths declared by the v7 manifest; never
writes there. Prices rounded to price_precision, volume to size_precision
before entering features/matching.

Strategy bars: governed 10m dataset (`datasets` in manifest).
Fine sub-bars: governed 5m source refs (`source_5m_refs` in manifest) used
ONLY to resolve m2 fill existence/timestamp inside the processed 10m bar's
own window [timestamp, timestamp + 600000).
"""
from __future__ import annotations

import numpy as np
import pyarrow.parquet as pq

from . import contract as C

_STRAT_CACHE: dict = {}
_FINE_CACHE: dict = {}


def _prec(venue, label):
    spec = C.SPECS[(venue, label)]
    return spec["price_precision"], spec["size_precision"]


def load_symbol_data(venue, label):
    """Load one governed v7 10m dataset -> dict of rounded numpy arrays."""
    key = (venue, label)
    cached = _STRAT_CACHE.get(key)
    if cached is not None:
        return cached
    prec, sprec = _prec(venue, label)
    sym = C.symbol_for(venue, label)
    path = C.dataset_path(venue, sym)
    tbl = pq.read_table(path, columns=["timestamp", "open", "high", "low", "close", "volume"])
    ts = tbl["timestamp"].to_numpy().astype("int64")
    if ts.size > 1 and not bool(np.all(np.diff(ts) > 0)):
        raise ValueError(f"governed 10m timestamps not strictly increasing: {path}")
    out = dict(
        ts=ts,
        cd=ts + C.TF_MS[C.TIMEFRAME],
        o=np.round(tbl["open"].to_numpy().astype("float64"), prec),
        h=np.round(tbl["high"].to_numpy().astype("float64"), prec),
        l=np.round(tbl["low"].to_numpy().astype("float64"), prec),
        c=np.round(tbl["close"].to_numpy().astype("float64"), prec),
        v=np.round(tbl["volume"].to_numpy().astype("float64"), sprec),
    )
    _STRAT_CACHE[key] = out
    return out


def load_fine(venue, label):
    """Load the governed 5m fine source ONCE -> dict(ts, low, high)."""
    key = (venue, label)
    cached = _FINE_CACHE.get(key)
    if cached is not None:
        return cached
    prec, _ = _prec(venue, label)
    sym = C.symbol_for(venue, label)
    path = C.fine_path(venue, sym)
    tbl = pq.read_table(path, columns=["timestamp", "high", "low"])
    ts = tbl["timestamp"].to_numpy().astype("int64")
    if ts.size > 1 and not bool(np.all(np.diff(ts) > 0)):
        raise ValueError(f"governed 5m timestamps not strictly increasing: {path}")
    out = dict(
        ts=ts,
        cd=ts + C.FINE_TF_MS,
        low=np.round(tbl["low"].to_numpy().astype("float64"), prec),
        high=np.round(tbl["high"].to_numpy().astype("float64"), prec),
    )
    _FINE_CACHE[key] = out
    return out
