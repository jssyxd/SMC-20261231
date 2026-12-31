"""Independent verification of matrix v7 vectorbt outputs (SPEC_V7 section 7).

Reads back the governed v7 lake and the vectorbt result parquet files and checks:
  A. summary coverage / columns / domains / nulls / dups per venue (501/69/69)
  B. trades columns/domains; trades<->summary reconciliation; accounting identities
  C. concurrent positions <= max_positions; same-symbol non-overlap
  D. exit_px == governed 10m close at exit_ts; exit bar == governed bar
  E. n_bars / data_start_utc / data_end_utc / rows_consumed_strategy recompute
  F. provenance: 2 strategy + 2 fine 5m refs per venue match manifest/files;
     per-slice fed/consumed; warmup audit 426/426 and matches recomputation
  G. metric sanity: total_net_pnl / return_pct / win_rate / profit_factor
  H. trade-level ledger audit: signal bar score, m2 limit reconstruction,
     5m fine touch + first-touch, sl_dist/tp_dist, SL/TP trigger direction
     (stop priority), no earlier trigger, fee/gross/net identities
  I. spot checks (all 3 venues, early/mid/late slices, min_score 90/95/100)
     against the independent single-config simulator verify/ref_sim_v7.py
  J. in-run vbt.Portfolio reconciliation parts

Writes verify_summary.json and VERIFY.md next to this file.
"""
import argparse
import hashlib
import importlib.util
import json
import os
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from spec import (
    DATA_ROOT, MANIFEST_PATH, WARMUP_AUDIT_PATH, AUDIT_PATH, VENUES,
    VENUE_SLICE_COUNTS, VENUE_ROW_COUNTS, TF_MS, FINE_TF, TIMEFRAME, SL_VARIANT,
    EXCHANGE_SPECS, EXCHANGE_SYM, MIN_SCORES, SUMMARY_COLUMNS, TRADES_COLUMNS,
    MAKER_FEE, TAKER_FEE, WARMUP_BARS, CONFIGS_PER_SLICE, gen_configs,
    slices_for_venue, read_manifest,
)
from data import DataCache, slice_run, sha256_file
from features import slice_features

HERE = os.path.dirname(os.path.abspath(__file__))
V7_DIR = os.path.dirname(HERE)
RESULTS_ROOT = os.path.join(V7_DIR, "results", "vectorbt")
VERIFY_DIR = os.path.join(V7_DIR, "verify")

SYM_ORDER = ["BTC", "ETH"]
KEY_COLS = ["slice", "universe", "min_score", "timeframe", "sl_variant",
            "direction", "entry_mode"]
TRADE_KEY_COLS = KEY_COLS + ["symbol"]

# Curated independent spot checks: (venue, slice, min_score), early/mid/late.
SPOTS = [
    ("binance_um", "2020-01-16_2020-02-01", 95),
    ("binance_um", "2020-03-16_2020-04-01", 90),
    ("binance_um", "2021-11-16_2021-12-01", 100),
    ("binance_um", "2023-06-01_2023-06-16", 95),
    ("binance_um", "2024-03-01_2024-03-16", 100),
    ("binance_um", "2025-01-16_2025-02-01", 90),
    ("binance_um", "2026-11-16_2026-12-01", 95),
    ("binance_um", "2026-12-16_2027-01-01", 100),
    ("okx", "2026-01-16_2026-02-01", 95),
    ("okx", "2026-03-01_2026-03-16", 100),
    ("okx", "2026-06-16_2026-07-01", 90),
    ("okx", "2026-09-01_2026-09-16", 90),
    ("okx", "2026-12-16_2027-01-01", 100),
    ("bybit", "2026-01-16_2026-02-01", 95),
    ("bybit", "2026-03-16_2026-04-01", 90),
    ("bybit", "2026-06-16_2026-07-01", 95),
    ("bybit", "2026-09-01_2026-09-16", 100),
    ("bybit", "2026-11-16_2026-12-01", 100),
    ("bybit", "2026-12-16_2027-01-01", 90),
]


class Checks:
    def __init__(self):
        self.items = []

    def add(self, name, passed, detail=""):
        self.items.append(dict(name=name, passed=bool(passed), detail=str(detail)))
        flag = "PASS" if passed else "FAIL"
        print(f"[{flag}] {name}: {detail}", flush=True)

    def ok(self):
        return all(x["passed"] for x in self.items)


def _load_ref_sim():
    """Import verify/ref_sim_v7.py read-only (no bytecode written)."""
    sys.dont_write_bytecode = True
    p = os.path.join(VERIFY_DIR, "ref_sim_v7.py")
    sp = importlib.util.spec_from_file_location("ref_sim_v7_independent", p)
    mod = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# Expected per-slice stream facts (independent recompute from governed 10m)
# ---------------------------------------------------------------------------

def venue_expected(venue, man, cache):
    slices = slices_for_venue(man, venue)
    syms = [EXCHANGE_SYM[venue][b] for b in SYM_ORDER]
    out = {}
    for name, a, b in slices:
        per = {}
        for sym in syms:
            sr = slice_run(venue, sym, a, b, cache, TIMEFRAME)
            per[sym] = dict(warmup=sr["warmup_bars"], slice=sr["slice_bars"],
                            ts=sr["ts"], run_len=len(sr["run_idx"]))
        union = np.unique(np.concatenate([per[s]["ts"] for s in syms]))
        out[name] = dict(
            bounds=(a, b), per=per, n_bars=int(len(union)),
            data_start=int(union[0]), data_end=int(union[-1]),
            rows_consumed_strategy=int(sum(per[s]["run_len"] for s in syms)),
        )
    return out


# ---------------------------------------------------------------------------
# Summary checks
# ---------------------------------------------------------------------------

