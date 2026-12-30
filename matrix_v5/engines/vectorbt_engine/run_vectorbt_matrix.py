"""Independent vectorbt matrix backtest engine (SPEC_V5.md).

v5 extends the v4 baseline with:
  - 3 synthesized timeframes: 60m, 2h, 4h (UTC-epoch aligned 5m synthesis)
  - US-session stratification: us_open / us_closed, each a separate bar stream
    with its own 200-bar warmup (left-open timestamp in America/New_York,
    full 2026 NYSE holiday set + 2026-11-27/2026-12-24 13:00 early close)
  - governed 10s fine bars for m2/m3 fills on ALL timeframes; pending fills in
    the next processed strategy bar's window [bar.timestamp, bar.timestamp+tf_ms)
  - 1,152 configs per exchange per slice; 8,064 summary rows per exchange

CLI:
  python run_vectorbt_matrix.py --exchange okx|bybit|both --workers 7
      [--slice <name>] [--configs 0,1,2] [--no-vbt] [--out-root DIR]
      [--allow-missing-manifest]

Outputs (SPEC_V5 section 5):
  results/vectorbt/{exchange}/summary_{exchange}.parquet
  results/vectorbt/{exchange}/trades/{slice}.parquet
  results/vectorbt/{exchange}/provenance_{exchange}.json

Runs are resumable per (exchange, slice) via summary_parts/{slice}.parquet.
"""
import argparse
import json
import os
import sys
import time
import traceback
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np
import pandas as pd

from spec import (
    ENGINE, DATA_ROOT, DATA_ROOT_V3, MANIFEST_PATH, AUDIT_PATH, SLICE_BOUNDS,
    TF_MS, FINE_TF, SESSIONS, EXCHANGE_SPECS, EXCHANGE_SYM, UNIVERSES,
    SUMMARY_COLUMNS, TRADES_COLUMNS, MODE_IDX, DIRECTION_IDX, TIMEFRAMES,
    gen_configs,
)
from data import (
    DataCache, slice_run, fine_slice_window, read_manifest, sha256_file,
    parquet_path, fine_parquet_path,
)
from features import slice_features, compute_limits
from engine import run_config
from vbt_exec import reconcile, reconcile_trades

ENGINE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_OUT_ROOT = os.path.join(os.path.dirname(ENGINE_DIR), "results", "vectorbt")
BIG = 1.0e18  # effectively-unbounded max_qty for bybit

SYM_ORDER = ["BTC", "ETH", "BNB"]


def results_dir(exchange, out_root):
    return os.path.join(out_root, exchange)


def summary_parts_dir(exchange, out_root):
    return os.path.join(results_dir(exchange, out_root), "summary_parts")


def trades_dir(exchange, out_root):
    return os.path.join(results_dir(exchange, out_root), "trades")


def prov_parts_dir(exchange, out_root):
    return os.path.join(results_dir(exchange, out_root), "prov_parts")


def atomic_write_parquet(df, path):
    d = os.path.dirname(path)
    os.makedirs(d, exist_ok=True)
    tmp = path + ".tmp"
    df.to_parquet(tmp, index=False)
    os.replace(tmp, path)


def atomic_write_json(obj, path):
    d = os.path.dirname(path)
    os.makedirs(d, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2)
    os.replace(tmp, path)


def expected_rows(exchange, slice_name):
    return 1152


# ---------------------------------------------------------------------------
# Per-slice worker
# ---------------------------------------------------------------------------

