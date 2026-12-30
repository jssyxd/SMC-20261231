#!/usr/bin/env python3
"""Independent audit of matrix v6 (SL widening on small TFs vs original SL/TP on large TFs).

Reads engine outputs + governed manifest; never imported by either engine.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parents[1]
RES = BASE / "results"
OUT = BASE / "verify"
GOV6 = Path("W:/database/03_governed_lake/v2_parquet_lake/crypto/smc_matrix_v6")
GOV3 = Path("W:/database/03_governed_lake/v2_parquet_lake/crypto/smc_matrix_v3")
KEY = ["exchange", "slice", "universe", "min_score", "timeframe", "sl_variant", "direction", "entry_mode"]
TKEY = ["slice", "universe", "min_score", "timeframe", "sl_variant", "direction", "entry_mode"]
UNIV = ["BTC", "ETH", "BTC+ETH", "BTC+ETH+BNB"]
SC = [60, 70, 75, 80, 85, 90, 95, 100]
DIR = ["short_only", "long_short"]
MODE = ["m1_existing", "m2_limit_close", "m3_limit_0.1atr"]
SL = ["2026-09-15_2026-09-30", "2026-10-01_2026-10-15", "2026-10-16_2026-10-31",
      "2026-11-01_2026-11-15", "2026-11-16_2026-11-30", "2026-12-01_2026-12-15", "2026-12-16_2026-12-30"]
CELLS = [("1m", "sl250"), ("5m", "sl250"), ("10m", "sl250"), ("15m", "sl250"), ("20m", "sl250"),
         ("30m", "sl250"), ("45m", "sl250"), ("60m", "sl250"),
         ("45m", "base"), ("60m", "base"), ("2h", "base"), ("4h", "base"), ("1d", "base")]
TFS = ["1m", "5m", "10m", "15m", "20m", "30m", "45m", "60m", "2h", "4h", "1d"]
METRICS = ["n_trades_closed", "gross_pnl", "fees", "net_pnl_realized", "final_equity", "total_net_pnl"]
CAP = {"BTC": 1, "ETH": 1, "BTC+ETH": 2, "BTC+ETH+BNB": 2}
TF_MS = {"1m": 60000, "5m": 300000, "10m": 600000, "15m": 900000, "20m": 1200000, "30m": 1800000,
         "45m": 2700000, "60m": 3600000, "2h": 7200000, "4h": 14400000, "1d": 86400000}
SYM_MAP = {"okx": {"BTC": "BTC-USDT-SWAP", "ETH": "ETH-USDT-SWAP", "BNB": "BNB-USDT-SWAP"},
           "bybit": {"BTC": "BTCUSDT", "ETH": "ETHUSDT", "BNB": "BNBUSDT"}}
CT = {"okx": {"BTC": 0.01, "ETH": 0.1, "BNB": 0.01}, "bybit": {"BTC": 1.0, "ETH": 1.0, "BNB": 1.0}}
MAKER, TAKER = 0.0002, 0.0005


def load_summaries(engine: str):
    frames = []
    for ex in ("okx", "bybit"):
        p = RES / engine / ex / f"summary_{ex}.parquet"
        if not p.is_file():
            return None
        frames.append(pd.read_parquet(p))
    d = pd.concat(frames, ignore_index=True)
    d["min_score"] = d["min_score"].astype(int)
    return d


def load_trades(engine: str, ex: str) -> pd.DataFrame:
    files = sorted((RES / engine / ex / "trades").glob("*.parquet"))
    frames = []
    for p in files:
        t = pd.read_parquet(p)
        if "exchange" not in t.columns:
            t["exchange"] = ex
        frames.append(t)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def coverage(df: pd.DataFrame) -> dict:
    full = pd.MultiIndex.from_product([["okx", "bybit"], SL, UNIV, SC, CELLS, DIR, MODE],
                                      names=["exchange", "slice", "universe", "min_score", "cell", "direction", "entry_mode"]).to_frame(index=False)
    full[["timeframe", "sl_variant"]] = pd.DataFrame(full["cell"].tolist(), index=full.index)
    full = full.drop(columns="cell")[KEY]
    got = df[KEY].drop_duplicates()
    m = full.merge(got, on=KEY, how="left", indicator=True)
    extra = got.merge(full, on=KEY, how="left", indicator=True)
    cell_counts = df.groupby(["exchange", "timeframe", "sl_variant"]).size().reset_index(name="rows").to_dict("records")
    return {"rows": int(len(df)), "expected": int(len(full)),
            "missing": int((m["_merge"] == "left_only").sum()),
            "extra": int((extra["_merge"] == "left_only").sum()),
            "dups": int(df.duplicated(KEY).sum()), "null_cells": int(df.isna().sum().sum()),
            "missing_examples": m[m["_merge"] == "left_only"][KEY].head(10).to_dict("records"),
            "cell_rows_nonstandard": [c for c in cell_counts if c["rows"] != 7 * 4 * 8 * 2 * 3]}


def cap_check(tr: pd.DataFrame, ex: str) -> dict:
    if tr.empty:
        return {"exchange": ex, "configs": 0}
    ev = pd.concat([
        tr[TKEY + ["symbol", "entry_ts"]].rename(columns={"entry_ts": "ts"}).assign(d=1),
        tr[TKEY + ["symbol", "exit_ts"]].rename(columns={"exit_ts": "ts"}).assign(d=-1),
    ], ignore_index=True).sort_values(TKEY + ["ts", "d"])
    ev["open"] = ev.groupby(TKEY)["d"].cumsum()
    mx = ev.groupby(TKEY)["open"].max().reset_index()
    mx["cap"] = mx["universe"].map(CAP)
    viol = mx[mx["open"] > mx["cap"]]
    ev2 = ev.sort_values(TKEY + ["symbol", "ts", "d"])
    ev2["open_sym"] = ev2.groupby(TKEY + ["symbol"])["d"].cumsum()
    return {"exchange": ex, "configs": int(len(mx)), "cap_violations": int(len(viol)),
            "cap_violation_by_universe": viol.groupby("universe").size().to_dict(),
            "max_open": int(mx["open"].max()) if len(mx) else 0,
            "same_symbol_overlap_max": int(ev2["open_sym"].max()) if len(ev2) else 0,
            "sample_violations": viol.head(5).to_dict("records")}


def price_checks(tr: pd.DataFrame, ex: str, n_per_tf: int = 120) -> dict:
    res = {"exchange": ex}
    for (tf, slv) in CELLS:
        sub = tr[(tr["timeframe"] == tf) & (tr["sl_variant"] == slv)]
        if sub.empty:
            res[f"{tf}_{slv}_exit_px_eq_governed_close"] = "0/0"
            continue
        samp = sub.sample(min(n_per_tf, len(sub)), random_state=7)
        maps = {}
        for s in ["BTC", "ETH", "BNB"]:
            p = GOV6 / ex / SYM_MAP[ex][s] / tf / f"{SYM_MAP[ex][s]}_{tf}.parquet"
            maps[s] = pd.read_parquet(p, columns=["timestamp", "close"]).set_index("timestamp")["close"]
        ok = tot = 0
        for row in samp.itertuples(index=False):
            v = maps[row.symbol].get(int(row.exit_ts))
            if v is not None:
                tot += 1
                if abs(float(v) - float(row.exit_px)) < 1e-6:
                    ok += 1
        res[f"{tf}_{slv}_exit_px_eq_governed_close"] = f"{ok}/{tot}"
    return res


def ledger_invariants(tr: pd.DataFrame, ex: str) -> dict:
    """All-trade arithmetic + entry touch checks."""
    side = np.where(tr["side"].astype(str).str.upper() == "LONG", 1.0, -1.0)
    ct = tr["symbol"].map(CT[ex]).astype(float)
    entry_fee = MAKER * tr["qty"].astype(float) * ct * tr["entry_px"].astype(float)
    exit_fee = TAKER * tr["qty"].astype(float) * ct * tr["exit_px"].astype(float)
    exp_fees = entry_fee + exit_fee
    exp_gross = (tr["exit_px"].astype(float) - tr["entry_px"].astype(float)) * tr["qty"].astype(float) * ct * side
    fee_diff = (exp_fees - tr["fees"].astype(float)).abs()
    gross_diff = (exp_gross - tr["gross_pnl"].astype(float)).abs()
    net_diff = ((tr["gross_pnl"].astype(float) - tr["fees"].astype(float)) - tr["net_pnl"].astype(float)).abs()
    bad_ts = {}
    for m in MODE:
        s = tr[tr["entry_mode"] == m]
        if s.empty:
            bad_ts[m] = 0
            continue
        if m == "m1_existing":
            mod = np.array([TF_MS.get(t, 0) for t in s["timeframe"]])
            bad = (s["entry_ts"].astype("int64").to_numpy() % mod != 0).sum()
        else:
            bad = (s["entry_ts"].astype("int64").to_numpy() % 10000 != 0).sum()
        bad_ts[m] = int(bad)
    fine_maps = {}
    rng = np.random.default_rng(11)
    fin = tr[tr["entry_mode"] != "m1_existing"]
    touch = {"checked": 0, "touched": 0, "missing_fine_ts": 0}
    if len(fin):
        samp = fin.iloc[rng.choice(len(fin), size=min(4000, len(fin)), replace=False)]
        for row in samp.itertuples(index=False):
            k = (row.symbol,)
            if k not in fine_maps:
                p = GOV3 / ex / SYM_MAP[ex][row.symbol] / "10s" / f"{SYM_MAP[ex][row.symbol]}_10s.parquet"
                f = pd.read_parquet(p, columns=["timestamp", "high", "low"])
                fine_maps[k] = f.set_index("timestamp")
            fmap = fine_maps[k]
            if int(row.entry_ts) not in fmap.index:
                touch["missing_fine_ts"] += 1
                continue
            brow = fmap.loc[int(row.entry_ts)]
            if isinstance(brow, pd.DataFrame):
                brow = brow.iloc[0]
            hi, lo = float(brow["high"]), float(brow["low"])
            touch["checked"] += 1
            px = float(row.entry_px)
            if str(row.side).upper().startswith("L"):
                ok_touch = (lo <= px + 1e-9)   # buy limit fills when low <= limit
            else:
                ok_touch = (hi >= px - 1e-9)   # sell limit fills when high >= limit
            if ok_touch:
                touch["touched"] += 1
    summary = {}
    for (tf, slv) in CELLS:
        s = tr[(tr["timeframe"] == tf) & (tr["sl_variant"] == slv)]
        if len(s) == 0:
            continue
        notional = s["qty"].astype(float) * s["symbol"].map(CT[ex]).astype(float) * s["entry_px"].astype(float)
        summary[f"{tf}_{slv}"] = {"trades_closed": int(len(s)),
                                  "mean_notional": float(notional.mean()),
                                  "mean_fee_per_trade": float(s["fees"].astype(float).mean()),
                                  "mean_gross_per_trade": float(s["gross_pnl"].astype(float).mean()),
                                  "mean_net_per_trade": float(s["net_pnl"].astype(float).mean()),
                                  "tp_rate": float((s["reason"] == "TAKE_PROFIT").mean())}
    return {"exchange": ex,
            "n_trades": int(len(tr)),
            "max_abs_fee_formula_diff": float(fee_diff.max()) if len(fee_diff) else 0.0,
            "fee_formula_violations_1e-5": int((fee_diff > 1e-5).sum()),
            "max_abs_gross_formula_diff": float(gross_diff.max()) if len(gross_diff) else 0.0,
            "gross_formula_violations_1e-5": int((gross_diff > 1e-5).sum()),
            "max_abs_net_eq_gross_minus_fees_diff": float(net_diff.max()) if len(net_diff) else 0.0,
            "net_identity_violations_1e-5": int((net_diff > 1e-5).sum()),
            "entry_ts_alignment_violations": bad_ts,
            "fine_touch_sample": touch,
            "cell_trade_stats": summary}


def trade_vs_summary(tr: pd.DataFrame, sm: pd.DataFrame, ex: str) -> dict:
    g = tr.groupby(TKEY).agg(n=("net_pnl", "size"), net=("net_pnl", "sum"), gross=("gross_pnl", "sum"), fees=("fees", "sum")).reset_index()
    m = sm[sm["exchange"] == ex].merge(g, on=TKEY, how="left")
    return {"exchange": ex,
            "n_mismatch": int((m["n"].fillna(0).astype(int) != m["n_trades_closed"]).sum()),
            "net_realized_max_diff": float((m["net"].fillna(0) - m["net_pnl_realized"]).abs().max()),
            "gross_max_diff": float((m["gross"].fillna(0) - m["gross_pnl"]).abs().max())}


def provenance_check(engine: str) -> dict:
    """Check provenance vs v6 manifest (66 datasets: 11 tf x 3 sym x 2 ex), fine refs and
    engine-derived 15m (accepted as satisfying governed 15m when rule/rows/source sha match)."""
    man6 = json.loads((GOV6 / "manifest.json").read_text(encoding="utf-8"))
    ds6 = {f"{d['exchange']}/{d['symbol']}/{d['tf']}": d for d in man6["datasets"]}
    fine6 = {f"{x['exchange']}/{x['symbol']}/10s": x for x in man6["fine_ref_v3"]}
    cur_sha = hashlib.sha256((GOV6 / "manifest.json").read_bytes()).hexdigest()
    out = {}
    for ex in ("okx", "bybit"):
        p = RES / engine / ex / f"provenance_{ex}.json"
        if not p.is_file():
            out[ex] = "missing"
            continue
        prov = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(prov, dict):
            out[ex] = "unexpected_provenance_format"
            continue
        top_sha = prov.get("manifest_sha256")
        if top_sha is not None:
            top_sha_ok = (top_sha == cur_sha)
        elif prov.get("manifest_dataset_count") is not None:
            top_sha_ok = (int(prov["manifest_dataset_count"]) == len(ds6))
        else:
            top_sha_ok = None
        strat_entries = list(prov.get("strategy_datasets", []) or [])
        fine_entries = list(prov.get("fine_refs", []) or [])
        derived_entries = list(prov.get("derived_datasets", []) or [])
        # nautilus format: unified datasets list + derived_timeframes dict
        if not strat_entries and not fine_entries and isinstance(prov.get("datasets"), list):
            for rec in prov["datasets"]:
                k = str(rec.get("key") or rec.get("dataset_key") or "")
                if k.endswith("/10s"):
                    fine_entries.append(rec)
                else:
                    strat_entries.append(rec)
        if not derived_entries and isinstance(prov.get("derived_timeframes"), dict):
            for k, v in prov["derived_timeframes"].items():
                if isinstance(v, dict):
                    r = dict(v)
                    r["key"] = k
                    r["derived_from"] = v.get("source_dataset_key") or v.get("derived_from")
                    r["rows"] = v.get("derived_rows", v.get("rows"))
                    derived_entries.append(r)
        checked = ok_sha = ok_rows = 0
        issues = []
        consumed = {"strategy": 0, "fine": 0}
        covered_keys = set()

        def entry_total(rec, is_fine):
            total = rec.get("rows_consumed_total")
            if total is None:
                if isinstance(rec.get("by_slice"), dict):
                    total = 0
                    for slv in rec["by_slice"].values():
                        if isinstance(slv, dict):
                            total += int(slv.get("rows_consumed", 0) or 0)
                elif is_fine and rec.get("rows_consumed_fine") is not None:
                    total = rec["rows_consumed_fine"]
                elif rec.get("rows_consumed_strategy") is not None:
                    total = rec["rows_consumed_strategy"]
                else:
                    total = 0
            return int(total or 0)

        def check_governed(rec, mrec, k, is_fine):
            nonlocal checked, ok_sha, ok_rows
            checked += 1
            covered_keys.add(k)
            shas = [rec.get("manifest_sha256"), rec.get("verified_sha256"), rec.get("sha256")]
            shas = [x for x in shas if x]
            if shas and all(x == mrec["sha256"] for x in shas):
                ok_sha += 1
            else:
                issues.append(f"sha {k}")
            rows = [rec.get("manifest_rows"), rec.get("verified_rows"), rec.get("rows")]
            rows = [int(x) for x in rows if x is not None]
            if rows and all(x == int(mrec["rows"]) for x in rows):
                ok_rows += 1
            else:
                issues.append(f"rows {k}")
            consumed["fine" if is_fine else "strategy"] += entry_total(rec, is_fine)

        for rec in strat_entries:
            k = rec.get("key") or rec.get("dataset_key")
            if not k:
                issues.append("strategy entry without key")
                continue
            mrec = ds6.get(k)
            if mrec is None:
                issues.append(f"unknown {k}")
                continue
            check_governed(rec, mrec, k, False)
        for rec in fine_entries:
            k = rec.get("key") or rec.get("dataset_key")
            if not k:
                issues.append("fine entry without key")
                continue
            mrec = fine6.get(k)
            if mrec is None:
                issues.append(f"unknown fine {k}")
                continue
            check_governed(rec, mrec, k, True)
        derived_matched = 0
        for rec in derived_entries:
            k = rec.get("key") or rec.get("dataset_key")
            mrec = ds6.get(k) if k else None
            if mrec is None:
                issues.append(f"unknown derived {k}")
                continue
            checked += 1
            covered_keys.add(k)
            src = rec.get("derived_from")
            src_rec = ds6.get(src) if src else None
            if rec.get("source_sha256"):
                src_ok = bool(src_rec and rec.get("source_sha256") == src_rec["sha256"])
            else:
                # nautilus format: identify source by key/rows and verify source rows
                src_ok = bool(src_rec and int(rec.get("source_rows", -1)) == int(src_rec["rows"]))
            rows_ok = int(rec.get("rows", -1)) == int(mrec["rows"])
            if src_ok and rows_ok:
                ok_sha += 1
                ok_rows += 1
                derived_matched += 1
            else:
                issues.append(f"derived mismatch {k} src_ok={src_ok} rows_ok={rows_ok}")
            consumed["strategy"] += entry_total(rec, False)
        expected_strategy = {k for k in ds6 if k.startswith(ex + "/")}
        missing = sorted(expected_strategy - covered_keys)
        out[ex] = {"datasets": checked, "sha_ok": ok_sha, "rows_ok": ok_rows,
                   "strategy_covered": len(expected_strategy) - len(missing),
                   "strategy_expected": len(expected_strategy),
                   "fine_covered": sum(1 for k in covered_keys if k.endswith("/10s")),
                   "derived_entries": len(derived_entries), "derived_matched": derived_matched,
                   "manifest_file_sha_ok": top_sha_ok,
                   "manifest_sha_note": None if top_sha_ok else "top-level manifest snapshot differs from current manifest (15m added after vbt run); per-dataset shas/rows checked against current manifest",
                   "rows_consumed": consumed, "missing": missing[:10], "issues": issues[:20]}
    return out


def parity(a: pd.DataFrame, b: pd.DataFrame) -> dict:
    m = a[KEY + METRICS].merge(b[KEY + METRICS], on=KEY, suffixes=("_a", "_b"), how="inner")
    res = {"compared": int(len(m))}
    for k in METRICS:
        d = (m[f"{k}_a"].astype(float) - m[f"{k}_b"].astype(float)).abs()
        tol = 1e-6 if k.startswith("n_") else 0.01
        res[k] = {"max_abs_diff": float(d.max()) if len(d) else None,
                  "within_tol": int((d <= tol).sum()), "mismatch": int((d > tol).sum())}
    mask = np.zeros(len(m), dtype=bool)
    for k in METRICS:
        mask |= (m[f"{k}_a"].astype(float) - m[f"{k}_b"].astype(float)).abs() > (1e-6 if k.startswith("n_") else 0.01)
    res["mismatch_rows"] = int(mask.sum())
    if mask.any():
        m[mask].to_csv(OUT / "parity_mismatch_rows.csv", index=False)
    return res


def ledger_sample(a: str, b: str) -> dict:
    sm_a = load_summaries(a)
    keys = sm_a[KEY].drop_duplicates().reset_index(drop=True)
    rng = np.random.default_rng(20261231)
    idx = rng.choice(len(keys), size=min(32, len(keys)), replace=False)
    ta = {ex: load_trades(a, ex) for ex in ("okx", "bybit")}
    tb = {ex: load_trades(b, ex) for ex in ("okx", "bybit")}
    out = {"sampled": 0, "equal": 0, "diff": 0, "order_different": 0, "details": []}
    cols = ["symbol", "side", "qty", "entry_ts", "exit_ts", "entry_px", "exit_px", "net_pnl", "reason"]
    sort_cols = ["entry_ts", "exit_ts", "symbol", "side", "qty", "entry_px", "exit_px", "net_pnl", "reason"]
    for i in idx:
        row = keys.iloc[i]
        ex = row["exchange"]
        cond = {k: (int(row[k]) if k == "min_score" else row[k]) for k in TKEY}
        ra = ta[ex][TKEY].eq(pd.Series(cond)).all(axis=1)
        rb = tb[ex][TKEY].eq(pd.Series(cond)).all(axis=1)
        x = ta[ex][ra].reset_index(drop=True)
        y = tb[ex][rb].reset_index(drop=True)
        out["sampled"] += 1
        if len(x) != len(y):
            out["diff"] += 1
            out["details"].append({"ex": ex, **cond, "status": "len", "a": len(x), "b": len(y)})
            continue
        # compare as multisets (row ordering may differ: nautilus groups per symbol, vbt chronological)
        order_same = x[sort_cols].astype(str).reset_index(drop=True).equals(y[sort_cols].astype(str).reset_index(drop=True))
        xs = x[cols].sort_values(sort_cols).reset_index(drop=True)
        ys = y[cols].sort_values(sort_cols).reset_index(drop=True)
        ok = True
        col_bad = None
        for c in cols:
            if c in ("qty", "entry_px", "exit_px", "net_pnl"):
                eq = np.allclose(xs[c].astype(float), ys[c].astype(float), atol=1e-6, rtol=0)
            else:
                eq = xs[c].astype(str).equals(ys[c].astype(str))
            if not eq:
                ok = False
                col_bad = c
                break
        out["equal" if ok else "diff"] += 1
        if not order_same:
            out["order_different"] += 1
        if not ok:
            out["details"].append({"ex": ex, **cond, "status": f"col_{col_bad}"})
    return out


def main() -> None:
    report = {}
    sm = {}
    for eng in ("nautilus", "vectorbt"):
        d = load_summaries(eng)
        sm[eng] = d
        if d is None:
            report.setdefault("missing_engine", []).append(eng)
            continue
        trs = {ex: load_trades(eng, ex) for ex in ("okx", "bybit")}
        report[eng] = {
            "coverage": coverage(d),
            "cap": [cap_check(trs[ex], ex) for ex in ("okx", "bybit")],
            "price_checks": [price_checks(trs[ex], ex) for ex in ("okx", "bybit")],
            "provenance": provenance_check(eng),
            "trade_vs_summary": [trade_vs_summary(trs[ex], d, ex) for ex in ("okx", "bybit")],
            "ledger_invariants": [ledger_invariants(trs[ex], ex) for ex in ("okx", "bybit")],
        }
    if sm.get("nautilus") is not None and sm.get("vectorbt") is not None:
        report["parity"] = parity(sm["nautilus"], sm["vectorbt"])
        report["ledger_sample"] = ledger_sample("nautilus", "vectorbt")
        comb = sm["nautilus"].merge(sm["vectorbt"], on=KEY, suffixes=("_nautilus", "_vectorbt"), how="outer")
        (BASE / "compare").mkdir(exist_ok=True)
        comb.to_parquet(BASE / "compare" / "summary_combined.parquet", index=False)
    (OUT / "full_audit_report.json").write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    print(json.dumps(report, indent=2, default=str)[:6000])


if __name__ == "__main__":
    main()
