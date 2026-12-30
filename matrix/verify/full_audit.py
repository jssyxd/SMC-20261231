#!/usr/bin/env python3
"""Independent audit of matrix v4 (timeframes 10m/20m/25m/40m/45m x US sessions).

Reads engine outputs + governed manifest; never imported by either engine.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parents[1]
RES = BASE / "results"
OUT = BASE / "verify"
GOV4 = Path("W:/database/03_governed_lake/v2_parquet_lake/crypto/smc_matrix_v4")
GOV3 = Path("W:/database/03_governed_lake/v2_parquet_lake/crypto/smc_matrix_v3")
KEY = ["exchange", "slice", "session", "universe", "min_score", "timeframe", "direction", "entry_mode"]
TKEY = ["slice", "session", "universe", "min_score", "timeframe", "direction", "entry_mode"]
UNIV = ["BTC", "ETH", "BTC+ETH", "BTC+ETH+BNB"]
SC = [60, 70, 75, 80, 85, 90, 95, 100]
TF = ["10m", "20m", "25m", "40m", "45m"]
DIR = ["short_only", "long_short"]
MODE = ["m1_existing", "m2_limit_close", "m3_limit_0.1atr"]
SESS = ["us_open", "us_closed"]
SL = ["2026-09-15_2026-09-30", "2026-10-01_2026-10-15", "2026-10-16_2026-10-31",
      "2026-11-01_2026-11-15", "2026-11-16_2026-11-30", "2026-12-01_2026-12-15", "2026-12-16_2026-12-30"]
METRICS = ["n_trades_closed", "gross_pnl", "fees", "net_pnl_realized", "final_equity", "total_net_pnl"]
CAP = {"BTC": 1, "ETH": 1, "BTC+ETH": 2, "BTC+ETH+BNB": 2}
TF_MS = {"10m": 600000, "20m": 1200000, "25m": 1500000, "40m": 2400000, "45m": 2700000}
SYM_MAP = {"okx": {"BTC": "BTC-USDT-SWAP", "ETH": "ETH-USDT-SWAP", "BNB": "BNB-USDT-SWAP"},
           "bybit": {"BTC": "BTCUSDT", "ETH": "ETHUSDT", "BNB": "BNBUSDT"}}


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
    full = pd.MultiIndex.from_product([["okx", "bybit"], SL, SESS, UNIV, SC, TF, DIR, MODE], names=KEY).to_frame(index=False)
    got = df[KEY].drop_duplicates()
    m = full.merge(got, on=KEY, how="left", indicator=True)
    extra = got.merge(full, on=KEY, how="left", indicator=True)
    return {"rows": int(len(df)), "expected": int(len(full)),
            "missing": int((m["_merge"] == "left_only").sum()),
            "extra": int((extra["_merge"] == "left_only").sum()),
            "dups": int(df.duplicated(KEY).sum()), "null_cells": int(df.isna().sum().sum()),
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
            "cap_violation_by_universe": viol.groupby("universe").size().to_dict(),
            "max_open": int(mx["open"].max()) if len(mx) else 0,
            "same_symbol_overlap_max": int(ev2["open_sym"].max()) if len(ev2) else 0,
            "sample_violations": viol.head(5).to_dict("records")}


def price_checks(tr: pd.DataFrame, ex: str) -> dict:
    res = {"exchange": ex}
    for tf in TF:
        sub = tr[tr["timeframe"] == tf]
        if sub.empty:
            continue
        samp = sub.sample(min(200, len(sub)), random_state=7)
        maps = {}
        for s in ["BTC", "ETH", "BNB"]:
            p = GOV4 / ex / SYM_MAP[ex][s] / tf / f"{SYM_MAP[ex][s]}_{tf}.parquet"
            maps[s] = pd.read_parquet(p, columns=["timestamp", "close"]).set_index("timestamp")["close"]
        ok = tot = 0
        for row in samp.itertuples(index=False):
            v = maps[row.symbol].get(int(row.exit_ts))
            if v is not None:
                tot += 1
                if abs(float(v) - float(row.exit_px)) < 1e-6:
                    ok += 1
        res[f"{tf}_exit_px_eq_governed_close"] = f"{ok}/{tot}"
    for mode in MODE:
        s = tr[(tr["entry_mode"] == mode) & (tr["timeframe"] != "")]
        if len(s):
            res[f"{mode}_nonbar_entry_ts_share"] = round(float((s["entry_ts"] % 60000 != 0).mean()), 4) if mode != "m1_existing" else round(float((s["entry_ts"] % 10000 != 0).mean()), 4)
    return res


def trade_vs_summary(tr: pd.DataFrame, sm: pd.DataFrame, ex: str) -> dict:
    g = tr.groupby(TKEY).agg(n=("net_pnl", "size"), net=("net_pnl", "sum"), gross=("gross_pnl", "sum")).reset_index()
    m = sm[sm["exchange"] == ex].merge(g, on=TKEY, how="left")
    return {"exchange": ex,
            "n_mismatch": int((m["n"].fillna(0).astype(int) != m["n_trades_closed"]).sum()),
            "net_realized_max_diff": float((m["net"].fillna(0) - m["net_pnl_realized"]).abs().max()),
            "gross_max_diff": float((m["gross"].fillna(0) - m["gross_pnl"]).abs().max())}


def provenance_check(engine: str) -> dict:
    man4 = json.loads((GOV4 / "manifest.json").read_text(encoding="utf-8"))["datasets"]
    man3 = json.loads((GOV3 / "manifest.json").read_text(encoding="utf-8"))["datasets"]
    out = {}
    for ex in ("okx", "bybit"):
        p = RES / engine / ex / f"provenance_{ex}.json"
        if not p.is_file():
            out[ex] = "missing"
            continue
        prov = json.loads(p.read_text(encoding="utf-8"))
        top_sha_ok = None
        if isinstance(prov, dict) and prov.get("manifest_sha256"):
            import hashlib
            top_sha_ok = prov["manifest_sha256"] == hashlib.sha256((GOV4 / "manifest.json").read_bytes()).hexdigest()
        if isinstance(prov, list):
            entries = prov
        elif isinstance(prov, dict) and ("strategy_datasets" in prov or "fine_refs" in prov):
            entries = list(prov.get("strategy_datasets", []) or []) + list(prov.get("fine_refs", []) or [])
        else:
            ds = prov.get("datasets", []) if isinstance(prov, dict) else []
            entries = list(ds.values()) if isinstance(ds, dict) else ds
        checked = ok_sha = ok_rows = 0
        issues = []
        consumed = {"strategy": 0, "fine": 0}
        for rec in entries:
            k = rec.get("key") or rec.get("dataset_key")
            if not k:
                continue
            mrec = man3.get(k) if k.endswith("/10s") else man4.get(k)
            if mrec is None:
                issues.append(f"unknown {k}")
                continue
            checked += 1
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
            total = rec.get("rows_consumed_total")
            if total is None:
                if isinstance(rec.get("by_slice"), dict):
                    total = 0
                    for slv in rec["by_slice"].values():
                        if isinstance(slv, dict):
                            total += int(slv.get("rows_consumed", 0) or 0)
                elif k.endswith("/10s") and rec.get("rows_consumed_fine") is not None:
                    total = rec["rows_consumed_fine"]
                elif rec.get("rows_consumed_strategy") is not None:
                    total = rec["rows_consumed_strategy"]
                else:
                    total = 0
            if k.endswith("/10s"):
                consumed["fine"] += int(total or 0)
            else:
                consumed["strategy"] += int(total or 0)
        out[ex] = {"datasets": checked, "sha_ok": ok_sha, "rows_ok": ok_rows,
                   "manifest_file_sha_ok": top_sha_ok, "rows_consumed": consumed, "issues": issues[:20]}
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
    out = {"sampled": 0, "equal": 0, "diff": 0, "details": []}
    cols = ["symbol", "side", "qty", "entry_ts", "exit_ts", "entry_px", "exit_px", "net_pnl", "reason"]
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
        ok = True
        col_bad = None
        for c in cols:
            if c in ("qty", "entry_px", "exit_px", "net_pnl"):
                eq = np.allclose(x[c].astype(float), y[c].astype(float), atol=1e-6, rtol=0)
            else:
                eq = x[c].astype(str).equals(y[c].astype(str))
            if not eq:
                ok = False
                col_bad = c
                break
        out["equal" if ok else "diff"] += 1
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
        report[eng] = {
            "coverage": coverage(d),
            "cap": [cap_check(load_trades(eng, ex), ex) for ex in ("okx", "bybit")],
            "price_checks": [price_checks(load_trades(eng, ex), ex) for ex in ("okx", "bybit")],
            "provenance": provenance_check(eng),
            "trade_vs_summary": [trade_vs_summary(load_trades(eng, ex), d, ex) for ex in ("okx", "bybit")],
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