def process_slice(exchange, slice_name, sl_start, sl_end, config_indices, do_vbt, out_root):
    t_start = time.time()
    cache = DataCache()
    syms_full = [EXCHANGE_SYM[exchange][b] for b in SYM_ORDER]
    specs = EXCHANGE_SPECS[exchange]

    # 1) precompute session-filtered features + limits per (session, tf, symbol)
    feat = {}
    runlens = {}
    stream_stats = {}
    for session in SESSIONS:
        for tf in TIMEFRAMES:
            for sym in syms_full:
                sr = slice_run(exchange, sym, tf, session, sl_start, sl_end, cache)
                f = slice_features(sr)
                sp = specs[sym]
                lims = compute_limits(f["c"], f["atr14"], sp["prec"], sp["tick"])
                feat[(session, tf, sym)] = dict(f=f, lims=lims)
                runlens[(session, tf, sym)] = len(sr["run_idx"])
                stream_stats[(session, tf, sym)] = dict(
                    warmup_bars=sr["warmup_bars"], slice_bars=sr["slice_bars"])

    # 2) governed 10s fine data sliced once per (symbol) and reused for all tfs
    fine = {}
    fine_window_rows = {}
    for sym in syms_full:
        t_, lo_, hi_ = fine_slice_window(cache, exchange, sym, sl_start, sl_end)
        fine[sym] = (t_, lo_, hi_)
        fine_window_rows[sym] = int(len(t_))

    # 3) run configs
    all_cfgs = list(gen_configs())
    rows = []
    trades_rows = []
    recon = dict(max_gross=0.0, max_fee=0.0, max_eq=0.0,
                 n_vbt_trades=0, n_ledger_trades=0)
    fine_examined_total = 0

    for ci in config_indices:
        cfg = all_cfgs[ci]
        session = cfg["session"]
        universe = cfg["universe"]
        base_syms, max_pos = UNIVERSES[universe]
        ns = len(base_syms)
        tf = cfg["timeframe"]
        mode_idx = MODE_IDX[cfg["entry_mode"]]
        dir_idx = DIRECTION_IDX[cfg["direction"]]
        min_score = cfg["min_score"]

        ts, hh, ll, cc, atr, sl, ss, lims, lens = [], [], [], [], [], [], [], [], []
        ct_val, qty_step, min_qty, max_qty = [], [], [], []
        fts, fl, fh, flen = [], [], [], []
        for b in base_syms:
            sym = EXCHANGE_SYM[exchange][b]
            sp = specs[sym]
            f = feat[(session, tf, sym)]["f"]
            lm = feat[(session, tf, sym)]["lims"]
            ts.append(f["ts"]); hh.append(f["h"]); ll.append(f["l"]); cc.append(f["c"])
            atr.append(f["atr14"]); sl.append(f["score_long"]); ss.append(f["score_short"])
            lims.append(lm); lens.append(len(f["ts"]))
            ct_val.append(sp["ct_val"]); qty_step.append(sp["qty_step"])
            min_qty.append(sp["min_qty"]); max_qty.append(sp["max_qty"] if sp["max_qty"] else BIG)
            if mode_idx == 0:
                fts.append(np.zeros(0, np.int64)); fl.append(np.zeros(0, np.float64))
                fh.append(np.zeros(0, np.float64)); flen.append(0)
            else:
                t_, lo_, hi_ = fine[sym]
                fts.append(t_); fl.append(lo_); fh.append(hi_); flen.append(len(t_))

        r = run_config(
            ts, hh, ll, cc, atr, sl, ss, lims, lens,
            fts, fl, fh, flen,
            ns, min_score, dir_idx, mode_idx, max_pos, TF_MS[tf],
            ct_val, qty_step, min_qty, max_qty)
        fine_examined_total += int(r["rows_consumed_fine"])

        # vbt.Portfolio reconciliation
        if do_vbt and len(r["fills"]) > 0:
            union_ts = np.unique(np.concatenate([t_ for t_ in ts]))
            marks = []
            for t_, c_ in zip(ts, cc):
                idx = np.searchsorted(t_, union_ts, side="right") - 1
                idx = np.clip(idx, 0, len(t_) - 1)
                marks.append(c_[idx])
            rc = reconcile(r["fills"], union_ts, marks, ns)
            eq_diff = abs(r["final_equity"] - rc["vbt_final_equity"])
            recon["max_eq"] = max(recon["max_eq"], eq_diff)
            recon["n_vbt_trades"] += rc["n_vbt_trades_closed"]
            recon["n_ledger_trades"] += r["n_trades_closed"]
            lg = r["trades"][:, 7].tolist(); lf = r["trades"][:, 8].tolist()
            mg, mf = reconcile_trades(rc["vbt_closed_gross"], rc["vbt_closed_fees"], lg, lf)
            recon["max_gross"] = max(recon["max_gross"], mg)
            recon["max_fee"] = max(recon["max_fee"], mf)

        # summary metrics derived from closed trades
        net_list = r["trades"][:, 9].tolist() if len(r["trades"]) else []
        n_closed = len(net_list)
        wins = sum(1 for x in net_list if x > 0)
        pos_sum = sum(x for x in net_list if x > 0)
        neg_sum = sum(x for x in net_list if x < 0)
        win_rate = (wins / n_closed) if n_closed else 0.0
        if neg_sum == 0.0:
            pf = 999.0 if pos_sum > 0 else 0.0
        else:
            pf = pos_sum / abs(neg_sum)

        data_start = min(int(t_[0]) for t_ in ts if len(t_))
        data_end = max(int(t_[-1]) for t_ in ts if len(t_))

        rows_consumed_strategy = sum(
            runlens[(session, tf, EXCHANGE_SYM[exchange][b])] for b in base_syms)

        rows.append(dict(
            exchange=exchange, engine=ENGINE, slice=slice_name, session=session,
            universe=universe, min_score=min_score, timeframe=tf,
            direction=cfg["direction"], entry_mode=cfg["entry_mode"],
            n_bars=r["n_bars"], n_signals=r["n_signals"], n_orders=r["n_orders"],
            n_fills=r["n_fills"], n_trades_closed=r["n_trades_closed"],
            n_open_positions=r["n_open_positions"],
            gross_pnl=r["gross_pnl"], fees=r["fees"],
            net_pnl_realized=r["net_pnl_realized"], final_equity=r["final_equity"],
            total_net_pnl=r["total_net_pnl"], return_pct=r["return_pct"],
            max_drawdown_pct=r["max_drawdown_pct"], win_rate=win_rate,
            profit_factor=pf, sharpe_annualized=r["sharpe_annualized"],
            data_start_utc=data_start, data_end_utc=data_end,
            rows_consumed_strategy=rows_consumed_strategy,
            rows_consumed_fine=r["rows_consumed_fine"],
        ))

        for t in r["trades"]:
            sym = base_syms[int(t[0])]
            side = "LONG" if t[1] == 1 else "SHORT"
            reason = "TAKE_PROFIT" if int(t[10]) == 2 else "STOP_LOSS"
            trades_rows.append(dict(
                slice=slice_name, session=session, universe=universe,
                min_score=min_score, timeframe=tf, direction=cfg["direction"],
                entry_mode=cfg["entry_mode"], symbol=sym, side=side, qty=t[2],
                entry_ts=int(t[3]), exit_ts=int(t[4]),
                entry_px=t[5], exit_px=t[6],
                gross_pnl=t[7], fees=t[8], net_pnl=t[9], reason=reason,
            ))

    summary_df = pd.DataFrame(rows, columns=SUMMARY_COLUMNS)
    trades_df = pd.DataFrame(trades_rows, columns=TRADES_COLUMNS)

    # write parts atomically
    sp_dir = summary_parts_dir(exchange, out_root)
    tr_dir = trades_dir(exchange, out_root)
    pp_dir = prov_parts_dir(exchange, out_root)
    os.makedirs(sp_dir, exist_ok=True)
    os.makedirs(tr_dir, exist_ok=True)
    os.makedirs(pp_dir, exist_ok=True)
    atomic_write_parquet(summary_df, os.path.join(sp_dir, f"{slice_name}.parquet"))
    atomic_write_parquet(trades_df, os.path.join(tr_dir, f"{slice_name}.parquet"))

    # provenance part: rows fed / consumed per dataset for this slice
    strategy_part = {}
    for tf in TIMEFRAMES:
        for sym in syms_full:
            sess = {}
            warm_total = 0
            slice_total = 0
            for session in SESSIONS:
                st = stream_stats[(session, tf, sym)]
                sess[session] = dict(warmup_bars=st["warmup_bars"],
                                     slice_bars=st["slice_bars"])
                warm_total += st["warmup_bars"]
                slice_total += st["slice_bars"]
            strategy_part[f"{sym}/{tf}"] = dict(
                sessions=sess,
                rows_fed=warm_total + slice_total,
                rows_consumed=slice_total,
            )
    fine_part = {}
    for sym in syms_full:
        nwin = fine_window_rows[sym]
        fine_part[f"{sym}/10s"] = dict(rows_fed=nwin, rows_consumed=nwin)
    prov_part = dict(
        slice=slice_name,
        strategy=strategy_part,
        fine=fine_part,
        fine_rows_examined_total=int(fine_examined_total),
        configs=[int(ci) for ci in config_indices],
    )
    atomic_write_json(prov_part, os.path.join(pp_dir, f"{slice_name}.json"))
    atomic_write_json(recon, os.path.join(pp_dir, f"{slice_name}.recon.json"))

    elapsed = time.time() - t_start
    return dict(exchange=exchange, slice=slice_name, n_rows=len(summary_df),
                n_trades=len(trades_df), elapsed=elapsed, recon=recon)