def check_summary(venue, sm, exp, C):
    C.add(f"{venue}: summary columns exact", list(sm.columns) == SUMMARY_COLUMNS,
          f"{len(sm.columns)} cols")
    C.add(f"{venue}: summary rows == {VENUE_ROW_COUNTS[venue]}",
          len(sm) == VENUE_ROW_COUNTS[venue], len(sm))
    C.add(f"{venue}: summary nulls == 0", int(sm.isna().sum().sum()) == 0,
          int(sm.isna().sum().sum()))
    C.add(f"{venue}: no duplicate keys", int(sm.duplicated(KEY_COLS).sum()) == 0,
          int(sm.duplicated(KEY_COLS).sum()))

    exp_keys = pd.MultiIndex.from_product(
        [list(exp.keys()), ["BTC+ETH"], MIN_SCORES, ["10m"], ["sl250"],
         ["short_only"], ["m2_limit_close"]],
        names=KEY_COLS).to_frame(index=False)
    got = sm[KEY_COLS].drop_duplicates()
    miss = exp_keys.merge(got, on=KEY_COLS, how="left", indicator=True)
    extra = got.merge(exp_keys, on=KEY_COLS, how="left", indicator=True)
    n_miss = int((miss["_merge"] == "left_only").sum())
    n_extra = int((extra["_merge"] == "left_only").sum())
    C.add(f"{venue}: complete cartesian coverage (slices x min_score)",
          n_miss == 0 and n_extra == 0,
          f"{len(got)}/{len(exp_keys)} missing={n_miss} extra={n_extra}")
    C.add(f"{venue}: slice set == manifest slices",
          set(sm["slice"]) == set(exp.keys()),
          f"{sm['slice'].nunique()} slices")

    C.add(f"{venue}: labels/domains",
          bool((sm["exchange"] == venue).all()
               and (sm["engine"] == "vectorbt").all()
               and (sm["universe"] == "BTC+ETH").all()
               and (sm["timeframe"] == TIMEFRAME).all()
               and (sm["sl_variant"] == SL_VARIANT).all()
               and (sm["direction"] == "short_only").all()
               and (sm["entry_mode"] == "m2_limit_close").all()
               and set(sm["min_score"].unique()) == set(MIN_SCORES)),
          "ok")

    tot_diff = np.abs(sm["total_net_pnl"] - (sm["final_equity"] - 5000.0)).max()
    ret_diff = np.abs(sm["return_pct"] - sm["total_net_pnl"] / 50.0).max()
    C.add(f"{venue}: total_net_pnl == final_equity-5000", tot_diff <= 1e-9, f"max {tot_diff:.3e}")
    C.add(f"{venue}: return_pct == total_net_pnl/50", ret_diff <= 1e-9, f"max {ret_diff:.3e}")
    C.add(f"{venue}: max_drawdown_pct <= 0", bool((sm["max_drawdown_pct"] <= 0).all()),
          f"max={sm['max_drawdown_pct'].max():.6f}")
    C.add(f"{venue}: sharpe_annualized finite", bool(np.isfinite(sm["sharpe_annualized"]).all()), "ok")
    C.add(f"{venue}: n_open_positions <= 2", bool((sm["n_open_positions"] <= 2).all()),
          f"max={int(sm['n_open_positions'].max())}")
    ent = sm["n_trades_closed"] + sm["n_open_positions"]
    C.add(f"{venue}: n_fills == 2*closed + open",
          bool((sm["n_fills"] == 2 * sm["n_trades_closed"] + sm["n_open_positions"]).all()),
          f"violations={int((sm['n_fills'] != 2 * sm['n_trades_closed'] + sm['n_open_positions']).sum())}")
    C.add(f"{venue}: n_orders >= entries", bool((sm["n_orders"] >= ent).all()),
          f"violations={int((sm['n_orders'] < ent).sum())}")
    C.add(f"{venue}: n_signals >= n_orders", bool((sm["n_signals"] >= sm["n_orders"]).all()),
          f"violations={int((sm['n_signals'] < sm['n_orders']).sum())}")

    # recompute n_bars / data span / rows_consumed_strategy from governed lake
    bad_n = bad_ds = bad_de = bad_rc = 0
    for row in sm.itertuples(index=False):
        e = exp[row.slice]
        if int(row.n_bars) != e["n_bars"]:
            bad_n += 1
        if int(row.data_start_utc) != e["data_start"]:
            bad_ds += 1
        if int(row.data_end_utc) != e["data_end"]:
            bad_de += 1
        if int(row.rows_consumed_strategy) != e["rows_consumed_strategy"]:
            bad_rc += 1
    C.add(f"{venue}: n_bars == independent union count", bad_n == 0, f"mismatches={bad_n}")
    C.add(f"{venue}: data_start_utc/data_end_utc match recompute",
          bad_ds == 0 and bad_de == 0, f"start_bad={bad_ds} end_bad={bad_de}")
    C.add(f"{venue}: rows_consumed_strategy == warmup+slice per universe",
          bad_rc == 0, f"mismatches={bad_rc}")


# ---------------------------------------------------------------------------
# Trades checks
# ---------------------------------------------------------------------------

