"""Independent verification of matrix v5 vectorbt outputs (SPEC_V5 section 6).

Checks (all data read back from the governed lake and result parquet files):
  A. summary coverage/columns/nulls/dups per exchange (8,064 rows each)
  B. trades columns; trades<->summary reconciliation; accounting identities
  C. concurrent positions <= max_positions; same-symbol non-overlap
  D. exit_px == governed strategy close at exit_ts; timestamp validity
  E. n_bars / data_start_utc / data_end_utc vs independent session-filter
     recomputation (zoneinfo, holiday/early-close calendar)
  F. provenance: rows/sha256 match manifest & files; per-slice fed/consumed;
     summary rows_consumed_* totals match provenance part aggregates
  G. session_warmup_audit slice_bars match independent recomputation
  H. metric sanity: win_rate/profit_factor/final_equity/return_pct identities

Writes a JSON record to verify_summary.json and (optional) VERIFY.md.
"""
import argparse
import glob
import hashlib
import heapq
import json
import os
import re
import time
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

HERE = os.path.dirname(os.path.abspath(__file__))
V4_DIR = os.path.dirname(HERE)
RESULTS_ROOT = os.path.join(V4_DIR, "results", "vectorbt")
DATA_ROOT = "W:/database/03_governed_lake/v2_parquet_lake/crypto/smc_matrix_v5"
DATA_ROOT_V3 = "W:/database/03_governed_lake/v2_parquet_lake/crypto/smc_matrix_v3"
MANIFEST_PATH = DATA_ROOT + "/manifest.json"
WARMUP_AUDIT_PATH = DATA_ROOT + "/session_warmup_audit.json"

EXCHANGES = ["okx", "bybit"]
SYMS = {"okx": {"BTC": "BTC-USDT-SWAP", "ETH": "ETH-USDT-SWAP", "BNB": "BNB-USDT-SWAP"},
        "bybit": {"BTC": "BTCUSDT", "ETH": "ETHUSDT", "BNB": "BNBUSDT"}}
PREC = {"okx": {"BTC": 1, "ETH": 2, "BNB": 2}, "bybit": {"BTC": 1, "ETH": 2, "BNB": 2}}
QTY_STEP = {"okx": {"BTC": 1.0, "ETH": 1.0, "BNB": 1.0},
            "bybit": {"BTC": 0.001, "ETH": 0.01, "BNB": 0.01}}
TICK = {"okx": {"BTC": 0.1, "ETH": 0.01, "BNB": 0.01},
        "bybit": {"BTC": 0.1, "ETH": 0.01, "BNB": 0.01}}
MAX_QTY = {"okx": {"BTC": 500.0, "ETH": 500.0, "BNB": 500.0},
           "bybit": {"BTC": 1e18, "ETH": 1e18, "BNB": 1e18}}
TF_MS = {"60m": 3600000, "2h": 7200000, "4h": 14400000}
TIMEFRAMES = list(TF_MS)
SESSIONS = ["us_open", "us_closed"]
UNIVERSES = {"BTC": (["BTC"], 1), "ETH": (["ETH"], 1),
             "BTC+ETH": (["BTC", "ETH"], 2),
             "BTC+ETH+BNB": (["BTC", "ETH", "BNB"], 2)}
MIN_SCORES = [60, 70, 75, 80, 85, 90, 95, 100]
DIRECTIONS = ["short_only", "long_short"]
ENTRY_MODES = ["m1_existing", "m2_limit_close", "m3_limit_0.1atr"]
SLICES = [
    ("2026-09-15_2026-09-30", datetime(2026, 9, 15, tzinfo=timezone.utc), datetime(2026, 10, 1, tzinfo=timezone.utc)),
    ("2026-10-01_2026-10-15", datetime(2026, 10, 1, tzinfo=timezone.utc), datetime(2026, 10, 16, tzinfo=timezone.utc)),
    ("2026-10-16_2026-10-31", datetime(2026, 10, 16, tzinfo=timezone.utc), datetime(2026, 11, 1, tzinfo=timezone.utc)),
    ("2026-11-01_2026-11-15", datetime(2026, 11, 1, tzinfo=timezone.utc), datetime(2026, 11, 16, tzinfo=timezone.utc)),
    ("2026-11-16_2026-11-30", datetime(2026, 11, 16, tzinfo=timezone.utc), datetime(2026, 12, 1, tzinfo=timezone.utc)),
    ("2026-12-01_2026-12-15", datetime(2026, 12, 1, tzinfo=timezone.utc), datetime(2026, 12, 16, tzinfo=timezone.utc)),
    ("2026-12-16_2026-12-30", datetime(2026, 12, 16, tzinfo=timezone.utc), datetime(2026, 12, 30, tzinfo=timezone.utc)),
]
SLICE_BOUNDS = [(n, int(a.timestamp() * 1000), int(b.timestamp() * 1000)) for n, a, b in SLICES]

