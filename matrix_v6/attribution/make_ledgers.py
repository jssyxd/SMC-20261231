#!/usr/bin/env python3
"""Build rea-quant canonical fill ledgers from matrix_v6 trades (nautilus primary).

Two ledger families per exchange:
  1. all_{ex}_{arm}.csv : every closed trade in the arm, with synthetic symbol per
     (timeframe, sl_variant, config) so that per-symbol positions never overlap and
     rea-quant can reconstruct round trips cleanly.  Optionally sampled to a cap.
  2. best_{ex}_{arm}.csv : the best config (7-slice total net) of the arm, all 7
     slices concatenated in time order with original symbols (realistic stream).
Arms:
  A: sl250 small timeframes {1m,5m,10m,15m,20m,30m,45m,60m}
  B: base  large timeframes {45m,60m,2h,4h,1d}
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent
RES = BASE / "results"
CT = {"okx": {"BTC": 0.01, "ETH": 0.1, "BNB": 0.01},
      "bybit": {"BTC": 1.0, "ETH": 1.0, "BNB": 1.0}}
SYM_NAME = {"okx": {"BTC": "BTC-USDT-SWAP", "ETH": "ETH-USDT-SWAP", "BNB": "BNB-USDT-SWAP"},
            "bybit": {"BTC": "BTCUSDT", "ETH": "ETHUSDT", "BNB": "BNBUSDT"}}
MAKER, TAKER = 0.0002, 0.0005
ARM_A = [("1m", "sl250"), ("5m", "sl250"), ("10m", "sl250"), ("15m", "sl250"),
         ("20m", "sl250"), ("30m", "sl250"), ("45m", "sl250"), ("60m", "sl250")]
ARM_B = [("45m", "base"), ("60m", "base"), ("2h", "base"), ("4h", "base"), ("1d", "base")]
CFG_KEY = ["timeframe", "sl_variant", "universe", "min_score", "direction", "entry_mode"]


def load_trades(engine: str, ex: str) -> pd.DataFrame:
    frames = []
    for p in sorted((RES / engine / ex / "trades").glob("*.parquet")):
        t = pd.read_parquet(p)
        if "exchange" not in t.columns:
            t["exchange"] = ex
        frames.append(t)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def infer_tf(trades: pd.DataFrame, slice_name: str) -> pd.DataFrame:
    # timeframe is already a column in v6 trades (from summary key); guard if missing
    if "timeframe" in trades.columns and "sl_variant" in trades.columns:
        return trades
    raise RuntimeError("v6 trades must contain timeframe and sl_variant columns")


def to_fills(tr: pd.DataFrame, ex: str, synthetic: bool, tag: str) -> pd.DataFrame:
    if tr.empty:
        return pd.DataFrame()
    rows = []
    ct_map = CT[ex]
    sym_name = SYM_NAME[ex]
    for i, r in enumerate(tr.itertuples(index=False)):
        sym = str(r.symbol)
        if sym not in ct_map:
            # symbol may already be full venue symbol or synthetic
            for k in ct_map:
                if sym.upper().startswith(k):
                    sym = k
                    break
        ct = ct_map[sym]
        if not synthetic:
            sym_out = sym_name[sym]
        else:
            univ_tag = str(r.universe).replace("+", "")
            mode_tag = {"m1_existing": "M1", "m2_limit_close": "M2", "m3_limit_0.1atr": "M3"}.get(str(r.entry_mode), "MX")
            dir_tag = "LS" if str(r.direction) == "long_short" else "SO"
            sym_out = f"{sym_name[sym]}_{r.timeframe}_{r.sl_variant}_U{univ_tag}_S{int(r.min_score)}_{dir_tag}_{mode_tag}".upper()
        side_long = str(r.side).upper().startswith("L")
        open_side, close_side = ("BUY", "SELL") if side_long else ("SELL", "BUY")
        qty = float(r.qty)
        ep, xp = float(r.entry_px), float(r.exit_px)
        ef = MAKER * qty * ct * ep
        xf = TAKER * qty * ct * xp
        rows.append(dict(timestamp_ms=int(r.entry_ts), symbol=sym_out, side=open_side, price=ep,
                         qty=qty, fee=ef, contract_multiplier=ct, order_type="LIMIT",
                         liquidity_role="MAKER", position_side="ONE_WAY",
                         native_fill_id=f"{tag}-e{i}", native_order_id=f"{tag}-eo{i}",
                         quote_currency="USDT", asset_class="crypto_perp"))
        rows.append(dict(timestamp_ms=int(r.exit_ts), symbol=sym_out, side=close_side, price=xp,
                         qty=qty, fee=xf, contract_multiplier=ct, order_type="MARKET",
                         liquidity_role="TAKER", position_side="ONE_WAY",
                         native_fill_id=f"{tag}-x{i}", native_order_id=f"{tag}-xo{i}",
                         quote_currency="USDT", asset_class="crypto_perp"))
    return pd.DataFrame(rows).sort_values("timestamp_ms").reset_index(drop=True)


def write_ledger(tr: pd.DataFrame, ex: str, name: str, synthetic: bool, outdir: Path,
                 max_trades: int | None = None, seed: int = 20261231) -> dict:
    if tr.empty:
        return {"name": name, "trades": 0, "fills": 0}
    if max_trades is not None and len(tr) > max_trades:
        rng = np.random.default_rng(seed)
        tr = tr.iloc[np.sort(rng.choice(len(tr), size=max_trades, replace=False))].reset_index(drop=True)
    fills = to_fills(tr, ex, synthetic, name)
    p = outdir / f"{name}.csv"
    fills.to_csv(p, index=False)
    return {"name": name, "trades": int(len(tr)), "fills": int(len(fills)),
            "net_pnl_sum": float(tr["net_pnl"].sum()) if "net_pnl" in tr.columns else None,
            "path": str(p)}


def select_arm(tr: pd.DataFrame, arm: str) -> pd.DataFrame:
    cells = ARM_A if arm == "A" else ARM_B
    m = pd.Series(False, index=tr.index)
    for tf, slv in cells:
        m |= (tr["timeframe"] == tf) & (tr["sl_variant"] == slv)
    return tr[m].reset_index(drop=True)


def best_config(tr: pd.DataFrame) -> pd.DataFrame | None:
    if tr.empty:
        return None
    g = tr.groupby(CFG_KEY)["net_pnl"].sum().reset_index().sort_values("net_pnl", ascending=False)
    if not len(g):
        return None
    top = g.iloc[0]
    mask = pd.Series(True, index=tr.index)
    for k in CFG_KEY:
        mask &= (tr[k] == top[k])
    return tr[mask].sort_values("entry_ts").reset_index(drop=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", default="nautilus")
    ap.add_argument("--max-trades-all", type=int, default=60000)
    a = ap.parse_args()
    outdir = OUT / "ledgers"
    outdir.mkdir(parents=True, exist_ok=True)
    meta = []
    for ex in ("okx", "bybit"):
        tr = load_trades(a.engine, ex)
        if tr.empty:
            print("no trades", ex)
            continue
        tr = infer_tf(tr, "")
        for arm in ("A", "B"):
            sub = select_arm(tr, arm)
            meta.append(write_ledger(sub, ex, f"all_{ex}_{arm}", True, outdir, max_trades=a.max_trades_all))
            bc = best_config(sub)
            if bc is not None:
                meta.append(write_ledger(bc, ex, f"best_{ex}_{arm}", False, outdir))
                meta[-1]["best_config"] = {k: (int(bc.iloc[0][k]) if k == "min_score" else str(bc.iloc[0][k])) for k in CFG_KEY}
                meta[-1]["slices"] = sorted(bc["slice"].unique().tolist())
    (OUT / "ledger_manifest.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    for m in meta:
        print(m["name"], "trades=", m["trades"], "fills=", m["fills"], "net=", m.get("net_pnl_sum"),
              ("best=" + json.dumps(m.get("best_config"))) if "best_config" in m else "")


if __name__ == "__main__":
    main()
