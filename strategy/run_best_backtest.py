#!/usr/bin/env python3
"""Reproduce the v4 best-config results with the rewritten strategy.

Defaults point at the governed lake used to build the matrix:
  SMC_V4_ROOT = W:/database/03_governed_lake/v2_parquet_lake/crypto/smc_matrix_v4
  SMC_V3_ROOT = W:/database/03_governed_lake/v2_parquet_lake/crypto/smc_matrix_v3
Override with --v4-root / --v3-root or env vars.

Examples:
  python strategy/run_best_backtest.py --exchange both --verify-matrix
  python strategy/run_best_backtest.py --exchange bybit --slice 2026-12-01_2026-12-15
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

# allow running from repo root or strategy/
sys.path.insert(0, str(Path(__file__).resolve().parent))
from smc_v4_best_strategy import (  # noqa: E402
    BEST_CONFIGS, BYBIT_BEST_CONFIG, OKX_BEST_CONFIG, OVERALL_BEST_CONFIG,
    StrategyConfig, SMCV4Strategy, TF_MS, WARMUP_BARS, session_of,
)

DEFAULT_V4_ROOT = os.environ.get(
    "SMC_V4_ROOT",
    "W:/database/03_governed_lake/v2_parquet_lake/crypto/smc_matrix_v4",
)
DEFAULT_V3_ROOT = os.environ.get(
    "SMC_V3_ROOT",
    "W:/database/03_governed_lake/v2_parquet_lake/crypto/smc_matrix_v3",
)

SLICES = [
    ("2026-09-15_2026-09-30", 1789430400000, 1790812800000),
    ("2026-10-01_2026-10-15", 1790812800000, 1792108800000),
    ("2026-10-16_2026-10-31", 1792108800000, 1793491200000),
    ("2026-11-01_2026-11-15", 1793491200000, 1794787200000),
    ("2026-11-16_2026-11-30", 1794787200000, 1796083200000),
    ("2026-12-01_2026-12-15", 1796083200000, 1797379200000),
    ("2026-12-16_2026-12-30", 1797379200000, 1798588800000),
]
# NOTE: slice end ms above are UTC boundaries (exclusive of next start for
# close_dt <= end).  Sourced from SPEC_V4: 2026-12-30 00:00 UTC = 1798588800000.
SLICE_NAMES = [s[0] for s in SLICES]

SPECS = {
    "okx": {
        "BTC": dict(sym="BTC-USDT-SWAP", prec=1, sprec=2),
        "ETH": dict(sym="ETH-USDT-SWAP", prec=2, sprec=2),
        "BNB": dict(sym="BNB-USDT-SWAP", prec=2, sprec=2),
    },
    "bybit": {
        "BTC": dict(sym="BTCUSDT", prec=1, sprec=3),
        "ETH": dict(sym="ETHUSDT", prec=2, sprec=2),
        "BNB": dict(sym="BNBUSDT", prec=2, sprec=2),
    },
}


def _round_arr(a: np.ndarray, ndigits: int) -> np.ndarray:
    if ndigits == 0:
        return np.round(a).astype(np.float64)
    f = 10.0 ** ndigits
    return np.round(a * f) / f


def load_bars(root: str, exchange: str, base: str, tf: str) -> Dict[str, np.ndarray]:
    sp = SPECS[exchange][base]
    p = os.path.join(root, exchange, sp["sym"], tf, f"{sp['sym']}_{tf}.parquet")
    t = pd.read_parquet(p, columns=["timestamp", "open", "high", "low", "close", "volume"])
    return dict(
        ts=t["timestamp"].to_numpy(np.int64),
        o=_round_arr(t["open"].to_numpy(np.float64), sp["prec"]),
        h=_round_arr(t["high"].to_numpy(np.float64), sp["prec"]),
        l=_round_arr(t["low"].to_numpy(np.float64), sp["prec"]),
        c=_round_arr(t["close"].to_numpy(np.float64), sp["prec"]),
        v=_round_arr(t["volume"].to_numpy(np.float64), sp["sprec"]),
    )


def load_fine(root: str, exchange: str, base: str) -> Dict[str, np.ndarray]:
    sp = SPECS[exchange][base]
    p = os.path.join(root, exchange, sp["sym"], "10s", f"{sp['sym']}_10s.parquet")
    t = pd.read_parquet(p, columns=["timestamp", "low", "high"])
    return dict(
        ts=t["timestamp"].to_numpy(np.int64),
        low=_round_arr(t["low"].to_numpy(np.float64), sp["prec"]),
        high=_round_arr(t["high"].to_numpy(np.float64), sp["prec"]),
    )


class DataBundle:
    def __init__(self, v4_root: str, v3_root: str, exchange: str, tf: str):
        self.v4_root = v4_root
        self.v3_root = v3_root
        self.exchange = exchange
        self.tf = tf
        self.bars: Dict[str, Dict[str, np.ndarray]] = {}
        self.fine: Dict[str, Dict[str, np.ndarray]] = {}
        self._sess_masks: Dict[str, np.ndarray] = {}
        for base in ("BTC", "ETH", "BNB"):
            self.bars[base] = load_bars(v4_root, exchange, base, tf)
            self.fine[base] = load_fine(v3_root, exchange, base)
            self._sess_masks[base] = np.array(
                [session_of(int(ts)) for ts in self.bars[base]["ts"]], dtype=object)
        self._fine_cache = None

    def slice_stream(self, base: str, session: str, slice_start: int, slice_end: int,
                     tf_ms: int):
        b = self.bars[base]
        mask = self._sess_masks[base] == session
        idx = np.where(mask)[0]
        ts = b["ts"][idx]
        close_dt = ts + tf_ms
        warm_end = int(np.searchsorted(close_dt, slice_start, side="right"))
        warm_lo = max(0, warm_end - WARMUP_BARS)
        warm_idx = idx[warm_lo:warm_end]
        sl_lo = int(np.searchsorted(close_dt, slice_start, side="right"))
        sl_hi = int(np.searchsorted(close_dt, slice_end, side="right"))
        sl_idx = idx[sl_lo:sl_hi]
        return warm_idx, sl_idx

    def make_fine_provider(self):
        def provider(symbol: str, w0: int, w1: int):
            f = self.fine[symbol]
            ts = f["ts"]
            lo = int(np.searchsorted(ts, w0, side="left"))
            hi = int(np.searchsorted(ts, w1, side="left"))
            if hi <= lo:
                return None
            return ts[lo:hi], f["low"][lo:hi], f["high"][lo:hi]
        return provider


def run_slice(bundle: DataBundle, config: StrategyConfig, slice_name: str,
              slice_start: int, slice_end: int) -> Tuple[SMCV4Strategy, Dict[str, Any], List[Dict[str, Any]]]:
    tf_ms = TF_MS[config.timeframe]
    st = SMCV4Strategy(config)
    all_slice_bars: List[Dict[str, Any]] = []
    for base in config.universe:
        warm_idx, sl_idx = bundle.slice_stream(base, config.session, slice_start, slice_end, tf_ms)
        b = bundle.bars[base]
        warm_bars = [dict(symbol=base, timestamp=int(b["ts"][i]), open=float(b["o"][i]),
                          high=float(b["h"][i]), low=float(b["l"][i]),
                          close=float(b["c"][i]), volume=float(b["v"][i]))
                     for i in warm_idx]
        st.warmup(base, warm_bars)
        for i in sl_idx:
            all_slice_bars.append(dict(
                symbol=base, timestamp=int(b["ts"][i]),
                open=float(b["o"][i]), high=float(b["h"][i]), low=float(b["l"][i]),
                close=float(b["c"][i]), volume=float(b["v"][i])))
    data_start = min(b["timestamp"] for b in all_slice_bars)
    data_end = max(b["timestamp"] for b in all_slice_bars)
    summary = st.process_bars(all_slice_bars, fine_provider=bundle.make_fine_provider(),
                              slice_name=slice_name, data_start_utc=data_start,
                              data_end_utc=data_end)
    summary["slice"] = slice_name
    return st, summary, st.trades


def matrix_best_rows(exchange: str, matrix_dir: Optional[str] = None) -> pd.DataFrame:
    """Best config's 7 slice rows from the saved v4 vectorbt summary."""
    root = Path(matrix_dir) if matrix_dir else Path(__file__).resolve().parents[1] / "matrix" / "results"
    p = root / f"summary_vectorbt_{exchange}.parquet"
    if not p.exists():
        return pd.DataFrame()
    df = pd.read_parquet(p)
    cfg = BEST_CONFIGS[exchange]
    m = df[(df["exchange"] == exchange) &
           (df["session"] == cfg.session) &
           (df["universe"] == "+".join(cfg.universe)) &
           (df["min_score"] == cfg.min_score) &
           (df["timeframe"] == cfg.timeframe) &
           (df["direction"] == cfg.direction) &
           (df["entry_mode"] == cfg.entry_mode)].copy()
    return m.sort_values("slice").reset_index(drop=True)