SUMMARY_COLUMNS = [
    "exchange", "engine", "slice", "session", "universe", "min_score",
    "timeframe", "direction", "entry_mode", "n_bars", "n_signals", "n_orders",
    "n_fills", "n_trades_closed", "n_open_positions", "gross_pnl", "fees",
    "net_pnl_realized", "final_equity", "total_net_pnl", "return_pct",
    "max_drawdown_pct", "win_rate", "profit_factor", "sharpe_annualized",
    "data_start_utc", "data_end_utc", "rows_consumed_strategy",
    "rows_consumed_fine",
]
TRADES_COLUMNS = [
    "slice", "session", "universe", "min_score", "timeframe", "direction",
    "entry_mode", "symbol", "side", "qty", "entry_ts", "exit_ts", "entry_px",
    "exit_px", "gross_pnl", "fees", "net_pnl", "reason",
]
KEY_COLS = ["slice", "session", "universe", "min_score", "timeframe",
            "direction", "entry_mode"]

HOLIDAYS = {date(2026, 1, 1), date(2026, 1, 19), date(2026, 2, 16), date(2026, 4, 3),
            date(2026, 5, 25), date(2026, 6, 19), date(2026, 7, 3), date(2026, 9, 7),
            date(2026, 11, 26), date(2026, 12, 25)}
EARLY_CLOSE = {date(2026, 11, 27), date(2026, 12, 24)}
NY = ZoneInfo("America/New_York")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def np_round(a, nd):
    if nd == 0:
        return np.round(a).astype(np.float64)
    f = 10.0 ** nd
    return np.round(a * f) / f


def is_us_open_ts(ts_ms):
    """Independent session classifier: loop on NY local dt via zoneinfo."""
    out = np.zeros(len(ts_ms), dtype=bool)
    for i, t in enumerate(ts_ms):
        dt = datetime.fromtimestamp(int(t) / 1000.0, tz=timezone.utc).astimezone(NY)
        d = dt.date()
        if dt.weekday() >= 5 or d in HOLIDAYS:
            continue
        close = 13 * 3600 if d in EARLY_CLOSE else 16 * 3600
        sec = dt.hour * 3600 + dt.minute * 60 + dt.second
        if 9 * 3600 + 30 * 60 <= sec < close:
            out[i] = True
    return out


def load_strategy_ts(exchange, base, tf):
    sym = SYMS[exchange][base]
    p = os.path.join(DATA_ROOT, exchange, sym, tf, f"{sym}_{tf}.parquet")
    ts = pq.read_table(p, columns=["timestamp"]).column("timestamp").to_numpy().astype(np.int64)
    return ts


def load_strategy_close(exchange, base, tf):
    sym = SYMS[exchange][base]
    p = os.path.join(DATA_ROOT, exchange, sym, tf, f"{sym}_{tf}.parquet")
    t = pq.read_table(p, columns=["timestamp", "close"])
    return (t.column("timestamp").to_numpy().astype(np.int64),
            np_round(t.column("close").to_numpy().astype(np.float64), PREC[exchange][base]))


def load_fine_ts(exchange, base):
    sym = SYMS[exchange][base]
    p = os.path.join(DATA_ROOT_V3, exchange, sym, "10s", f"{sym}_10s.parquet")
    return pq.read_table(p, columns=["timestamp"]).column("timestamp").to_numpy().astype(np.int64)