def check_trades_meta(venue, tr, sm, C):
    C.add(f"{venue}: trades columns exact", list(tr.columns) == TRADES_COLUMNS,
          f"{len(tr.columns)} cols")
    C.add(f"{venue}: trades nulls == 0", int(tr.isna().sum().sum()) == 0,
          int(tr.isna().sum().sum()))
    C.add(f"{venue}: trade symbol domain (base symbols BTC/ETH)",
          set(tr["symbol"].unique()) <= set(SYM_ORDER), sorted(tr["symbol"].unique()))
    C.add(f"{venue}: trade side domain (short_only => all SHORT)",
          set(tr["side"].unique()) <= {"SHORT"}, sorted(tr["side"].unique()))
    C.add(f"{venue}: trade reason domain",
          set(tr["reason"].unique()) <= {"STOP_LOSS", "TAKE_PROFIT"},
          sorted(tr["reason"].unique()))
    C.add(f"{venue}: trade labels/domains",
          bool((tr["universe"] == "BTC+ETH").all()
               and (tr["timeframe"] == TIMEFRAME).all()
               and (tr["sl_variant"] == SL_VARIANT).all()
               and (tr["direction"] == "short_only").all()
               and (tr["entry_mode"] == "m2_limit_close").all()
               and set(tr["min_score"].unique()) <= set(MIN_SCORES)),
          "ok")
    tkeys = tr[TRADE_KEY_COLS].drop_duplicates()
    skeys = sm[TRADE_KEY_COLS[:0] + KEY_COLS].drop_duplicates()
    j = tkeys.merge(skeys, on=KEY_COLS, how="left", indicator=True)
    C.add(f"{venue}: trades keys subset of summary keys",
          bool((j["_merge"] == "both").all()), f"orphan={(j['_merge'] != 'both').sum()}")

    g = tr.groupby(KEY_COLS).agg(n=("net_pnl", "size"), net=("net_pnl", "sum"),
                                 gross=("gross_pnl", "sum"), tfees=("fees", "sum")).reset_index()
    m = sm.merge(g, on=KEY_COLS, how="left")
    m[["n", "net", "gross", "tfees"]] = m[["n", "net", "gross", "tfees"]].fillna(0.0)
    C.add(f"{venue}: n_trades_closed == trades count",
          bool((m["n"].astype(int) == m["n_trades_closed"]).all()),
          f"mismatches={int((m['n'].astype(int) != m['n_trades_closed']).sum())}")
    C.add(f"{venue}: gross_pnl == sum(trades.gross_pnl)",
          float((m["gross"] - m["gross_pnl"]).abs().max()) <= 1e-6,
          f"max diff {float((m['gross'] - m['gross_pnl']).abs().max()):.3e}")
    C.add(f"{venue}: net_pnl_realized == sum(trades.net_pnl)",
          float((m["net"] - m["net_pnl_realized"]).abs().max()) <= 1e-6,
          f"max diff {float((m['net'] - m['net_pnl_realized']).abs().max()):.3e}")
    # summary fees = closed fees + entry fees of positions still open at slice end
    fee_resid = m["fees"] - m["tfees"]
    C.add(f"{venue}: fees == closed fees + open entry fees (>=0)",
          bool((fee_resid >= -1e-6).all()),
          f"min residual={float(fee_resid.min()):.3e}")
    mask = m["n_open_positions"] == 0
    C.add(f"{venue}: n_open==0 => fees == trades fees",
          bool((fee_resid[mask].abs() <= 1e-6).all()),
          f"violations={int((fee_resid[mask].abs() > 1e-6).sum())}")

    n_closed = tr.groupby(KEY_COLS).size().rename("n").reset_index()
    mm = sm.merge(n_closed, on=KEY_COLS, how="left")
    mm["n"] = mm["n"].fillna(0).astype(int)
    wins = tr.assign(w=(tr["net_pnl"] > 0).astype(float)).groupby(KEY_COLS)["w"].sum().rename("wins").reset_index()
    ps = tr[tr["net_pnl"] > 0].groupby(KEY_COLS)["net_pnl"].sum().rename("pos").reset_index()
    ns = tr[tr["net_pnl"] < 0].groupby(KEY_COLS)["net_pnl"].sum().rename("neg").reset_index()
    mm = mm.merge(wins, on=KEY_COLS, how="left").merge(ps, on=KEY_COLS, how="left").merge(ns, on=KEY_COLS, how="left")
    mm[["wins", "pos", "neg"]] = mm[["wins", "pos", "neg"]].fillna(0.0)
    exp_wr = np.where(mm["n"] > 0, mm["wins"] / mm["n"].replace(0, 1), 0.0)
    exp_pf = np.where(mm["neg"] == 0.0, np.where(mm["pos"] > 0, 999.0, 0.0), mm["pos"] / mm["neg"].abs())
    wr_bad = int((np.abs(mm["win_rate"].to_numpy() - exp_wr) > 1e-9).sum())
    pf_bad = int((np.abs(mm["profit_factor"].to_numpy() - exp_pf) > 1e-6).sum())
    C.add(f"{venue}: win_rate recompute", wr_bad == 0, f"mismatches={wr_bad}")
    C.add(f"{venue}: profit_factor recompute", pf_bad == 0, f"mismatches={pf_bad}")


def check_caps(venue, tr, C):
    if tr.empty:
        C.add(f"{venue}: concurrent positions <= 2", True, "no trades")
        return
    TKEY = ["slice", "min_score"]
    ev = pd.concat([
        tr[TKEY + ["symbol", "entry_ts"]].rename(columns={"entry_ts": "ts"}).assign(d=1),
        tr[TKEY + ["symbol", "exit_ts"]].rename(columns={"exit_ts": "ts"}).assign(d=-1),
    ], ignore_index=True).sort_values(TKEY + ["ts", "d"], kind="stable")
    ev["open"] = ev.groupby(TKEY)["d"].cumsum()
    mx = ev.groupby(TKEY)["open"].max()
    C.add(f"{venue}: concurrent closed positions <= max_positions", int((mx > 2).sum()) == 0,
          f"violations={int((mx > 2).sum())}; max_seen={int(mx.max())}")
    ev2 = ev.sort_values(TKEY + ["symbol", "ts", "d"], kind="stable")
    ev2["open_sym"] = ev2.groupby(TKEY + ["symbol"])["d"].cumsum()
    C.add(f"{venue}: same-symbol positions non-overlapping", int((ev2["open_sym"] > 1).sum()) == 0,
          f"violations={int((ev2['open_sym'] > 1).sum())}")
    C.add(f"{venue}: exit_ts > entry_ts",
          bool((tr["exit_ts"].to_numpy(np.int64) > tr["entry_ts"].to_numpy(np.int64)).all()),
          f"violations={int((tr['exit_ts'].to_numpy(np.int64) <= tr['entry_ts'].to_numpy(np.int64)).sum())}")


# ---------------------------------------------------------------------------
# Trade-level ledger audit (SPEC_V7 section 7.5)
# ---------------------------------------------------------------------------

