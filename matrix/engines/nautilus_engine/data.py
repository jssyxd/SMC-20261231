"""Governed parquet loading + rounding (SPEC_V4 1 + v3 SPEC 1.1/1.3/1.5).

Reads only from the governed lake; never writes there. Prices rounded to
price_precision, volume to size_precision before entering features/matching.
Caches loaded arrays per process: strategy datasets are small and the 10s
fine dataset is loaded ONCE per (exchange, symbol) and reused by every slice
and config via sorted-timestamp searchsorted lookups.
"""
from __future__ import annotations

import numpy as np
import pyarrow.parquet as pq

from . import contract as C

_STRAT_CACHE: dict = {}
_FINE_CACHE: dict = {}


def _prec(exchange, symbol):
    spec = C.SPECS[(exchange, C.SYMBOL_LABEL[symbol])]
    return spec["price_precision"], spec["size_precision"]


def load_symbol_data(exchange, symbol, tf):
    """Load one governed v4 strategy dataset -> dict of numpy arrays (cached).

    Returns timestamp (left-open ms), close_dt, open/high/low/close/volume
    (rounded per SPEC 1.1) and is_open (US regular session boolean per bar's
    left-open timestamp).
    """
    key = (exchange, symbol, tf)
    cached = _STRAT_CACHE.get(key)
    if cached is not None:
        return cached

    prec, sprec = _prec(exchange, symbol)
    path = C.gov_path(exchange, symbol, tf)
    tbl = pq.read_table(path, columns=["timestamp", "open", "high", "low", "close", "volume"])
    df = tbl.to_pandas()
    ts = df["timestamp"].to_numpy(dtype="int64")
    o = np.round(df["open"].to_numpy(dtype="float64"), prec)
    h = np.round(df["high"].to_numpy(dtype="float64"), prec)
    l = np.round(df["low"].to_numpy(dtype="float64"), prec)
    c = np.round(df["close"].to_numpy(dtype="float64"), prec)
    v = np.round(df["volume"].to_numpy(dtype="float64"), sprec)
    tf_ms = C.TF_MS[tf]
    cd = ts + tf_ms
    is_open = np.fromiter(
        (C.session_of_ms(int(t)) == "us_open" for t in ts), dtype=bool, count=len(ts)
    )
    out = dict(ts=ts, cd=cd, o=o, h=h, l=l, c=c, v=v, is_open=is_open)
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
    df = tbl.to_pandas()
    ts = df["timestamp"].to_numpy(dtype="int64")
    high = np.round(df["high"].to_numpy(dtype="float64"), prec)
    low = np.round(df["low"].to_numpy(dtype="float64"), prec)
    out = dict(ts=ts, low=low, high=high)
    _FINE_CACHE[key] = out
    return out