def compare_rows(ours: Dict[str, Any], ref: pd.Series) -> Dict[str, float]:
    out = {}
    for col in ["n_bars", "n_signals", "n_orders", "n_fills", "n_trades_closed",
                "n_open_positions", "gross_pnl", "fees", "net_pnl_realized",
                "final_equity", "total_net_pnl", "rows_consumed_fine"]:
        if col in ref and col in ours:
            out[col] = float(ours[col]) - float(ref[col])
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exchange", choices=["okx", "bybit", "both"], default="both")
    ap.add_argument("--slice", default=None, help="single slice name")
    ap.add_argument("--v4-root", default=DEFAULT_V4_ROOT)
    ap.add_argument("--v3-root", default=DEFAULT_V3_ROOT)
    ap.add_argument("--verify-matrix", action="store_true")
    ap.add_argument("--out", default=None, help="optional JSON output path")
    args = ap.parse_args(argv)
    exchanges = ["okx", "bybit"] if args.exchange == "both" else [args.exchange]
    slices = [s for s in SLICES if (args.slice is None or s[0] == args.slice)]
    results = []
    for ex in exchanges:
        cfg = BEST_CONFIGS[ex]
        bundle = DataBundle(args.v4_root, args.v3_root, ex, cfg.timeframe)
        ref = matrix_best_rows(ex) if args.verify_matrix else pd.DataFrame()
        for name, s0, s1 in slices:
            st, summary, trades = run_slice(bundle, cfg, name, s0, s1)
            row = dict(exchange=ex, slice=name, summary=summary,
                       total_net_pnl=summary["total_net_pnl"])
            if len(ref):
                r = ref[ref["slice"] == name]
                if len(r):
                    row["diff_vs_matrix"] = compare_rows(summary, r.iloc[0])
                    row["matrix_total_net_pnl"] = float(r.iloc[0]["total_net_pnl"])
            results.append(row)
            print(f"{ex:5s} {name}: net={summary['total_net_pnl']:9.2f} "
                  f"trades={summary['n_trades_closed']:4d} "
                  f"signals={summary['n_signals']:4d} "
                  f"equity={summary['final_equity']:9.2f}", flush=True)
            if args.verify_matrix and "diff_vs_matrix" in row:
                bad = {k: v for k, v in row["diff_vs_matrix"].items()
                       if (k.startswith("n_") and abs(v) > 1e-9) or
                          (not k.startswith("n_") and abs(v) > 0.01)}
                if bad:
                    print("  DIFF", bad)
    for ex in exchanges:
        ex_rows = [r for r in results if r["exchange"] == ex]
        if ex_rows:
            print(f"== {ex} total_net_pnl over {len(ex_rows)} slices: "
                  f"{sum(r['total_net_pnl'] for r in ex_rows):.2f}")
    if args.out:
        Path(args.out).write_text(json.dumps(results, indent=2, default=str), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
