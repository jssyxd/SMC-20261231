#!/usr/bin/env python3
"""NautilusTrader matrix backtest driver for smc_matrix_v6 (SPEC_V6.md).

Usage:
    python -m nautilus_engine.run_nautilus_matrix --exchange both --workers 4
    python -m nautilus_engine.run_nautilus_matrix --exchange okx --slice 2026-09-15_2026-09-30 --cell 1m:sl250
    python -m nautilus_engine.run_nautilus_matrix --exchange okx --configs "BTC+ETH:70:60m:base:long_short:m1_existing"

Outputs (SPEC_V6 section 5):
    results/nautilus/{exchange}/summary_{exchange}.parquet   (17,472 rows)
    results/nautilus/{exchange}/trades/{slice}.parquet
    results/nautilus/{exchange}/provenance_{exchange}.json   (33 datasets)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import multiprocessing as mp
import os
import sys
import time
from pathlib import Path

import pandas as pd

if __package__ in (None, ""):  # allow `python run_nautilus_matrix.py`
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    __package__ = "nautilus_engine"

from . import contract as C
from .runner import build_context, run_config

BASE = Path(__file__).resolve().parents[1]
RESULTS = BASE / "results" / "nautilus"
PARTIALS = RESULTS / "_partials"

SUMMARY_COLS = [
    "exchange", "engine", "slice", "universe", "min_score", "timeframe", "sl_variant",
    "direction", "entry_mode", "n_bars", "n_signals", "n_orders", "n_fills",
    "n_trades_closed", "n_open_positions", "gross_pnl", "fees", "net_pnl_realized",
    "final_equity", "total_net_pnl", "return_pct", "max_drawdown_pct", "win_rate",
    "profit_factor", "sharpe_annualized", "data_start_utc", "data_end_utc",
    "rows_consumed_strategy", "rows_consumed_fine",
]

TRADE_COLS = [
    "slice", "universe", "min_score", "timeframe", "sl_variant", "direction", "entry_mode",
    "symbol", "side", "qty", "entry_ts", "exit_ts", "entry_px", "exit_px", "gross_pnl",
    "fees", "net_pnl", "reason",
]

SORT_KEYS = ["slice", "universe", "min_score", "timeframe", "sl_variant", "direction", "entry_mode"]
TRADE_SORT_KEYS = SORT_KEYS + ["symbol", "entry_ts", "exit_ts"]

CONFIGS_PER_CELL = len(C.UNIVERSES) * len(C.SCORES) * len(C.DIRECTIONS) * len(C.ENTRY_MODES)  # 192
ROWS_PER_EXCHANGE = len(C.SLICES) * len(C.CELLS) * CONFIGS_PER_CELL  # 17,472


# ---------------------------------------------------------------------------
# data governance gate (SPEC_V6 section 6.1)
# ---------------------------------------------------------------------------
def _manifest_maps():
    root = Path(C.GOV_ROOT)
    man = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    ds = {}
    for rec in man.get("datasets", []):
        ds[f"{rec['exchange']}/{rec['symbol']}/{rec['tf']}"] = rec
    fr = {}
    for rec in man.get("fine_ref_v3", []):
        fr[f"{rec['exchange']}/{rec['symbol']}/10s"] = rec
    return man, ds, fr


def check_gate():
    """Validate the governed v6 manifest + fine refs + all-day warmup audit."""
    problems = []
    root = Path(C.GOV_ROOT)
    mp_path = root / "manifest.json"
    if not mp_path.is_file():
        return False, [f"missing manifest: {mp_path}"], {}
    man, ds, fr = _manifest_maps()
    if man.get("overall_status") != "PASS":
        problems.append(f"manifest overall_status={man.get('overall_status')}")
    if int(man.get("warmup_failures", -1)) != 0:
        problems.append(f"manifest warmup_failures={man.get('warmup_failures')}")
    strat_keys = [
        f"{ex}/{sym}/{tf}"
        for ex, syms in C.EXCHANGE_SYMBOLS.items()
        for sym in syms
        for tf in C.GOV_TFS
    ]
    if len(strat_keys) != 60:
        problems.append(f"expected 60 strategy datasets, listed {len(strat_keys)}")
    for k in strat_keys:
        rec = ds.get(k)
        if rec is None:
            problems.append(f"missing dataset {k}")
        elif rec.get("governance_status") != "PASS":
            problems.append(f"dataset {k} status {rec.get('governance_status')}")
    fine_keys = [
        f"{ex}/{sym}/10s" for ex, syms in C.EXCHANGE_SYMBOLS.items() for sym in syms
    ]
    if len(fine_keys) != 6:
        problems.append(f"expected 6 fine refs, listed {len(fine_keys)}")
    for k in fine_keys:
        rec = fr.get(k)
        if rec is None:
            problems.append(f"missing fine_ref_v3 {k}")
        elif rec.get("governance_status") != "PASS":
            problems.append(f"fine_ref {k} status {rec.get('governance_status')}")
    wa_path = root / "warmup_audit.json"
    if not wa_path.is_file():
        problems.append(f"missing {wa_path}")
    else:
        wa = json.loads(wa_path.read_text(encoding="utf-8"))
        n_entries = 0
        for ex, syms in C.EXCHANGE_SYMBOLS.items():
            for sym in syms:
                for tf in C.GOV_TFS:
                    for sl_name, _, _ in C.SLICES:
                        k = f"{ex}/{sym}/{tf}/{sl_name}"
                        e = wa.get(k)
                        if e is None:
                            problems.append(f"missing warmup entry {k}")
                        else:
                            n_entries += 1
                            if e.get("warmup_bars", 0) < C.WARMUP_BARS or e.get("slice_bars", 0) <= 0:
                                problems.append(f"warmup entry {k} = {e}")
        if n_entries != len(wa):
            problems.append(f"warmup audit entry count {len(wa)} != {n_entries}")
    info = dict(datasets=len(ds), fine_refs=len(fr), warmup_entries=420)
    return (len(problems) == 0), problems, info


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def atomic_write_parquet(df: pd.DataFrame, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    df.to_parquet(tmp, index=False)
    os.replace(tmp, path)


def atomic_write_json(obj, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, default=str), encoding="utf-8")
    os.replace(tmp, path)


def parse_config_filter(spec: str):
    """Parse one --configs item:
    'universe:min_score:timeframe:sl_variant:direction:entry_mode' or key=value."""
    out = {}
    keys = ["universe", "min_score", "timeframe", "sl_variant", "direction", "entry_mode"]
    if ":" in spec:
        parts = spec.split(":")
        if len(parts) > len(keys):
            raise ValueError(f"bad --configs spec: {spec}")
        for k, v in zip(keys, parts):
            if v and v != "-":
                out[k] = int(v) if k == "min_score" else v
        return out
    if "=" in spec:
        k, v = spec.split("=", 1)
        k = k.strip()
        if k not in keys:
            raise ValueError(f"bad --configs key: {k}")
        out[k] = int(v) if k == "min_score" else v
        return out
    out["min_score"] = int(spec)
    return out


def matches(cfg, filt):
    for k, v in filt.items():
        if cfg[k] != v:
            return False
    return True


def config_key(cfgs):
    parts = sorted(
        f"{c['universe']}|{c['min_score']}|{c['timeframe']}|{c['sl_variant']}|{c['direction']}|{c['entry_mode']}"
        for c in cfgs
    )
    return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()[:16]


def _sym_name(exchange, label):
    for s in C.EXCHANGE_SYMBOLS[exchange]:
        if C.SYMBOL_LABEL[s] == label:
            return s
    raise KeyError(label)


# ---------------------------------------------------------------------------
# worker
# ---------------------------------------------------------------------------
def run_job(job):
    """Execute one (exchange, slice, tf, sl_variant) job (192 configs)."""
    exchange, slice_name, tf, slv, cfgs = job
    pdir = PARTIALS / exchange / slice_name
    stem = f"{tf}__{slv}"
    spath = pdir / f"{stem}.summary.parquet"
    tpath = pdir / f"{stem}.trades.parquet"
    mpath = pdir / f"{stem}.meta.json"

    if spath.exists() and mpath.exists() and tpath.exists():
        try:
            prev = json.loads(mpath.read_text(encoding="utf-8"))
        except Exception:
            prev = {}
        if prev.get("config_key") == config_key(cfgs) and int(prev.get("n_configs", -1)) == len(cfgs):
            return dict(exchange=exchange, slice=slice_name, tf=tf, sl_variant=slv,
                        skipped=True, n_configs=len(cfgs), elapsed=0.0)

    slice_def = dict((n, (s, e)) for n, s, e in C.SLICES)[slice_name]
    t0 = time.time()
    need_fine = any(c["entry_mode"] in C.FINE_MODES for c in cfgs)
    ctx = build_context(exchange, slice_name, tf, slice_def[0], slice_def[1],
                        need_fine=need_fine)

    rows = []
    trades = []
    strat_consumed = {}
    fine_consumed = {}
    for cfg in cfgs:
        row, rep = run_config(ctx, cfg)
        rows.append(row)
        for t in rep["trades"]:
            trades.append({k: t[k] for k in TRADE_COLS})
        labels = C.UNIVERSE_SYMBOLS[cfg["universe"]]
        for lab in labels:
            key = f"{exchange}/{_sym_name(exchange, lab)}/{tf}"
            strat_consumed[key] = strat_consumed.get(key, 0) + ctx.rows_strategy[lab]
            if cfg["entry_mode"] in C.FINE_MODES and ctx.fine.get(lab) is not None:
                fkey = f"{exchange}/{_sym_name(exchange, lab)}/{C.FINE_TF}"
                fine_consumed[fkey] = fine_consumed.get(fkey, 0) + ctx.rows_fine[lab]

    sdf = pd.DataFrame(rows, columns=SUMMARY_COLS)
    tdf = pd.DataFrame(trades, columns=TRADE_COLS) if trades else pd.DataFrame(columns=TRADE_COLS)
    atomic_write_parquet(tdf, tpath)
    atomic_write_parquet(sdf, spath)

    meta = dict(
        exchange=exchange, slice=slice_name, tf=tf, sl_variant=slv,
        n_configs=len(cfgs), config_key=config_key(cfgs),
        elapsed=time.time() - t0,
        strategy_rows_fed={f"{exchange}/{_sym_name(exchange, l)}/{tf}": ctx.rows_strategy[l]
                           for l in ctx.labels},
        fine_rows_fed={f"{exchange}/{_sym_name(exchange, l)}/{C.FINE_TF}": ctx.rows_fine[l]
                       for l in ctx.labels} if need_fine else {},
        strategy_rows_consumed=strat_consumed,
        fine_rows_consumed=fine_consumed,
        data_start_utc=str(pd.Timestamp(ctx.data_start_ms, unit="ms", tz="UTC")),
        data_end_utc=str(pd.Timestamp(ctx.data_end_ms, unit="ms", tz="UTC")),
    )
    atomic_write_json(meta, mpath)
    return dict(exchange=exchange, slice=slice_name, tf=tf, sl_variant=slv, skipped=False,
                n_configs=len(cfgs), elapsed=time.time() - t0)


# ---------------------------------------------------------------------------
# orchestration
# ---------------------------------------------------------------------------
def build_jobs(exchange, slices, cell_filter=None, filters=None):
    jobs = []
    cells = list(C.CELLS)
    if cell_filter:
        cells = [c for c in cells if c in cell_filter]
    for slice_name, _, _ in slices:
        for tf, slv in cells:
            cfgs = [
                cfg for cfg in C.iter_matrix([(tf, slv)])
                if (not filters or any(matches(cfg, f) for f in filters))
            ]
            if cfgs:
                jobs.append((exchange, slice_name, tf, slv, cfgs))
    # Longest-processing-time-first: heavy short-timeframe jobs start early.
    jobs.sort(key=lambda j: (C.TF_MS[j[2]], len(j[4])))
    return jobs


def merge_exchange(exchange, slices, require_complete=True):
    """Merge partials into the final summary / trades / provenance artefacts."""
    ex_dir = RESULTS / exchange
    ex_dir.mkdir(parents=True, exist_ok=True)

    parts = []
    missing = []
    for slice_name, _, _ in slices:
        pdir = PARTIALS / exchange / slice_name
        for tf, slv in C.CELLS:
            p = pdir / f"{tf}__{slv}.summary.parquet"
            if p.exists():
                parts.append(p)
            else:
                missing.append((slice_name, tf, slv))
    if missing and require_complete:
        raise RuntimeError(f"[{exchange}] missing {len(missing)} partials, e.g. {missing[:5]}")
    if not parts:
        return None
    frames = [pd.read_parquet(p) for p in parts]
    sdf = pd.concat(frames, ignore_index=True)
    sdf = sdf[SUMMARY_COLS].drop_duplicates(subset=SUMMARY_COLS[:9], keep="last")
    sdf = sdf.sort_values(SORT_KEYS).reset_index(drop=True)
    if require_complete and len(sdf) != ROWS_PER_EXCHANGE:
        raise RuntimeError(f"[{exchange}] summary rows {len(sdf)} != {ROWS_PER_EXCHANGE}")
    atomic_write_parquet(sdf, ex_dir / f"summary_{exchange}.parquet")

    tdir = ex_dir / "trades"
    tdir.mkdir(parents=True, exist_ok=True)
    for slice_name, _, _ in slices:
        tframes = []
        for tf, slv in C.CELLS:
            p = PARTIALS / exchange / slice_name / f"{tf}__{slv}.trades.parquet"
            if p.exists():
                t = pd.read_parquet(p)
                if len(t):
                    tframes.append(t)
        if tframes:
            tdf = pd.concat(tframes, ignore_index=True)[TRADE_COLS]
            tdf = tdf.sort_values(TRADE_SORT_KEYS).reset_index(drop=True)
        else:
            tdf = pd.DataFrame(columns=TRADE_COLS)
        atomic_write_parquet(tdf, tdir / f"{slice_name}.parquet")

    # ---- provenance (33 entries/exchange: 30 strategy + 3 fine) --------
    manifest_path = Path(C.GOV_ROOT) / "manifest.json"
    man, mds, mfine = _manifest_maps()

    fed_s = {}
    fed_f = {}
    consumed_s = {}
    consumed_f = {}
    consumed_s_ps = {}
    consumed_f_ps = {}
    fed_15m = {}
    consumed_15m = {}
    consumed_15m_ps = {}
    windows = {}
    for slice_name, _, _ in slices:
        pdir = PARTIALS / exchange / slice_name
        for tf, slv in C.CELLS:
            mp_ = pdir / f"{tf}__{slv}.meta.json"
            if not mp_.exists():
                continue
            meta = json.loads(mp_.read_text(encoding="utf-8"))
            for k, v in meta["strategy_rows_fed"].items():
                if k.endswith("/15m"):
                    fed_15m.setdefault(k, {})[slice_name] = v
                else:
                    fed_s.setdefault(k, {})[slice_name] = v
            for k, v in meta["fine_rows_fed"].items():
                fed_f.setdefault(k, {})[slice_name] = v
            for k, v in meta["strategy_rows_consumed"].items():
                if k.endswith("/15m"):
                    consumed_15m[k] = consumed_15m.get(k, 0) + v
                    consumed_15m_ps.setdefault(k, {})[slice_name] = \
                        consumed_15m_ps.setdefault(k, {}).get(slice_name, 0) + v
                else:
                    consumed_s[k] = consumed_s.get(k, 0) + v
                    consumed_s_ps.setdefault(k, {})[slice_name] = \
                        consumed_s_ps.setdefault(k, {}).get(slice_name, 0) + v
            for k, v in meta["fine_rows_consumed"].items():
                consumed_f[k] = consumed_f.get(k, 0) + v
                consumed_f_ps.setdefault(k, {})[slice_name] = \
                    consumed_f_ps.setdefault(k, {}).get(slice_name, 0) + v
            w = windows.setdefault(slice_name, [meta["data_start_utc"], meta["data_end_utc"]])
            if meta["data_start_utc"] < w[0]:
                w[0] = meta["data_start_utc"]
            if meta["data_end_utc"] > w[1]:
                w[1] = meta["data_end_utc"]

    strat_keys = sorted(
        k for k in mds if k.startswith(exchange + "/") and k.split("/")[2] in C.GOV_TFS
    )
    fine_keys = sorted(k for k in mfine if k.startswith(exchange + "/"))
    datasets = []
    for key in strat_keys:
        rec = mds.get(key) or {}
        ex, sym, tfk = key.split("/")
        datasets.append({
            "dataset_key": key,
            "key": key,
            "path": C.gov_path(ex, sym, tfk),
            "manifest_path": rec.get("path"),
            "sha256": rec.get("sha256"),
            "manifest_sha256": rec.get("sha256"),
            "rows": rec.get("rows"),
            "manifest_rows": rec.get("rows"),
            "governance_status": rec.get("governance_status"),
            "rows_fed_per_slice": fed_s.get(key, {}),
            "rows_consumed_strategy": int(consumed_s.get(key, 0)),
            "rows_consumed_strategy_per_slice": consumed_s_ps.get(key, {}),
            "rows_consumed_fine": 0,
        })
    for key in fine_keys:
        rec = mfine.get(key) or {}
        ex, sym, _tfk = key.split("/")
        datasets.append({
            "dataset_key": key,
            "key": key,
            "path": C.fine_path(ex, sym),
            "manifest_path": rec.get("path"),
            "sha256": rec.get("sha256"),
            "manifest_sha256": rec.get("sha256"),
            "rows": rec.get("rows"),
            "manifest_rows": rec.get("rows"),
            "governance_status": rec.get("governance_status"),
            "rows_fed_per_slice": fed_f.get(key, {}),
            "rows_consumed_strategy": 0,
            "rows_consumed_fine": int(consumed_f.get(key, 0)),
            "rows_consumed_fine_per_slice": consumed_f_ps.get(key, {}),
        })

    # 15m cell (Arm A) is composed in-engine from governed v6 5m; it consumes
    # the governed 5m dataset but has no separate governed manifest entry.
    derived = {}
    for sym in C.EXCHANGE_SYMBOLS[exchange]:
        dkey = f"{exchange}/{sym}/15m"
        skey5 = f"{exchange}/{sym}/5m"
        src_rows = mds.get(skey5, {}).get("rows")
        derived[dkey] = {
            "timeframe": "15m",
            "sl_variant": "sl250",
            "source_dataset_key": skey5,
            "rule": "UTC epoch-aligned 3x5m full buckets only (SPEC_V6 section 1)",
            "source_rows": src_rows,
            "derived_rows": int(src_rows) // 3 if src_rows is not None else None,
            "rows_fed_per_slice": fed_15m.get(dkey, {}),
            "rows_consumed_strategy": int(consumed_15m.get(dkey, 0)),
            "rows_consumed_strategy_per_slice": consumed_15m_ps.get(dkey, {}),
        }

    prov = {
        "exchange": exchange,
        "engine": "nautilus",
        "spec": "SPEC_V6.md section 5",
        "manifest_path": str(manifest_path),
        "manifest_created_utc": man.get("created_utc"),
        "manifest_dataset_count": len(mds),
        "slices": [s[0] for s in slices],
        "slice_windows": windows,
        "datasets": datasets,
        "derived_timeframes": derived,
    }
    atomic_write_json(prov, ex_dir / f"provenance_{exchange}.json")
    return sdf


def main(argv=None):
    ap = argparse.ArgumentParser(description="NautilusTrader smc_matrix_v6 matrix backtest")
    ap.add_argument("--exchange", default="both", choices=["okx", "bybit", "both"])
    ap.add_argument("--workers", type=int, default=4, help="process pool size (max 6)")
    ap.add_argument("--slice", default=None, help="single slice name")
    ap.add_argument("--cell", action="append", default=None,
                    help="restrict to cell 'tf:sl_variant' (repeatable)")
    ap.add_argument("--timeframe", default=None, help="restrict to one timeframe")
    ap.add_argument("--sl-variant", default=None, choices=["base", "sl250"])
    ap.add_argument("--configs", default=None,
                    help="comma separated config filter(s) for smoke runs")
    args = ap.parse_args(argv)

    gate_ok, gate_problems, gate_info = check_gate()
    if not gate_ok:
        print("[gate] DATA GATE FAILED (SPEC_V6 6.1):", flush=True)
        for p in gate_problems[:20]:
            print("  -", p, flush=True)
        return 2
    print(f"[gate] manifest PASS: {gate_info['datasets']} strategy datasets, "
          f"{gate_info['fine_refs']} fine refs, warmup audit ok", flush=True)

    workers = max(1, min(int(args.workers), 6))
    slices = C.SLICES
    if args.slice:
        slices = [s for s in C.SLICES if s[0] == args.slice]
        if not slices:
            raise SystemExit(f"unknown slice: {args.slice}")
    cell_filter = None
    if args.cell:
        cell_filter = set()
        for spec in args.cell:
            tf, slv = spec.split(":")
            cell = (tf, slv)
            if cell not in C.CELL_SET:
                raise SystemExit(f"unknown cell: {spec}")
            cell_filter.add(cell)
    if args.timeframe:
        cell_filter = {c for c in (cell_filter or C.CELL_SET) if c[0] == args.timeframe}
    if args.sl_variant:
        cell_filter = {c for c in (cell_filter or C.CELL_SET) if c[1] == args.sl_variant}
    if cell_filter is not None and not cell_filter:
        raise SystemExit("cell filter selects no cells")
    filters = None
    if args.configs:
        filters = [parse_config_filter(x.strip()) for x in args.configs.split(",") if x.strip()]
    restricted = bool(args.slice or cell_filter is not None or filters)

    exchanges = ["okx", "bybit"] if args.exchange == "both" else [args.exchange]

    t_all = time.time()
    for exchange in exchanges:
        jobs = build_jobs(exchange, slices, cell_filter=cell_filter, filters=filters)
        print(f"[{exchange}] {len(jobs)} job(s), "
              f"{sum(len(j[4]) for j in jobs)} config(s) to run", flush=True)
        if jobs:
            if workers == 1:
                for j in jobs:
                    st = run_job(j)
                    print(f"  {st['slice']} {st['tf']} {st['sl_variant']}: {st['n_configs']} cfg "
                          f"{'SKIP' if st['skipped'] else 'done'} in {st['elapsed']:.1f}s",
                          flush=True)
            else:
                ctxmp = mp.get_context("spawn")
                with ctxmp.Pool(processes=workers) as pool:
                    for st in pool.imap_unordered(run_job, jobs):
                        print(f"  {st['exchange']} {st['slice']} {st['tf']} {st['sl_variant']}: "
                              f"{st['n_configs']} cfg "
                              f"{'SKIP' if st['skipped'] else 'done'} in {st['elapsed']:.1f}s",
                              flush=True)
        if restricted:
            print(f"[{exchange}] restricted run: skipping final merge", flush=True)
        else:
            sdf = merge_exchange(exchange, slices, require_complete=True)
            if sdf is not None:
                print(f"[{exchange}] summary rows: {len(sdf)}, "
                      f"provenance datasets: 33", flush=True)
    print(f"total elapsed: {time.time() - t_all:.1f}s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
