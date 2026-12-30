#!/usr/bin/env python3
"""Self-checks for the Nautilus v6 matrix engine (SPEC_V6 section 6).

  1. Nautilus matching semantics unit test (matching_test.py).
  2. Targeted (exchange, slice, config) reconciliation: Nautilus trader report
     (fills / positions / account) vs the strategy ledger.
  3. Independent re-derivation of closed trades from the governed parquet
     (entry touch, fine 10s touch + first-touch timestamp, SL/TP exit
     condition incl. sl_variant distances, fee/pnl identities).
  4. Summary integrity + coverage (17,472 rows/exchange, unique keys incl.
     sl_variant, no NaN, 13 cells complete, n_bars matches governed union).
  5. Trades <-> summary reconciliation, concurrency cap, same-symbol overlap,
     exit_px == governed strategy close for ALL trades.
  6. Provenance rows/sha256 match the governed v6 manifest (33 entries/exchange:
     30 strategy + 3 fine) + derived 15m metadata.
"""
from __future__ import annotations

import json
import random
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
from .run_nautilus_matrix import ROWS_PER_EXCHANGE, SUMMARY_COLS, TRADE_COLS
from .runner import build_context, run_config

SUMMARY_KEY = ["exchange", "slice", "universe", "min_score", "timeframe", "sl_variant",
               "direction", "entry_mode"]
TKEY = ["slice", "universe", "min_score", "timeframe", "sl_variant", "direction", "entry_mode"]


def _sym_name(exchange, label):
    for s in C.EXCHANGE_SYMBOLS[exchange]:
        if C.SYMBOL_LABEL[s] == label:
            return s
    raise KeyError(label)


def check_matching():
    script = Path(__file__).with_name("matching_test.py")
    p = subprocess.run([sys.executable, str(script)], capture_output=True, text=True)
    print(p.stdout[-2000:])
    if p.returncode != 0:
        print(p.stderr[-2000:])
    return p.returncode == 0


def reconcile_one(exchange, slice_name, cfg, verbose=True):
    slice_def = dict((n, (s, e)) for n, s, e in C.SLICES)[slice_name]
    ctx = build_context(exchange, slice_name, cfg["timeframe"],
                        slice_def[0], slice_def[1],
                        need_fine=cfg["entry_mode"] in C.FINE_MODES)
    row, rep, strat, engine, venue = run_config(ctx, cfg, keep_strategy=True)
    problems = []

    fills = engine.trader.generate_fills_report()
    if len(fills) != rep["n_fills"]:
        problems.append(f"fill count: engine={len(fills)} ledger={rep['n_fills']}")
    for kind, label, comm, expected in rep["comm_check"]:
        if abs(comm - expected) > 1e-9:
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
            problems.append(f"fills/trades mismatch: fills={len(fills)} ledger={len(ledger_vals)}")
        else:
            eng = sorted(zip(np.round(fx, 8), np.round(fq, 8)))
            led = sorted((round(p, 8), round(q, 8)) for p, q, _ in ledger_vals)
            if eng != led:
                problems.append("fills price/qty multiset differs from ledger")
            led_c = sorted(round(c, 10) for _, _, c in ledger_vals)
            eng_c = sorted(np.round(fc, 10).tolist())
            if led_c != eng_c:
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

    acc = engine.trader.generate_account_report(venue)
    bal_col = "total" if "total" in acc.columns else acc.columns[1]
    last_balance = float(acc[bal_col].iloc[-1])
    err = abs(last_balance - rep["cash"])
    if err >= 1e-6:
        problems.append(f"account balance mismatch: engine={last_balance} ledger={rep['cash']} err={err}")

    if rep["equity"]:
        eq = rep["equity"][-1][1]
        recomputed = rep["cash"]
        for label, p in rep["positions"].items():
            ct = C.SPECS[(exchange, label)]["ct_val"]
            recomputed += (strat.last_px[label] - p["entry_px"]) * p["qty"] * ct * p["side"]
        if abs(eq - recomputed) > 1e-6:
            problems.append("equity identity broken")
        if abs(eq - row["final_equity"]) > 1e-9:
            problems.append("summary final_equity != ledger equity")
        if abs(row["total_net_pnl"] - (eq - C.STARTING_EQUITY)) > 1e-6:
            problems.append("summary total_net_pnl != final_equity - 5000")
    if abs(row["fees"] - rep["fees_total"]) > 1e-9:
        problems.append("summary fees != ledger fees")

    if verbose:
        print(f"  engine fills={len(fills)} ledger={rep['n_fills']} "
              f"trades={row['n_trades_closed']} open={row['n_open_positions']} "
              f"bal_err={err:.2e} equity={row['final_equity']:.6f}")
    return problems, row, rep, ctx


