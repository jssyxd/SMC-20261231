"""Independent vectorbt matrix backtest engine (SPEC_V6.md).

13 (timeframe, sl_variant) cells, all-day streams (no session dimension):
  Arm A sl250: 1m,5m,10m,15m,20m,30m,45m,60m
  Arm B base : 45m,60m,2h,4h,1d
2,496 configs per exchange per slice; 17,472 rows per exchange; 34,944 rows total.
15m is derived in memory from the governed v6 5m base (full-bucket 3x5m rule).

CLI:
  python run_vectorbt_matrix.py --exchange okx|bybit|both --workers 7
      [--slice <name>] [--configs 0,1,2] [--no-vbt] [--out-root DIR]
      [--allow-missing-manifest]

Outputs (SPEC_V6 section 5):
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
    ENGINE, DATA_ROOT, DATA_ROOT_V3, MANIFEST_PATH, AUDIT_PATH, WARMUP_AUDIT_PATH,
    SLICE_BOUNDS, TF_MS, TIMEFRAMES, GOVERNED_TIMEFRAMES, DERIVED_TIMEFRAMES,
    EXCHANGE_SPECS, EXCHANGE_SYM, UNIVERSES, UNIVERSE_NAMES, SUMMARY_COLUMNS,
    TRADES_COLUMNS, MODE_IDX, DIRECTION_IDX, CELLS, SL_MULT, CONFIGS_PER_SLICE,
    gen_configs,
)
from data import (
    DataCache, slice_run, fine_slice_window, read_manifest, sha256_file,
    parquet_path, fine_parquet_path,
)
from features import slice_features, compute_limits
from engine import run_prepared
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
    return CONFIGS_PER_SLICE


# ---------------------------------------------------------------------------
# Padded array preparation (reused across configs of a (tf, universe))
# ---------------------------------------------------------------------------

def _build_strategy_padded(feat, lims_by_sym, syms, specs, tf, sl_variant):
    """Pad per-symbol arrays to (3, maxlen) once per (tf, universe, sl_variant)."""
    ns = len(syms)
    lens = np.array([len(feat[s]["ts"]) for s in syms], np.int64)
    maxlen = int(lens.max()) if ns else 0
    TS = np.zeros((3, maxlen), np.int64)
    H = np.zeros((3, maxlen), np.float64)
    L = np.zeros((3, maxlen), np.float64)
    C = np.zeros((3, maxlen), np.float64)
    ATR = np.zeros((3, maxlen), np.float64)
    SL = np.zeros((3, maxlen), np.int64)
    SS = np.zeros((3, maxlen), np.int64)
    LIMIT = np.zeros((3, 6, maxlen), np.float64)
    ct_val = np.zeros(3, np.float64)
    qty_step = np.zeros(3, np.float64)
    min_qty = np.zeros(3, np.float64)
    max_qty = np.zeros(3, np.float64)
    for s in range(ns):
        sym = syms[s]
        f = feat[sym]
        n = lens[s]
        TS[s, :n] = f["ts"]
        H[s, :n] = f["h"]
        L[s, :n] = f["l"]
        C[s, :n] = f["c"]
        ATR[s, :n] = f["atr14"]
        SL[s, :n] = f["score_long"]
        SS[s, :n] = f["score_short"]
        lm = lims_by_sym[sym]
        for m in range(6):
            LIMIT[s, m, :n] = lm[m]
        sp = specs[sym]
        ct_val[s] = sp["ct_val"]
        qty_step[s] = sp["qty_step"]
        min_qty[s] = sp["min_qty"]
        max_qty[s] = sp["max_qty"] if sp["max_qty"] else BIG
    # per-call buffers (caller-owned, zero reallocation across configs)
    max_alloc = int(lens.sum()) + 16
    equity = np.zeros(max_alloc, np.float64)
    trades_b = np.zeros((max_alloc, 11), np.float64)
    fills_b = np.zeros((max_alloc, 5), np.float64)
    return dict(
        TS=TS, H=H, L=L, C=C, ATR=ATR, SL=SL, SS=SS, LEN=lens, LIMIT=LIMIT,
        ct_val=ct_val, qty_step=qty_step, min_qty=min_qty, max_qty=max_qty,
        equity=equity, trades_b=trades_b, fills_b=fills_b,
    )


def _build_fine_padded(fine_win, syms):
    ns = len(syms)
    lens = np.array([len(fine_win[s][0]) for s in syms], np.int64)
    maxflen = int(lens.max()) if ns else 1
    if maxflen < 1:
        maxflen = 1
    FTS = np.zeros((3, maxflen), np.int64)
    FL = np.zeros((3, maxflen), np.float64)
    FH = np.zeros((3, maxflen), np.float64)
    for s in range(ns):
        t_, lo_, hi_ = fine_win[syms[s]]
        n = lens[s]
        FTS[s, :n] = t_
        FL[s, :n] = lo_
        FH[s, :n] = hi_
    return dict(FTS=FTS, FL=FL, FH=FH, FLEN=lens)


def _vbt_aux(feat, syms):
    ts0 = [feat[s]["ts"] for s in syms]
    union_ts = np.unique(np.concatenate(ts0)) if ts0 else np.zeros(0, np.int64)
    marks = []
    for s in syms:
        t_ = feat[s]["ts"]
        c_ = feat[s]["c"]
        idx = np.searchsorted(t_, union_ts, side="right") - 1
        idx = np.clip(idx, 0, len(t_) - 1)
        marks.append(c_[idx])
    return union_ts, marks


# ---------------------------------------------------------------------------
# Per-slice worker
# ---------------------------------------------------------------------------

def process_slice(exchange, slice_name, sl_start, sl_end, config_indices, do_vbt, out_root):
    t_start = time.time()
    cache = DataCache()
    syms_full = [EXCHANGE_SYM[exchange][b] for b in SYM_ORDER]
    specs = EXCHANGE_SPECS[exchange]

    # 1) precompute all-day features + limits per (tf, symbol) for the slice
    feat_tf = {}
    lims_tf = {}
    runlens = {}
    stream_stats = {}
    for tf in TIMEFRAMES:
        for sym in syms_full:
            sr = slice_run(exchange, sym, tf, sl_start, sl_end, cache)
            f = slice_features(sr)
            sp = specs[sym]
            lims = compute_limits(f["c"], f["atr14"], sp["prec"], sp["tick"])
            feat_tf.setdefault(tf, {})[sym] = f
            lims_tf.setdefault(tf, {})[sym] = lims
            runlens[(tf, sym)] = len(sr["run_idx"])
            stream_stats[(tf, sym)] = dict(
                warmup_bars=sr["warmup_bars"], slice_bars=sr["slice_bars"])

    # 2) governed 10s fine data sliced once per symbol, reused for all tfs
    fine_win = {}
    fine_window_rows = {}
    for sym in syms_full:
        t_, lo_, hi_ = fine_slice_window(cache, exchange, sym, sl_start, sl_end)
        fine_win[sym] = (t_, lo_, hi_)
        fine_window_rows[sym] = int(len(t_))

    all_cfgs = list(gen_configs())
    rows = []
    trades_rows = []
    recon = dict(max_gross=0.0, max_fee=0.0, max_eq=0.0,
                 n_vbt_trades=0, n_ledger_trades=0)
    fine_examined_total = 0

    strat_cache = {}
    fine_cache = {}
    vbt_cache = {}

    for ci in config_indices:
        cfg = all_cfgs[ci]
        universe = cfg["universe"]
        base_syms, max_pos = UNIVERSES[universe]
        ns = len(base_syms)
        tf = cfg["timeframe"]
        slv = cfg["sl_variant"]
        mode_idx = MODE_IDX[cfg["entry_mode"]]
        dir_idx = DIRECTION_IDX[cfg["direction"]]
        min_score = cfg["min_score"]
        syms = [EXCHANGE_SYM[exchange][b] for b in base_syms]

        ukey = (tf, universe, slv)
        if ukey not in strat_cache:
            # sl_variant does not change signals/limits; only padded copy per cell
            strat_cache[ukey] = _build_strategy_padded(
                feat_tf[tf], lims_tf[tf], syms, specs, tf, slv)
        pa = strat_cache[ukey]
        if universe not in fine_cache:
            fine_cache[universe] = _build_fine_padded(fine_win, syms)
        pf = fine_cache[universe]

        r = run_prepared(
            pa["TS"], pa["H"], pa["L"], pa["C"], pa["ATR"], pa["SL"], pa["SS"],
            pa["LEN"], pa["LIMIT"],
            pf["FTS"], pf["FL"], pf["FH"], pf["FLEN"],
            ns, min_score, dir_idx, mode_idx, max_pos, TF_MS[tf],
            pa["ct_val"], pa["qty_step"], pa["min_qty"], pa["max_qty"],
            SL_MULT[slv],
            pa["equity"], pa["trades_b"], pa["fills_b"])
        fine_examined_total += int(r["rows_consumed_fine"])

        # vbt.Portfolio reconciliation
        if do_vbt and len(r["fills"]) > 0:
            vkey = (tf, universe)
            if vkey not in vbt_cache:
                vbt_cache[vkey] = _vbt_aux(feat_tf[tf], syms)
            union_ts, marks = vbt_cache[vkey]
            rc = reconcile(r["fills"].copy(), union_ts, marks, ns)
            eq_diff = abs(r["final_equity"] - rc["vbt_final_equity"])
            recon["max_eq"] = max(recon["max_eq"], eq_diff)
            recon["n_vbt_trades"] += rc["n_vbt_trades_closed"]
            recon["n_ledger_trades"] += r["n_trades_closed"]
            lg = r["trades"][:, 7].tolist()
            lf = r["trades"][:, 8].tolist()
            mg, mf = reconcile_trades(rc["vbt_closed_gross"], rc["vbt_closed_fees"], lg, lf)
            recon["max_gross"] = max(recon["max_gross"], mg)
            recon["max_fee"] = max(recon["max_fee"], mf)

        net_list = r["trades"][:, 9].tolist() if len(r["trades"]) else []
        n_closed = len(net_list)
        wins = sum(1 for x in net_list if x > 0)
        pos_sum = sum(x for x in net_list if x > 0)
        neg_sum = sum(x for x in net_list if x < 0)
        win_rate = (wins / n_closed) if n_closed else 0.0
        if neg_sum == 0.0:
            pf_ = 999.0 if pos_sum > 0 else 0.0
        else:
            pf_ = pos_sum / abs(neg_sum)

        ts_list = [feat_tf[tf][s]["ts"] for s in syms]
        data_start = min(int(t_[0]) for t_ in ts_list if len(t_))
        data_end = max(int(t_[-1]) for t_ in ts_list if len(t_))

        rows_consumed_strategy = sum(runlens[(tf, s)] for s in syms)

        rows.append(dict(
            exchange=exchange, engine=ENGINE, slice=slice_name,
            universe=universe, min_score=min_score, timeframe=tf,
            sl_variant=slv, direction=cfg["direction"],
            entry_mode=cfg["entry_mode"],
            n_bars=r["n_bars"], n_signals=r["n_signals"], n_orders=r["n_orders"],
            n_fills=r["n_fills"], n_trades_closed=r["n_trades_closed"],
            n_open_positions=r["n_open_positions"],
            gross_pnl=r["gross_pnl"], fees=r["fees"],
            net_pnl_realized=r["net_pnl_realized"], final_equity=r["final_equity"],
            total_net_pnl=r["total_net_pnl"], return_pct=r["return_pct"],
            max_drawdown_pct=r["max_drawdown_pct"], win_rate=win_rate,
            profit_factor=pf_, sharpe_annualized=r["sharpe_annualized"],
            data_start_utc=data_start, data_end_utc=data_end,
            rows_consumed_strategy=int(rows_consumed_strategy),
            rows_consumed_fine=r["rows_consumed_fine"],
        ))

        for t in r["trades"]:
            sym = base_syms[int(t[0])]
            side = "LONG" if t[1] == 1 else "SHORT"
            reason = "TAKE_PROFIT" if int(t[10]) == 2 else "STOP_LOSS"
            trades_rows.append(dict(
                slice=slice_name, universe=universe, min_score=min_score,
                timeframe=tf, sl_variant=slv, direction=cfg["direction"],
                entry_mode=cfg["entry_mode"], symbol=sym, side=side,
                qty=t[2], entry_ts=int(t[3]), exit_ts=int(t[4]),
                entry_px=t[5], exit_px=t[6], gross_pnl=t[7], fees=t[8],
                net_pnl=t[9], reason=reason,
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
    for tf in GOVERNED_TIMEFRAMES:
        for sym in syms_full:
            st = stream_stats[(tf, sym)]
            strategy_part[f"{sym}/{tf}"] = dict(
                warmup_bars=st["warmup_bars"], slice_bars=st["slice_bars"],
                rows_fed=st["warmup_bars"] + st["slice_bars"],
                rows_consumed=st["slice_bars"],
            )
    derived_part = {}
    for tf in DERIVED_TIMEFRAMES:
        for sym in syms_full:
            st = stream_stats[(tf, sym)]
            derived_part[f"{sym}/{tf}"] = dict(
                warmup_bars=st["warmup_bars"], slice_bars=st["slice_bars"],
                rows_fed=st["warmup_bars"] + st["slice_bars"],
                rows_consumed=st["slice_bars"],
            )
    fine_part = {}
    for sym in syms_full:
        nwin = fine_window_rows[sym]
        fine_part[f"{sym}/10s"] = dict(rows_fed=nwin, rows_consumed=nwin)
    prov_part = dict(
        slice=slice_name,
        strategy=strategy_part,
        derived=derived_part,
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

def _manifest_strategy(exchange):
    man = read_manifest()
    out = {}
    for d in man.get("datasets", []):
        if d.get("exchange") != exchange:
            continue
        key = f"{d['exchange']}/{d['symbol']}/{d['tf']}"
        out[key] = dict(d)
        out[key]["timeframe"] = d.get("tf")
        out[key]["key"] = key
    return out


def _manifest_fine(exchange):
    man = read_manifest()
    out = {}
    for d in man.get("fine_ref_v3", []):
        if d.get("exchange") != exchange:
            continue
        key = f"{d['exchange']}/{d['symbol']}/10s"
        nd = dict(d)
        nd.update(key=key, timeframe="10s")
        out[key] = nd
    return out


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
    strat_man = _manifest_strategy(exchange)
    fine_man = _manifest_fine(exchange)
    parts = _load_prov_parts(exchange, out_root)
    exam_by_slice = {p["slice"]: p.get("fine_rows_examined_total", 0) for p in parts}

    import pyarrow.parquet as pq

    def _ds_entry(d, local, tf, part_key_sec, sym, dataset_key):
        verified_sha = sha256_file(local) if os.path.exists(local) else None
        verified_rows = pq.ParquetFile(local).metadata.num_rows if os.path.exists(local) else None
        by_slice = {}
        fed_total = 0
        consumed_total = 0
        for p in parts:
            e = p[part_key_sec].get(f"{sym}/{tf}")
            if e is None:
                continue
            by_slice[p["slice"]] = e
            fed_total += e["rows_fed"]
            consumed_total += e["rows_consumed"]
        return dict(
            key=dataset_key,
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
            by_slice=by_slice,
            rows_fed_total=fed_total,
            rows_consumed_total=consumed_total,
        )

    strategy_out = []
    for k in sorted(strat_man):
        d = strat_man[k]
        sym = d["symbol"]
        tf = d["timeframe"]
        strategy_out.append(_ds_entry(
            d, parquet_path(exchange, sym, tf), tf, "strategy", sym, k))

    fine_out = []
    for k in sorted(fine_man):
        d = fine_man[k]
        sym = d["symbol"]
        fine_out.append(_ds_entry(
            d, fine_parquet_path(exchange, sym), "10s", "fine", sym, k))

    # 15m derived in memory from governed 5m (SPEC 13-cell matrix requires it;
    # lake has 10 governed tfs only).  Provenance documented separately.
    derived_out = []
    for k in sorted(strat_man):
        d = strat_man[k]
        if d["timeframe"] != "5m":
            continue
        sym = d["symbol"]
        by_slice = {}
        fed_total = 0
        consumed_total = 0
        for p in parts:
            e = p.get("derived", {}).get(f"{sym}/15m")
            if e is None:
                continue
            by_slice[p["slice"]] = e
            fed_total += e["rows_fed"]
            consumed_total += e["rows_consumed"]
        derived_out.append(dict(
            key=f"{exchange}/{sym}/15m",
            derived_from=f"{exchange}/{sym}/5m",
            source_path=d.get("path"),
            source_sha256=d.get("sha256"),
            exchange=exchange,
            symbol=sym,
            timeframe="15m",
            compose_rule="3x5m UTC-epoch full-bucket: open=first, high=max, low=min, close=last, volume=sum",
            rows=int(d["rows"]) // 3 if d.get("rows") else None,
            governance_status="DERIVED_IN_ENGINE",
            by_slice=by_slice,
            rows_fed_total=fed_total,
            rows_consumed_total=consumed_total,
        ))

    return dict(
        engine=ENGINE,
        exchange=exchange,
        spec="matrix_v6_20260915/SPEC_V6.md",
        manifest_path=MANIFEST_PATH,
        manifest_sha256=sha256_file(MANIFEST_PATH) if os.path.exists(MANIFEST_PATH) else None,
        n_strategy_datasets=len(strategy_out),
        n_fine_refs=len(fine_out),
        n_entries=len(strategy_out) + len(fine_out),
        n_derived_datasets=len(derived_out),
        strategy_datasets=strategy_out,
        fine_refs=fine_out,
        derived_datasets=derived_out,
        fine_rows_examined_by_configs_by_slice=exam_by_slice,
    )


# ---------------------------------------------------------------------------
# Governance gate
# ---------------------------------------------------------------------------

def check_governance():
    """Return (ok, problems list, info dict). Checks SPEC_V6 section 6 gate 1."""
    problems = []
    if not os.path.exists(MANIFEST_PATH):
        return False, [f"missing manifest: {MANIFEST_PATH}"], {}
    man = read_manifest()
    ds = man.get("datasets", [])
    n_pass = sum(1 for d in ds if d.get("governance_status") == "PASS")
    if len(ds) != 60 or n_pass != 60:
        problems.append(f"strategy datasets: {n_pass}/{len(ds)} PASS (need 60/60)")
    tfs = set(d.get("tf") for d in ds)
    if tfs != set(GOVERNED_TIMEFRAMES):
        problems.append(f"dataset tfs {sorted(tfs)} != governed {GOVERNED_TIMEFRAMES}")
    fine = man.get("fine_ref_v3", [])
    n_fine_pass = sum(1 for d in fine if d.get("governance_status") == "PASS")
    if len(fine) != 6 or n_fine_pass != 6:
        problems.append(f"fine_ref_v3: {n_fine_pass}/{len(fine)} PASS (need 6/6)")

    if not os.path.exists(WARMUP_AUDIT_PATH):
        problems.append(f"missing warmup audit: {WARMUP_AUDIT_PATH}")
        return False, problems, dict(n_strategy_pass=n_pass, n_fine_pass=n_fine_pass)
    with open(WARMUP_AUDIT_PATH, "r", encoding="utf-8") as f:
        wa = json.load(f)
    entries = wa.get("entries", wa)
    n_entries = 0
    n_bad = 0
    min_warm = None
    min_slice = None
    for k, e in entries.items():
        if not (isinstance(e, dict) and "warmup_bars" in e and "slice_bars" in e):
            continue
        n_entries += 1
        wb = int(e["warmup_bars"])
        sb = int(e["slice_bars"])
        min_warm = wb if min_warm is None else min(min_warm, wb)
        min_slice = sb if min_slice is None else min(min_slice, sb)
        if wb < 200 or sb <= 0:
            n_bad += 1
            if n_bad <= 5:
                problems.append(f"warmup_audit bad at {k}: {e}")
    if n_entries != 420:
        problems.append(f"warmup_audit entries: {n_entries} (expected 420 = 2*3*10*7)")
    if n_bad > 0:
        problems.append(f"warmup_audit: {n_bad}/{n_entries} fail warmup>=200/slice>0")
    if os.path.exists(AUDIT_PATH):
        with open(AUDIT_PATH, "r", encoding="utf-8") as f:
            ar = json.load(f)
        if ar.get("overall_status") != "PASS":
            problems.append(f"audit_report overall_status={ar.get('overall_status')}")
        if ar.get("warmup_failures"):
            problems.append(f"audit_report warmup_failures={ar.get('warmup_failures')}")
    else:
        problems.append(f"missing audit report: {AUDIT_PATH}")
    info = dict(n_strategy_pass=n_pass, n_strategy=len(ds),
                n_fine_pass=n_fine_pass, n_fine=len(fine),
                n_warmup_entries=n_entries, n_warmup_bad=n_bad,
                min_warmup_bars=min_warm, min_slice_bars=min_slice)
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
                    help="output root (default matrix_v6_20260915/results/vectorbt)")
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
            print("[gate] BLOCKED: governed v6 manifest/audit not PASS. Refusing to run.", flush=True)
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
            if done and not args.configs:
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
                    r = results[-1]
                    print(f"[{exchange}] {r['slice']} done: {r['n_rows']} rows, "
                          f"{r['n_trades']} trades, {r['elapsed']:.1f}s", flush=True)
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
        ["slice", "timeframe", "sl_variant", "universe", "min_score",
         "direction", "entry_mode"], kind="stable").reset_index(drop=True)
    atomic_write_parquet(df, os.path.join(results_dir(exchange, out_root),
                                          f"summary_{exchange}.parquet"))
    print(f"[{exchange}] summary merged: {len(df)} rows", flush=True)


if __name__ == "__main__":
    main()