# ---------------------------------------------------------------------------
# Provenance assembly
# ---------------------------------------------------------------------------

def _normalize_dataset_items(container, key_field_hint="timeframe"):
    """Yield (key, dict) pairs from a manifest container that may be dict/list."""
    if container is None:
        return
    if isinstance(container, dict):
        for k, v in container.items():
            if isinstance(v, dict):
                yield k, v
    elif isinstance(container, list):
        for v in container:
            if isinstance(v, dict):
                k = v.get("key") or f"{v.get('exchange')}/{v.get('symbol')}/{v.get(key_field_hint)}"
                yield k, v


def _load_strategy_manifest_datasets(exchange):
    man = read_manifest()
    out = {}
    for k, d in _normalize_dataset_items(man.get("datasets")):
        if d.get("exchange") != exchange:
            continue
        if d.get("timeframe") not in TIMEFRAMES:
            continue
        out[k] = d
    return out


def _load_fine_manifest_refs(exchange):
    """Return dict key -> manifest entry for governed 10s refs of `exchange`."""
    man = read_manifest()
    out = {}
    cand = man.get("fine_ref_v3")
    source = "manifest.fine_ref_v3"
    if cand is None:
        # fall back to governed v3 manifest datasets (10s entries)
        p3 = os.path.join(DATA_ROOT_V3, "manifest.json")
        if os.path.exists(p3):
            with open(p3, "r", encoding="utf-8") as f:
                man3 = json.load(f)
            cand = man3.get("datasets")
            source = "smc_matrix_v3/manifest.json.datasets"
    for k, d in _normalize_dataset_items(cand):
        # fine_ref_v3 entries are keyed "exchange/symbol/10s" and omit
        # exchange/symbol/timeframe fields; derive them from the key.
        parts = str(k).split("/")
        ex = d.get("exchange") or (parts[0] if len(parts) >= 3 else None)
        sym = d.get("symbol") or (parts[1] if len(parts) >= 3 else None)
        tf = d.get("timeframe") or (parts[2] if len(parts) >= 3 else "10s")
        if ex != exchange or tf != "10s":
            continue
        nd = dict(d)
        nd["exchange"] = ex
        nd["symbol"] = sym
        nd["timeframe"] = tf
        out[k] = nd
    return out, source