def validate_trades_against_parquet(exchange, slice_name, cfg, rep):
    """Re-derive entry/exit conditions from the governed v6 + 10s parquet."""
    problems = []
    tf = cfg["timeframe"]
    tf_ms = C.TF_MS[tf]
    slice_def = dict((n, (s, e)) for n, s, e in C.SLICES)[slice_name]
    start_ms, end_ms = slice_def
    labels = C.UNIVERSE_SYMBOLS[cfg["universe"]]
    bars = {lab: D.load_symbol_data(exchange, _sym_name(exchange, lab), tf) for lab in labels}
    fine_cache = {}

    for t in rep["trades"]:
        lab = t["symbol"]
        spec = C.SPECS[(exchange, lab)]
        ct = spec["ct_val"]
        b = bars[lab]
        # exit bar inside slice: slice_start < close_dt <= slice_end
        if start_ms >= int(t["exit_ts"]) or int(t["exit_ts"]) + tf_ms > end_ms:
            problems.append(f"exit bar outside slice {t['exit_ts']}")
        # --- entry ---
        if t["mode"] == "m1_existing":
            idxs = np.nonzero(b["ts"] == t["entry_ts"])[0]
            if len(idxs) == 0:
                problems.append(f"m1 entry bar missing ts={t['entry_ts']}")
                continue
            i = int(idxs[0])
            touched = (b["l"][i] <= t["limit"]) if t["side"] == "LONG" else (b["h"][i] >= t["limit"])
            if not touched:
                problems.append(f"entry limit={t['limit']} not touched on m1 bar {t['entry_ts']}")
            if abs(t["entry_px"] - t["limit"]) > 1e-9:
                problems.append("entry px != limit")
        else:
            if lab not in fine_cache:
                fine_cache[lab] = D.load_fine(exchange, _sym_name(exchange, lab))
            fa = fine_cache[lab]
            fi = int(np.searchsorted(fa["ts"], t["entry_ts"], side="left"))
            if fi >= fa["ts"].size or int(fa["ts"][fi]) != int(t["entry_ts"]):
                problems.append(f"fine bar at entry_ts {t['entry_ts']} missing")
                continue
            if t["side"] == "LONG" and not (fa["low"][fi] <= t["limit"]):
                problems.append("fine entry bar does not touch limit (long)")
            if t["side"] == "SHORT" and not (fa["high"][fi] >= t["limit"]):
                problems.append("fine entry bar does not touch limit (short)")
            if abs(t["entry_px"] - t["limit"]) > 1e-9:
                problems.append("entry px != limit")
            bar_ts = (int(t["entry_ts"]) // tf_ms) * tf_ms
            idxs = np.nonzero(b["ts"] == bar_ts)[0]
            if len(idxs) == 0:
                problems.append(f"no strategy bar at window ts={bar_ts}")
                continue
            if start_ms >= bar_ts or bar_ts + tf_ms > end_ms:
                problems.append(f"fill window bar outside slice {bar_ts}")
            i0 = int(np.searchsorted(fa["ts"], bar_ts, side="left"))
            i1 = int(np.searchsorted(fa["ts"], bar_ts + tf_ms, side="left"))
            if i1 <= i0:
                problems.append("no fine bars in fill window")
                continue
            if t["side"] == "LONG":
                hit = np.nonzero(fa["low"][i0:i1] <= t["limit"])[0]
            else:
                hit = np.nonzero(fa["high"][i0:i1] >= t["limit"])[0]
            if hit.size == 0:
                problems.append("fine window never touches limit")
            elif int(fa["ts"][i0 + int(hit[0])]) != int(t["entry_ts"]):
                problems.append("entry_ts is not the first fine touch in window")
        # --- exit ---
        idxs = np.nonzero(b["ts"] == t["exit_ts"])[0]
        if len(idxs) == 0:
            problems.append(f"exit bar missing ts={t['exit_ts']}")
            continue
        i = int(idxs[0])
        if abs(b["c"][i] - t["exit_px"]) > 1e-9:
            problems.append(f"exit px {t['exit_px']} != governed close {b['c'][i]}")
        # SL/TP price geometry (variant-specific sl_dist)
        sl_dist = t["sl_dist"]
        if sl_dist <= 0:
            problems.append("sl_dist <= 0")
        if t["side"] == "LONG":
            if abs(t["sl"] - (t["entry_px"] - sl_dist)) > 1e-9:
                problems.append("long sl != entry - sl_dist")
            if abs(t["tp"] - (t["entry_px"] + C.TP_SL_MULT * sl_dist)) > 1e-9:
                problems.append("long tp != entry + 2*sl_dist")
        else:
            if abs(t["sl"] - (t["entry_px"] + sl_dist)) > 1e-9:
                problems.append("short sl != entry + sl_dist")
            if abs(t["tp"] - (t["entry_px"] - C.TP_SL_MULT * sl_dist)) > 1e-9:
                problems.append("short tp != entry - 2*sl_dist")
        if t["side"] == "LONG":
            ok = (b["l"][i] <= t["sl"]) or (b["h"][i] >= t["tp"])
            exp_reason = "STOP_LOSS" if b["l"][i] <= t["sl"] else "TAKE_PROFIT"
        else:
            ok = (b["h"][i] >= t["sl"]) or (b["l"][i] <= t["tp"])
            exp_reason = "STOP_LOSS" if b["h"][i] >= t["sl"] else "TAKE_PROFIT"
        if not ok:
            problems.append("exit condition not met on exit bar")
        if t["reason"] != exp_reason:
            problems.append(f"reason {t['reason']} != {exp_reason}")
        # --- fees / pnl ---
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


def expected_keys(exchange):
    rows = []
    for sl_name, _, _ in C.SLICES:
        for tf, slv in C.CELLS:
            for u in C.UNIVERSES:
                for sc in C.SCORES:
                    for d in C.DIRECTIONS:
                        for m in C.ENTRY_MODES:
                            rows.append(dict(exchange=exchange, slice=sl_name, universe=u,
                                             min_score=sc, timeframe=tf, sl_variant=slv,
                                             direction=d, entry_mode=m))
    return pd.DataFrame(rows)


def _expected_n_bars(exchange, tf, sl_name):
    slice_def = dict((n, (s, e)) for n, s, e in C.SLICES)[sl_name]
    start_ms, end_ms = slice_def
    cds = {}
    for lab in C.UNIVERSE_SYMBOLS["BTC+ETH+BNB"]:
        arr = D.load_symbol_data(exchange, _sym_name(exchange, lab), tf)
        cd = arr["cd"]
        i0 = int(np.searchsorted(cd, start_ms, side="right"))
        i1 = int(np.searchsorted(cd, end_ms, side="right"))
        cds[lab] = cd[i0:i1]
    out = {}
    for uni, labs in C.UNIVERSE_SYMBOLS.items():
        u = np.unique(np.concatenate([cds[l] for l in labs]))
        out[uni] = int(u.size)
    return out


def check_summary_integrity(exchange, expect_rows=ROWS_PER_EXCHANGE):
    problems = []
    path = BASE / "results" / "nautilus" / exchange / f"summary_{exchange}.parquet"
    if not path.exists():
        return [f"missing {path}"], None
    df = pd.read_parquet(path)
    if list(df.columns) != SUMMARY_COLS:
        problems.append(f"summary columns mismatch: {list(df.columns)}")
    if len(df) != expect_rows:
        problems.append(f"row count {len(df)} != expected {expect_rows}")
    if df.duplicated(subset=SUMMARY_KEY).any():
        problems.append(f"{int(df.duplicated(subset=SUMMARY_KEY).sum())} duplicated key rows")
    exp = expected_keys(exchange)
    m = exp.merge(df[SUMMARY_KEY], on=SUMMARY_KEY, how="left", indicator=True)
    if (m["_merge"] == "left_only").any():
        problems.append(f"missing keys: {int((m['_merge']=='left_only').sum())}")
    extra = df[SUMMARY_KEY].merge(exp, on=SUMMARY_KEY, how="left", indicator=True)
    if (extra["_merge"] == "left_only").any():
        problems.append(f"extra keys: {int((extra['_merge']=='left_only').sum())}")
    if df.isna().sum().sum() != 0:
        problems.append(f"null cells present: {dict(df.isna().sum()[df.isna().sum()>0])}")
    if set(df["exchange"].unique()) != {exchange}:
        problems.append("exchange labels wrong")
    if set(df["engine"].unique()) != {"nautilus"}:
        problems.append("engine labels wrong")
    if set(df["sl_variant"].unique()) != {"base", "sl250"}:
        problems.append(f"sl_variant labels wrong: {set(df['sl_variant'].unique())}")
    cells = df.groupby(["timeframe", "sl_variant"]).size().to_dict()
    if set(cells.keys()) != set(C.CELLS):
        problems.append(f"cell set mismatch: {set(cells) ^ set(C.CELLS)}")
    bad_cells = {k: v for k, v in cells.items() if v != len(C.SLICES) * 192}
    if bad_cells:
        problems.append(f"cell row counts wrong: {bad_cells}")
    if set(df["slice"].unique()) != {s[0] for s in C.SLICES}:
        problems.append("slice labels wrong")
    if len(df) and (df.groupby("slice").size() != len(C.CELLS) * 192).any():
        problems.append("slice row counts wrong")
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
    caps = df["universe"].map(C.MAX_POSITIONS)
    if (df["n_open_positions"].astype(int) > caps.astype(int)).any():
        problems.append("n_open_positions exceeds cap")
    # n_bars == event-time union of governed close_dt across universe symbols
    nb = []
    for sl_name, _, _ in C.SLICES:
        for tf, slv in C.CELLS:
            exp_nb = _expected_n_bars(exchange, tf, sl_name)
            for uni, val in exp_nb.items():
                nb.append(dict(slice=sl_name, timeframe=tf, sl_variant=slv,
                               universe=uni, exp_n_bars=val))
    nbf = pd.DataFrame(nb)
    mm = df.merge(nbf, on=["slice", "timeframe", "sl_variant", "universe"], how="left")
    if (mm["exp_n_bars"].isna().any()):
        problems.append("n_bars expected table missing rows")
    else:
        bad_nb = int((mm["n_bars"].astype(int) != mm["exp_n_bars"].astype(int)).sum())
        if bad_nb:
            problems.append(f"{bad_nb} rows n_bars != governed union size")
    return problems, df


def load_trades(exchange):
    files = sorted((BASE / "results" / "nautilus" / exchange / "trades").glob("*.parquet"))
    frames = []
    for p in files:
        t = pd.read_parquet(p)
        if len(t):
            frames.append(t)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=TRADE_COLS)