def trade_audit(venue, tr, slices, cache):
    specs = EXCHANGE_SPECS[venue]
    sym_of = {"BTC": EXCHANGE_SYM[venue]["BTC"], "ETH": EXCHANGE_SYM[venue]["ETH"]}
    fine = {b: cache.fine(venue, sym_of[b]) for b in SYM_ORDER}
    cnt = defaultdict(int)
    ex_samples = defaultdict(list)

    def bad(kind, msg):
        cnt[kind] += 1
        if len(ex_samples[kind]) < 5:
            ex_samples[kind].append(msg)

    n_checked = 0
    for slice_name, sl_a, sl_b in slices:
        tsl = tr[tr["slice"] == slice_name]
        if len(tsl) == 0:
            continue
        feat = {}
        for b in SYM_ORDER:
            sr = slice_run(venue, sym_of[b], sl_a, sl_b, cache, TIMEFRAME)
            feat[b] = slice_features(sr)
        for (min_score, b), grp in tsl.groupby(["min_score", "symbol"], sort=False):
            sym = sym_of[b]
            sp = specs[sym]
            prec, tick, ct, step, minq, maxq = (
                sp["prec"], sp["tick"], sp["ct_val"], sp["qty_step"],
                sp["min_qty"], sp["max_qty"])
            f = feat[b]
            ts = f["ts"]
            n = len(ts)
            idx_of = {int(t): i for i, t in enumerate(ts)}
            c = f["c"]; h = f["h"]; l = f["l"]; atr = f["atr14"]
            sL = f["score_long"]; sS = f["score_short"]
            fb = fine[b]
            fts, fl, fh = fb["ts"], fb["low"], fb["high"]
            fifo = {int(t): i for i, t in enumerate(fts)} if len(fts) < 300000 else None

            def fine_idx(t):
                if fifo is not None:
                    return fifo.get(int(t))
                i = int(np.searchsorted(fts, t, side="left"))
                if i < len(fts) and int(fts[i]) == int(t):
                    return i
                return None

            for row in grp.itertuples(index=False):
                n_checked += 1
                key = f"{slice_name}/{min_score}/{b}/{row.entry_ts}"
                # --- timestamps / bars ---
                ets = int(row.entry_ts)
                xts = int(row.exit_ts)
                if ets % TF_MS["5m"] != 0:
                    bad("entry_ts_alignment", key)
                if xts % TF_MS[TIMEFRAME] != 0:
                    bad("exit_ts_alignment", key)
                w0 = ets - (ets % TF_MS[TIMEFRAME])
                ip = idx_of.get(w0)
                ix = idx_of.get(xts)
                if ip is None:
                    bad("fill_bar_missing", key)
                    continue
                if ix is None:
                    bad("exit_ts_missing", key)
                    continue
                if ip < 1 or int(ts[ip - 1]) != w0 - TF_MS[TIMEFRAME]:
                    bad("signal_bar_mapping", key)
                    continue
                isig = ip - 1
                if ix <= ip:
                    bad("exit_not_after_fill_bar", key)
                    continue

                side = 1 if row.side == "LONG" else -1
                # --- signal & limit reconstruction ---
                if side != -1:
                    bad("side_unexpected", key)
                if not (sS[isig] >= min_score and sS[isig] > sL[isig]):
                    bad("signal_score", f"{key} sS={sS[isig]} sL={sL[isig]}")
                base = round(float(c[isig]), prec)
                exp_limit = base + tick if side == -1 else base - tick
                if abs(float(row.entry_px) - exp_limit) > 1e-9:
                    bad("limit_reconstruction", f"{key} got={row.entry_px} exp={exp_limit}")

                # --- 5m fine touch + first touch ---
                fi = fine_idx(ets)
                if fi is None:
                    bad("fine_ts_missing", key)
                else:
                    px = float(row.entry_px)
                    touched = (fl[fi] <= px + 1e-9) if side == 1 else (fh[fi] >= px - 1e-9)
                    if not touched:
                        bad("fine_touch", f"{key} h={fh[fi]} l={fl[fi]} px={px}")
                    # no earlier touching 5m sub-bar inside the fill window
                    lo = int(np.searchsorted(fts, w0, side="left"))
                    for j in range(lo, fi):
                        earlier = (fl[j] <= px + 1e-9) if side == 1 else (fh[j] >= px - 1e-9)
                        if earlier:
                            bad("fine_first_touch", f"{key} earlier ts={fts[j]}")
                            break

                # --- sl/tp from signal-bar ATR ---
                sl_dist = max(2.5 * float(atr[isig]), 0.005 * float(c[isig]))
                tp_dist = 2.0 * sl_dist
                if side == -1:
                    sl = float(row.entry_px) + sl_dist
                    tp = float(row.entry_px) - tp_dist
                else:
                    sl = float(row.entry_px) - sl_dist
                    tp = float(row.entry_px) + tp_dist

                seg_h = h[ip + 1:ix + 1]
                seg_l = l[ip + 1:ix + 1]
                if side == -1:
                    trig = (seg_h >= sl) | (seg_l <= tp)
                else:
                    trig = (seg_l <= sl) | (seg_h >= tp)
                if not trig[-1]:
                    bad("exit_bar_no_trigger", key)
                elif bool(trig[:-1].any()):
                    bad("earlier_trigger", key)
                if side == -1:
                    exp_reason = "STOP_LOSS" if h[ix] >= sl else ("TAKE_PROFIT" if l[ix] <= tp else None)
                else:
                    exp_reason = "STOP_LOSS" if l[ix] <= sl else ("TAKE_PROFIT" if h[ix] >= tp else None)
                if exp_reason != row.reason:
                    bad("exit_trigger_reason", f"{key} got={row.reason} exp={exp_reason}")

                # --- exit price == governed close ---
                if abs(float(row.exit_px) - float(c[ix])) > 1e-9:
                    bad("exit_px_vs_close", f"{key} got={row.exit_px} close={c[ix]}")

                # --- fees / gross / net identities ---
                qty = float(row.qty)
                gross = (float(row.exit_px) - float(row.entry_px)) * qty * ct * side
                fees = MAKER_FEE * qty * ct * float(row.entry_px) + TAKER_FEE * qty * ct * float(row.exit_px)
                if abs(gross - float(row.gross_pnl)) > 1e-6:
                    bad("gross_identity", key)
                if abs(fees - float(row.fees)) > 1e-6:
                    bad("fees_identity", key)
                if abs((gross - fees) - float(row.net_pnl)) > 1e-6:
                    bad("net_identity", key)

                # --- grid / size checks ---
                if abs(float(row.entry_px) / tick - round(float(row.entry_px) / tick)) > 1e-6:
                    bad("entry_px_tick_grid", key)
                if abs(float(row.exit_px) / tick - round(float(row.exit_px) / tick)) > 1e-6:
                    bad("exit_px_tick_grid", key)
                if step > 0 and abs(qty / step - round(qty / step)) > 1e-6:
                    bad("qty_step_grid", key)
                if qty < minq - 1e-9:
                    bad("qty_below_min", key)
                if maxq is not None and qty > maxq + 1e-9:
                    bad("qty_above_max", key)
                if qty * ct * float(row.entry_px) <= 0:
                    bad("qty_nonpositive_notional", key)

    return n_checked, dict(cnt), dict(ex_samples)