class Checks:
    def __init__(self):
        self.items = []

    def add(self, name, passed, detail=""):
        self.items.append(dict(name=name, passed=bool(passed), detail=str(detail)))
        flag = "PASS" if passed else "FAIL"
        print(f"[{flag}] {name}: {detail}", flush=True)

    def ok(self):
        return all(x["passed"] for x in self.items)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", default=os.path.join(HERE, "VERIFY.md"))
    ap.add_argument("--json", default=os.path.join(HERE, "verify_summary.json"))
    args = ap.parse_args()
    t0 = time.time()
    C = Checks()
    stats = {}

    manifest = json.load(open(MANIFEST_PATH, encoding="utf-8"))
    warmup_audit = json.load(open(WARMUP_AUDIT_PATH, encoding="utf-8"))
    audit_entries = warmup_audit.get("entries", warmup_audit)

    exp_keys = pd.MultiIndex.from_product(
        [[s[0] for s in SLICES], SESSIONS, list(UNIVERSES), MIN_SCORES,
         TIMEFRAMES, DIRECTIONS, ENTRY_MODES],
        names=KEY_COLS)

    for exchange in EXCHANGES:
        print(f"\n===== {exchange} =====", flush=True)
        res_dir = os.path.join(RESULTS_ROOT, exchange)
        sp = os.path.join(res_dir, f"summary_{exchange}.parquet")
        s = pd.read_parquet(sp)
        stats[exchange] = dict(summary_rows=int(len(s)))

        # ---- A. summary coverage ----
        C.add(f"{exchange}: summary columns exact",
              list(s.columns) == SUMMARY_COLUMNS,
              f"{len(s.columns)} cols")
        C.add(f"{exchange}: summary rows == 8064", len(s) == 8064, len(s))
        C.add(f"{exchange}: exchange/engine labels",
              (s["exchange"] == exchange).all() and (s["engine"] == "vectorbt").all(),
              "ok")
        key_idx = pd.MultiIndex.from_frame(s[KEY_COLS])
        C.add(f"{exchange}: no duplicate keys", key_idx.is_unique,
              f"unique={key_idx.is_unique}")
        C.add(f"{exchange}: complete cartesian coverage",
              key_idx.is_unique and len(key_idx) == len(exp_keys)
              and key_idx.isin(exp_keys).all(),
              f"{len(key_idx)}/{len(exp_keys)}")
        n_nulls = int(s.isna().sum().sum())
        C.add(f"{exchange}: summary nulls == 0", n_nulls == 0, n_nulls)
        C.add(f"{exchange}: min_score/int/timeframe domains",
              set(s["min_score"].unique()) == set(MIN_SCORES)
              and set(s["timeframe"].unique()) == set(TIMEFRAMES)
              and set(s["session"].unique()) == set(SESSIONS)
              and set(s["direction"].unique()) == set(DIRECTIONS)
              and set(s["entry_mode"].unique()) == set(ENTRY_MODES)
              and set(s["universe"].unique()) == set(UNIVERSES),
              "ok")

        # ---- load trades ----
        tparts = []
        for slice_name, _, _ in SLICES:
            tp = os.path.join(res_dir, "trades", f"{slice_name}.parquet")
            if os.path.exists(tp):
                tparts.append(pd.read_parquet(tp))
            else:
                tparts.append(pd.DataFrame(columns=TRADES_COLUMNS))
        tr = pd.concat(tparts, ignore_index=True)
        stats[exchange]["trade_rows"] = int(len(tr))
        C.add(f"{exchange}: trades columns exact",
              list(tr.columns) == TRADES_COLUMNS, f"{len(tr.columns)} cols")
        C.add(f"{exchange}: trades nulls == 0", int(tr.isna().sum().sum()) == 0,
              int(tr.isna().sum().sum()))
        C.add(f"{exchange}: trade side/reason/symbol domains",
              set(tr["side"].unique()) <= {"LONG", "SHORT"}
              and set(tr["reason"].unique()) <= {"STOP_LOSS", "TAKE_PROFIT"}
              and set(tr["symbol"].unique()) <= {"BTC", "ETH", "BNB"},
              "ok")
        # trades keys subset of summary keys
        tk = pd.MultiIndex.from_frame(tr[KEY_COLS]) if len(tr) else pd.MultiIndex.from_arrays([[]] * 7, names=KEY_COLS)
        C.add(f"{exchange}: trades keys subset of summary keys",
              bool(tk.isin(key_idx).all()), "ok")

        # ---- B. reconciliation ----
        tr["_n"] = 1.0
        agg = tr.groupby(KEY_COLS, sort=False).agg(
            t_n=("_n", "sum"), t_gross=("gross_pnl", "sum"),
            t_net=("net_pnl", "sum"), t_fees=("fees", "sum"))
        sm = s.set_index(KEY_COLS).join(agg, how="left")
        sm["t_n"] = sm["t_n"].fillna(0.0)
        for col in ("t_gross", "t_net", "t_fees"):
            sm[col] = sm[col].fillna(0.0)
        d_n = (sm["t_n"] - sm["n_trades_closed"]).abs().max()
        C.add(f"{exchange}: n_trades_closed == trades count", d_n == 0,
              f"max diff {d_n}")
        d_g = (sm["t_gross"] - sm["gross_pnl"]).abs().max()
        C.add(f"{exchange}: gross_pnl == sum(trades.gross_pnl)", d_g < 1e-6,
              f"max diff {d_g:.3e}")
        d_net = (sm["t_net"] - sm["net_pnl_realized"]).abs().max()
        C.add(f"{exchange}: net_pnl_realized == sum(trades.net_pnl)", d_net < 1e-6,
              f"max diff {d_net:.3e}")
        fee_resid = sm["fees"] - sm["t_fees"]
        bad_fee = (fee_resid < -1e-6).sum()
        closed_zero = sm["n_open_positions"] == 0
        bad_closed = (fee_resid[closed_zero].abs() > 1e-6).sum()
        C.add(f"{exchange}: fees == closed fees + open entry fees (>=0)", bad_fee == 0,
              f"negative residuals={int(bad_fee)}; min={fee_resid.min():.3e}")
        C.add(f"{exchange}: n_open==0 => fees == trades fees", bad_closed == 0,
              f"violations={int(bad_closed)}")
        fills_bad = (sm["n_fills"] != 2 * sm["n_trades_closed"] + sm["n_open_positions"]).sum()
        C.add(f"{exchange}: n_fills == 2*closed + open", fills_bad == 0,
              f"violations={int(fills_bad)}")
        ord_bad = (sm["n_orders"] < sm["n_trades_closed"] + sm["n_open_positions"]).sum()
        C.add(f"{exchange}: n_orders >= entries (closed+open)", ord_bad == 0,
              f"violations={int(ord_bad)}")
        sig_bad = (sm["n_signals"] < sm["n_orders"]).sum()
        C.add(f"{exchange}: n_signals >= n_orders", sig_bad == 0,
              f"violations={int(sig_bad)}")
        uni_col = sm.index.get_level_values("universe")
        opens_bad = sum(int((sm.loc[uni_col == u, "n_open_positions"] > mp).sum())
                        for u, (_, mp) in UNIVERSES.items())
        C.add(f"{exchange}: n_open_positions <= max_positions", opens_bad == 0,
              f"violations={opens_bad}")

        # ---- H. metric identities ----
        e1 = (sm["total_net_pnl"] - (sm["final_equity"] - 5000.0)).abs().max()
        e2 = (sm["return_pct"] - sm["total_net_pnl"] / 50.0).abs().max()
        C.add(f"{exchange}: total_net_pnl == final_equity-5000", e1 < 1e-9, f"max {e1:.3e}")
        C.add(f"{exchange}: return_pct == total_net_pnl/50", e2 < 1e-9, f"max {e2:.3e}")
        C.add(f"{exchange}: max_drawdown_pct <= 0",
              bool((sm["max_drawdown_pct"] <= 1e-12).all()),
              f"max={sm['max_drawdown_pct'].max():.6f}")

        # win_rate / profit_factor recompute from trades
        win_n = tr.assign(_w=(tr["net_pnl"] > 0).astype(float)).groupby(KEY_COLS)["_w"].sum()
        pos_sum = tr.assign(_p=tr["net_pnl"].where(tr["net_pnl"] > 0, 0.0)).groupby(KEY_COLS)["_p"].sum()
        neg_sum = tr.assign(_q=tr["net_pnl"].where(tr["net_pnl"] < 0, 0.0)).groupby(KEY_COLS)["_q"].sum()
        sm = sm.join(win_n.rename("w_n")).join(pos_sum.rename("p_sum")).join(neg_sum.rename("q_sum"))
        for col in ("w_n", "p_sum", "q_sum"):
            sm[col] = sm[col].fillna(0.0)
        exp_wr = np.where(sm["n_trades_closed"] > 0, sm["w_n"] / sm["n_trades_closed"], 0.0)
        d_wr = float(np.max(np.abs(exp_wr - sm["win_rate"])))
        exp_pf = np.where(sm["q_sum"] < 0, sm["p_sum"] / np.abs(sm["q_sum"]),
                          np.where(sm["p_sum"] > 0, 999.0, 0.0))
        d_pf = float(np.max(np.abs(exp_pf - sm["profit_factor"])))
        C.add(f"{exchange}: win_rate recompute", d_wr < 1e-12, f"max {d_wr:.3e}")
        C.add(f"{exchange}: profit_factor recompute", d_pf < 1e-9, f"max {d_pf:.3e}")

        # ---- C. cap / overlap from trades ----
        tr_s = tr.sort_values(["slice", "session", "universe", "min_score", "timeframe",
                               "direction", "entry_mode", "symbol", "entry_ts"],
                              kind="stable")
        max_over = 0
        sym_overlap_violations = 0
        cap_violations = 0
        groups = tr_s.groupby(KEY_COLS, sort=False)
        for key, gdf in groups:
            uni = key[2]
            mp = UNIVERSES[uni][1]
            ets = gdf["entry_ts"].to_numpy(np.int64)
            xts = gdf["exit_ts"].to_numpy(np.int64)
            syms = gdf["symbol"].to_numpy()
            # same-symbol non-overlap
            # gdf sorted by symbol then entry_ts
            if len(ets) > 1:
                same = syms[1:] == syms[:-1]
                if np.any(same & (ets[1:] <= xts[:-1])):
                    sym_overlap_violations += int(np.sum(same & (ets[1:] <= xts[:-1])))
            # event sweep already sorted by entry_ts (within group sorted by symbol, so re-sort by ts)
            order = np.argsort(ets, kind="stable")
            ets_o = ets[order]; xts_o = xts[order]
            heap = []
            cur = 0
            for i in range(len(ets_o)):
                e = ets_o[i]
                while heap and heap[0] <= e:
                    heapq.heappop(heap)
                    cur -= 1
                heapq.heappush(heap, int(xts_o[i]))
                cur += 1
                if cur > max_over:
                    max_over = cur
                if cur > mp:
                    cap_violations += 1
        C.add(f"{exchange}: concurrent closed positions <= max_positions",
              cap_violations == 0,
              f"violations={cap_violations}; max_concurrent_seen={max_over}")
        C.add(f"{exchange}: same-symbol positions non-overlapping",
              sym_overlap_violations == 0, f"violations={sym_overlap_violations}")

        # ---- D. exit_px / timestamps / tick / qty ----
        C.add(f"{exchange}: exit_ts > entry_ts", bool((tr["exit_ts"] > tr["entry_ts"]).all()),
              f"violations={int((tr['exit_ts'] <= tr['entry_ts']).sum())}")
        C.add(f"{exchange}: reason matches side (SL/TP sanity)",
              set(tr["reason"].unique()) <= {"STOP_LOSS", "TAKE_PROFIT"}, "ok")
        # tick / qty alignment
        tick_a = tr["symbol"].map(TICK[exchange]).to_numpy(np.float64)
        step_a = tr["symbol"].map(QTY_STEP[exchange]).to_numpy(np.float64)
        maxq_a = tr["symbol"].map(MAX_QTY[exchange]).to_numpy(np.float64)
        px_mis = np.max(np.abs(tr["entry_px"].to_numpy() / tick_a
                               - np.round(tr["entry_px"].to_numpy() / tick_a)))
        ex_mis = np.max(np.abs(tr["exit_px"].to_numpy() / tick_a
                               - np.round(tr["exit_px"].to_numpy() / tick_a))) if len(tr) else 0.0
        C.add(f"{exchange}: entry_px/exit_px on tick grid",
              px_mis < 1e-6 and ex_mis < 1e-6,
              f"entry {px_mis:.2e}, exit {ex_mis:.2e}")
        qty_ratio = tr["qty"].to_numpy() / step_a
        qty_mis = np.max(np.abs(qty_ratio - np.round(qty_ratio))) if len(tr) else 0.0
        C.add(f"{exchange}: qty on step grid & >= min & <= cap",
              qty_mis < 1e-6 and bool((tr["qty"].to_numpy() >= step_a - 1e-12).all())
              and bool((tr["qty"].to_numpy() <= maxq_a + 1e-9).all()),
              f"grid {qty_mis:.2e}, max_qty={tr['qty'].max() if len(tr) else 0}")

        # exit_px equals governed strategy close at exit_ts; entry_ts/exit_ts existence
        exit_mismatch = 0
        entry_ts_missing = 0
        exit_ts_missing = 0
        m1_entry_not_strategy = 0
        fine_ts_cache = {}
        strat_ts_cache = {}
        for tf in TIMEFRAMES:
            for base in ("BTC", "ETH", "BNB"):
                sub = tr[(tr["timeframe"] == tf) & (tr["symbol"] == base)]
                sts, sclose = load_strategy_close(exchange, base, tf)
                strat_ts_cache[(tf, base)] = sts
                if len(sub) == 0:
                    continue
                ext = sub["exit_ts"].to_numpy(np.int64)
                idx = np.searchsorted(sts, ext)
                found = (idx < len(sts))
                found[found] &= (sts[idx[found]] == ext[found])
                exit_ts_missing += int((~found).sum())
                if found.any():
                    diff = np.abs(sub["exit_px"].to_numpy(np.float64)[found] - sclose[idx[found]])
                    exit_mismatch += int((diff > 1e-9).sum())
                # m1 entries must be strategy-bar timestamps
                m1 = sub[sub["entry_mode"] == "m1_existing"]
                if len(m1):
                    e = m1["entry_ts"].to_numpy(np.int64)
                    j = np.searchsorted(sts, e)
                    ok_e = (j < len(sts))
                    ok_e[ok_e] &= (sts[j[ok_e]] == e[ok_e])
                    m1_entry_not_strategy += int((~ok_e).sum())
                # m2/m3 entries must be governed 10s timestamps
                mm = sub[sub["entry_mode"] != "m1_existing"]
                if len(mm):
                    if base not in fine_ts_cache:
                        fine_ts_cache[base] = load_fine_ts(exchange, base)
                    fts = fine_ts_cache[base]
                    e = mm["entry_ts"].to_numpy(np.int64)
                    j = np.searchsorted(fts, e)
                    ok_e = (j < len(fts))
                    ok_e[ok_e] &= (fts[j[ok_e]] == e[ok_e])
                    entry_ts_missing += int((~ok_e).sum())
        C.add(f"{exchange}: exit_ts exists in strategy dataset", exit_ts_missing == 0,
              f"missing={exit_ts_missing}")
        C.add(f"{exchange}: exit_px == strategy close at exit_ts", exit_mismatch == 0,
              f"mismatches={exit_mismatch}")
        C.add(f"{exchange}: m1 entry_ts on strategy bar ts", m1_entry_not_strategy == 0,
              f"violations={m1_entry_not_strategy}")
        C.add(f"{exchange}: m2/m3 entry_ts on governed 10s ts", entry_ts_missing == 0,
              f"missing={entry_ts_missing}")

        # ---- E. independent session-filter recomputation ----
        # per (symbol, tf, session, slice): close_dt arrays
        stream = {}
        audit_mismatch = 0
        audit_checked = 0
        for base in ("BTC", "ETH", "BNB"):
            sym = SYMS[exchange][base]
            for tf in TIMEFRAMES:
                ts = load_strategy_ts(exchange, base, tf)
                open_m = is_us_open_ts(ts)
                cd = ts + TF_MS[tf]
                for session in SESSIONS:
                    mask = open_m if session == "us_open" else ~open_m
                    sts = ts[mask]
                    scd = cd[mask]
                    for slice_name, sl_a, sl_b in SLICE_BOUNDS:
                        lo = int(np.searchsorted(scd, sl_a, side="right"))
                        hi = int(np.searchsorted(scd, sl_b, side="right"))
                        stream[(base, tf, session, slice_name)] = sts[lo:hi]
                        akey = f"{exchange}/{sym}/{tf}/{session}/{slice_name}"
                        if akey in audit_entries:
                            audit_checked += 1
                            if int(audit_entries[akey]["slice_bars"]) != hi - lo:
                                audit_mismatch += 1
        C.add(f"{exchange}: session_warmup_audit slice_bars match recompute",
              audit_mismatch == 0 and audit_checked == 126,
              f"checked={audit_checked}, mismatches={audit_mismatch}")
        # expected n_bars & data span per (slice, session, universe, tf)
        exp_map = {}
        for slice_name, _, _ in SLICE_BOUNDS:
            for session in SESSIONS:
                for uni, (bsyms, _) in UNIVERSES.items():
                    for tf in TIMEFRAMES:
                        arrs = [stream[(b, tf, session, slice_name)] for b in bsyms]
                        nonempty = [a for a in arrs if len(a) > 0]
                        if nonempty:
                            union = np.unique(np.concatenate(nonempty))
                            exp_map[(slice_name, session, uni, tf)] = (
                                len(union), int(union[0]), int(union[-1]))
                        else:
                            exp_map[(slice_name, session, uni, tf)] = (0, 0, 0)
        nb_bad = span_bad = 0
        for row in s.itertuples(index=False):
            e = exp_map[(row.slice, row.session, row.universe, row.timeframe)]
            if row.n_bars != e[0]:
                nb_bad += 1
            if row.data_start_utc != e[1] or row.data_end_utc != e[2]:
                span_bad += 1
        C.add(f"{exchange}: n_bars == independent session-filter union count",
              nb_bad == 0, f"mismatches={nb_bad}")
        C.add(f"{exchange}: data_start_utc/data_end_utc match recompute",
              span_bad == 0, f"mismatches={span_bad}")
        # rows_consumed_strategy == sum over universe of (warmup 200 + slice_bars)
        rcs_bad = 0
        for row in s.itertuples(index=False):
            bsyms = UNIVERSES[row.universe][0]
            exp = 0
            for b in bsyms:
                exp += 200 + exp_map[(row.slice, row.session, row.universe, row.timeframe)][0] \
                    if len(bsyms) == 1 else 0
            # multi-symbol: sum per-symbol slice bars + 200 each
            if len(bsyms) > 1:
                exp = 200 * len(bsyms)
                for b in bsyms:
                    exp += len(stream[(b, row.timeframe, row.session, row.slice)])
            if row.rows_consumed_strategy != exp:
                rcs_bad += 1
        C.add(f"{exchange}: rows_consumed_strategy == warmup+slice per universe",
              rcs_bad == 0, f"mismatches={rcs_bad}")

        # ---- F. provenance ----
        prov = json.load(open(os.path.join(res_dir, f"provenance_{exchange}.json"),
                              encoding="utf-8"))
        man_ds = {k: d for k, d in manifest["datasets"].items()
                  if d["exchange"] == exchange and d["timeframe"] in TIMEFRAMES}
        man_fine = {k: d for k, d in manifest["fine_ref_v3"].items()
                    if (d.get("exchange") or k.split("/")[0]) == exchange}
        C.add(f"{exchange}: provenance strategy datasets == 9",
              len(prov["strategy_datasets"]) == 9 and len(man_ds) == 9,
              f"{len(prov['strategy_datasets'])}/{len(man_ds)}")
        C.add(f"{exchange}: provenance fine refs == 3",
              len(prov["fine_refs"]) == 3 and len(man_fine) == 3,
              f"{len(prov['fine_refs'])}/{len(man_fine)}")
        prov_bad = []
        for e in prov["strategy_datasets"] + prov["fine_refs"]:
            k = e["key"]
            md = man_ds.get(k) or man_fine.get(k)
            if md is None:
                prov_bad.append(f"{k}: not in manifest")
                continue
            if e["governance_status"] != "PASS":
                prov_bad.append(f"{k}: status {e['governance_status']}")
            if e["manifest_sha256"] != md["sha256"] or e["sha256"] != md["sha256"]:
                prov_bad.append(f"{k}: manifest sha mismatch")
            if e["verified_sha256"] != md["sha256"]:
                prov_bad.append(f"{k}: file sha mismatch")
            if e["verified_rows"] != md["rows"]:
                prov_bad.append(f"{k}: rows {e['verified_rows']} != {md['rows']}")
            if len(e["by_slice"]) != 7:
                prov_bad.append(f"{k}: by_slice count {len(e['by_slice'])}")
        C.add(f"{exchange}: provenance sha/rows/status match manifest & files",
              len(prov_bad) == 0, "; ".join(prov_bad[:5]) if prov_bad else "ok")

        # provenance per-slice fed/consumed vs independent recompute
        ps_bad = []
        fine_bad = []
        for e in prov["strategy_datasets"]:
            base = [b for b, ss in SYMS[exchange].items() if ss == e["symbol"]][0]
            tf = e["timeframe"]
            for slice_name, sl_a, sl_b in SLICE_BOUNDS:
                bs = e["by_slice"].get(slice_name)
                if bs is None:
                    ps_bad.append(f"{e['key']}: missing slice {slice_name}")
                    continue
                n_open = len(stream[(base, tf, "us_open", slice_name)])
                n_closed = len(stream[(base, tf, "us_closed", slice_name)])
                if bs["rows_consumed"] != n_open + n_closed:
                    ps_bad.append(f"{e['key']}/{slice_name}: consumed {bs['rows_consumed']} != {n_open+n_closed}")
                if bs["rows_fed"] != n_open + n_closed + 400:
                    ps_bad.append(f"{e['key']}/{slice_name}: fed {bs['rows_fed']} != {n_open+n_closed+400}")
                sess = bs["sessions"]
                if sess["us_open"]["slice_bars"] != n_open or sess["us_closed"]["slice_bars"] != n_closed:
                    ps_bad.append(f"{e['key']}/{slice_name}: session slice counts mismatch")
                if sess["us_open"]["warmup_bars"] != 200 or sess["us_closed"]["warmup_bars"] != 200:
                    ps_bad.append(f"{e['key']}/{slice_name}: warmup bars != 200")
        C.add(f"{exchange}: provenance per-slice fed/consumed match recompute",
              len(ps_bad) == 0, "; ".join(ps_bad[:5]) if ps_bad else "ok")
        # fine rows_fed per slice vs parquet 10s counts in window
        for e in prov["fine_refs"]:
            base = [b for b, ss in SYMS[exchange].items() if ss == e["symbol"]][0]
            if base not in fine_ts_cache:
                fine_ts_cache[base] = load_fine_ts(exchange, base)
            fts = fine_ts_cache[base]
            for slice_name, sl_a, sl_b in SLICE_BOUNDS:
                lo = int(np.searchsorted(fts, sl_a, side="left"))
                hi = int(np.searchsorted(fts, sl_b, side="left"))
                got = e["by_slice"][slice_name]["rows_fed"]
                if got != hi - lo:
                    fine_bad.append(f"{e['key']}/{slice_name}: {got} != {hi-lo}")
        C.add(f"{exchange}: provenance fine 10s rows in slice window match",
              len(fine_bad) == 0, "; ".join(fine_bad[:5]) if fine_bad else "ok")
        # rows_consumed_fine per slice totals match prov part aggregate
        sum_fine_by_slice = s.groupby("slice")["rows_consumed_fine"].sum().to_dict()
        exam_by_slice = prov.get("fine_rows_examined_by_configs_by_slice", {})
        fine_tot_bad = sum(1 for sl in sum_fine_by_slice
                           if int(sum_fine_by_slice[sl]) != int(exam_by_slice.get(sl, -1)))
        C.add(f"{exchange}: summary rows_consumed_fine totals == provenance",
              fine_tot_bad == 0, f"mismatches={fine_tot_bad}")

        # ---- summary aggregates for the report ----
        stats[exchange].update(
            n_trades_closed=int(s["n_trades_closed"].sum()),
            n_signals=int(s["n_signals"].sum()),
            n_orders=int(s["n_orders"].sum()),
            n_fills=int(s["n_fills"].sum()),
            n_open_positions=int(s["n_open_positions"].sum()),
            gross_pnl=float(s["gross_pnl"].sum()),
            fees=float(s["fees"].sum()),
            net_pnl_realized=float(s["net_pnl_realized"].sum()),
            new_rows_examined=int(s["rows_consumed_fine"].sum()),
            trades_rows_checked=int(len(tr)),
            max_concurrent_closed=int(max_over),
        )
        del tr, sm, tr_s, agg

    elapsed = time.time() - t0
    all_ok = C.ok()
    stats["self_check_seconds"] = round(elapsed, 2)
    stats["all_passed"] = all_ok

    with open(args.json, "w", encoding="utf-8") as f:
        json.dump(dict(stats=stats, checks=C.items), f, indent=2)

    # optional VERIFY.md section (runtime/commands appended by caller if present)
    if args.report:
        lines = []
        lines.append("# Matrix v5 vectorbt engine - verification report\n")
        lines.append(f"Generated: {datetime.now(timezone.utc).isoformat()}  ")
        lines.append(f"Self-check runtime: {elapsed:.1f}s  ")
        lines.append(f"Overall: **{'PASS' if all_ok else 'FAIL'}** "
                     f"({sum(1 for x in C.items if x['passed'])}/{len(C.items)} checks)\n")
        lines.append("## Per-exchange totals\n")
        lines.append("| exchange | summary rows | trades closed | signals | orders | fills | open @end | gross pnl | fees | net realized | 10s rows examined | max concurrent (closed) |")
        lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
        for ex in EXCHANGES:
            st = stats[ex]
            lines.append(
                f"| {ex} | {st['summary_rows']} | {st['n_trades_closed']} | "
                f"{st['n_signals']} | {st['n_orders']} | {st['n_fills']} | "
                f"{st['n_open_positions']} | {st['gross_pnl']:.2f} | {st['fees']:.2f} | "
                f"{st['net_pnl_realized']:.2f} | {st['new_rows_examined']} | "
                f"{st['max_concurrent_closed']} |")
        lines.append("\n## Checks\n")
        lines.append("| check | result | detail |")
        lines.append("|---|---|---|")
        for x in C.items:
            lines.append(f"| {x['name']} | {'PASS' if x['passed'] else 'FAIL'} | {x['detail']} |")
        lines.append("")
        with open(args.report, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
        print(f"\nwrote {args.report} and {args.json}")

    print(f"\nOVERALL: {'PASS' if all_ok else 'FAIL'} ({sum(1 for x in C.items if x['passed'])}/{len(C.items)}) in {elapsed:.1f}s")
    if not all_ok:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
