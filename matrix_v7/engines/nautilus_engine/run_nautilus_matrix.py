#!/usr/bin/env python3
"""NautilusTrader matrix backtest driver for smc_10m_longhist_v7 (SPEC_V7.md).

Usage:
    python -m nautilus_engine.run_nautilus_matrix --exchange all --workers 8
    python -m nautilus_engine.run_nautilus_matrix --exchange okx --slice 2026-01-16_2026-02-01
    python -m nautilus_engine.run_nautilus_matrix --exchange binance_um --workers 8

Outputs (SPEC_V7 section 6):
    results/nautilus/{venue}/summary_{venue}.parquet   (501 / 69 / 69 rows)
    results/nautilus/{venue}/trades/{slice}.parquet
    results/nautilus/{venue}/provenance_{venue}.json   (4 entries: 2 10m + 2 5m)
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
import pyarrow.parquet as pq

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
TRADE_SORT_KEYS = ["min_score", "symbol", "entry_ts", "exit_ts"]


# ---------------------------------------------------------------------------
# data governance gate (SPEC_V7 section 3 / 7.1)
# ---------------------------------------------------------------------------
def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


def check_gate():
    """Validate the governed v7 manifest + 5m refs + audit + warmup audit.

    Enforced at runtime before any backtest; the driver refuses to run if any
    check fails. Also re-verifies on-disk row counts and sha256 of all six
    10m datasets and all six 5m sources against the manifest.
    """
    problems = []
    info = {}
    if not Path(C.MANIFEST_PATH).is_file():
        return False, [f"missing manifest: {C.MANIFEST_PATH}"], info
    man = C.manifest()
    if man.get("overall_status") != "PASS":
        problems.append(f"manifest overall_status={man.get('overall_status')}")
    if int(man.get("warmup_failures", -1)) != 0:
        problems.append(f"manifest warmup_failures={man.get('warmup_failures')}")

    # 6 10m datasets
    ds = man.get("datasets", [])
    exp_ds = {f"{v}/{C.symbol_for(v, l)}/10m" for v in C.VENUES for l in C.LABELS}
    got_ds = {f"{d['exchange']}/{d['symbol']}/{d['tf']}" for d in ds}
    if len(ds) != 6 or got_ds != exp_ds:
        problems.append(f"manifest datasets {len(ds)} keys={sorted(got_ds)}")
    for rec in ds:
        k = f"{rec['exchange']}/{rec['symbol']}/{rec['tf']}"
        if rec.get("governance_status") != "PASS":
            problems.append(f"dataset {k} status {rec.get('governance_status')}")
        p = Path(rec["path"])
        if not p.is_file():
            problems.append(f"dataset file missing {k}: {p}")
            continue
        rows = int(pq.read_metadata(p).num_rows)
        sha = _sha256(p)
        if rows != int(rec["rows"]):
            problems.append(f"dataset rows {k}: file={rows} manifest={rec['rows']}")
        if sha != rec["sha256"]:
            problems.append(f"dataset sha {k}: file={sha} manifest={rec['sha256']}")

    # 6 5m source refs
    fr = man.get("source_5m_refs", [])
    exp_fr = {f"{v}/{C.symbol_for(v, l)}/5m" for v in C.VENUES for l in C.LABELS}
    got_fr = {f"{d['exchange']}/{d['symbol']}/{d['tf']}" for d in fr}
    if len(fr) != 6 or got_fr != exp_fr:
        problems.append(f"source_5m_refs {len(fr)} keys={sorted(got_fr)}")
    for rec in fr:
        k = f"{rec['exchange']}/{rec['symbol']}/{rec['tf']}"
        if rec.get("governance_status") != "PASS":
            problems.append(f"5m ref {k} status {rec.get('governance_status')}")
        p = Path(rec["path"])
        if not p.is_file():
            problems.append(f"5m ref file missing {k}: {p}")
            continue
        rows = int(pq.read_metadata(p).num_rows)
        sha = _sha256(p)
        if rows != int(rec["rows"]):
            problems.append(f"5m ref rows {k}: file={rows} manifest={rec['rows']}")
        if sha != rec["sha256"]:
            problems.append(f"5m ref sha {k}: file={sha} manifest={rec['sha256']}")

    # audit report overall PASS
    ap = Path(C.AUDIT_PATH)
    if not ap.is_file():
        problems.append(f"missing {ap}")
    else:
        audit = json.loads(ap.read_text(encoding="utf-8"))
        if audit.get("overall_status") != "PASS":
            problems.append(f"audit overall_status={audit.get('overall_status')}")
        for k, rec in audit.get("datasets", {}).items():
            if rec.get("status") != "PASS":
                problems.append(f"audit dataset {k} status {rec.get('status')}")

    # warmup audit: 426/426 entries, warmup >= 200, slice > 0
    wp = Path(C.WARMUP_PATH)
    if not wp.is_file():
        problems.append(f"missing {wp}")
    else:
        wa = json.loads(wp.read_text(encoding="utf-8"))
        exp_wa = set()
        for v in C.VENUES:
            for l in C.LABELS:
                sym = C.symbol_for(v, l)
                for name, _, _ in C.slices_for(v):
                    exp_wa.add(f"{v}/{sym}/{name}")
        if len(wa) != len(exp_wa) or set(wa) != exp_wa:
            problems.append(f"warmup audit entries {len(wa)} vs expected {len(exp_wa)}; "
                            f"missing={len(exp_wa - set(wa))} extra={len(set(wa) - exp_wa)}")
        bad = [(k, e) for k, e in wa.items()
               if int(e.get("warmup_bars", 0)) < C.WARMUP_BARS or int(e.get("slice_bars", 0)) <= 0]
        if bad:
            problems.append(f"{len(bad)} warmup entries fail, e.g. {bad[:3]}")
        info["warmup_min_bars"] = int(min(e["warmup_bars"] for e in wa.values()))
        info["warmup_min_slice"] = int(min(e["slice_bars"] for e in wa.values()))

    info["datasets"] = len(ds)
    info["fine_refs"] = len(fr)
    info["warmup_entries"] = sum(len(C.slices_for(v)) for v in C.VENUES) * len(C.LABELS)
    info["slices"] = {v: len(C.slices_for(v)) for v in C.VENUES}
    info["expected_rows"] = {v: C.expected_rows(v) for v in C.VENUES}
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
    tmp = path.with_suffix(path.suffix + ".json.tmp")
    tmp.write_text(json.dumps(obj, indent=2, default=str), encoding="utf-8")
    os.replace(tmp, path)


# ---------------------------------------------------------------------------
# worker: one (venue, slice) job = 3 configs (min_score 90/95/100)
# ---------------------------------------------------------------------------
def run_job(job):
    """Execute one (venue, slice) job: 3 frozen configs share the context."""
    venue, slice_name = job
    pdir = PARTIALS / venue / slice_name
    spath = pdir / "summary.parquet"
    tpath = pdir / "trades.parquet"
    mpath = pdir / "meta.json"

    if spath.exists() and tpath.exists() and mpath.exists():
        try:
            prev = json.loads(mpath.read_text(encoding="utf-8"))
        except Exception:
            prev = {}
        if prev.get("scores") == C.SCORES and prev.get("signature") == "v7":
            return dict(exchange=venue, slice=slice_name, skipped=True, n_configs=len(C.SCORES),
                        elapsed=0.0)

    start_ms, end_ms = C.slice_bounds(venue, slice_name)
    t0 = time.time()
    ctx = build_context(venue, slice_name, start_ms, end_ms)

    rows = []
    trades = []
    for cfg in C.iter_configs():
        row, rep = run_config(ctx, cfg)
        rows.append(row)
        for t in rep["trades"]:
            trades.append({k: t[k] for k in TRADE_COLS})

    sdf = pd.DataFrame(rows, columns=SUMMARY_COLS)
    tdf = pd.DataFrame(trades, columns=TRADE_COLS) if trades else pd.DataFrame(columns=TRADE_COLS)
    atomic_write_parquet(tdf, tpath)
    atomic_write_parquet(sdf, spath)

    n_cfg = len(C.SCORES)
    strat_fed, fine_fed, strat_cons, fine_cons = {}, {}, {}, {}
    for lab in C.LABELS:
        sym = C.symbol_for(venue, lab)
        skey = f"{venue}/{sym}/{C.TIMEFRAME}"
        fkey = f"{venue}/{sym}/{C.FINE_TF}"
        strat_fed[skey] = int(ctx.rows_strategy[lab])
        fine_fed[fkey] = int(ctx.rows_fine[lab])
        strat_cons[skey] = int(ctx.rows_strategy[lab]) * n_cfg
        fine_cons[fkey] = int(ctx.rows_fine[lab]) * n_cfg

    meta = dict(
        exchange=venue, slice=slice_name, signature="v7", scores=list(C.SCORES),
        n_configs=n_cfg, elapsed=time.time() - t0,
        strategy_rows_fed=strat_fed,
        fine_rows_fed=fine_fed,
        strategy_rows_consumed=strat_cons,
        fine_rows_consumed=fine_cons,
        data_start_utc=str(pd.Timestamp(ctx.data_start_ms, unit="ms", tz="UTC")),
        data_end_utc=str(pd.Timestamp(ctx.data_end_ms, unit="ms", tz="UTC")),
    )
    atomic_write_json(meta, mpath)
    return dict(exchange=venue, slice=slice_name, skipped=False, n_configs=n_cfg,
                elapsed=time.time() - t0)


# ---------------------------------------------------------------------------
# orchestration + merge
# ---------------------------------------------------------------------------
def build_jobs(venue, slices):
    return [(venue, s[0]) for s in slices]


def _relpath(p: str) -> str:
    return p.replace("\\", "/")


def merge_venue(venue, slices, require_complete=True):
    """Merge partials into summary / trades / provenance for one venue."""
    ex_dir = RESULTS / venue
    ex_dir.mkdir(parents=True, exist_ok=True)
    slices = list(slices)
    missing = []
    for s in slices:
        pdir = PARTIALS / venue / s[0]
        if not all((pdir / f).exists() for f in ("summary.parquet", "trades.parquet", "meta.json")):
            missing.append(s[0])
    if missing and require_complete:
        raise RuntimeError(f"[{venue}] missing {len(missing)} slice partials, e.g. {missing[:5]}")

    frames = [pd.read_parquet(PARTIALS / venue / s[0] / "summary.parquet") for s in slices
              if (PARTIALS / venue / s[0] / "summary.parquet").exists()]
    sdf = pd.concat(frames, ignore_index=True)[SUMMARY_COLS]
    sdf = sdf.drop_duplicates(subset=SUMMARY_COLS[:9], keep="last")
    sdf = sdf.sort_values(SORT_KEYS).reset_index(drop=True)
    expect = C.expected_rows(venue)
    if require_complete and len(sdf) != expect:
        raise RuntimeError(f"[{venue}] summary rows {len(sdf)} != {expect}")
    atomic_write_parquet(sdf, ex_dir / f"summary_{venue}.parquet")

    tdir = ex_dir / "trades"
    tdir.mkdir(parents=True, exist_ok=True)
    for s in slices:
        tp = PARTIALS / venue / s[0] / "trades.parquet"
        tdf = pd.read_parquet(tp) if tp.exists() else pd.DataFrame(columns=TRADE_COLS)
        if len(tdf):
            tdf = tdf[TRADE_COLS].sort_values(TRADE_SORT_KEYS).reset_index(drop=True)
        else:
            tdf = pd.DataFrame(columns=TRADE_COLS)
        atomic_write_parquet(tdf, tdir / f"{s[0]}.parquet")

    # ---- provenance: 2 strategy (10m) + 2 fine (5m) entries ---------------
    man = C.manifest()
    manifest_sha = _sha256(Path(C.MANIFEST_PATH))
    fed_s, fed_f, cons_s, cons_f, cons_s_ps, cons_f_ps, windows = {}, {}, {}, {}, {}, {}, {}
    for s in slices:
        mp_ = PARTIALS / venue / s[0] / "meta.json"
        if not mp_.exists():
            continue
        meta = json.loads(mp_.read_text(encoding="utf-8"))
        for k, v in meta["strategy_rows_fed"].items():
            fed_s.setdefault(k, {})[s[0]] = int(v)
        for k, v in meta["fine_rows_fed"].items():
            fed_f.setdefault(k, {})[s[0]] = int(v)
        for k, v in meta["strategy_rows_consumed"].items():
            cons_s[k] = cons_s.get(k, 0) + int(v)
            cons_s_ps.setdefault(k, {})[s[0]] = int(v)
        for k, v in meta["fine_rows_consumed"].items():
            cons_f[k] = cons_f.get(k, 0) + int(v)
            cons_f_ps.setdefault(k, {})[s[0]] = int(v)
        windows[s[0]] = [meta["data_start_utc"], meta["data_end_utc"]]

    strategy_datasets = []
    fine_refs = []
    for lab in C.LABELS:
        sym = C.symbol_for(venue, lab)
        # ---- 10m strategy dataset ----
        rec = C.dataset_record(venue, sym)
        key = f"{venue}/{sym}/10m"
        path = Path(rec["path"])
        rows_file = int(pq.read_metadata(path).num_rows)
        sha_file = _sha256(path)
        if sha_file != rec["sha256"] or rows_file != int(rec["rows"]):
            raise RuntimeError(f"provenance mismatch {key}: sha/rows vs manifest")
        fs, cs = fed_s.get(key, {}), cons_s_ps.get(key, {})
        by_slice = {s[0]: {"rows_fed": int(fs.get(s[0], 0)), "rows_consumed": int(cs.get(s[0], 0))}
                    for s in slices}
        strategy_datasets.append({
            "key": key,
            "dataset_key": key,
            "kind": "strategy_10m",
            "timeframe": "10m",
            "path": _relpath(rec["path"]),
            "manifest_path": _relpath(rec["path"]),
            "rows": rows_file,
            "manifest_rows": int(rec["rows"]),
            "verified_rows": rows_file,
            "sha256": rec["sha256"],
            "manifest_sha256": rec["sha256"],
            "verified_sha256": sha_file,
            "governance_status": rec["governance_status"],
            "slices_fed": len(fs),
            "rows_fed_per_slice": {k: int(v) for k, v in fs.items()},
            "rows_consumed_strategy": int(cons_s.get(key, 0)),
            "rows_consumed_strategy_per_slice": {k: int(v) for k, v in cs.items()},
            "rows_consumed_fine": 0,
            "rows_consumed_total": int(cons_s.get(key, 0)),
            "by_slice": by_slice,
        })
        # ---- 5m fine source ----
        frec = C.fine_record(venue, sym)
        fkey = f"{venue}/{sym}/5m"
        fpath = Path(frec["path"])
        frows_file = int(pq.read_metadata(fpath).num_rows)
        fsha_file = _sha256(fpath)
        if fsha_file != frec["sha256"] or frows_file != int(frec["rows"]):
            raise RuntimeError(f"provenance mismatch {fkey}: sha/rows vs manifest")
        ffs, fcs = fed_f.get(fkey, {}), cons_f_ps.get(fkey, {})
        fby_slice = {s[0]: {"rows_fed": int(ffs.get(s[0], 0)), "rows_consumed": int(fcs.get(s[0], 0))}
                     for s in slices}
        fine_refs.append({
            "key": fkey,
            "dataset_key": fkey,
            "kind": "fine_5m",
            "timeframe": "5m",
            "path": _relpath(frec["path"]),
            "manifest_path": _relpath(frec["path"]),
            "rows": frows_file,
            "manifest_rows": int(frec["rows"]),
            "verified_rows": frows_file,
            "sha256": frec["sha256"],
            "manifest_sha256": frec["sha256"],
            "verified_sha256": fsha_file,
            "governance_status": frec["governance_status"],
            "slices_fed": len(ffs),
            "rows_fed_per_slice": {k: int(v) for k, v in ffs.items()},
            "rows_consumed_strategy": 0,
            "rows_consumed_fine": int(cons_f.get(fkey, 0)),
            "rows_consumed_fine_per_slice": {k: int(v) for k, v in fcs.items()},
            "rows_consumed_total": int(cons_f.get(fkey, 0)),
            "by_slice": fby_slice,
        })

    datasets = strategy_datasets + fine_refs
    prov = {
        "exchange": venue,
        "engine": "nautilus",
        "spec": "SPEC_V7.md section 6",
        "manifest_path": _relpath(C.MANIFEST_PATH),
        "manifest_sha256": manifest_sha,
        "manifest_created_utc": man.get("created_utc"),
        "manifest_dataset_count": len(man.get("datasets", [])),
        "manifest_source_5m_ref_count": len(man.get("source_5m_refs", [])),
        "timeframe": C.TIMEFRAME,
        "sl_variant": C.SL_VARIANT,
        "fine_tf": C.FINE_TF,
        "fine_tf_role": "governed 5m sub-bars for m2 first-touch fill timestamp",
        "slices": [s[0] for s in slices],
        "slice_count": len(slices),
        "slice_windows": windows,
        "datasets": datasets,
        "strategy_datasets": strategy_datasets,
        "fine_refs": fine_refs,
        "dataset_count": len(datasets),
    }
    atomic_write_json(prov, ex_dir / f"provenance_{venue}.json")
    return sdf


def main(argv=None):
    ap = argparse.ArgumentParser(description="NautilusTrader smc_matrix_v7 long-history backtest")
    ap.add_argument("--exchange", default="all",
                    choices=["binance_um", "okx", "bybit", "all"])
    ap.add_argument("--workers", type=int, default=8, help="process pool size (max 16)")
    ap.add_argument("--slice", default=None, help="single slice name (smoke run)")
    args = ap.parse_args(argv)

    gate_ok, gate_problems, gate_info = check_gate()
    if not gate_ok:
        print("[gate] DATA GATE FAILED (SPEC_V7 section 3/7.1):", flush=True)
        for p in gate_problems[:30]:
            print("  -", p, flush=True)
        return 2
    print(f"[gate] manifest PASS: {gate_info['datasets']} 10m datasets, "
          f"{gate_info['fine_refs']} 5m refs (sha256+rows re-verified), "
          f"{gate_info['warmup_entries']} warmup entries ok "
          f"(min warmup={gate_info['warmup_min_bars']}, min slice={gate_info['warmup_min_slice']}), "
          f"slices={gate_info['slices']}, expected rows={gate_info['expected_rows']}",
          flush=True)

    workers = max(1, min(int(args.workers), 16))
    venues = list(C.VENUES) if args.exchange == "all" else [args.exchange]
    restricted = bool(args.slice)

    t_all = time.time()
    for venue in venues:
        slices = C.slices_for(venue)
        if args.slice:
            slices = [s for s in slices if s[0] == args.slice]
            if not slices:
                raise SystemExit(f"unknown slice for {venue}: {args.slice}")
        jobs = build_jobs(venue, slices)
        print(f"[{venue}] {len(jobs)} job(s) x {len(C.SCORES)} configs = "
              f"{len(jobs) * len(C.SCORES)} config(s)", flush=True)
        if jobs:
            if workers == 1:
                for j in jobs:
                    st = run_job(j)
                    print(f"  {st['exchange']} {st['slice']}: {st['n_configs']} cfg "
                          f"{'SKIP' if st['skipped'] else 'done'} in {st['elapsed']:.1f}s",
                          flush=True)
            else:
                ctxmp = mp.get_context("spawn")
                done = 0
                with ctxmp.Pool(processes=workers) as pool:
                    for st in pool.imap_unordered(run_job, jobs):
                        done += 1
                        print(f"  [{done}/{len(jobs)}] {st['exchange']} {st['slice']}: "
                              f"{st['n_configs']} cfg "
                              f"{'SKIP' if st['skipped'] else 'done'} in {st['elapsed']:.1f}s",
                              flush=True)
        if restricted:
            print(f"[{venue}] restricted run: skipping final merge", flush=True)
        else:
            sdf = merge_venue(venue, C.slices_for(venue), require_complete=True)
            if sdf is not None:
                print(f"[{venue}] summary rows: {len(sdf)}, trades: "
                      f"{int(sdf['n_trades_closed'].sum())}, provenance datasets: 4 "
                      f"(2 x 10m + 2 x 5m)", flush=True)
    print(f"total elapsed: {time.time() - t_all:.1f}s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