def _load_prov_parts(exchange, out_root):
    pp_dir = prov_parts_dir(exchange, out_root)
    parts = []
    if os.path.isdir(pp_dir):
        for fn in sorted(os.listdir(pp_dir)):
            if fn.endswith(".json") and not fn.endswith(".recon.json"):
                with open(os.path.join(pp_dir, fn), encoding="utf-8") as f:
                    parts.append(json.load(f))
    return parts


def build_provenance(exchange, out_root):
    strat_man = _load_strategy_manifest_datasets(exchange)
    fine_man, fine_source = _load_fine_manifest_refs(exchange)
    parts = _load_prov_parts(exchange, out_root)
    exam_by_slice = {p["slice"]: p.get("fine_rows_examined_total", 0) for p in parts}

    strategy_out = []
    for k in sorted(strat_man):
        d = strat_man[k]
        sym = d["symbol"]
        tf = d["timeframe"]
        local = parquet_path(exchange, sym, tf)
        verified_sha = sha256_file(local) if os.path.exists(local) else None
        verified_rows = None
        if os.path.exists(local):
            import pyarrow.parquet as pq
            verified_rows = pq.ParquetFile(local).metadata.num_rows
        by_slice = {}
        fed_total = 0
        consumed_total = 0
        for p in parts:
            e = p["strategy"].get(f"{sym}/{tf}")
            if e is None:
                continue
            by_slice[p["slice"]] = e
            fed_total += e["rows_fed"]
            consumed_total += e["rows_consumed"]
        strategy_out.append(dict(
            key=k,
            path=d.get("path"),
            local_path=local,
            exchange=exchange,
            symbol=sym,
            timeframe=tf,
            rows=d.get("rows"),
            manifest_rows=d.get("rows"),
            verified_rows=verified_rows,
            sha256=d.get("sha256"),
            manifest_sha256=d.get("sha256"),
            verified_sha256=verified_sha,
            governance_status=d.get("governance_status"),
            start_ms=d.get("start_ms"),
            end_ms_exclusive=d.get("end_ms_exclusive"),
            by_slice=by_slice,
            rows_fed_total=fed_total,
            rows_consumed_total=consumed_total,
        ))

    fine_out = []
    for k in sorted(fine_man):
        d = fine_man[k]
        sym = d["symbol"]
        local = fine_parquet_path(exchange, sym)
        verified_sha = sha256_file(local) if os.path.exists(local) else None
        verified_rows = None
        if os.path.exists(local):
            import pyarrow.parquet as pq
            verified_rows = pq.ParquetFile(local).metadata.num_rows
        by_slice = {}
        fed_total = 0
        consumed_total = 0
        for p in parts:
            e = p["fine"].get(f"{sym}/10s")
            if e is None:
                continue
            sl = p["slice"]
            entry = dict(
                rows_fed=e["rows_fed"],
                rows_consumed=e["rows_consumed"],
            )
            by_slice[sl] = entry
            fed_total += e["rows_fed"]
            consumed_total += e["rows_consumed"]
        fine_out.append(dict(
            key=k,
            path=d.get("path"),
            local_path=local,
            exchange=exchange,
            symbol=sym,
            timeframe="10s",
            rows=d.get("rows"),
            manifest_rows=d.get("rows"),
            verified_rows=verified_rows,
            sha256=d.get("sha256"),
            manifest_sha256=d.get("sha256"),
            verified_sha256=verified_sha,
            governance_status=d.get("governance_status"),
            start_ms=d.get("start_ms"),
            end_ms_exclusive=d.get("end_ms_exclusive"),
            by_slice=by_slice,
            rows_fed_total=fed_total,
            rows_consumed_total=consumed_total,
        ))

    return dict(
        engine=ENGINE,
        exchange=exchange,
        spec="matrix_v5_20260915/SPEC_V5.md",
        manifest_path=MANIFEST_PATH,
        manifest_sha256=sha256_file(MANIFEST_PATH) if os.path.exists(MANIFEST_PATH) else None,
        fine_ref_source=fine_source,
        strategy_datasets=strategy_out,
        fine_refs=fine_out,
        fine_rows_examined_by_configs_by_slice=exam_by_slice,
    )


