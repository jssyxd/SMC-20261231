#!/usr/bin/env python3
"""Build rea-quant fill ledgers + market dirs for matrix v7 (score 95 primary; 3 venues)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

BASE = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent
RES = BASE / "results"
GOV7 = Path("W:/database/03_governed_lake/v2_parquet_lake/crypto/smc_10m_longhist_v7")
CT = {"okx": {"BTC": 0.01, "ETH": 0.1}, "bybit": {"BTC": 1.0, "ETH": 1.0}, "binance_um": {"BTC": 1.0, "ETH": 1.0}}
SYM_NAME = {"okx": {"BTC": "BTC-USDT-SWAP", "ETH": "ETH-USDT-SWAP"},
            "bybit": {"BTC": "BTCUSDT", "ETH": "ETHUSDT"},
            "binance_um": {"BTC": "BTCUSDT", "ETH": "ETHUSDT"}}
MARKET_FNAME = {"okx": {"BTC": "BTCUSDTSWAP_10m.parquet", "ETH": "ETHUSDTSWAP_10m.parquet"},
                "bybit": {"BTC": "BTCUSDT_10m.parquet", "ETH": "ETHUSDT_10m.parquet"},
                "binance_um": {"BTC": "BTCUSDT_10m.parquet", "ETH": "ETHUSDT_10m.parquet"}}
MAKER, TAKER = 0.0002, 0.0005


def load_trades(engine: str, ex: str) -> pd.DataFrame:
    frames = []
    for p in sorted((RES / engine / ex / "trades").glob("*.parquet")):
        frames.append(pd.read_parquet(p))
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def to_fills(tr: pd.DataFrame, ex: str, tag: str) -> pd.DataFrame:
    if tr.empty:
        return pd.DataFrame()
    rows = []
    ct_map = CT[ex]; sym_name = SYM_NAME[ex]
    for i, r in enumerate(tr.itertuples(index=False)):
        sym = str(r.symbol)
        if sym not in ct_map:
            for k in ct_map:
                if sym.upper().startswith(k):
                    sym = k; break
        ct = ct_map[sym]
        sym_out = sym_name[sym]
        side_long = str(r.side).upper().startswith("L")
        open_side, close_side = ("BUY", "SELL") if side_long else ("SELL", "BUY")
        qty = float(r.qty); ep, xp = float(r.entry_px), float(r.exit_px)
        rows.append(dict(timestamp_ms=int(r.entry_ts), symbol=sym_out, side=open_side, price=ep, qty=qty,
                         fee=MAKER * qty * ct * ep, contract_multiplier=ct, order_type="LIMIT",
                         liquidity_role="MAKER", position_side="ONE_WAY",
                         native_fill_id=f"{tag}-e{i}", native_order_id=f"{tag}-eo{i}",
                         quote_currency="USDT", asset_class="crypto_perp"))
        rows.append(dict(timestamp_ms=int(r.exit_ts), symbol=sym_out, side=close_side, price=xp, qty=qty,
                         fee=TAKER * qty * ct * xp, contract_multiplier=ct, order_type="MARKET",
                         liquidity_role="TAKER", position_side="ONE_WAY",
                         native_fill_id=f"{tag}-x{i}", native_order_id=f"{tag}-xo{i}",
                         quote_currency="USDT", asset_class="crypto_perp"))
    return pd.DataFrame(rows).sort_values("timestamp_ms").reset_index(drop=True)


def write_market():
    man = json.loads((GOV7 / "manifest.json").read_text(encoding="utf-8"))
    src = {(r["exchange"], r["symbol"]): r["path"] for r in man["source_5m_refs"]}
    for ex in ("okx", "bybit", "binance_um"):
        md = OUT / f"market_{ex}"
        md.mkdir(exist_ok=True)
        for base, sym in SYM_NAME[ex].items():
            d = pd.read_parquet(src[(ex, sym)], columns=["timestamp", "open", "high", "low", "close", "volume"])
            m = pd.DataFrame({"ts_ms": d["timestamp"].astype("int64"), "open": d["open"], "high": d["high"],
                              "low": d["low"], "close": d["close"], "volume": d["volume"]})
            if ex == "okx":
                fname = sym.replace("-", "") + "_5m.parquet"
            else:
                fname = sym + "_5m.parquet"
            m.to_parquet(md / fname, index=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", default="nautilus")
    a = ap.parse_args()
    (OUT / "ledgers").mkdir(exist_ok=True)
    write_market()
    meta = []
    for ex in ("binance_um", "okx", "bybit"):
        tr = load_trades(a.engine, ex)
        if tr.empty:
            print("no trades", ex); continue
        tr95 = tr[tr["min_score"] == 95].sort_values(["slice", "entry_ts"]).reset_index(drop=True)
        for name, sub in [(f"{ex}_score95", tr95)]:
            if sub.empty:
                continue
            fills = to_fills(sub, ex, name)
            p = OUT / "ledgers" / f"{name}.csv"
            fills.to_csv(p, index=False)
            meta.append({"name": name, "trades": int(len(sub)), "fills": int(len(fills)),
                         "net_pnl_sum": float(sub["net_pnl"].sum()), "path": str(p), "exchange": ex})
        if ex == "binance_um":
            for tag, lo, hi in [("binance_um_2020_2022", "2020", "2022"), ("binance_um_2023_2026", "2023", "2026")]:
                sub = tr95[tr95["slice"].str.slice(0, 4).astype(int).between(int(lo), int(hi))]
                fills = to_fills(sub, ex, tag)
                p = OUT / "ledgers" / f"{tag}.csv"
                fills.to_csv(p, index=False)
                meta.append({"name": tag, "trades": int(len(sub)), "fills": int(len(fills)),
                             "net_pnl_sum": float(sub["net_pnl"].sum()), "path": str(p), "exchange": ex})
    (OUT / "ledger_manifest.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    for m in meta:
        print(m["name"], "trades=", m["trades"], "fills=", m["fills"], "net=", round(m["net_pnl_sum"], 2))


if __name__ == "__main__":
    main()
