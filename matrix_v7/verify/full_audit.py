#!/usr/bin/env python3
"""Independent audit of matrix v7 (10m V6 best scheme, long-history half-month slices).

Reads engine outputs + governed v7 manifest; never imported by either engine.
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
GOV7 = Path("W:/database/03_governed_lake/v2_parquet_lake/crypto/smc_10m_longhist_v7")
MAN = json.loads((GOV7 / "manifest.json").read_text(encoding="utf-8"))
KEY = ["exchange", "slice", "universe", "min_score", "timeframe", "sl_variant", "direction", "entry_mode"]
TKEY = ["slice", "universe", "min_score", "timeframe", "sl_variant", "direction", "entry_mode"]
VENUES = ["binance_um", "okx", "bybit"]
SC = [90, 95, 100]
UNIV = ["BTC+ETH"]
DIR = ["short_only"]
MODE = ["m2_limit_close"]
TF = ["10m"]
SLV = ["sl250"]
SLICES_BY_EX = {v: [r["name"] for r in MAN["slices_by_exchange"][v]] for v in VENUES}
METRICS = ["n_trades_closed", "gross_pnl", "fees", "net_pnl_realized", "final_equity", "total_net_pnl"]
CAP = {"BTC+ETH": 2}
TF_MS = {"10m": 600000, "5m": 300000}
SYM_MAP = {"okx": {"BTC": "BTC-USDT-SWAP", "ETH": "ETH-USDT-SWAP"},
           "bybit": {"BTC": "BTCUSDT", "ETH": "ETHUSDT"},
           "binance_um": {"BTC": "BTCUSDT", "ETH": "ETHUSDT"}}
CT = {"okx": {"BTC": 0.01, "ETH": 0.1},
      "bybit": {"BTC": 1.0, "ETH": 1.0},
      "binance_um": {"BTC": 1.0, "ETH": 1.0}}
MAKER, TAKER = 0.0002, 0.0005
FINE5 = {(r["exchange"], r["symbol"]): r["path"] for r in MAN["source_5m_refs"]}


def load_summaries(engine: str, venues=VENUES):
    frames = []
    for ex in venues:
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
    parts = []
    for v in VENUES:
        idx = pd.MultiIndex.from_product([[v], SLICES_BY_EX[v], UNIV, SC, TF, SLV, DIR, MODE],
                                         names=["exchange", "slice", "universe", "min_score", "timeframe", "sl_variant", "direction", "entry_mode"]).to_frame(index=False)
        parts.append(idx)
    full = pd.concat(parts, ignore_index=True)[KEY]
    got = df[KEY].drop_duplicates()
    m = full.merge(got, on=KEY, how="left", indicator=True)
    extra = got.merge(full, on=KEY, how="left", indicator=True)
    counts = df.groupby("exchange").size().to_dict()
    return {"rows": int(len(df)), "expected": int(len(full)),
            "missing": int((m["_merge"] == "left_only").sum()),
            "extra": int((extra["_merge"] == "left_only").sum()),
            "dups": int(df.duplicated(KEY).sum()), "null_cells": int(df.isna().sum().sum()),
            "rows_by_exchange": {k: int(v) for k, v in counts.items()},
            "expected_by_exchange": {v: len(SLICES_BY_EX[v]) * 3 for v in VENUES},
            "missing_examples": m[m["_merge"] == "left_only"][KEY].head(10).to_dict("records")}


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
            "max_open": int(mx["open"].max()) if len(mx) else 0,
            "same_symbol_overlap_max": int(ev2["open_sym"].max()) if len(ev2) else 0,
            "sample_violations": viol.head(5).to_dict("records")}


def price_checks(tr: pd.DataFrame, ex: str, n: int = 200) -> dict:
    if tr.empty:
        return {"exchange": ex, "exit_px_eq_governed_close": "0/0"}
    samp = tr.sample(min(n, len(tr)), random_state=7)
    maps = {}
    for s in ("BTC", "ETH"):
        p = GOV7 / ex / SYM_MAP[ex][s] / "10m" / f"{SYM_MAP[ex][s]}_10m.parquet"
        maps[s] = pd.read_parquet(p, columns=["timestamp", "close"]).set_index("timestamp")["close"]
    ok = tot = 0
    for row in samp.itertuples(index=False):
        v = maps[row.symbol].get(int(row.exit_ts))
        if v is not None:
            tot += 1
            if abs(float(v) - float(row.exit_px)) < 1e-6:
                ok += 1
    return {"exchange": ex, "exit_px_eq_governed_close": f"{ok}/{tot}"}


def ledger_invariants(tr: pd.DataFrame, ex: str) -> dict:
    if tr.empty:
        return {"exchange": ex, "n_trades": 0}
    side = np.where(tr["side"].astype(str).str.upper() == "LONG", 1.0, -1.0)
    ct = tr["symbol"].map(CT[ex]).astype(float)
    entry_fee = MAKER * tr["qty"].astype(float) * ct * tr["entry_px"].astype(float)
    exit_fee = TAKER * tr["qty"].astype(float) * ct * tr["exit_px"].astype(float)
    exp_fees = entry_fee + exit_fee
    exp_gross = (tr["exit_px"].astype(float) - tr["entry_px"].astype(float)) * tr["qty"].astype(float) * ct * side
    fee_diff = (exp_fees - tr["fees"].astype(float)).abs()
    gross_diff = (exp_gross - tr["gross_pnl"].astype(float)).abs()
    net_diff = ((tr["gross_pnl"].astype(float) - tr["fees"].astype(float)) - tr["net_pnl"].astype(float)).abs()
    entry_mod = int((tr["entry_ts"].astype("int64").to_numpy() % TF_MS["5m"] != 0).sum())
    exit_mod = int((tr["exit_ts"].astype("int64").to_numpy() % TF_MS["10m"] != 0).sum())
    # 5m fine touch check for every closed trade (datasets small)
    fine = {}
    for s in ("BTC", "ETH"):
        f = pd.read_parquet(FINE5[(ex, SYM_MAP[ex][s])], columns=["timestamp", "high", "low"]).set_index("timestamp")
        fine[s] = f
    touched = checked = miss = 0
    for row in tr.itertuples(index=False):
        fmap = fine[row.symbol]
        ts = int(row.entry_ts)
        try:
            brow = fmap.loc[ts]
        except KeyError:
            miss += 1
            continue
        if isinstance(brow, pd.DataFrame):
            brow = brow.iloc[0]
        hi, lo = float(brow["high"]), float(brow["low"])
        px = float(row.entry_px)
        checked += 1
        ok_touch = (lo <= px + 1e-9) if str(row.side).upper().startswith("L") else (hi >= px - 1e-9)
        if ok_touch:
            touched += 1
    return {"exchange": ex, "n_trades": int(len(tr)),
            "max_abs_fee_formula_diff": float(fee_diff.max()),
            "fee_formula_violations_1e-5": int((fee_diff > 1e-5).sum()),
            "max_abs_gross_formula_diff": float(gross_diff.max()),
            "gross_formula_violations_1e-5": int((gross_diff > 1e-5).sum()),
            "max_abs_net_eq_gross_minus_fees_diff": float(net_diff.max()),
            "net_identity_violations_1e-5": int((net_diff > 1e-5).sum()),
            "entry_ts_alignment_violations": entry_mod,
            "exit_ts_alignment_violations": exit_mod,
            "fine5_touch": {"checked": checked, "touched": touched, "missing_fine_ts": miss}}


def trade_vs_summary(tr: pd.DataFrame, sm: pd.DataFrame, ex: str) -> dict:
    g = tr.groupby(TKEY).agg(n=("net_pnl", "size"), net=("net_pnl", "sum"), gross=("gross_pnl", "sum")).reset_index()
    m = sm[sm["exchange"] == ex].merge(g, on=TKEY, how="left")
    return {"exchange": ex,
            "n_mismatch": int((m["n"].fillna(0).astype(int) != m["n_trades_closed"]).sum()),
            "net_realized_max_diff": float((m["net"].fillna(0) - m["net_pnl_realized"]).abs().max()),
            "gross_max_diff": float((m["gross"].fillna(0) - m["gross_pnl"]).abs().max())}


def provenance_check(engine: str) -> dict:
    ds7 = {f"{d['exchange']}/{d['symbol']}/10m": d for d in MAN["datasets"]}
    fine7 = {f"{r['exchange']}/{r['symbol']}/5m": r for r in MAN["source_5m_refs"]}
    cur_sha = hashlib.sha256((GOV7 / "manifest.json").read_bytes()).hexdigest()
    out = {}
    for ex in VENUES:
        p = RES / engine / ex / f"provenance_{ex}.json"
        if not p.is_file():
            out[ex] = "missing"
            continue
        prov = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(prov, dict):
            out[ex] = "unexpected_format"
            continue
        strat = list(prov.get("strategy_datasets", []) or [])
        fine_e = list(prov.get("fine_refs", []) or [])
        if not strat and not fine_e:
            ds = prov.get("datasets", [])
            if isinstance(ds, dict):
                ds = list(ds.values())
            for rec in ds:
                k = str(rec.get("key") or rec.get("dataset_key") or "")
                (fine_e if k.endswith("/5m") else strat).append(rec)
        if not fine_e:
            for k in ("fine_5m_refs", "fine_refs_5m", "source_5m_refs"):
                if isinstance(prov.get(k), list):
                    fine_e = prov[k]
                    break
        top_sha = prov.get("manifest_sha256")
        top_ok = (top_sha == cur_sha) if top_sha is not None else None
        checked = ok_sha = ok_rows = 0
        issues = []
        covered = set()
        consumed = {"strategy": 0, "fine": 0}

        def total(rec, is_fine):
            t = rec.get("rows_consumed_total")
            if t is None:
                if isinstance(rec.get("by_slice"), dict):
                    t = sum(int(x.get("rows_consumed", 0) or 0) for x in rec["by_slice"].values() if isinstance(x, dict))
                elif is_fine and rec.get("rows_consumed_fine") is not None:
                    t = rec["rows_consumed_fine"]
                elif rec.get("rows_consumed_strategy") is not None:
                    t = rec["rows_consumed_strategy"]
                else:
                    t = 0
            return int(t or 0)

        for rec, mrec, is_fine in [(r, ds7.get(r.get("key") or r.get("dataset_key")), False) for r in strat] + \
                                  [(r, fine7.get(r.get("key") or r.get("dataset_key")), True) for r in fine_e]:
            k = rec.get("key") or rec.get("dataset_key")
            if mrec is None:
                issues.append(f"unknown {k}")
                continue
            checked += 1
            covered.add(k)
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
            consumed["fine" if is_fine else "strategy"] += total(rec, is_fine)
        exp = {k for k in list(ds7) + list(fine7) if k.startswith(ex + "/")}
        out[ex] = {"datasets": checked, "sha_ok": ok_sha, "rows_ok": ok_rows,
                   "expected": len(exp), "covered": len(covered & exp),
                   "missing": sorted(exp - covered)[:10],
                   "manifest_file_sha_ok": top_ok, "rows_consumed": consumed, "issues": issues[:20]}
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
    ta = {ex: load_trades(a, ex) for ex in VENUES}
    tb = {ex: load_trades(b, ex) for ex in VENUES}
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
        order_same = x[sort_cols].astype(str).reset_index(drop=True).equals(y[sort_cols].astype(str).reset_index(drop=True))
        xs = x[cols].sort_values(sort_cols).reset_index(drop=True)
        ys = y[cols].sort_values(sort_cols).reset_index(drop=True)
        ok = True
        bad = None
        for c in cols:
            if c in ("qty", "entry_px", "exit_px", "net_pnl"):
                eq = np.allclose(xs[c].astype(float), ys[c].astype(float), atol=1e-6, rtol=0)
            else:
                eq = xs[c].astype(str).equals(ys[c].astype(str))
            if not eq:
                ok = False
                bad = c
                break
        out["equal" if ok else "diff"] += 1
        if not order_same:
            out["order_different"] += 1
        if not ok:
            out["details"].append({"ex": ex, **cond, "status": f"col_{bad}"})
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
        trs = {ex: load_trades(eng, ex) for ex in VENUES}
        report[eng] = {
            "coverage": coverage(d),
            "cap": [cap_check(trs[ex], ex) for ex in VENUES],
            "price_checks": [price_checks(trs[ex], ex) for ex in VENUES],
            "provenance": provenance_check(eng),
            "trade_vs_summary": [trade_vs_summary(trs[ex], d, ex) for ex in VENUES],
            "ledger_invariants": [ledger_invariants(trs[ex], ex) for ex in VENUES],
        }
    if sm.get("nautilus") is not None and sm.get("vectorbt") is not None:
        report["parity"] = parity(sm["nautilus"], sm["vectorbt"])
        report["ledger_sample"] = ledger_sample("nautilus", "vectorbt")
        comb = sm["nautilus"].merge(sm["vectorbt"], on=KEY, suffixes=("_nautilus", "_vectorbt"), how="outer")
        (BASE / "compare").mkdir(exist_ok=True)
        comb.to_parquet(BASE / "compare" / "summary_combined.parquet", index=False)
    (OUT / "full_audit_report.json").write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    print(json.dumps(report, indent=2, default=str)[:5000])


if __name__ == "__main__":
    main()