# ---------------------------------------------------------------------------
# Provenance + governance checks
# ---------------------------------------------------------------------------

def check_provenance(venue, man, sm, cache, C):
    p = os.path.join(RESULTS_ROOT, venue, f"provenance_{venue}.json")
    if not os.path.isfile(p):
        C.add(f"{venue}: provenance exists", False, p)
        return
    prov = json.load(open(p, encoding="utf-8"))
    strat = prov.get("strategy_datasets", [])
    fine = prov.get("fine_refs", [])
    C.add(f"{venue}: provenance entries = 2 strategy + 2 fine = 4",
          len(strat) == 2 and len(fine) == 2 and prov.get("n_entries") == 4,
          f"{len(strat)}+{len(fine)}")
    C.add(f"{venue}: provenance manifest_sha256 matches manifest file",
          prov.get("manifest_sha256") == sha256_file(MANIFEST_PATH), prov.get("manifest_sha256"))

    ds_map = {f"{d['exchange']}/{d['symbol']}/10m": d for d in man["datasets"]}
    fine_map = {f"{r['exchange']}/{r['symbol']}/5m": r for r in man["source_5m_refs"]}
    ok_all = True
    detail = []
    for rec, mrec, is_fine in ([(r, ds_map.get(r["key"]), False) for r in strat]
                               + [(r, fine_map.get(r["key"]), True) for r in fine]):
        if mrec is None:
            ok_all = False
            detail.append(f"unknown {rec.get('key')}")
            continue
        k = rec["key"]
        if rec.get("path") != mrec["path"]:
            ok_all = False
            detail.append(f"path {k}")
        if not (rec.get("sha256") == rec.get("manifest_sha256") == rec.get("verified_sha256") == mrec["sha256"]):
            ok_all = False
            detail.append(f"sha {k}")
        if not (int(rec.get("rows")) == int(rec.get("manifest_rows")) == int(rec.get("verified_rows")) == int(mrec["rows"])):
            ok_all = False
            detail.append(f"rows {k}")
        if rec.get("governance_status") != mrec["governance_status"] or mrec["governance_status"] != "PASS":
            ok_all = False
            detail.append(f"status {k}")
    C.add(f"{venue}: provenance sha/rows/status match manifest & files", ok_all,
          "ok" if ok_all else "; ".join(detail[:5]))

    # fine 5m rows in slice window + per-slice strategy fed/consumed recompute
    slices = slices_for_venue(man, venue)
    exp = venue_expected(venue, man, cache)
    bad_f = bad_s = 0
    fb = cache.fine(venue, EXCHANGE_SYM[venue]["BTC"])
    fb2 = cache.fine(venue, EXCHANGE_SYM[venue]["ETH"])
    fine_ts = {"BTC": fb["ts"], "ETH": fb2["ts"]}
    for rec, is_fine in ([(r, False) for r in strat] + [(r, True) for r in fine]):
        b = EXCHANGE_SYM[venue].get(rec["symbol"])
        base = [k for k, v in EXCHANGE_SYM[venue].items() if v == rec["symbol"]][0]
        by = rec.get("by_slice", {})
        if set(by.keys()) != set(exp.keys()):
            bad_s += 1
            continue
        for name, a, bnd in slices:
            e = by[name]
            if is_fine:
                ts5 = fine_ts[base]
                lo = int(np.searchsorted(ts5, a, side="left"))
                hi = int(np.searchsorted(ts5, bnd, side="left"))
                nwin = hi - lo
                if int(e["rows_fed"]) != nwin or int(e["rows_consumed"]) != nwin:
                    bad_f += 1
            else:
                per = exp[name]["per"][rec["symbol"]]
                if int(e["rows_consumed"]) != per["slice"]:
                    bad_s += 1
                if int(e["rows_fed"]) != per["warmup"] + per["slice"]:
                    bad_s += 1
    C.add(f"{venue}: provenance per-slice strategy fed/consumed match recompute",
          bad_s == 0, f"bad={bad_s}")
    C.add(f"{venue}: provenance per-slice fine 5m rows in slice window match",
          bad_f == 0, f"bad={bad_f}")

    exam = prov.get("fine_rows_examined_by_configs_by_slice", {})
    sums = sm.groupby("slice")["rows_consumed_fine"].sum().to_dict()
    mism = sum(1 for k in sums if int(sums[k]) != int(exam.get(k, -1)))
    C.add(f"{venue}: summary rows_consumed_fine totals == provenance",
          mism == 0 and set(exam.keys()) == set(sums.keys()), f"mismatches={mism}")


