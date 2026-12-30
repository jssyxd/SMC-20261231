#!/usr/bin/env python3
"""NautilusTrader matrix backtest driver for smc_matrix_v5 (SPEC_V5.md).

Usage:
    python -m nautilus_engine.run_nautilus_matrix --exchange okx --workers 4
    python -m nautilus_engine.run_nautilus_matrix --exchange both --workers 4
    python -m nautilus_engine.run_nautilus_matrix --exchange okx --slice 2026-09-15_2026-09-30 --session us_open --timeframe 60m
    python -m nautilus_engine.run_nautilus_matrix --exchange okx --configs "us_open:BTC+ETH:70:60m:long_short:m1_existing"

Outputs (SPEC_V5 section 5):
    results/nautilus/{exchange}/summary_{exchange}.parquet   (8,064 rows)
    results/nautilus/{exchange}/trades/{slice}.parquet
    results/nautilus/{exchange}/provenance_{exchange}.json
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
    "exchange", "engine", "slice", "session", "universe", "min_score", "timeframe",
    "direction", "entry_mode", "n_bars", "n_signals", "n_orders", "n_fills",
    "n_trades_closed", "n_open_positions", "gross_pnl", "fees", "net_pnl_realized",
    "final_equity", "total_net_pnl", "return_pct", "max_drawdown_pct", "win_rate",
    "profit_factor", "sharpe_annualized", "data_start_utc", "data_end_utc",
    "rows_consumed_strategy", "rows_consumed_fine",
]

TRADE_COLS = [
    "slice", "session", "universe", "min_score", "timeframe", "direction", "entry_mode",
    "symbol", "side", "qty", "entry_ts", "exit_ts", "entry_px", "exit_px", "gross_pnl",
    "fees", "net_pnl", "reason",
]

SORT_KEYS = ["slice", "session", "universe", "min_score", "timeframe", "direction", "entry_mode"]


# ---------------------------------------------------------------------------
# data governance gate (SPEC_V4 section 6.1)
# ---------------------------------------------------------------------------
def check_gate():
    """Validate the governed v4 manifest + fine refs + session warmup audit."""
    problems = []
    root = Path(C.GOV_ROOT)
    mp_path = root / "manifest.json"
    if not mp_path.is_file():
        return False, [f"missing manifest: {mp_path}"]
    man = json.loads(mp_path.read_text(encoding="utf-8"))
    ds = man.get("datasets", {})
    strat_keys = [
        f"{ex}/{sym}/{tf}"
        for ex, syms in C.EXCHANGE_SYMBOLS.items()
        for sym in syms
        for tf in [C.BASE_TF] + C.TFS
    ]
    for k in strat_keys:
        rec = ds.get(k)
        if rec is None:
            problems.append(f"missing dataset {k}")
        elif rec.get("governance_status") != "PASS":
            problems.append(f"dataset {k} status {rec.get('governance_status')}")
    fr = man.get("fine_ref_v3", {})
    for ex, syms in C.EXCHANGE_SYMBOLS.items():
        for sym in syms:
            k = f"{ex}/{sym}/10s"
            rec = fr.get(k)
            if rec is None:
                problems.append(f"missing fine_ref_v3 {k}")
            elif rec.get("governance_status") != "PASS":
                problems.append(f"fine_ref {k} status {rec.get('governance_status')}")
    wa_path = root / "session_warmup_audit.json"
    if not wa_path.is_file():
        problems.append(f"missing {wa_path}")
    else:
        wa = json.loads(wa_path.read_text(encoding="utf-8"))
        entries = wa.get("entries", {})
        if wa.get("problems"):
            problems.append(f"session_warmup_audit problems: {wa['problems'][:5]}")
        for ex, syms in C.EXCHANGE_SYMBOLS.items():
            for sym in syms:
                for tf in C.TFS:
                    for sess in C.SESSIONS:
                        for sl_name, _, _ in C.SLICES:
                            k = f"{ex}/{sym}/{tf}/{sess}/{sl_name}"
                            e = entries.get(k)
                            if e is None:
                                problems.append(f"missing warmup entry {k}")
                            elif e.get("warmup_bars", 0) < C.WARMUP_BARS or e.get("slice_bars", 0) <= 0:
                                problems.append(f"warmup entry {k} = {e}")
    return (len(problems) == 0), problems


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
    """Parse one --configs item: 'session:universe:min_score:timeframe:direction:entry_mode' or key=value."""
    out = {}
    keys = ["session", "universe", "min_score", "timeframe", "direction", "entry_mode"]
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
    import hashlib as _h

    parts = sorted(
        f"{c['session']}|{c['universe']}|{c['min_score']}|{c['timeframe']}|{c['direction']}|{c['entry_mode']}"
        for c in cfgs
    )
    return _h.sha256("\n".join(parts).encode("utf-8")).hexdigest()[:16]


def _sym_name(exchange, label):
    for s in C.EXCHANGE_SYMBOLS[exchange]:
        if C.SYMBOL_LABEL[s] == label:
            return s
    raise KeyError(label)


# ---------------------------------------------------------------------------
# worker
# ---------------------------------------------------------------------------
def run_job(job):
    """Execute one (exchange, slice, session, tf) job (192 configs). Returns status dict."""
    exchange, slice_name, session, tf, cfgs = job
    pdir = PARTIALS / exchange / slice_name
    stem = f"{session}__{tf}"
    spath = pdir / f"{stem}.summary.parquet"
    tpath = pdir / f"{stem}.trades.parquet"
    mpath = pdir / f"{stem}.meta.json"

    if spath.exists() and mpath.exists():
        try:
            prev = json.loads(mpath.read_text(encoding="utf-8"))
        except Exception:
            prev = {}
        if prev.get("config_key") == config_key(cfgs):
            return dict(exchange=exchange, slice=slice_name, session=session, tf=tf,
                        skipped=True, n_configs=len(cfgs), elapsed=0.0)

    slice_def = dict((n, (s, e)) for n, s, e in C.SLICES)[slice_name]
    t0 = time.time()
    need_fine = any(c["entry_mode"] in C.FINE_MODES for c in cfgs)
    ctx = build_context(exchange, slice_name, session, tf, slice_def[0], slice_def[1],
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
        exchange=exchange, slice=slice_name, session=session, tf=tf, n_configs=len(cfgs),
        config_key=config_key(cfgs),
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
    return dict(exchange=exchange, slice=slice_name, session=session, tf=tf, skipped=False,
                n_configs=len(cfgs), elapsed=time.time() - t0)


# ---------------------------------------------------------------------------
# orchestration
# ---------------------------------------------------------------------------
def build_jobs(exchange, slices, session_filter=None, tf_filter=None, filters=None):
    jobs = []
    for slice_name, _, _ in slices:
        cfgs = []
        for cfg in C.iter_matrix():
            if session_filter and cfg["session"] != session_filter:
                continue
            if tf_filter and cfg["timeframe"] != tf_filter:
                continue
            if filters and not any(matches(cfg, f) for f in filters):
                continue
            cfgs.append(cfg)
        for session in C.SESSIONS:
            if session_filter and session != session_filter:
                continue
            for tf in C.TFS:
                if tf_filter and tf != tf_filter:
                    continue
                sub = [c for c in cfgs if c["session"] == session and c["timeframe"] == tf]
                if sub:
                    jobs.append((exchange, slice_name, session, tf, sub))
    return jobs


def merge_exchange(exchange, slices, session_filter=None, tf_filter=None):
    """Merge partials into the final summary / trades / provenance artefacts."""
    ex_dir = RESULTS / exchange
    ex_dir.mkdir(parents=True, exist_ok=True)
    sessions = [session_filter] if session_filter else C.SESSIONS
    tfs = [tf_filter] if tf_filter else C.TFS

    frames = []
    for slice_name, _, _ in slices:
        pdir = PARTIALS / exchange / slice_name
        for session in sessions:
            for tf in tfs:
                p = pdir / f"{session}__{tf}.summary.parquet"
                if p.exists():
                    frames.append(pd.read_parquet(p))
    if not frames:
        return None
    sdf = pd.concat(frames, ignore_index=True)
    sdf = sdf[SUMMARY_COLS].sort_values(SORT_KEYS).reset_index(drop=True)
    atomic_write_parquet(sdf, ex_dir / f"summary_{exchange}.parquet")

    tdir = ex_dir / "trades"
    tdir.mkdir(parents=True, exist_ok=True)
    for slice_name, _, _ in slices:
        tframes = []
        for session in sessions:
            for tf in tfs:
                p = PARTIALS / exchange / slice_name / f"{session}__{tf}.trades.parquet"
                if p.exists():
                    t = pd.read_parquet(p)
                    if len(t):
                        tframes.append(t)
        if tframes:
            tdf = pd.concat(tframes, ignore_index=True)[TRADE_COLS]
        else:
            tdf = pd.DataFrame(columns=TRADE_COLS)
        atomic_write_parquet(tdf, tdir / f"{slice_name}.parquet")

    # ---- provenance -------------------------------------------------
    manifest_path = Path(C.GOV_ROOT) / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    mds = manifest.get("datasets", {})
    mfine = manifest.get("fine_ref_v3", {})

    fed = {}
    consumed_s = {}
    consumed_f = {}
    windows = {}
    for slice_name, _, _ in slices:
        for session in sessions:
            for tf in tfs:
                mp_ = PARTIALS / exchange / slice_name / f"{session}__{tf}.meta.json"
                if not mp_.exists():
                    continue
                meta = json.loads(mp_.read_text(encoding="utf-8"))
                for k, v in meta["strategy_rows_fed"].items():
                    fed.setdefault(k, {})[f"{slice_name}|{session}|strategy"] = v
                for k, v in meta["fine_rows_fed"].items():
                    fed.setdefault(k, {})[f"{slice_name}|{session}|fine"] = v
                for k, v in meta["strategy_rows_consumed"].items():
                    consumed_s[k] = consumed_s.get(k, 0) + v
                for k, v in meta["fine_rows_consumed"].items():
                    consumed_f[k] = consumed_f.get(k, 0) + v
                w = windows.setdefault(slice_name, [meta["data_start_utc"], meta["data_end_utc"]])
                if meta["data_start_utc"] < w[0]:
                    w[0] = meta["data_start_utc"]
                if meta["data_end_utc"] > w[1]:
                    w[1] = meta["data_end_utc"]

    strat_keys = sorted(
        k for k in mds if k.startswith(exchange + "/") and k.split("/")[2] in C.TFS
    )
    fine_keys = sorted(k for k in mfine if k.startswith(exchange + "/"))
    datasets = []
    for key in strat_keys + fine_keys:
        is_fine = key.endswith("/10s")
        rec = (mfine if is_fine else mds).get(key) or {}
        ex, sym, tfk = key.split("/")
        entry = {
            "dataset_key": key,
            "key": key,
            "path": C.fine_path(ex, sym) if is_fine else C.gov_path(ex, sym, tfk),
            "manifest_path": rec.get("path"),
            "sha256": rec.get("sha256"),
            "manifest_sha256": rec.get("sha256"),
            "rows": rec.get("rows"),
            "manifest_rows": rec.get("rows"),
            "governance_status": rec.get("governance_status"),
            "start_utc": rec.get("start_utc"),
            "end_utc": rec.get("end_utc"),
            "rows_fed_per_slice": fed.get(key, {}),
            "rows_consumed_strategy": int(consumed_s.get(key, 0)),
            "rows_consumed_fine": int(consumed_f.get(key, 0)),
        }
        datasets.append(entry)

    prov = {
        "exchange": exchange,
        "engine": "nautilus",
        "spec": "SPEC_V5.md section 5",
        "manifest_path": str(manifest_path),
        "manifest_created_at_utc": manifest.get("created_at_utc"),
        "manifest_dataset_count": len(mds),
        "sessions": sessions,
        "slices": [s[0] for s in slices],
        "slice_windows": windows,
        "datasets": datasets,
    }
    atomic_write_json(prov, ex_dir / f"provenance_{exchange}.json")
    return sdf


def main(argv=None):
    ap = argparse.ArgumentParser(description="NautilusTrader smc_matrix_v5 matrix backtest")
    ap.add_argument("--exchange", default="both", choices=["okx", "bybit", "both"])
    ap.add_argument("--workers", type=int, default=4, help="process pool size (max 4)")
    ap.add_argument("--slice", default=None, help="single slice name")
    ap.add_argument("--session", default=None, choices=["us_open", "us_closed"])
    ap.add_argument("--timeframe", default=None, help="restrict to one strategy timeframe")
    ap.add_argument("--configs", default=None,
                    help="comma separated config filter(s) for smoke runs")
    args = ap.parse_args(argv)

    gate_ok, gate_problems = check_gate()
    if not gate_ok:
        print("[gate] DATA GATE FAILED (SPEC_V5 6.1):", flush=True)
        for p in gate_problems[:20]:
            print("  -", p, flush=True)
        return 2
    print("[gate] manifest PASS: 18 strategy datasets + 6 5m base, 6 fine refs, warmup audit ok", flush=True)

    workers = max(1, min(int(args.workers), 4))
    slices = C.SLICES
    if args.slice:
        slices = [s for s in C.SLICES if s[0] == args.slice]
        if not slices:
            raise SystemExit(f"unknown slice: {args.slice}")
    filters = None
    if args.configs:
        filters = [parse_config_filter(x.strip()) for x in args.configs.split(",") if x.strip()]

    exchanges = ["okx", "bybit"] if args.exchange == "both" else [args.exchange]

    t_all = time.time()
    for exchange in exchanges:
        jobs = build_jobs(exchange, slices, session_filter=args.session,
                          tf_filter=args.timeframe, filters=filters)
        print(f"[{exchange}] {len(jobs)} job(s), "
              f"{sum(len(j[4]) for j in jobs)} config(s) to run", flush=True)
        if jobs:
            if workers == 1:
                for j in jobs:
                    st = run_job(j)
                    print(f"  {st['slice']} {st['session']} {st['tf']}: {st['n_configs']} cfg "
                          f"{'SKIP' if st['skipped'] else 'done'} in {st['elapsed']:.1f}s",
                          flush=True)
            else:
                ctxmp = mp.get_context("spawn")
                with ctxmp.Pool(processes=workers) as pool:
                    for st in pool.imap_unordered(run_job, jobs):
                        print(f"  {st['exchange']} {st['slice']} {st['session']} {st['tf']}: "
                              f"{st['n_configs']} cfg "
                              f"{'SKIP' if st['skipped'] else 'done'} in {st['elapsed']:.1f}s",
                              flush=True)
        sdf = merge_exchange(exchange, slices, session_filter=args.session,
                             tf_filter=args.timeframe)
        if sdf is not None:
            print(f"[{exchange}] summary rows: {len(sdf)}", flush=True)
    print(f"total elapsed: {time.time() - t_all:.1f}s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
