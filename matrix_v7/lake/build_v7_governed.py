"""Build governed v7 10m long-history datasets for the v6 10m best scheme.

Venues:
  binance_um : Binance USDT-M perpetual futures (futures_um) BTCUSDT/ETHUSDT, source 5m consolidated 2020-01-01..2026-12-26
  okx        : smc_matrix_v5 5m base BTC-USDT-SWAP/ETH-USDT-SWAP, 2026-01-01..2026-12-29
  bybit      : smc_matrix_v5 5m base BTCUSDT/ETHUSDT, 2026-01-01..2026-12-29
10m composition: UTC epoch aligned buckets = 2 contiguous 5m bars; complete buckets only; OHLCV standard.
Fine fill sub-bars = governed 5m source bars (first 5m touch inside the next processed 10m bar interval).
Slices = natural calendar month halves: [1st 00:00, 16th 00:00) and [16th 00:00, next 1st 00:00) in UTC,
processed as (slice_start, slice_end] on bar close_dt; slices with warmup_bars>=200 (both symbols) & slice_bars>0 auto-included.
"""
import hashlib, json, os, shutil
import numpy as np
import pandas as pd
from pathlib import Path

CRYPTO = Path("W:/database/03_governed_lake/v2_parquet_lake/crypto")
OUT = CRYPTO / "smc_10m_longhist_v7"
TF_MS = {"5m": 300_000, "10m": 600_000}
VENUES = {
    "binance_um": {
        "symbols": {"BTC": "BTCUSDT", "ETH": "ETHUSDT"},
        "source": lambda sym: CRYPTO / "futures_um" / sym / "5m" / f"{sym}_5m_consolidated.parquet",
        "source_label": "governed futures_um 5m consolidated (Binance USDT-M)",
    },
    "okx": {
        "symbols": {"BTC": "BTC-USDT-SWAP", "ETH": "ETH-USDT-SWAP"},
        "source": lambda sym: CRYPTO / "smc_matrix_v5" / "okx" / sym / "5m" / f"{sym}_5m.parquet",
        "source_label": "governed smc_matrix_v5 5m (OKX)",
    },
    "bybit": {
        "symbols": {"BTC": "BTCUSDT", "ETH": "ETHUSDT"},
        "source": lambda sym: CRYPTO / "smc_matrix_v5" / "bybit" / sym / "5m" / f"{sym}_5m.parquet",
        "source_label": "governed smc_matrix_v5 5m (Bybit)",
    },
}
VENUE_ORDER = ["binance_um", "okx", "bybit"]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def compose_10m(d5):
    ts = d5["timestamp"].to_numpy().astype("int64")
    ms = TF_MS["10m"]
    assert len(ts) >= 100
    assert (np.diff(ts) == TF_MS["5m"]).all(), "source 5m not continuous"
    assert (ts % TF_MS["5m"] == 0).all()
    # group by 10m bucket; keep buckets with exactly 2 contiguous 5m bars aligned to bucket start
    bucket = (ts // ms) * ms
    n_buckets = len(ts) // 2
    tgrp = ts[: n_buckets * 2].reshape(-1, 2)
    bgrp = bucket[: n_buckets * 2].reshape(-1, 2)
    full = (bgrp[:, 0] == bgrp[:, 1]) & (tgrp[:, 0] == bgrp[:, 0]) & (tgrp[:, 1] == bgrp[:, 0] + TF_MS["5m"])
    # handle trailing partial bar(s)
    idx = np.where(full)[0]
    valid_buckets = set((tgrp[idx, 0] // ms * ms).tolist())
    d5s = d5[((d5["timestamp"] // ms) * ms).isin(valid_buckets)].copy()
    g = d5s.groupby((d5s["timestamp"] // ms) * ms, sort=True)
    out = pd.DataFrame({
        "timestamp": g["timestamp"].first().to_numpy().astype("int64"),
        "open": g["open"].first().to_numpy(),
        "high": g["high"].max().to_numpy(),
        "low": g["low"].min().to_numpy(),
        "close": g["close"].last().to_numpy(),
        "volume": g["volume"].sum().to_numpy(),
        "quote_volume": g["quote_volume"].sum().to_numpy() if "quote_volume" in d5s.columns else np.nan,
    })
    out["datetime"] = pd.to_datetime(out["timestamp"], unit="ms", utc=True)
    if "quote_volume" not in d5s.columns:
        out = out.drop(columns="quote_volume")
    return out[["timestamp", "datetime", "open", "high", "low", "close", "volume"] + (["quote_volume"] if "quote_volume" in out.columns else [])]


def month_halves(start_ts_ms, end_ts_ms):
    s = pd.Timestamp(start_ts_ms, unit="ms", tz="UTC").normalize().to_period("M")
    e = pd.Timestamp(end_ts_ms, unit="ms", tz="UTC").normalize().to_period("M")
    out = []
    m = s
    while m <= e:
        m_start = m.start_time.tz_localize("UTC")
        m16 = m_start + pd.Timedelta(days=15)
        nxt = (m + 1).start_time.tz_localize("UTC")
        out.append((f"{m_start:%Y-%m-%d}_{m16:%Y-%m-%d}", int(m_start.value // 10**6), int(m16.value // 10**6)))
        out.append((f"{m16:%Y-%m-%d}_{nxt:%Y-%m-%d}", int(m16.value // 10**6), int(nxt.value // 10**6)))
        m = m + 1
    return out


def invariants(df, tf="10m"):
    ms = TF_MS[tf]
    bad = {
        "nan_rows": int(df.isna().any(axis=1).sum()),
        "ts_not_sorted_unique": int((~(np.diff(df["timestamp"].to_numpy()) > 0)).sum()),
        "ts_not_aligned": int((df["timestamp"].to_numpy() % ms != 0).sum()),
        "ts_gap_ne_ms": int((np.diff(df["timestamp"].to_numpy()) != ms).sum()),
        "high_lt_max_oc": int((df["high"] < df[["open", "close"]].max(axis=1) - 1e-12).sum()),
        "low_gt_min_oc": int((df["low"] > df[["open", "close"]].min(axis=1) + 1e-12).sum()),
        "low_gt_high": int((df["low"] > df["high"] + 1e-12).sum()),
        "neg_volume": int((df["volume"] < 0).sum()),
    }
    return bad


def main():
    if OUT.exists():
        for v in VENUE_ORDER:
            if (OUT / v).exists():
                shutil.rmtree(OUT / v)
    OUT.mkdir(parents=True, exist_ok=True)
    datasets = []
    source_refs = []
    audit = {}
    warm = {}
    slices_by_exchange = {}
    for venue in VENUE_ORDER:
        conf = VENUES[venue]
        # load & compose per symbol first
        per_sym = {}
        for sym in conf["symbols"].values():
            src = conf["source"](sym)
            d5 = pd.read_parquet(src)
            d5 = d5[["timestamp", "open", "high", "low", "close", "volume"] + (["quote_volume"] if "quote_volume" in d5.columns else [])].copy()
            inv5 = {
                "rows": int(len(d5)),
                "diff_ne_5m": int((np.diff(d5["timestamp"].to_numpy()) != TF_MS["5m"]).sum()),
                "nan": int(d5.isna().any(axis=1).sum()),
                "ohlc_bad": int((d5["high"] < d5[["open", "close"]].max(axis=1)).sum() + (d5["low"] > d5[["open", "close"]].min(axis=1)).sum() + (d5["low"] > d5["high"]).sum()),
            }
            src_status = "PASS" if all(v == 0 for k, v in inv5.items() if k != "rows") else "FAIL"
            source_refs.append({"exchange": venue, "symbol": sym, "tf": "5m", "path": str(src),
                                "rows": int(len(d5)), "sha256": sha256(src),
                                "governance_status": src_status,
                                "start_utc": str(pd.to_datetime(d5["timestamp"].iloc[0], unit="ms", utc=True)),
                                "end_utc": str(pd.to_datetime(d5["timestamp"].iloc[-1], unit="ms", utc=True)),
                                "source": conf["source_label"]})
            d10 = compose_10m(d5)
            per_sym[sym] = d10
            outdir = OUT / venue / sym / "10m"
            outdir.mkdir(parents=True, exist_ok=True)
            outp = outdir / f"{sym}_10m.parquet"
            d10.to_parquet(outp, index=False)
            inv = invariants(d10, "10m")
            status = "PASS" if all(v == 0 for v in inv.values()) else "FAIL"
            key = f"{venue}/{sym}/10m"
            audit[key] = {"checks": inv, "status": status, "rows": int(len(d10)),
                          "start_utc": str(d10["datetime"].iloc[0]), "end_utc": str(d10["datetime"].iloc[-1]),
                          "sha256": sha256(outp)}
            datasets.append({"exchange": venue, "symbol": sym, "tf": "10m", "path": str(outp),
                             "rows": int(len(d10)), "sha256": audit[key]["sha256"],
                             "governance_status": status, "source_5m": str(src),
                             "start_utc": str(d10["datetime"].iloc[0]), "end_utc": str(d10["datetime"].iloc[-1])})
            # verify v7 okx/bybit 10m equal v6 governed 10m
            if venue in ("okx", "bybit"):
                p6 = CRYPTO / "smc_matrix_v6" / venue / sym / "10m" / f"{sym}_10m.parquet"
                if p6.exists():
                    d6 = pd.read_parquet(p6)
                    eq = len(d6) == len(d10) and all(np.allclose(d6[c].to_numpy(), d10[c].to_numpy(), rtol=0, atol=1e-9)
                                                     for c in ["timestamp", "open", "high", "low", "close", "volume"])
                    audit[key]["equals_v6_10m"] = bool(eq)
                    assert eq, f"{key} differs from v6 10m"
        # slices for venue
        first_ts = min(int(d["timestamp"].iloc[0]) for d in per_sym.values())
        last_ts = max(int(d["timestamp"].iloc[-1]) for d in per_sym.values())
        cand = month_halves(first_ts, last_ts)
        vslices = []
        for name, s_ms, e_ms in cand:
            rec = {"name": name, "start": str(pd.to_datetime(s_ms, unit="ms", utc=True)),
                   "end_exclusive": str(pd.to_datetime(e_ms, unit="ms", utc=True)),
                   "start_ms": int(s_ms), "end_ms": int(e_ms), "bounds": "(start_ms, end_ms]"}
            ok = True
            tmp = {}
            for sym, d10 in per_sym.items():
                close_dt = d10["timestamp"].to_numpy() + TF_MS["10m"]
                wb = int((close_dt <= s_ms).sum())
                sb = int(((close_dt > s_ms) & (close_dt <= e_ms)).sum())
                tmp[f"{venue}/{sym}/{name}"] = {"warmup_bars": wb, "slice_bars": sb}
                if wb < 200 or sb <= 0:
                    ok = False
            if ok:
                warm.update(tmp)
                vslices.append(rec)
        slices_by_exchange[venue] = vslices
        print(venue, "datasets", len(per_sym), "slices", len(vslices), "range", vslices[0]["name"], "..", vslices[-1]["name"],
              "rows10m", {k: len(v) for k, v in per_sym.items()})
    wbad = {k: v for k, v in warm.items() if v["warmup_bars"] < 200 or v["slice_bars"] <= 0}
    all_pass = all(d["governance_status"] == "PASS" for d in datasets) and all(s["governance_status"] == "PASS" for s in source_refs) and not wbad
    manifest = {
        "matrix": "smc_10m_longhist_v7",
        "created_utc": "2026-12-31",
        "description": "10m long-history governed lake for v6 10m best scheme: binance_um 2020-2026 from governed futures_um 5m; okx/bybit 2026 from smc_matrix_v5 5m; 10m composed from 5m full buckets; natural-month half slices; fine sub-bars = governed 5m source",
        "timeframe": "10m", "fine_tf": "5m", "tf_ms": TF_MS,
        "venues": VENUE_ORDER,
        "symbols": {v: VENUES[v]["symbols"] for v in VENUE_ORDER},
        "datasets": datasets,
        "source_5m_refs": source_refs,
        "slices_by_exchange": slices_by_exchange,
        "slice_counts": {v: len(slices_by_exchange[v]) for v in VENUE_ORDER},
        "warmup_audit_count": len(warm),
        "warmup_failures": len(wbad),
        "overall_status": "PASS" if all_pass else "FAIL",
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False))
    (OUT / "warmup_audit.json").write_text(json.dumps(warm, indent=2))
    (OUT / "audit_report.json").write_text(json.dumps({"overall_status": manifest["overall_status"], "datasets": audit, "warmup_failures": wbad}, indent=2, ensure_ascii=False))
    print("overall", manifest["overall_status"], "datasets", len(datasets), "sources", len(source_refs), "warmup", len(warm), "fail", len(wbad))
    print("slice counts", manifest["slice_counts"], "total rows/engine (3 scores):", 3 * sum(manifest["slice_counts"].values()))


if __name__ == "__main__":
    main()