def check_governance_recompute(man, cache, C):
    wa = json.load(open(WARMUP_AUDIT_PATH, encoding="utf-8"))
    entries = wa.get("entries", wa)
    n_entries = 0
    n_bad = 0
    mism = 0
    for venue in VENUES:
        slices = slices_for_venue(man, venue)
        for b in SYM_ORDER:
            sym = EXCHANGE_SYM[venue][b]
            bars = cache.bars(venue, sym, TIMEFRAME)
            close_dt = bars["ts"] + TF_MS[TIMEFRAME]
            for name, a, bnd in slices:
                k = f"{venue}/{sym}/{name}"
                n_entries += 1
                e = entries.get(k)
                if e is None:
                    mism += 1
                    continue
                wb = int(np.searchsorted(close_dt, a, side="right"))
                sb = int(np.searchsorted(close_dt, bnd, side="right")) - wb
                if int(e["warmup_bars"]) != wb or int(e["slice_bars"]) != sb:
                    mism += 1
                if int(e["warmup_bars"]) < 200 or int(e["slice_bars"]) <= 0:
                    n_bad += 1
    C.add("warmup_audit 426 entries PASS (warmup>=200, slice>0)",
          n_entries == 426 and n_bad == 0, f"checked={n_entries}, bad={n_bad}")
    C.add("warmup_audit matches independent recompute (manifest bounds)",
          mism == 0, f"mismatches={mism}")

    # manifest + audit report gate
    n_ds = len(man["datasets"]); n_ds_pass = sum(1 for d in man["datasets"] if d["governance_status"] == "PASS")
    n_f = len(man["source_5m_refs"]); n_f_pass = sum(1 for d in man["source_5m_refs"] if d["governance_status"] == "PASS")
    ar = json.load(open(AUDIT_PATH, encoding="utf-8"))
    C.add("governed v7 manifest: 6 10m + 6 5m refs PASS",
          n_ds == 6 and n_ds_pass == 6 and n_f == 6 and n_f_pass == 6,
          f"10m {n_ds_pass}/{n_ds}, 5m {n_f_pass}/{n_f}")
    C.add("audit_report overall PASS",
          ar.get("overall_status") == "PASS" and not ar.get("warmup_failures"),
          ar.get("overall_status"))
    # frozen SPEC_V7 section 2 contract table (+ precision fix: binance_um BTC prec=2/tick=0.01)
    want = {
        "binance_um": {"BTCUSDT": (1.0, 2, 0.01, 0.001, 0.001, 3, None),
                       "ETHUSDT": (1.0, 2, 0.01, 0.001, 0.001, 3, None)},
        "okx": {"BTC-USDT-SWAP": (0.01, 1, 0.1, 1.0, 1.0, 2, 500.0),
                "ETH-USDT-SWAP": (0.1, 2, 0.01, 1.0, 1.0, 2, 500.0)},
        "bybit": {"BTCUSDT": (1.0, 1, 0.1, 0.001, 0.001, 3, None),
                  "ETHUSDT": (1.0, 2, 0.01, 0.01, 0.01, 2, None)},
    }
    spec_bad = []
    for v, syms in want.items():
        for sym, tup in syms.items():
            sp = EXCHANGE_SPECS[v][sym]
            got = (sp["ct_val"], sp["prec"], sp["tick"], sp["qty_step"],
                   sp["min_qty"], sp["size_prec"], sp["max_qty"])
            if got != tup:
                spec_bad.append(f"{v}/{sym}: {got} != {tup}")
    C.add("frozen contract specs match SPEC_V7 section 2 (binance_um BTC prec=2/tick=0.01)",
          not spec_bad, "ok" if not spec_bad else "; ".join(spec_bad))

    C.add("manifest slice_counts 167/23/23",
          man.get("slice_counts") == VENUE_SLICE_COUNTS and
          all(len(man["slices_by_exchange"][v]) == VENUE_SLICE_COUNTS[v] for v in VENUES),
          str(man.get("slice_counts")))


# ---------------------------------------------------------------------------
# Spot checks against independent ref_sim_v7
# ---------------------------------------------------------------------------

def check_spots(sm_by_venue, tr_by_venue, C):
    try:
        R = _load_ref_sim()
    except Exception as e:  # pragma: no cover
        C.add("spot checks vs verify/ref_sim_v7", False, f"cannot import ref_sim_v7: {e}")
        return []
    out = []
    n_match = 0
    bad = []
    for venue, slc, sc in SPOTS:
        sm = sm_by_venue[venue]
        m = sm[(sm["slice"] == slc) & (sm["min_score"] == sc)]
        if len(m) == 0:
            bad.append(f"{venue}/{slc}/{sc}: missing row")
            out.append(dict(exchange=venue, slice=slc, min_score=sc, match=False,
                            status="missing_row"))
            continue
        row = m.iloc[0]
        r = R.sim(venue, slc, "BTC+ETH", sc, "short_only", "m2_limit_close", "sl250")
        ok_sum = (
            int(row.n_signals) == r["n_signals"]
            and int(row.n_orders) == r["n_orders"]
            and int(row.n_fills) == r["n_fills"]
            and int(row.n_trades_closed) == r["n_trades_closed"]
            and abs(float(row.gross_pnl) - r["gross_pnl"]) < 1e-2
            and abs(float(row.fees) - r["fees"]) < 1e-2
            and abs(float(row.net_pnl_realized) - r["net_pnl_realized"]) < 1e-2
            and abs(float(row.final_equity) - r["final_equity"]) < 1e-2
        )
        # trade-level ledger equality (order-insensitive)
        tr = tr_by_venue[venue]
        got = tr[(tr["slice"] == slc) & (tr["min_score"] == sc)].reset_index(drop=True)
        ref = r["trades"]
        cols = ["symbol", "side", "qty", "entry_ts", "exit_ts", "entry_px",
                "exit_px", "gross_pnl", "fees", "net_pnl", "reason"]
        ok_tr = len(got) == len(ref)
        if ok_tr and len(ref) > 0:
            g = got[cols].copy()
            g["entry_ts"] = g["entry_ts"].astype(np.int64)
            g["exit_ts"] = g["exit_ts"].astype(np.int64)
            rf = pd.DataFrame(ref)[cols].copy()
            rf["entry_ts"] = rf["entry_ts"].astype(np.int64)
            rf["exit_ts"] = rf["exit_ts"].astype(np.int64)
            g = g.sort_values(["entry_ts", "exit_ts", "symbol", "reason"]).reset_index(drop=True)
            rf = rf.sort_values(["entry_ts", "exit_ts", "symbol", "reason"]).reset_index(drop=True)
            for c_ in cols:
                if c_ in ("qty", "entry_px", "exit_px", "gross_pnl", "fees", "net_pnl"):
                    if not np.allclose(g[c_].astype(float), rf[c_].astype(float), atol=1e-6, rtol=0):
                        ok_tr = False
                        bad.append(f"{venue}/{slc}/{sc}: trade col {c_}")
                        break
                elif not g[c_].astype(str).equals(rf[c_].astype(str)):
                    ok_tr = False
                    bad.append(f"{venue}/{slc}/{sc}: trade col {c_}")
                    break
        ok = bool(ok_sum and ok_tr)
        n_match += int(ok)
        if not ok and ok_sum:
            bad.append(f"{venue}/{slc}/{sc}: trades mismatch")
        elif not ok:
            bad.append(f"{venue}/{slc}/{sc}: summary mismatch")
        out.append(dict(exchange=venue, slice=slc, min_score=sc, match=ok,
                        engine_trades=int(row.n_trades_closed), ref_trades=r["n_trades_closed"],
                        engine_final_eq=float(row.final_equity), ref_final_eq=r["final_equity"],
                        engine_fees=float(row.fees), ref_fees=r["fees"],
                        engine_signals=int(row.n_signals), ref_signals=r["n_signals"],
                        trades_match=bool(ok_tr)))
    C.add(f"spot checks vs verify/ref_sim_v7 ({len(SPOTS)} spots: summary+trades)",
          n_match == len(SPOTS), f"matched {n_match}/{len(SPOTS)}" + (f"; {bad[:3]}" if bad else ""))
    return out


