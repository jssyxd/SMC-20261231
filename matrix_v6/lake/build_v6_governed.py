"""Build governed v6 datasets for SL/TF equivalence matrix.

Sources:
  - 5m base: smc_matrix_v5 5m (2026-01-01..2026-12-29 23:55 UTC, complete)
  - 1m: smc_matrix_v3 1m (2026-09-01..2026-12-29 23:59 UTC, direct copy)
  - 10s fine ref: smc_matrix_v3 10s (hash only)
Composed from 5m with UTC epoch-aligned full-bucket rule:
  {5m,10m,20m,30m,45m,60m,2h,4h,1d}
"""
import hashlib, json, os, shutil
import numpy as np
import pandas as pd

LAKE = "W:/database/03_governed_lake/v2_parquet_lake/crypto"
OUT = f"{LAKE}/smc_matrix_v6"
EXCH = {"okx": ["BTC-USDT-SWAP", "ETH-USDT-SWAP", "BNB-USDT-SWAP"],
        "bybit": ["BTCUSDT", "ETHUSDT", "BNBUSDT"]}
TF_MS = {"1m": 60_000, "5m": 300_000, "10m": 600_000, "15m": 900_000, "20m": 1_200_000,
         "30m": 1_800_000, "45m": 2_700_000, "60m": 3_600_000,
         "2h": 7_200_000, "4h": 14_400_000, "1d": 86_400_000}
COMPOSE_TFS = ["5m", "10m", "15m", "20m", "30m", "45m", "60m", "2h", "4h", "1d"]
# v3/v4/v5 slice convention: (slice_start, slice_end] with next-day 00:00 end (last slice ends 12/30 00:00)
SLICES = [("2026-09-15_2026-09-30", "2026-09-15", "2026-10-01"),
          ("2026-10-01_2026-10-15", "2026-10-01", "2026-10-16"),
          ("2026-10-16_2026-10-31", "2026-10-16", "2026-11-01"),
          ("2026-11-01_2026-11-15", "2026-11-01", "2026-11-16"),
          ("2026-11-16_2026-11-30", "2026-11-16", "2026-12-01"),
          ("2026-12-01_2026-12-15", "2026-12-01", "2026-12-16"),
          ("2026-12-16_2026-12-30", "2026-12-16", "2026-12-30")]