def check_trades(exchange, df_summary):
    problems = []
    tr = load_trades(exchange)
    if list(tr.columns) != TRADE_COLS:
        problems.append(f"trade columns mismatch: {list(tr.columns)}")
    if tr.isna().sum().sum() != 0:
        problems.append("trade null cells present")
    if len(tr) == 0:
        return problems, tr
    g = tr.groupby(TKEY).agg(n=("net_pnl", "size"), net=("net_pnl", "sum"),
                             gross=("gross_pnl", "sum")).reset_index()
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

    ev = pd.concat([
        tr[TKEY + ["symbol", "entry_ts"]].rename(columns={"entry_ts": "ts"}).assign(d=1),
        tr[TKEY + ["symbol", "exit_ts"]].rename(columns={"exit_ts": "ts"}).assign(d=-1),
    ], ignore_index=True).sort_values(TKEY + ["ts", "d"])
    ev["open"] = ev.groupby(TKEY)["d"].cumsum()
    mx = ev.groupby(TKEY)["open"].max().reset_index()
    mx["cap"] = mx["universe"].map(C.MAX_POSITIONS)
    viol = mx[mx["open"] > mx["cap"]]
    if len(viol):
        problems.append(f"{len(viol)} configs exceed max_positions")
    ev2 = ev.sort_values(TKEY + ["symbol", "ts", "d"])
    ev2["open_sym"] = ev2.groupby(TKEY + ["symbol"])["d"].cumsum()
    if int(ev2["open_sym"].max()) > 1:
        problems.append(f"same-symbol overlap max {int(ev2['open_sym'].max())}")

    # exit_px == governed strategy close for ALL trades
    maps = {}
    all_tfs = sorted(set(tf for tf, _ in C.CELLS))
    for tf in all_tfs:
        for lab in ("BTC", "ETH", "BNB"):
            sym = _sym_name(exchange, lab)
            arr = D.load_symbol_data(exchange, sym, tf)
            maps[(tf, lab)] = dict(zip(arr["ts"].tolist(), arr["c"].tolist()))
    bad_px = 0
    for r in tr.itertuples(index=False):
        v = maps[(r.timeframe, r.symbol)].get(int(r.exit_ts))
        if v is None or abs(float(v) - float(r.exit_px)) > 1e-9:
            bad_px += 1
    if bad_px:
        problems.append(f"{bad_px} trades exit_px != governed close")

    # per-trade identities
    bad_ids = 0
    for r in tr.itertuples(index=False):
        spec = C.SPECS[(exchange, r.symbol)]
        ct = spec["ct_val"]
        sign = 1 if r.side == "LONG" else -1
        eg = (r.exit_px - r.entry_px) * r.qty * ct * sign
        ef = C.MAKER_FEE * r.qty * ct * r.entry_px + C.TAKER_FEE * r.qty * ct * r.exit_px
        if abs(eg - r.gross_pnl) > 1e-9 or abs(ef - r.fees) > 1e-9 or abs(r.net_pnl - (r.gross_pnl - r.fees)) > 1e-9:
            bad_ids += 1
    if bad_ids:
        problems.append(f"{bad_ids} trades fail gross/fees/net identity")
    return problems, tr