# ---------------------------------------------------------------------------
# Governance gate
# ---------------------------------------------------------------------------

def _flatten_audit_entries(obj, prefix=""):
    """Yield dict leaves that look like session_warmup_audit rows."""
    if isinstance(obj, dict):
        if ("warmup_bars" in obj) and ("slice_bars" in obj):
            yield prefix, obj
        else:
            for k, v in obj.items():
                yield from _flatten_audit_entries(v, f"{prefix}/{k}" if prefix else str(k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _flatten_audit_entries(v, f"{prefix}[{i}]")


def check_governance():
    """Return (ok, problems list, info dict). Checks SPEC_V5 section 6 gate 1."""
    problems = []
    if not os.path.exists(MANIFEST_PATH):
        return False, [f"missing manifest: {MANIFEST_PATH}"], {}
    man = read_manifest()
    # SPEC_V5: manifest registers 24 datasets (2 ex x 3 sym x {5m base,60m,2h,4h})
    strat = [d for _, d in _normalize_dataset_items(man.get("datasets"))
             if d.get("timeframe") in ("5m", "60m", "2h", "4h")]
    n_pass = sum(1 for d in strat if d.get("governance_status") == "PASS")
    if len(strat) != 24 or n_pass != 24:
        problems.append(f"strategy datasets: {n_pass}/{len(strat)} PASS (need 24/24)")
    fine_refs = list(_normalize_dataset_items(man.get("fine_ref_v3")))
    n_fine_pass = sum(1 for _, d in fine_refs if d.get("governance_status") == "PASS")
    if len(fine_refs) != 6 or n_fine_pass != 6:
        problems.append(f"fine_ref_v3: {n_fine_pass}/{len(fine_refs)} PASS (need 6/6)")
    if not os.path.exists(AUDIT_PATH):
        problems.append(f"missing audit report: {AUDIT_PATH}")
        return False, problems, dict(n_strategy_pass=n_pass, n_fine_pass=n_fine_pass)
    with open(AUDIT_PATH, "r", encoding="utf-8") as f:
        audit = json.load(f)
    swa = audit.get("session_warmup_audit")
    swa_problems = None
    if swa is None:
        # governed audit stores session warmup rows in a sibling json file
        swa_path = os.path.join(DATA_ROOT, "session_warmup_audit.json")
        if os.path.exists(swa_path):
            with open(swa_path, "r", encoding="utf-8") as f:
                swa_doc = json.load(f)
            swa = swa_doc.get("entries", swa_doc)
            swa_problems = swa_doc.get("problems")
        else:
            problems.append("audit_report.json missing session_warmup_audit "
                            f"(and {swa_path} not found)")
            return False, problems, dict(n_strategy_pass=n_pass, n_fine_pass=n_fine_pass)
    n_entries = 0
    n_bad = 0
    for path, e in _flatten_audit_entries(swa):
        if not (isinstance(e, dict) and "warmup_bars" in e and "slice_bars" in e):
            continue
        n_entries += 1
        if int(e.get("warmup_bars", 0)) < 200 or int(e.get("slice_bars", 0)) <= 0:
            n_bad += 1
            if n_bad <= 5:
                problems.append(f"session_warmup_audit bad at {path}: {e}")
    if swa_problems:
        problems.append(f"session_warmup_audit.json reports problems: {swa_problems[:5]}")
    if n_entries != 252:
        problems.append(f"session_warmup_audit entries: {n_entries} (expected 252 = 2*3*3*2*7)")
    if n_entries == 0:
        problems.append("session_warmup_audit has no auditable entries")
    if n_bad > 0:
        problems.append(f"session_warmup_audit: {n_bad}/{n_entries} entries fail warmup>=200/slice>0")
    info = dict(n_strategy_pass=n_pass, n_strategy=len(strat),
                n_fine_pass=n_fine_pass, n_fine=len(fine_refs),
                n_warmup_entries=n_entries, n_warmup_bad=n_bad)
    return len(problems) == 0, problems, info


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exchange", choices=["okx", "bybit", "both"], default="okx")
    ap.add_argument("--workers", type=int, default=7)
    ap.add_argument("--slice", default=None)
    ap.add_argument("--configs", default=None, help="comma-separated 0-based config indices (smoke)")
    ap.add_argument("--no-vbt", action="store_true", help="skip vbt reconciliation")
    ap.add_argument("--out-root", default=DEFAULT_OUT_ROOT,
                    help="output root (default matrix_v4_20260915/results/vectorbt)")
    ap.add_argument("--allow-missing-manifest", action="store_true",
                    help="bypass governance gate (smoke tests only)")
    args = ap.parse_args()

    workers = max(1, min(10, args.workers))
    exchanges = ["okx", "bybit"] if args.exchange == "both" else [args.exchange]

    ok, problems, info = check_governance()
    print(f"[gate] governance ok={ok} info={json.dumps(info)}", flush=True)
    if not ok:
        for p in problems:
            print(f"[gate] PROBLEM: {p}", flush=True)
        if not args.allow_missing_manifest:
            print("[gate] BLOCKED: waiting for governed manifest/audit PASS. "
                  "Refusing to start full matrix.", flush=True)
            sys.exit(2)

    all_cfgs = list(gen_configs())
    if args.configs:
        config_indices = [int(x) for x in args.configs.split(",") if x.strip() != ""]
    else:
        config_indices = list(range(len(all_cfgs)))

    overall = {}
    for exchange in exchanges:
        tasks = []
        for slice_name, s_start, s_end in SLICE_BOUNDS:
            if args.slice and slice_name != args.slice:
                continue
            sp = os.path.join(summary_parts_dir(exchange, args.out_root), f"{slice_name}.parquet")
            tp = os.path.join(trades_dir(exchange, args.out_root), f"{slice_name}.parquet")
            exp = expected_rows(exchange, slice_name) if not args.configs else len(config_indices)
            done = False
            if os.path.exists(sp) and os.path.exists(tp):
                try:
                    n = len(pd.read_parquet(sp))
                    if n >= exp:
                        done = True
                except Exception:
                    done = False
            if done:
                print(f"[resume] {exchange}/{slice_name} already complete ({exp} rows)", flush=True)
                continue
            tasks.append((exchange, slice_name, s_start, s_end, config_indices))

        if not tasks:
            print(f"[{exchange}] no tasks to run", flush=True)
        else:
            print(f"[{exchange}] running {len(tasks)} slices with {workers} workers", flush=True)
            t0 = time.time()
            results = []
            if workers == 1 or len(tasks) == 1:
                for (ex, sn, sst, sen, idxs) in tasks:
                    results.append(process_slice(ex, sn, sst, sen, idxs,
                                                 not args.no_vbt, args.out_root))
            else:
                with ProcessPoolExecutor(max_workers=workers) as ex:
                    futs = {ex.submit(process_slice, ex_, sn, sst, sen, idxs,
                                      not args.no_vbt, args.out_root): sn
                            for (ex_, sn, sst, sen, idxs) in tasks}
                    for fut in as_completed(futs):
                        try:
                            r = fut.result()
                            results.append(r)
                            print(f"[{exchange}] {r['slice']} done: {r['n_rows']} rows, "
                                  f"{r['n_trades']} trades, {r['elapsed']:.1f}s "
                                  f"(recon max_eq={r['recon']['max_eq']:.2e})", flush=True)
                        except Exception as e:
                            print(f"[{exchange}] worker FAILED: {e}", flush=True)
                            traceback.print_exc()
            total = time.time() - t0
            overall[exchange] = dict(elapsed=total, results=results)

        merge_summary(exchange, args.out_root)

        prov = build_provenance(exchange, args.out_root)
        atomic_write_json(
            prov,
            os.path.join(results_dir(exchange, args.out_root), f"provenance_{exchange}.json"))

    if overall:
        print(json.dumps({k: dict(elapsed=v["elapsed"], n_slices=len(v["results"]))
                          for k, v in overall.items()}, indent=2), flush=True)


def merge_summary(exchange, out_root):
    sp_dir = summary_parts_dir(exchange, out_root)
    if not os.path.isdir(sp_dir):
        return None
    parts = []
    for fn in sorted(os.listdir(sp_dir)):
        if fn.endswith(".parquet"):
            parts.append(pd.read_parquet(os.path.join(sp_dir, fn)))
    if not parts:
        return
    df = pd.concat(parts, ignore_index=True)
    df = df.sort_values(
        ["slice", "session", "universe", "min_score", "timeframe",
         "direction", "entry_mode"], kind="stable").reset_index(drop=True)
    atomic_write_parquet(df, os.path.join(results_dir(exchange, out_root),
                                          f"summary_{exchange}.parquet"))
    print(f"[{exchange}] summary merged: {len(df)} rows", flush=True)


if __name__ == "__main__":
    main()