# ---------------------------------------------------------------------------
# vbt reconciliation parts
# ---------------------------------------------------------------------------

def check_recon(venue, C):
    pp = os.path.join(RESULTS_ROOT, venue, "prov_parts")
    if not os.path.isdir(pp):
        C.add(f"{venue}: vbt reconciliation parts present", False, "missing prov_parts")
        return dict()
    agg = dict(max_eq=0.0, max_gross=0.0, max_fee=0.0, n_vbt=0, n_ledger=0, slices=0)
    for fn in sorted(os.listdir(pp)):
        if not fn.endswith(".recon.json"):
            continue
        with open(os.path.join(pp, fn), encoding="utf-8") as f:
            r = json.load(f)
        agg["max_eq"] = max(agg["max_eq"], float(r.get("max_eq", 0.0)))
        agg["max_gross"] = max(agg["max_gross"], float(r.get("max_gross", 0.0)))
        agg["max_fee"] = max(agg["max_fee"], float(r.get("max_fee", 0.0)))
        agg["n_vbt"] += int(r.get("n_vbt_trades", 0))
        agg["n_ledger"] += int(r.get("n_ledger_trades", 0))
        agg["slices"] += 1
    ok = (agg["slices"] == VENUE_SLICE_COUNTS[venue] and agg["n_vbt"] == agg["n_ledger"]
          and agg["max_eq"] < 1e-4 and agg["max_gross"] < 1e-6 and agg["max_fee"] < 1e-9)
    C.add(f"{venue}: vbt.Portfolio reconciliation (all slices)",
          ok, f"slices={agg['slices']} closed vbt={agg['n_vbt']} ledger={agg['n_ledger']} "
              f"max_eq={agg['max_eq']:.2e} max_gross={agg['max_gross']:.2e} max_fee={agg['max_fee']:.2e}")
    return agg


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exchange", choices=["all"] + VENUES, default="all")
    ap.add_argument("--skip-spots", action="store_true")
    args = ap.parse_args()

    t0 = time.time()
    man = read_manifest()
    C = Checks()
    cache = DataCache()
    venues = VENUES if args.exchange == "all" else [args.exchange]

    check_governance_recompute(man, cache, C)

    sm_by_venue = {}
    tr_by_venue = {}
    exp_by_venue = {}
    recon_by_venue = {}
    audit_by_venue = {}

    for venue in venues:
        sp = os.path.join(RESULTS_ROOT, venue, f"summary_{venue}.parquet")
        if not os.path.isfile(sp):
            C.add(f"{venue}: summary file exists", False, sp)
            continue
        sm = pd.read_parquet(sp)
        sm["min_score"] = sm["min_score"].astype(int)
        tr_files = sorted(f for f in os.listdir(os.path.join(RESULTS_ROOT, venue, "trades"))
                          if f.endswith(".parquet")) if os.path.isdir(
            os.path.join(RESULTS_ROOT, venue, "trades")) else []
        tr = pd.concat([pd.read_parquet(os.path.join(RESULTS_ROOT, venue, "trades", f))
                        for f in tr_files], ignore_index=True) if tr_files else pd.DataFrame(columns=TRADES_COLUMNS)
        C.add(f"{venue}: trades slice files == manifest slices",
              len(tr_files) == VENUE_SLICE_COUNTS[venue], f"{len(tr_files)} files")

        exp = venue_expected(venue, man, cache)
        check_summary(venue, sm, exp, C)
        check_trades_meta(venue, tr, sm, C)
        check_caps(venue, tr, C)
        check_provenance(venue, man, sm, cache, C)
        recon_by_venue[venue] = check_recon(venue, C)

        # trade-level ledger audit
        slices = slices_for_venue(man, venue)
        n_checked, cnt, samples = trade_audit(venue, tr, slices, cache)
        audit_by_venue[venue] = dict(n_checked=n_checked, violations=cnt, samples=samples)
        total_v = sum(cnt.values())
        C.add(f"{venue}: trade-level ledger audit ({n_checked} trades)",
              total_v == 0,
              "0 violations" if total_v == 0 else
              "; ".join(f"{k}={v}" for k, v in sorted(cnt.items())) + f" e.g. {str(samples)[:300]}")
        sm_by_venue[venue] = sm
        tr_by_venue[venue] = tr
        exp_by_venue[venue] = exp

    spots = []
    if not args.skip_spots and len(sm_by_venue) == len(VENUES):
        spots = check_spots(sm_by_venue, tr_by_venue, C)

    runtime = time.time() - t0
    overall = C.ok()
    passed = sum(1 for x in C.items if x["passed"])
    total = len(C.items)

    summary = dict(
        generated_utc=datetime.now(timezone.utc).isoformat(),
        runtime_sec=round(runtime, 1),
        overall="PASS" if overall else "FAIL",
        checks_passed=passed, checks_total=total,
        checks=C.items,
        recon=recon_by_venue,
        trade_audit=audit_by_venue,
        spots=spots,
        venues={v: dict(
            summary_rows=int(len(sm_by_venue[v])),
            trades=int(len(tr_by_venue[v])),
            slices=int(sm_by_venue[v]["slice"].nunique()),
            signals=int(sm_by_venue[v]["n_signals"].sum()),
            orders=int(sm_by_venue[v]["n_orders"].sum()),
            fills=int(sm_by_venue[v]["n_fills"].sum()),
            closed=int(sm_by_venue[v]["n_trades_closed"].sum()),
            open_end=int(sm_by_venue[v]["n_open_positions"].sum()),
            gross_pnl=float(sm_by_venue[v]["gross_pnl"].sum()),
            fees=float(sm_by_venue[v]["fees"].sum()),
            net_realized=float(sm_by_venue[v]["net_pnl_realized"].sum()),
            fine_rows=int(sm_by_venue[v]["rows_consumed_fine"].sum()),
        ) for v in sm_by_venue},
    )
    with open(os.path.join(HERE, "verify_summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, default=str)

    # ---------------- VERIFY.md ----------------
    lines = []
    lines.append("# Matrix v7 vectorbt engine - verification report")
    lines.append("")
    lines.append(f"Generated: {summary['generated_utc']}  ")
    lines.append(f"Self-check runtime: {runtime:.1f}s  ")
    lines.append(f"Overall: **{summary['overall']}** ({passed}/{total} checks)")
    lines.append("")
    lines.append("## Run summary")
    lines.append("")
    lines.append("- Governance gate enforced at run time (`check_governance`): v7 manifest 6/6 10m datasets PASS + 6/6 `source_5m_refs` PASS; "
                 "`warmup_audit.json` 426/426 entries with `warmup_bars >= 200` and `slice_bars > 0`; `audit_report.json` overall PASS.")
    lines.append("- Frozen v7 contract: timeframe=10m, sl_variant=sl250 (`sl_dist=max(2.5*ATR14, 0.005*c)`, `tp_dist=2*sl_dist`), "
                 "universe=BTC+ETH (max_positions=2, BTC->ETH), direction=short_only, entry_mode=m2_limit_close, min_score in {90,95,100}. "
                 "Slices read from `manifest.slices_by_exchange[venue]` (binance_um 167, okx 23, bybit 23).")
    lines.append("- v7 fine fill: pending m2_limit_close is evaluated on the next processed 10m bar; the fill window "
                 "`[bar.ts, bar.ts+600000)` is scanned over governed 5m sub-bars from `manifest.source_5m_refs`; first touch fills at `limit`, "
                 "`entry_ts` = that 5m sub-bar timestamp; no 5m touch => no fill (TTL=1 bar); exit checks start on the next processed 10m bar, exit at bar close, taker 5bps.")
    lines.append("- Engine files: `spec.py`, `data.py`, `features.py`, `engine.py` (numba state machine), `vbt_exec.py` (vbt.Portfolio reconciliation), "
                 "`run_vectorbt_matrix.py`, `self_check.py`. Results: `matrix_v7_20260915/results/vectorbt/{venue}/`.")
    lines.append("- Precision fix (per SPEC_V7 amendment from 104636): `binance_um` BTCUSDT price_precision=2 / tick=0.01 (was 1 / 0.1); ETHUSDT was already 2 / 0.01; okx/bybit unchanged. "
                 "`spec.py` updated and binance_um rerun in full (167 slices, log `logs/run_binance_um_precision_fix.log`); okx/bybit outputs carry over unchanged.")
    lines.append("- Run log: `matrix_v7_20260915/vectorbt_engine/logs/run_vectorbt_matrix.log` (all venues); `logs/run_binance_um_precision_fix.log` (binance_um rerun after precision fix); self-check log: `matrix_v7_20260915/vectorbt_engine/logs/self_check.log`.")
    lines.append("")
    lines.append("## Per-venue totals")
    lines.append("")
    lines.append("| venue | slices | summary rows | trades closed | signals | orders | fills | open @end | gross pnl | fees | net realized | 5m rows examined | max concurrent (closed) |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for v in sm_by_venue:
        s = summary["venues"][v]
        tr = tr_by_venue[v]
        mx = 0
        if len(tr):
            ev = pd.concat([tr[["slice", "min_score", "entry_ts"]].rename(columns={"entry_ts": "ts"}).assign(d=1),
                            tr[["slice", "min_score", "exit_ts"]].rename(columns={"exit_ts": "ts"}).assign(d=-1)],
                           ignore_index=True).sort_values(["slice", "min_score", "ts", "d"], kind="stable")
            ev["open"] = ev.groupby(["slice", "min_score"])["d"].cumsum()
            mx = int(ev["open"].max())
        lines.append(f"| {v} | {s['slices']} | {s['summary_rows']} | {s['closed']} | {s['signals']} | {s['orders']} | "
                     f"{s['fills']} | {s['open_end']} | {s['gross_pnl']:.2f} | {s['fees']:.2f} | {s['net_realized']:.2f} | "
                     f"{s['fine_rows']} | {mx} |")
    lines.append("")
    lines.append("## vbt.Portfolio reconciliation")
    lines.append("")
    lines.append("| venue | slices | vbt closed trades | ledger closed trades | max \\|equity diff\\| | max \\|gross diff\\| | max \\|fee diff\\| |")
    lines.append("|---|---|---|---|---|---|---|")
    for v, r in recon_by_venue.items():
        lines.append(f"| {v} | {r.get('slices', 0)} | {r.get('n_vbt', 0)} | {r.get('n_ledger', 0)} | "
                     f"{r.get('max_eq', 0):.2e} | {r.get('max_gross', 0):.2e} | {r.get('max_fee', 0):.2e} |")
    lines.append("")
    lines.append("## Spot checks vs independent `verify/ref_sim_v7.py`")
    lines.append("")
    if spots:
        lines.append(f"Matched {sum(1 for s in spots if s['match'])}/{len(spots)} spots (summary metrics + full trade ledger, order-insensitive).")
        lines.append("")
        lines.append("| venue | slice | min_score | trades (eng/ref) | final eq (eng/ref) | fees (eng/ref) | signals (eng/ref) | match |")
        lines.append("|---|---|---|---|---|---|---|---|")
        for s in spots:
            lines.append(f"| {s['exchange']} | {s['slice']} | {s['min_score']} | {s['engine_trades']}/{s['ref_trades']} | "
                         f"{s['engine_final_eq']:.4f}/{s['ref_final_eq']:.4f} | {s['engine_fees']:.4f}/{s['ref_fees']:.4f} | "
                         f"{s['engine_signals']}/{s['ref_signals']} | {'PASS' if s['match'] else 'FAIL'} |")
    else:
        lines.append("(skipped)")
    lines.append("")
    lines.append("## Checks")
    lines.append("")
    lines.append("| check | result | detail |")
    lines.append("|---|---|---|")
    for it in C.items:
        d = it["detail"].replace("|", "\\|")
        lines.append(f"| {it['name']} | {'PASS' if it['passed'] else 'FAIL'} | {d} |")
    lines.append("")
    with open(os.path.join(HERE, "VERIFY.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    print(f"\nOverall: {summary['overall']} ({passed}/{total}) in {runtime:.1f}s", flush=True)
    sys.exit(0 if overall else 1)


if __name__ == "__main__":
    main()