def check_provenance(exchange):
    problems = []
    p = BASE / "results" / "nautilus" / exchange / f"provenance_{exchange}.json"
    if not p.exists():
        return [f"missing {p}"], None
    prov = json.loads(p.read_text(encoding="utf-8"))
    man = json.loads((Path(C.GOV_ROOT) / "manifest.json").read_text(encoding="utf-8"))
    mds = {f"{d['exchange']}/{d['symbol']}/{d['tf']}": d for d in man.get("datasets", [])}
    mfine = {f"{d['exchange']}/{d['symbol']}/10s": d for d in man.get("fine_ref_v3", [])}
    entries = prov.get("datasets", [])
    n_strat = n_fine = 0
    for rec in entries:
        k = rec.get("key") or rec.get("dataset_key")
        if k.endswith("/10s"):
            n_fine += 1
            mrec = mfine.get(k)
        else:
            n_strat += 1
            mrec = mds.get(k)
        if mrec is None:
            problems.append(f"provenance unknown dataset {k}")
            continue
        if rec.get("sha256") != mrec.get("sha256"):
            problems.append(f"provenance sha mismatch {k}")
        if int(rec.get("rows", -1)) != int(mrec.get("rows", -2)):
            problems.append(f"provenance rows mismatch {k}")
        if rec.get("governance_status") != "PASS":
            problems.append(f"provenance status not PASS {k}")
        if k.endswith("/10s"):
            if int(rec.get("rows_consumed_fine", 0)) <= 0:
                problems.append(f"no consumed fine rows {k}")
        else:
            if int(rec.get("rows_consumed_strategy", 0)) <= 0:
                problems.append(f"no consumed strategy rows {k}")
    if n_strat != 30:
        problems.append(f"expected 30 strategy datasets, got {n_strat}")
    if n_fine != 3:
        problems.append(f"expected 3 fine datasets, got {n_fine}")
    if len(entries) != 33:
        problems.append(f"expected 33 provenance entries, got {len(entries)}")
    deriv = prov.get("derived_timeframes", {})
    for sym in C.EXCHANGE_SYMBOLS[exchange]:
        dk = f"{exchange}/{sym}/15m"
        d = deriv.get(dk)
        if d is None:
            problems.append(f"missing derived 15m provenance {dk}")
        elif int(d.get("rows_consumed_strategy", 0)) <= 0:
            problems.append(f"no consumed 15m rows {dk}")
    return problems, prov