SLICE_NAMES = [n for n, _, _ in SLICES]
SLICE_STARTS_MS = [pd.Timestamp(a, tz="UTC").value // 1_000_000 for _, a, _ in SLICES]
SLICE_ENDS_MS = [pd.Timestamp(b, tz="UTC").value // 1_000_000 for _, _, b in SLICES]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def compose(df5, tf):
    if tf == "5m":
        return df5.copy().reset_index(drop=True)
    ms = TF_MS[tf]
    k = ms // 300_000
    ts = df5["timestamp"].to_numpy()
    bucket = (ts // ms) * ms
    # every bucket must have exactly k contiguous 5m bars
    assert len(ts) % k == 0, (tf, len(ts), k)
    tgrp = ts.reshape(-1, k)
    bgrp = bucket.reshape(-1, k)
    assert (np.diff(tgrp, axis=1) == 300_000).all(), tf
    assert (bgrp == bgrp[:, :1]).all() and (tgrp[:, 0] % ms == 0).all(), tf
    g = df5.groupby(bucket, sort=True)
    out = pd.DataFrame({
        "timestamp": g["timestamp"].first().to_numpy(),
        "open": g["open"].first().to_numpy(),
        "high": g["high"].max().to_numpy(),
        "low": g["low"].min().to_numpy(),
        "close": g["close"].last().to_numpy(),
        "volume": g["volume"].sum().to_numpy(),
        "quote_volume": g["quote_volume"].sum().to_numpy(),
    })
    assert len(out) == len(ts) // k
    out["datetime"] = pd.to_datetime(out["timestamp"], unit="ms", utc=True)
    return out[["timestamp", "datetime", "open", "high", "low", "close", "volume", "quote_volume"]]


def invariants(df, tf):
    ms = TF_MS[tf]
    bad = {}
    bad["nan_rows"] = int(df.isna().any(axis=1).sum())
    bad["ts_not_sorted_unique"] = int((~(np.diff(df["timestamp"].to_numpy()) > 0)).sum())
    bad["ts_not_aligned"] = int((df["timestamp"].to_numpy() % ms != 0).sum())
    bad["high_lt_max_oc"] = int((df["high"] < df[["open", "close"]].max(axis=1) - 1e-12).sum())
    bad["low_gt_min_oc"] = int((df["low"] > df[["open", "close"]].min(axis=1) + 1e-12).sum())
    bad["low_gt_high"] = int((df["low"] > df["high"] + 1e-12).sum())
    bad["neg_volume"] = int((df["volume"] < 0).sum() + (df["quote_volume"] < 0).sum())
    return bad


def main():
    if os.path.isdir(OUT) and os.path.exists(f"{OUT}/manifest.json"):
        # rebuild cleanly
        for ex in EXCH:
            if os.path.isdir(f"{OUT}/{ex}"):
                shutil.rmtree(f"{OUT}/{ex}")
    os.makedirs(OUT, exist_ok=True)
    datasets, audit = [], {}
    warm = {}
    for ex, syms in EXCH.items():
        for sym in syms:
            p5 = f"{LAKE}/smc_matrix_v5/{ex}/{sym}/5m/{sym}_5m.parquet"
            df5 = pd.read_parquet(p5)
            for tf in COMPOSE_TFS:
                d = compose(df5, tf)
                outdir = f"{OUT}/{ex}/{sym}/{tf}"
                os.makedirs(outdir, exist_ok=True)
                outp = f"{outdir}/{sym}_{tf}.parquet"
                d.to_parquet(outp, index=False)
                inv = invariants(d, tf)
                status = "PASS" if all(v == 0 for v in inv.values()) else "FAIL"
                audit[f"{ex}/{sym}/{tf}"] = {"checks": inv, "status": status,
                                             "rows": int(len(d)),
                                             "start": str(d["datetime"].iloc[0]),
                                             "end": str(d["datetime"].iloc[-1]),
                                             "sha256": sha256(outp)}
                datasets.append({"exchange": ex, "symbol": sym, "tf": tf,
                                 "path": outp, "rows": int(len(d)),
                                 "sha256": audit[f"{ex}/{sym}/{tf}"]["sha256"],
                                 "governance_status": status,
                                 "source": "composed_from_smc_matrix_v5_5m" if tf != "5m" else "smc_matrix_v5_5m"})
                # warmup audit (all-day stream)
                close_dt = d["timestamp"].to_numpy() + TF_MS[tf]
                for name, s_ms, e_ms in zip(SLICE_NAMES, SLICE_STARTS_MS, SLICE_ENDS_MS):
                    wb = int((close_dt <= s_ms).sum())
                    sb = int(((close_dt > s_ms) & (close_dt <= e_ms)).sum())
                    warm[f"{ex}/{sym}/{tf}/{name}"] = {"warmup_bars": wb, "slice_bars": sb}
            # 1m from v3
            p1 = f"{LAKE}/smc_matrix_v3/{ex}/{sym}/1m/{sym}_1m.parquet"
            d1 = pd.read_parquet(p1)
            d1 = d1[(d1["timestamp"] >= pd.Timestamp("2026-09-01", tz="UTC").value // 10**6) &
                    (d1["timestamp"] < pd.Timestamp("2026-12-30", tz="UTC").value // 10**6)]
            d1 = d1.reset_index(drop=True)
            outdir = f"{OUT}/{ex}/{sym}/1m"
            os.makedirs(outdir, exist_ok=True)
            outp = f"{outdir}/{sym}_1m.parquet"
            d1.to_parquet(outp, index=False)
            inv = invariants(d1, "1m")
            # v3 1m may contain documented gaps on okx; only structural invariants, allow ts gaps
            status = "PASS" if all(v == 0 for v in inv.values()) else "FAIL"
            audit[f"{ex}/{sym}/1m"] = {"checks": inv, "status": status, "rows": int(len(d1)),
                                       "start": str(d1["datetime"].iloc[0]),
                                       "end": str(d1["datetime"].iloc[-1]),
                                       "sha256": sha256(outp),
                                       "note": "direct smc_matrix_v3 1m; OKX has 4 missing minutes documented in v3 audit"}
            datasets.append({"exchange": ex, "symbol": sym, "tf": "1m",
                             "path": outp, "rows": int(len(d1)),
                             "sha256": audit[f"{ex}/{sym}/1m"]["sha256"],
                             "governance_status": status,
                             "source": "smc_matrix_v3_1m"})
            close_dt = d1["timestamp"].to_numpy() + 60_000
            for name, s_ms, e_ms in zip(SLICE_NAMES, SLICE_STARTS_MS, SLICE_ENDS_MS):
                wb = int((close_dt <= s_ms).sum())
                sb = int(((close_dt > s_ms) & (close_dt <= e_ms)).sum())
                warm[f"{ex}/{sym}/1m/{name}"] = {"warmup_bars": wb, "slice_bars": sb}
    # fine 10s refs
    fine = []
    for ex, syms in EXCH.items():
        for sym in syms:
            p = f"{LAKE}/smc_matrix_v3/{ex}/{sym}/10s/{sym}_10s.parquet"
            n = len(pd.read_parquet(p, columns=["timestamp"]))
            fine.append({"exchange": ex, "symbol": sym, "path": p, "rows": n,
                         "sha256": sha256(p), "governance_status": "PASS"})
    # warmup checks
    wbad = {k: v for k, v in warm.items() if v["warmup_bars"] < 200 or v["slice_bars"] <= 0}
    all_pass = all(d["governance_status"] == "PASS" for d in datasets) and not wbad
    manifest = {
        "matrix": "smc_matrix_v6",
        "created_utc": "2026-12-31",
        "description": "SL/TF equivalence matrix governed dataset: 1m from v3; 5m..1d composed from v5 5m (complete full buckets only)",
        "timeframes": list(TF_MS.keys()),
        "tf_ms": TF_MS,
        "slices": [{"name": n, "start": a, "end_exclusive": b,
                    "start_ms": sa, "end_ms": eb, "bounds": "(start_ms, end_ms]"}
                   for n, a, b, sa, eb in zip(SLICE_NAMES, [x[1] for x in SLICES], [x[2] for x in SLICES], SLICE_STARTS_MS, SLICE_ENDS_MS)],
        "datasets": datasets,
        "fine_ref_v3": fine,
        "warmup_audit_count": len(warm),
        "warmup_failures": len(wbad),
        "overall_status": "PASS" if all_pass else "FAIL",
    }
    with open(f"{OUT}/manifest.json", "w") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
    with open(f"{OUT}/warmup_audit.json", "w") as f:
        json.dump(warm, f, indent=2)
    with open(f"{OUT}/audit_report.json", "w") as f:
        json.dump({"overall_status": manifest["overall_status"], "datasets": audit,
                   "warmup_failures": wbad}, f, indent=2, ensure_ascii=False)
    print("datasets:", len(datasets), "status:", manifest["overall_status"],
          "warmup entries:", len(warm), "warmup failures:", len(wbad))
    if wbad:
        for k, v in list(wbad.items())[:10]:
            print("WARMUP FAIL", k, v)
    for k, a in audit.items():
        if a["status"] != "PASS":
            print("AUDIT FAIL", k, a["checks"])
    # print summary per tf
    rows = {}
    for d in datasets:
        rows.setdefault(d["tf"], []).append(d["rows"])
    for tf in TF_MS:
        print(f"  {tf}: {rows.get(tf)}")


if __name__ == "__main__":
    main()
