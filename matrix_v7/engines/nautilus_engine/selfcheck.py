#!/usr/bin/env python3
"""Self-checks for the Nautilus v7 matrix engine (SPEC_V7 section 6 / 7).

  1. Nautilus matching semantics unit test (matching_test.py).
  2. Targeted (venue, slice, min_score) reconciliation: Nautilus trader report
     (fills / positions / account) vs the strategy ledger.
  3. Independent re-derivation of closed trades from governed v7 10m + 5m
     parquet (5m first-touch timestamp inside the fill window, limit touch,
     SL/TP exit condition, tick grid, fee/pnl identities).
  4. Summary integrity + coverage (501/69/69 rows, manifest slices x 3 scores,
     no missing/extra/dup/null, n_bars == governed union, identities).
  5. Trades <-> summary reconciliation, concurrency cap, same-symbol overlap,
     exit_px == governed 10m close for ALL trades, entry_ts % 300000 == 0,
     5m directional touch + first-touch for ALL trades.
  6. Provenance: 4 entries/venue (2 x 10m + 2 x 5m), sha256/rows/status match
     manifest, manifest_sha256 matches manifest file, consumed > 0.
  7. Independent reference simulator spot checks (verify/ref_sim_v7.py, read
     only; no file in verify/ is written).
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parents[1]
if __package__ in (None, ""):
    sys.path.insert(0, str(BASE))
    __package__ = "nautilus_engine"

from . import contract as C
from . import data as D
from .run_nautilus_matrix import SUMMARY_COLS, TRADE_COLS
from .runner import build_context, run_config

SUMMARY_KEY = ["exchange", "slice", "universe", "min_score", "timeframe", "sl_variant",
               "direction", "entry_mode"]
TKEY = ["slice", "universe", "min_score", "timeframe", "sl_variant", "direction", "entry_mode"]
REF_SPOTS = [
    ("binance_um", "2020-01-16_2020-02-01", 95),
    ("binance_um", "2020-03-16_2020-04-01", 90),
    ("binance_um", "2023-06-01_2023-06-16", 95),
    ("binance_um", "2024-03-01_2024-03-16", 100),
    ("binance_um", "2026-12-16_2027-01-01", 100),
    ("okx", "2026-01-16_2026-02-01", 95),
    ("okx", "2026-06-16_2026-07-01", 90),
    ("okx", "2026-12-16_2027-01-01", 100),
    ("bybit", "2026-01-16_2026-02-01", 95),
    ("bybit", "2026-09-01_2026-09-16", 100),
    ("bybit", "2026-12-16_2027-01-01", 90),
]


def check_matching():
    script = Path(__file__).with_name("matching_test.py")
    p = subprocess.run([sys.executable, str(script)], capture_output=True, text=True)
    print(p.stdout[-2000:])
    if p.returncode != 0:
        print(p.stderr[-2000:])
    return p.returncode == 0


def _cfg(min_score):
    return dict(universe=C.UNIVERSE, min_score=int(min_score), timeframe=C.TIMEFRAME,
                sl_variant=C.SL_VARIANT, direction=C.DIRECTION, entry_mode=C.ENTRY_MODE)


def reconcile_one(venue, slice_name, min_score):
    s, e = C.slice_bounds(venue, slice_name)
    ctx = build_context(venue, slice_name, s, e)
    cfg = _cfg(min_score)
    row, rep, strat, engine, venue_obj = run_config(ctx, cfg, keep_strategy=True)
    problems = []

    fills = engine.trader.generate_fills_report()
    if len(fills) != rep["n_fills"]:
        problems.append(f"fill count: engine={len(fills)} ledger={rep['n_fills']}")
    # Nautilus reports commission as Money rounded to 8 decimals (USDT); the
    # ledger fee is the exact formula, re-verified to 1e-9 in validate_trades.
    for kind, label, comm, expected in rep["comm_check"]:
        if abs(comm - expected) > 1e-7:
            problems.append(f"commission mismatch {kind} {label}: {comm} vs {expected}")

    if len(fills):
        fx = fills["last_px"].to_numpy(dtype="float64")
        fq = fills["last_qty"].to_numpy(dtype="float64")
        fc = np.array([float(str(x).split()[0]) for x in fills["commission"]], dtype="float64")
        ledger_vals = []
        for t in rep["trades"]:
            ledger_vals.append((t["entry_px"], t["qty"], t["entry_fee"]))
            ledger_vals.append((t["exit_px"], t["qty"], t["exit_fee"]))
        for lab, p_ in rep["positions"].items():
            ledger_vals.append((p_["entry_px"], p_["qty"], p_["entry_fee"]))
        if len(ledger_vals) != len(fills):
            problems.append(f"fills/ledger mismatch: fills={len(fills)} ledger={len(ledger_vals)}")
        else:
            eng = sorted(zip(np.round(fx, 8), np.round(fq, 8)))
            led = sorted((round(p, 8), round(q, 8)) for p, q, _ in ledger_vals)
            if eng != led:
                problems.append("fills price/qty multiset differs from ledger")
            led_c = np.array(sorted(c for _, _, c in ledger_vals), dtype="float64")
            eng_c = np.array(sorted(fc.tolist()), dtype="float64")
            if led_c.size != eng_c.size or np.max(np.abs(led_c - eng_c)) > 1e-7:
                problems.append("commission multiset differs")

    pos = engine.trader.generate_positions_report()
    open_engine = {}
    if len(pos):
        for r in pos.itertuples(index=False):
            iid = getattr(r, "instrument_id", None)
            q = float(getattr(r, "quantity", 0.0))
            if q != 0.0:
                open_engine[str(iid)] = q
    if len(open_engine) != len(rep["positions"]):
        problems.append(f"open positions: engine={len(open_engine)} ledger={len(rep['positions'])}")

    acc = engine.trader.generate_account_report(venue_obj)
    bal_col = "total" if "total" in acc.columns else acc.columns[1]
    last_balance = float(acc[bal_col].iloc[-1])
    err = abs(last_balance - rep["cash"])
    if err >= 1e-6:
        problems.append(f"account balance mismatch: engine={last_balance} ledger={rep['cash']} err={err}")

    if rep["equity"]:
        eq = rep["equity"][-1][1]
        recomputed = rep["cash"]
        for label, p in rep["positions"].items():
            ct = C.SPECS[(venue, label)]["ct_val"]
            recomputed += (strat.last_px[label] - p["entry_px"]) * p["qty"] * ct * p["side"]
        if abs(eq - recomputed) > 1e-6:
            problems.append("equity identity broken")
        if abs(eq - row["final_equity"]) > 1e-9:
            problems.append("summary final_equity != ledger equity")
        if abs(row["total_net_pnl"] - (eq - C.STARTING_EQUITY)) > 1e-6:
            problems.append("summary total_net_pnl != final_equity - 5000")
    if abs(row["fees"] - rep["fees_total"]) > 1e-9:
        problems.append("summary fees != ledger fees")

    print(f"  engine fills={len(fills)} ledger={rep['n_fills']} trades={row['n_trades_closed']} "
          f"open={row['n_open_positions']} bal_err={err:.2e} equity={row['final_equity']:.6f}")
    return problems, row, rep


def validate_trades_against_parquet(venue, slice_name, rep):
    """Re-derive entry/exit conditions from governed v7 10m + 5m parquet."""
    problems = []
    tf_ms = C.TF_MS[C.TIMEFRAME]
    fine_ms = C.FINE_TF_MS
    start_ms, end_ms = C.slice_bounds(venue, slice_name)
    bars = {lab: D.load_symbol_data(venue, lab) for lab in C.LABELS}
    fine = {lab: D.load_fine(venue, lab) for lab in C.LABELS}

    for t in rep["trades"]:
        lab = t["symbol"]
        spec = C.SPECS[(venue, lab)]
        ct = spec["ct_val"]
        b = bars[lab]
        fa = fine[lab]
        if t["mode"] != "m2_limit_close":
            problems.append(f"unexpected mode {t['mode']}")
        if t["side"] != "SHORT":
            problems.append(f"unexpected side {t['side']} under short_only")
        if abs(t["entry_px"] - t["limit"]) > 1e-9:
            problems.append("entry px != limit")
        tick = spec["tick"]
        if abs(t["entry_px"] / tick - round(t["entry_px"] / tick)) > 1e-6:
            problems.append("entry_px off tick grid")
        if int(t["entry_ts"]) % fine_ms != 0:
            problems.append(f"entry_ts not 5m aligned: {t['entry_ts']}")
        if int(t["exit_ts"]) % tf_ms != 0:
            problems.append(f"exit_ts not 10m aligned: {t['exit_ts']}")
        # --- 5m fine touch at entry_ts ---
        fi = int(np.searchsorted(fa["ts"], t["entry_ts"], side="left"))
        if fi >= fa["ts"].size or int(fa["ts"][fi]) != int(t["entry_ts"]):
            problems.append(f"5m bar at entry_ts {t['entry_ts']} missing")
            continue
        if t["side"] == "LONG":
            if not (fa["low"][fi] <= t["limit"]):
                problems.append("5m entry bar does not touch limit (long)")
        else:
            if not (fa["high"][fi] >= t["limit"]):
                problems.append("5m entry bar does not touch limit (short)")
        # --- fill window of the processed 10m bar ---
        bar_ts = (int(t["entry_ts"]) // tf_ms) * tf_ms
        if int(t["entry_ts"]) >= bar_ts + tf_ms:
            problems.append("entry_ts outside 10m window")
        idxs = np.nonzero(b["ts"] == bar_ts)[0]
        if len(idxs) == 0:
            problems.append(f"no 10m strategy bar at fill window ts={bar_ts}")
            continue
        if start_ms >= bar_ts or bar_ts + tf_ms > end_ms:
            problems.append(f"fill window bar outside slice {bar_ts}")
        i0 = int(np.searchsorted(fa["ts"], bar_ts, side="left"))
        i1 = int(np.searchsorted(fa["ts"], bar_ts + tf_ms, side="left"))
        if i1 <= i0:
            problems.append("no 5m bars in fill window")
            continue
        if t["side"] == "LONG":
            hit = np.nonzero(fa["low"][i0:i1] <= t["limit"])[0]
        else:
            hit = np.nonzero(fa["high"][i0:i1] >= t["limit"])[0]
        if hit.size == 0:
            problems.append("5m window never touches limit")
        elif int(fa["ts"][i0 + int(hit[0])]) != int(t["entry_ts"]):
            problems.append("entry_ts is not the first 5m touch in window")
        # --- exit bar ---
        idxs = np.nonzero(b["ts"] == t["exit_ts"])[0]
        if len(idxs) == 0:
            problems.append(f"exit bar missing ts={t['exit_ts']}")
            continue
        i = int(idxs[0])
        if start_ms >= int(t["exit_ts"]) or int(t["exit_ts"]) + tf_ms > end_ms:
            problems.append(f"exit bar outside slice {t['exit_ts']}")
        if int(t["exit_ts"]) <= bar_ts:
            problems.append("exit bar is not after the fill bar (must start next 10m bar)")
        if abs(b["c"][i] - t["exit_px"]) > 1e-9:
            problems.append(f"exit px {t['exit_px']} != governed close {b['c'][i]}")
        # --- SL/TP geometry + exit condition ---
        sl_dist = t["sl_dist"]
        if sl_dist <= 0:
            problems.append("sl_dist <= 0")
        if t["side"] == "LONG":
            if abs(t["sl"] - (t["entry_px"] - sl_dist)) > 1e-9:
                problems.append("long sl != entry - sl_dist")
            if abs(t["tp"] - (t["entry_px"] + C.TP_SL_MULT * sl_dist)) > 1e-9:
                problems.append("long tp != entry + 2*sl_dist")
            exp_reason = "STOP_LOSS" if b["l"][i] <= t["sl"] else ("TAKE_PROFIT" if b["h"][i] >= t["tp"] else None)
        else:
            if abs(t["sl"] - (t["entry_px"] + sl_dist)) > 1e-9:
                problems.append("short sl != entry + sl_dist")
            if abs(t["tp"] - (t["entry_px"] - C.TP_SL_MULT * sl_dist)) > 1e-9:
                problems.append("short tp != entry - 2*sl_dist")
            exp_reason = "STOP_LOSS" if b["h"][i] >= t["sl"] else ("TAKE_PROFIT" if b["l"][i] <= t["tp"] else None)
        if exp_reason is None:
            problems.append("exit condition not met on exit bar")
        elif t["reason"] != exp_reason:
            problems.append(f"reason {t['reason']} != {exp_reason}")
        # --- qty grid + fees/pnl ---
        step = spec["qty_step"]
        if abs(t["qty"] / step - round(t["qty"] / step)) > 1e-6 or t["qty"] < spec["min_qty"] - 1e-12:
            problems.append(f"qty off grid/min: {t['qty']}")
        if spec.get("max_qty") is not None and t["qty"] > float(spec["max_qty"]) + 1e-9:
            problems.append(f"qty above max_qty: {t['qty']}")
        exp_entry_fee = C.MAKER_FEE * t["qty"] * ct * t["entry_px"]
        exp_exit_fee = C.TAKER_FEE * t["qty"] * ct * t["exit_px"]
        if abs(t["entry_fee"] - exp_entry_fee) > 1e-9:
            problems.append("entry fee mismatch")
        if abs(t["exit_fee"] - exp_exit_fee) > 1e-9:
            problems.append("exit fee mismatch")
        if abs(t["fees"] - (exp_entry_fee + exp_exit_fee)) > 1e-9:
            problems.append("fee model mismatch")
        sign = 1 if t["side"] == "LONG" else -1
        exp_gross = (t["exit_px"] - t["entry_px"]) * t["qty"] * ct * sign
        if abs(t["gross_pnl"] - exp_gross) > 1e-9:
            problems.append("gross pnl mismatch")
        if abs(t["net_pnl"] - (t["gross_pnl"] - t["fees"])) > 1e-9:
            problems.append("net pnl mismatch")
    return problems


def expected_keys(venue):
    rows = []
    for sl_name, _, _ in C.slices_for(venue):
        for sc in C.SCORES:
            rows.append(dict(exchange=venue, slice=sl_name, universe=C.UNIVERSE,
                             min_score=sc, timeframe=C.TIMEFRAME, sl_variant=C.SL_VARIANT,
                             direction=C.DIRECTION, entry_mode=C.ENTRY_MODE))
    return pd.DataFrame(rows)


def _slice_stats(venue, label, slice_name):
    s, e = C.slice_bounds(venue, slice_name)
    arr = D.load_symbol_data(venue, label)
    cd = arr["cd"]
    n_warm = int(np.searchsorted(cd, s, side="right"))
    w0 = max(0, n_warm - C.WARMUP_BARS)
    s1 = int(np.searchsorted(cd, e, side="right"))
    rows_strat = (n_warm - w0) + (s1 - n_warm)
    fine = D.load_fine(venue, label)
    f0 = int(np.searchsorted(fine["cd"], s, side="right"))
    f1 = int(np.searchsorted(fine["cd"], e, side="right"))
    return cd[s1 - 1] if s1 > n_warm else None, rows_strat, f1 - f0, cd[n_warm:s1], cd[s1 - 1]


def check_summary_integrity(venue):
    problems = []
    path = BASE / "results" / "nautilus" / venue / f"summary_{venue}.parquet"
    if not path.exists():
        return [f"missing {path}"], None
    df = pd.read_parquet(path)
    if list(df.columns) != SUMMARY_COLS:
        problems.append(f"summary columns mismatch: {list(df.columns)}")
    expect_rows = C.expected_rows(venue)
    if len(df) != expect_rows:
        problems.append(f"row count {len(df)} != expected {expect_rows}")
    if df.duplicated(subset=SUMMARY_KEY).any():
        problems.append(f"{int(df.duplicated(subset=SUMMARY_KEY).sum())} duplicated key rows")
    exp = expected_keys(venue)
    m = exp.merge(df[SUMMARY_KEY], on=SUMMARY_KEY, how="left", indicator=True)
    if (m["_merge"] == "left_only").any():
        problems.append(f"missing keys: {int((m['_merge']=='left_only').sum())}")
    extra = df[SUMMARY_KEY].merge(exp, on=SUMMARY_KEY, how="left", indicator=True)
    if (extra["_merge"] == "left_only").any():
        problems.append(f"extra keys: {int((extra['_merge']=='left_only').sum())}")
    if df.isna().sum().sum() != 0:
        problems.append(f"null cells present: {dict(df.isna().sum()[df.isna().sum()>0])}")
    for col, val in [("exchange", venue), ("engine", "nautilus"), ("universe", C.UNIVERSE),
                     ("timeframe", C.TIMEFRAME), ("sl_variant", C.SL_VARIANT),
                     ("direction", C.DIRECTION), ("entry_mode", C.ENTRY_MODE)]:
        if set(df[col].unique()) != {val}:
            problems.append(f"{col} labels wrong: {set(df[col].unique())}")
    if set(df["min_score"].astype(int).unique()) != set(C.SCORES):
        problems.append(f"min_score labels wrong: {sorted(df['min_score'].unique())}")
    slice_names = [s[0] for s in C.slices_for(venue)]
    if set(df["slice"].unique()) != set(slice_names):
        problems.append("slice labels != manifest slices")
    if (df.groupby("slice").size() != len(C.SCORES)).any():
        problems.append("per-slice row count != 3")
    if (df.groupby("min_score").size() != len(slice_names)).any():
        problems.append("per-score row count != len(slices)")
    bad = df[(df["n_trades_closed"] == 0) & (df["profit_factor"] != 0.0)]
    if len(bad):
        problems.append(f"{len(bad)} rows with no trades but profit_factor != 0")
    d1 = (df["total_net_pnl"] - (df["final_equity"] - C.STARTING_EQUITY)).abs().max()
    if d1 > 1e-6:
        problems.append(f"total_net_pnl identity max diff {d1}")
    d2 = (df["return_pct"] - df["total_net_pnl"] / 50.0).abs().max()
    if d2 > 1e-9:
        problems.append(f"return_pct identity max diff {d2}")
    if (df["max_drawdown_pct"] > 1e-9).any():
        problems.append("positive max_drawdown_pct")
    if (df["n_open_positions"].astype(int) > C.MAX_POSITIONS).any():
        problems.append("n_open_positions exceeds max_positions")
    if (df["n_orders"] > df["n_signals"]).any():
        problems.append("n_orders > n_signals")
    if (df["n_fills"] != 2 * df["n_trades_closed"] + df["n_open_positions"]).any():
        problems.append("n_fills != 2*n_trades_closed + n_open_positions")
    if (df["win_rate"] < 0).any() or (df["win_rate"] > 1).any():
        problems.append("win_rate out of [0,1]")
    if not np.isfinite(df["sharpe_annualized"].to_numpy()).all():
        problems.append("non-finite sharpe")

    # n_bars + rows_consumed against governed data
    nb = []
    for sl_name, _, _ in C.slices_for(venue):
        cds = []
        rs = 0
        rf = 0
        for lab in C.LABELS:
            arr = D.load_symbol_data(venue, lab)
            s, e = C.slice_bounds(venue, sl_name)
            cd = arr["cd"]
            i0 = int(np.searchsorted(cd, s, side="right"))
            i1 = int(np.searchsorted(cd, e, side="right"))
            cds.append(cd[i0:i1])
            n_warm = i0
            rs += (n_warm - max(0, n_warm - C.WARMUP_BARS)) + (i1 - i0)
            fine = D.load_fine(venue, lab)
            rf += int(np.searchsorted(fine["cd"], e, side="right")) - int(np.searchsorted(fine["cd"], s, side="right"))
        nb.append(dict(slice=sl_name, exp_n_bars=int(np.unique(np.concatenate(cds)).size),
                       exp_rs=int(rs), exp_rf=int(rf)))
    nbf = pd.DataFrame(nb)
    mm = df.merge(nbf, on="slice", how="left")
    if mm["exp_n_bars"].isna().any():
        problems.append("n_bars expected table missing slices")
    else:
        if (mm["n_bars"].astype(int) != mm["exp_n_bars"].astype(int)).any():
            problems.append("n_bars != governed event-time union size")
        if (mm["rows_consumed_strategy"].astype(int) != mm["exp_rs"].astype(int)).any():
            problems.append("rows_consumed_strategy != warmup+slice rows")
        if (mm["rows_consumed_fine"].astype(int) != mm["exp_rf"].astype(int)).any():
            problems.append("rows_consumed_fine != 5m rows in slice")
    return problems, df


def load_trades(venue):
    files = sorted((BASE / "results" / "nautilus" / venue / "trades").glob("*.parquet"))
    frames = []
    for p in files:
        t = pd.read_parquet(p)
        if len(t):
            frames.append(t)
    return (pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=TRADE_COLS)), files


def check_trades(venue, df_summary):
    problems = []
    tr, files = load_trades(venue)
    slice_names = [s[0] for s in C.slices_for(venue)]
    if sorted(p.stem for p in files) != sorted(slice_names):
        problems.append(f"trades files != manifest slices ({len(files)} files)")
    if len(tr) and list(tr.columns) != TRADE_COLS:
        problems.append(f"trade columns mismatch: {list(tr.columns)}")
    if len(tr) == 0:
        return problems + ["no trades"], tr
    if tr.isna().sum().sum() != 0:
        problems.append("trade null cells present")
    if set(tr["side"].unique()) != {"SHORT"}:
        problems.append(f"side labels wrong: {set(tr['side'].unique())}")

    g = tr.groupby(TKEY).agg(n=("net_pnl", "size"), net=("net_pnl", "sum"),
                             gross=("gross_pnl", "sum"), fees=("fees", "sum")).reset_index()
    m = df_summary.merge(g, on=TKEY, how="left")
    n_bad = int((m["n"].fillna(0).astype(int) != m["n_trades_closed"]).sum())
    if n_bad:
        problems.append(f"{n_bad} rows n_trades_closed mismatch vs trades")
    dnet = float((m["net"].fillna(0) - m["net_pnl_realized"]).abs().max())
    dgross = float((m["gross"].fillna(0) - m["gross_pnl"]).abs().max())
    if dnet > 1e-6:
        problems.append(f"net_pnl_realized vs trades max diff {dnet}")
    if dgross > 1e-6:
        problems.append(f"gross_pnl vs trades max diff {dgross}")
    # summary fees == closed-trade fees for rows with no open position (for
    # rows with an open position the entry fee of that position is included)
    closed_rows = m[m["n_open_positions"] == 0]
    badf = int(((closed_rows["fees_y"] - closed_rows["fees_x"]).abs() > 1e-6).sum())
    if badf:
        problems.append(f"{badf} rows fees mismatch with trades (no open positions)")

    ev = pd.concat([
        tr[TKEY + ["symbol", "entry_ts"]].rename(columns={"entry_ts": "ts"}).assign(d=1),
        tr[TKEY + ["symbol", "exit_ts"]].rename(columns={"exit_ts": "ts"}).assign(d=-1),
    ], ignore_index=True).sort_values(TKEY + ["ts", "d"])
    ev["open"] = ev.groupby(TKEY)["d"].cumsum()
    mx = ev.groupby(TKEY)["open"].max().reset_index()
    viol = mx[mx["open"] > C.MAX_POSITIONS]
    if len(viol):
        problems.append(f"{len(viol)} configs exceed max_positions")
    ev2 = ev.sort_values(TKEY + ["symbol", "ts", "d"])
    ev2["open_sym"] = ev2.groupby(TKEY + ["symbol"])["d"].cumsum()
    if int(ev2["open_sym"].max()) > 1:
        problems.append(f"same-symbol overlap max {int(ev2['open_sym'].max())}")

    # entry_ts / exit_ts alignment
    if (tr["entry_ts"].astype("int64") % C.FINE_TF_MS != 0).any():
        problems.append("entry_ts not 5m aligned")
    if (tr["exit_ts"].astype("int64") % C.TF_MS[C.TIMEFRAME] != 0).any():
        problems.append("exit_ts not 10m aligned")

    # exit_px == governed 10m close for ALL trades + 5m touch / first-touch
    close_maps, fine_cache = {}, {}
    for lab in C.LABELS:
        arr = D.load_symbol_data(venue, lab)
        close_maps[lab] = dict(zip(arr["ts"].tolist(), arr["c"].tolist()))
        fa = D.load_fine(venue, lab)
        fine_cache[lab] = (fa["ts"], fa["high"], fa["low"])
    bad_px = bad_touch = bad_first = 0
    for r in tr.itertuples(index=False):
        v = close_maps[r.symbol].get(int(r.exit_ts))
        if v is None or abs(float(v) - float(r.exit_px)) > 1e-9:
            bad_px += 1
        fts, fh, fl = fine_cache[r.symbol]
        ts_e = int(r.entry_ts)
        fi = int(np.searchsorted(fts, ts_e, side="left"))
        if fi >= fts.size or int(fts[fi]) != ts_e:
            bad_touch += 1
            continue
        ok_touch = (fl[fi] <= r.entry_px + 1e-9) if r.side == "LONG" else (fh[fi] >= r.entry_px - 1e-9)
        if not ok_touch:
            bad_touch += 1
        bar_ts = (ts_e // C.TF_MS[C.TIMEFRAME]) * C.TF_MS[C.TIMEFRAME]
        i0 = int(np.searchsorted(fts, bar_ts, side="left"))
        i1 = int(np.searchsorted(fts, bar_ts + C.TF_MS[C.TIMEFRAME], side="left"))
        if r.side == "LONG":
            hit = np.nonzero(fl[i0:i1] <= r.entry_px)[0]
        else:
            hit = np.nonzero(fh[i0:i1] >= r.entry_px)[0]
        if hit.size == 0 or int(fts[i0 + int(hit[0])]) != ts_e:
            bad_first += 1
    if bad_px:
        problems.append(f"{bad_px} trades exit_px != governed 10m close")
    if bad_touch:
        problems.append(f"{bad_touch} trades entry 5m bar missing or no directional touch")
    if bad_first:
        problems.append(f"{bad_first} trades entry_ts is not the first 5m touch in the 10m window")

    # per-trade identities
    bad_ids = 0
    for r in tr.itertuples(index=False):
        spec = C.SPECS[(venue, r.symbol)]
        ct = spec["ct_val"]
        sign = 1 if r.side == "LONG" else -1
        eg = (r.exit_px - r.entry_px) * r.qty * ct * sign
        ef = C.MAKER_FEE * r.qty * ct * r.entry_px + C.TAKER_FEE * r.qty * ct * r.exit_px
        if abs(eg - r.gross_pnl) > 1e-9 or abs(ef - r.fees) > 1e-9 or abs(r.net_pnl - (r.gross_pnl - r.fees)) > 1e-9:
            bad_ids += 1
        step = spec["qty_step"]
        if abs(r.qty / step - round(r.qty / step)) > 1e-6 or r.qty < spec["min_qty"] - 1e-12:
            bad_ids += 1
        if spec.get("max_qty") is not None and r.qty > float(spec["max_qty"]) + 1e-9:
            bad_ids += 1
        if not (r.reason in ("STOP_LOSS", "TAKE_PROFIT")):
            bad_ids += 1
    if bad_ids:
        problems.append(f"{bad_ids} trades fail fee/gross/net/qty/reason checks")
    return problems, tr


def check_provenance(venue):
    problems = []
    p = BASE / "results" / "nautilus" / venue / f"provenance_{venue}.json"
    if not p.exists():
        return [f"missing {p}"], None
    prov = json.loads(p.read_text(encoding="utf-8"))
    man = C.manifest()
    ds7 = {f"{d['exchange']}/{d['symbol']}/10m": d for d in man["datasets"]}
    fine7 = {f"{r['exchange']}/{r['symbol']}/5m": r for r in man["source_5m_refs"]}
    entries = prov.get("datasets", [])
    n_strat = n_fine = 0
    for rec in entries:
        k = rec.get("key") or rec.get("dataset_key")
        is_fine = k.endswith("/5m")
        mrec = (fine7 if is_fine else ds7).get(k)
        if is_fine:
            n_fine += 1
        else:
            n_strat += 1
        if mrec is None:
            problems.append(f"provenance unknown dataset {k}")
            continue
        if not k.startswith(venue + "/"):
            problems.append(f"provenance key outside venue {k}")
        for fld in ("sha256", "manifest_sha256", "verified_sha256"):
            if rec.get(fld) != mrec.get("sha256"):
                problems.append(f"provenance {fld} mismatch {k}")
        for fld in ("rows", "manifest_rows", "verified_rows"):
            if int(rec.get(fld, -1)) != int(mrec.get("rows", -2)):
                problems.append(f"provenance {fld} mismatch {k}")
        if rec.get("governance_status") != "PASS":
            problems.append(f"provenance status not PASS {k}")
        if not Path(rec.get("path", "")).is_file():
            problems.append(f"provenance path missing {k}")
        if int(rec.get("rows_consumed_total", 0)) <= 0:
            problems.append(f"no consumed rows {k}")
        if int(rec.get("slices_fed", 0)) != len(C.slices_for(venue)):
            problems.append(f"slices_fed mismatch {k}")
        if set(rec.get("by_slice", {})) != {s[0] for s in C.slices_for(venue)}:
            problems.append(f"by_slice keys mismatch {k}")
    if n_strat != 2 or n_fine != 2 or len(entries) != 4:
        problems.append(f"expected 4 entries (2x10m + 2x5m), got {n_strat}+{n_fine}")
    if len(prov.get("strategy_datasets", [])) != 2 or len(prov.get("fine_refs", [])) != 2:
        problems.append("strategy_datasets/fine_refs lists must each have 2 entries")
    cur_sha = hashlib.sha256(Path(C.MANIFEST_PATH).read_bytes()).hexdigest()
    if prov.get("manifest_sha256") != cur_sha:
        problems.append("top-level manifest_sha256 != manifest file sha256")
    return problems, prov


def check_ref_sim():
    problems = []
    sys.path.insert(0, str(BASE / "verify"))
    import ref_sim_v7 as R  # read-only import; never writes into verify/
    parts = []
    for venue in C.VENUES:
        parts.append(pd.read_parquet(BASE / "results" / "nautilus" / venue / f"summary_{venue}.parquet"))
    sm = pd.concat(parts, ignore_index=True)
    n_ok = 0
    for venue, slc, sc in REF_SPOTS:
        m = sm[(sm.exchange == venue) & (sm.slice == slc) & (sm.min_score == sc) &
               (sm.timeframe == C.TIMEFRAME) & (sm.sl_variant == C.SL_VARIANT) &
               (sm.universe == C.UNIVERSE) & (sm.direction == C.DIRECTION) &
               (sm.entry_mode == C.ENTRY_MODE)]
        if not len(m):
            problems.append(f"ref spot missing summary row {venue}/{slc}/{sc}")
            continue
        row = m.iloc[0]
        r = R.sim(venue, slc, C.UNIVERSE, sc, C.DIRECTION, C.ENTRY_MODE, C.SL_VARIANT)
        ok = (int(row.n_trades_closed) == r["n_trades_closed"]
              and abs(float(row.final_equity) - r["final_equity"]) < 1e-2
              and abs(float(row.fees) - r["fees"]) < 1e-2
              and abs(float(row.gross_pnl) - r["gross_pnl"]) < 1e-2
              and abs(float(row.net_pnl_realized) - r["net_pnl_realized"]) < 1e-2
              and int(row.n_signals) == r["n_signals"]
              and int(row.n_orders) == r["n_orders"])
        if not ok:
            problems.append(f"ref spot mismatch {venue}/{slc}/{sc}: engine trades={row.n_trades_closed} "
                            f"eq={row.final_equity:.4f} vs ref trades={r['n_trades_closed']} eq={r['final_equity']:.4f}")
        else:
            n_ok += 1
        print(f"  {venue} {slc} score={sc}: trades={row.n_trades_closed} eq={row.final_equity:.4f} "
              f"{'PASS' if ok else 'FAIL'}")
    return problems, {"n": len(REF_SPOTS), "pass": n_ok}


def build_picks():
    return [
        ("binance_um", "2020-01-16_2020-02-01", 90),
        ("binance_um", "2023-06-01_2023-06-16", 100),
        ("binance_um", "2026-12-16_2027-01-01", 95),
        ("okx", "2026-01-16_2026-02-01", 95),
        ("okx", "2026-12-16_2027-01-01", 90),
        ("bybit", "2026-09-01_2026-09-16", 100),
    ]


def main():
    ok = True
    report = {}

    print("=== [1] matching semantics ===")
    r1 = check_matching()
    ok &= r1
    print(f"[1] matching semantics: {'PASS' if r1 else 'FAIL'}\n")

    print("=== [2]/[3] targeted reconciliation + trade re-derivation ===")
    picks = build_picks()
    res = []
    for venue, sl, sc in picks:
        print(f"  -> {venue} {sl} min_score={sc}")
        probs, row, rep = reconcile_one(venue, sl, sc)
        probs2 = validate_trades_against_parquet(venue, sl, rep)
        allp = probs + probs2
        if allp:
            ok = False
            for x in allp[:10]:
                print("    PROBLEM:", x)
        else:
            print(f"    PASS (trades={row['n_trades_closed']})")
        res.append(bool(not allp))
    report["reconcile"] = {"n": len(res), "pass": sum(res)}
    print(f"[2]/[3] reconcile: {sum(res)}/{len(res)} PASS\n")

    print("=== [4]/[5]/[6] full output integrity ===")
    report["exchange"] = {}
    for venue in C.VENUES:
        p4, df = check_summary_integrity(venue)
        p5, tr = check_trades(venue, df) if df is not None else (["no summary"], None)
        p6, prov = check_provenance(venue)
        probs = p4 + p5 + p6
        ok &= not probs
        for x in probs[:20]:
            print(f"  [{venue}] PROBLEM:", x)
        print(f"  [{venue}] summary rows={len(df) if df is not None else 0} "
              f"trades={len(tr) if tr is not None else 0} "
              f"checks={'PASS' if not probs else 'FAIL'}")
        report["exchange"][venue] = {
            "summary_rows": int(len(df)) if df is not None else 0,
            "trades": int(len(tr)) if tr is not None else 0,
            "problems": probs,
        }

    print("\n=== [7] ref_sim_v7 spot checks ===")
    p7, info7 = check_ref_sim()
    ok &= not p7
    for x in p7[:20]:
        print("  PROBLEM:", x)
    report["ref_sim"] = info7
    print(f"[7] ref_sim: {info7['pass']}/{info7['n']} PASS")

    report["all_ok"] = bool(ok)
    outp = BASE / "nautilus_engine" / "selfcheck_report.json"
    outp.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    print(f"\n=== SELFCHECK RESULT: {'PASS' if ok else 'FAIL'} (report: {outp}) ===")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