def build_picks():
    rng = random.Random(20261231)
    cells = [("1m", "sl250"), ("5m", "sl250"), ("15m", "sl250"), ("45m", "sl250"),
             ("45m", "base"), ("60m", "sl250"), ("60m", "base"), ("1d", "base")]
    picks = []
    for i, (tf, slv) in enumerate(cells):
        ex = "okx" if i % 2 == 0 else "bybit"
        sl_name = C.SLICES[rng.randrange(len(C.SLICES))][0]
        cfg = dict(universe=rng.choice(C.UNIVERSES),
                   min_score=rng.choice(C.SCORES),
                   timeframe=tf, sl_variant=slv,
                   direction=rng.choice(C.DIRECTIONS),
                   entry_mode=rng.choice(C.ENTRY_MODES))
        picks.append((ex, sl_name, cfg))
    return picks


def main():
    ok = True
    report = {}

    print("=== [1] matching semantics ===")
    r1 = check_matching()
    ok &= r1
    print(f"[1] matching semantics: {'PASS' if r1 else 'FAIL'}\n")

    print("=== [2]/[3] targeted config reconciliation + trade re-derivation ===")
    picks = build_picks()
    p2 = []
    for (ex, sl, cfg) in picks:
        print(f"  -> {ex} {sl} {cfg}")
        probs, row, rep, ctx = reconcile_one(ex, sl, cfg)
        probs2 = validate_trades_against_parquet(ex, sl, cfg, rep)
        probs = probs + probs2
        if probs:
            ok = False
            for x in probs[:10]:
                print("    PROBLEM:", x)
        else:
            print("    PASS")
        p2.append(bool(not probs))
    report["reconcile"] = {"n": len(p2), "pass": sum(p2)}
    print(f"[2]/[3] reconcile: {sum(p2)}/{len(p2)} PASS\n")

    print("=== [4]/[5]/[6] full output integrity ===")
    report["exchange"] = {}
    for exchange in ("okx", "bybit"):
        p4, df = check_summary_integrity(exchange)
        p5, tr = check_trades(exchange, df) if df is not None else (["no summary"], None)
        p6, prov = check_provenance(exchange)
        probs = p4 + p5 + p6
        ok &= not probs
        for x in probs[:20]:
            print(f"  [{exchange}] PROBLEM:", x)
        print(f"  [{exchange}] summary rows={len(df) if df is not None else 0} "
              f"trades={len(tr) if tr is not None else 0} "
              f"checks={'PASS' if not probs else 'FAIL'}")
        report["exchange"][exchange] = {
            "summary_rows": int(len(df)) if df is not None else 0,
            "trades": int(len(tr)) if tr is not None else 0,
            "problems": probs,
        }

    report["all_ok"] = bool(ok)
    outp = BASE / "nautilus_engine" / "selfcheck_report.json"
    outp.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    print(f"\n=== SELFCHECK RESULT: {'PASS' if ok else 'FAIL'} (report: {outp}) ===")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
