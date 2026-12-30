#!/usr/bin/env python3
"""Independent single-config reference simulator for matrix v5 (written from SPEC_V5).

Spot-check only; never imported by engines.
"""
from __future__ import annotations

import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import numpy as np

GOV4 = Path("W:/database/03_governed_lake/v2_parquet_lake/crypto/smc_matrix_v5")
GOV3 = Path("W:/database/03_governed_lake/v2_parquet_lake/crypto/smc_matrix_v3")
NY = ZoneInfo("America/New_York")
HOLIDAYS = {"2026-01-01", "2026-01-19", "2026-02-16", "2026-04-03", "2026-05-25",
            "2026-06-19", "2026-07-03", "2026-09-07", "2026-11-26", "2026-12-25"}
EARLY = {"2026-11-27": 13 * 60, "2026-12-24": 13 * 60}
TF_MS = {"60m": 3600000, "2h": 7200000, "4h": 14400000, "10s": 10000}
SLICES = {
    "2026-09-15_2026-09-30": ("2026-09-15", "2026-10-01"),
    "2026-10-01_2026-10-15": ("2026-10-01", "2026-10-16"),
    "2026-10-16_2026-10-31": ("2026-10-16", "2026-11-01"),
    "2026-11-01_2026-11-15": ("2026-11-01", "2026-11-16"),
    "2026-11-16_2026-11-30": ("2026-11-16", "2026-12-01"),
    "2026-12-01_2026-12-15": ("2026-12-01", "2026-12-16"),
    "2026-12-16_2026-12-30": ("2026-12-16", "2026-12-30"),
}
SPECS = {
    "okx": {"BTC": dict(sym="BTC-USDT-SWAP", ct=0.01, prec=1, tick=0.1, step=1.0, minq=1.0, sprec=2, maxq=500.0),
            "ETH": dict(sym="ETH-USDT-SWAP", ct=0.1, prec=2, tick=0.01, step=1.0, minq=1.0, sprec=2, maxq=500.0),
            "BNB": dict(sym="BNB-USDT-SWAP", ct=0.01, prec=2, tick=0.01, step=1.0, minq=1.0, sprec=2, maxq=500.0)},
    "bybit": {"BTC": dict(sym="BTCUSDT", ct=1.0, prec=1, tick=0.1, step=0.001, minq=0.001, sprec=3, maxq=None),
              "ETH": dict(sym="ETHUSDT", ct=1.0, prec=2, tick=0.01, step=0.01, minq=0.01, sprec=2, maxq=None),
              "BNB": dict(sym="BNBUSDT", ct=1.0, prec=2, tick=0.01, step=0.01, minq=0.01, sprec=2, maxq=None)},
}
MAKER, TAKER, LEV, RISK = 0.0002, 0.0005, 3.0, 0.01
SYM_ORDER = ["BTC", "ETH", "BNB"]


def session_of_ms(ts_ms: int) -> str:
    loc = datetime.fromtimestamp(ts_ms / 1000, tz=timezone.utc).astimezone(NY)
    if loc.weekday() >= 5:
        return "us_closed"
    ds = loc.strftime("%Y-%m-%d")
    if ds in HOLIDAYS:
        return "us_closed"
    mins = loc.hour * 60 + loc.minute
    close_m = EARLY.get(ds, 16 * 60)
    return "us_open" if (9 * 60 + 30) <= mins < close_m else "us_closed"


class Feat:
    def __init__(self):
        self.prev_c = None
        self.e20 = self.e50 = self.e96 = None
        self.a14 = self.a50 = None
        self.v = []

    def update(self, o, h, l, c, v):
        self.v.append(v)
        if len(self.v) > 20:
            self.v.pop(0)
        if self.e20 is None:
            self.e20 = self.e50 = self.e96 = c
        else:
            self.e20 = 2 / 21 * c + 19 / 21 * self.e20
            self.e50 = 2 / 51 * c + 49 / 51 * self.e50
            self.e96 = 2 / 97 * c + 95 / 97 * self.e96
        if self.prev_c is None:
            tr = h - l
        else:
            tr = max(h - l, abs(h - self.prev_c), abs(l - self.prev_c))
        if self.a14 is None:
            self.a14 = self.a50 = tr
        else:
            self.a14 = tr / 14 + 13 / 14 * self.a14
            self.a50 = tr / 50 + 49 / 50 * self.a50
        self.prev_c = c

    def scores(self, o, h, l, c, v):
        atr = self.a14 if self.a14 is not None else c * 0.005
        atrs = self.a50 if self.a50 is not None else atr
        e20, e50, e96 = self.e20 or c, self.e50 or c, self.e96 or c
        va = sum(self.v) / len(self.v)
        vr = v / (va + 1e-9)
        rng = max(h - l, 1e-9)
        body = abs(c - o)
        clv = ((c - l) - (h - c)) / rng
        bull = c - o > 0
        sl = ss = 0.0
        if c > e20 > e50 and c > e96:
            sl += 30.0
        elif c < e20 < e50 and c < e96:
            ss += 30.0
        if vr > 1.30:
            if bull and body > 0.30 * rng:
                sl += 25.0
            elif (not bull) and body > 0.30 * rng:
                ss += 25.0
        if clv > 0.35:
            sl += 15.0
        elif clv < -0.35:
            ss += 15.0
        ar = atr / (atrs + 1e-9)
        if 0.45 <= ar <= 2.0:
            sl += 15.0
            ss += 15.0
        if bull and abs(l - e20) / (atr + 1e-9) < 0.5:
            sl += 15.0
        elif (not bull) and abs(h - e20) / (atr + 1e-9) < 0.5:
            ss += 15.0
        return sl, ss, atr


def floor_step(x, step):
    if x <= 0:
        return 0.0
    return math.floor(x / step + 1e-12) * step


def load_bars_v4(ex, sym, tf, sprec, prec):
    sp = SPECS[ex][sym]
    df = pd.read_parquet(GOV4 / ex / sp["sym"] / tf / f"{sp['sym']}_{tf}.parquet")
    df = df[["timestamp", "open", "high", "low", "close", "volume"]].copy()
    for c in ("open", "high", "low", "close"):
        df[c] = df[c].astype(float).round(prec)
    df["volume"] = df["volume"].astype(float).round(sprec)
    df["close_dt"] = df["timestamp"] + TF_MS[tf]
    return df


def load_fine10(ex, sym, prec):
    sp = SPECS[ex][sym]
    df = pd.read_parquet(GOV3 / ex / sp["sym"] / "10s" / f"{sp['sym']}_10s.parquet")
    df = df[["timestamp", "high", "low"]].copy()
    df["high"] = df["high"].astype(float).round(prec)
    df["low"] = df["low"].astype(float).round(prec)
    return df


def sim(ex, tf, slice_name, session, universe, min_score, direction, mode):
    s0, s1 = SLICES[slice_name]
    start = int(pd.Timestamp(s0, tz="UTC").value // 10**6)
    end = int(pd.Timestamp(s1, tz="UTC").value // 10**6)
    syms = universe.split("+")
    maxpos = 1 if len(syms) == 1 else 2
    bars, fine = {}, {}
    for s in syms:
        sp = SPECS[ex][s]
        b = load_bars_v4(ex, s, tf, sp["sprec"], sp["prec"])
        b = b[b.close_dt <= end]
        b["sess"] = np.array([session_of_ms(int(t)) for t in b.timestamp])
        b = b[b.sess == session].drop(columns="sess").reset_index(drop=True)
        bars[s] = b
        fine[s] = load_fine10(ex, s, sp["prec"])
    feats = {}
    for s in syms:
        f = Feat()
        for r in bars[s][bars[s]["close_dt"] <= start].tail(200).itertuples(index=False):
            f.update(r.open, r.high, r.low, r.close, r.volume)
        feats[s] = f
    idx = {s: {int(t): i for i, t in zip(bars[s].index, bars[s]["close_dt"])} for s in syms}
    times = sorted(set().union(*[set(bars[s].loc[(bars[s]["close_dt"] > start) & (bars[s]["close_dt"] <= end), "close_dt"].astype("int64")) for s in syms]))
    state = {s: dict(in_pos=False, side=0, qty=0.0, entry_px=0.0, entry_fee=0.0, sl=0.0, tp=0.0,
                     pending=None, age=0, consec=0, breaker=0, entry_ts=None, entry_bar=None) for s in syms}
    last_px = {s: float(bars[s][bars[s]["close_dt"] <= start].iloc[-1]["close"]) for s in syms}
    cash = 5000.0
    trades = []
    n_signals = n_orders = n_fills = 0
    equity_curve = []
    tf_ms = TF_MS[tf]
    for t in times:
        batch = []
        for s in SYM_ORDER:
            if s not in syms:
                continue
            i = idx[s].get(t)
            if i is None:
                continue
            r = bars[s].iloc[i]
            o, h, l, c, v = float(r.open), float(r.high), float(r.low), float(r.close), float(r.volume)
            last_px[s] = c
            feats[s].update(o, h, l, c, v)
            sp = SPECS[ex][s]
            st = state[s]
            just_entered = False
            exited_this = False
            if st["pending"] is not None:
                po = st["pending"]
                st["age"] += 1
                filled = False
                fill_ts = None
                if mode == "m1_existing":
                    if (po["side"] == 1 and l <= po["limit"]) or (po["side"] == -1 and h >= po["limit"]):
                        filled = True
                        fill_ts = int(r.timestamp)
                else:
                    w0 = int(r.timestamp)
                    w1 = w0 + tf_ms
                    fb = fine[s]
                    sel = fb[(fb.timestamp >= w0) & (fb.timestamp < w1)]
                    if len(sel):
                        hit = sel[sel.low <= po["limit"]] if po["side"] == 1 else sel[sel.high >= po["limit"]]
                        if len(hit):
                            filled = True
                            fill_ts = int(hit.iloc[0]["timestamp"])
                if filled:
                    px = po["limit"]
                    fee = MAKER * po["qty"] * sp["ct"] * px
                    cash -= fee
                    st.update(in_pos=True, side=po["side"], qty=po["qty"], entry_px=px,
                              entry_fee=fee, entry_ts=fill_ts, entry_bar=t)
                    sl_dist = po["sl_dist"]
                    if po["side"] == 1:
                        st["sl"], st["tp"] = px - sl_dist, px + 2 * sl_dist
                    else:
                        st["sl"], st["tp"] = px + sl_dist, px - 2 * sl_dist
                    st["pending"] = None
                    st["age"] = 0
                    st["breaker"] = 0
                    n_fills += 1
                    just_entered = True
                else:
                    ttl = 3 if mode == "m1_existing" else 1
                    if st["age"] >= ttl:
                        st["pending"] = None
                        st["age"] = 0
            if st["in_pos"] and not just_entered and st["entry_bar"] != t:
                reason = None
                if st["side"] == 1:
                    if l <= st["sl"]:
                        reason = "STOP_LOSS"
                    elif h >= st["tp"]:
                        reason = "TAKE_PROFIT"
                else:
                    if h >= st["sl"]:
                        reason = "STOP_LOSS"
                    elif l <= st["tp"]:
                        reason = "TAKE_PROFIT"
                if reason:
                    qty = st["qty"]
                    gross = (c - st["entry_px"]) * qty * sp["ct"] * st["side"]
                    exit_fee = TAKER * qty * sp["ct"] * c
                    cash += gross - exit_fee
                    trades.append(dict(symbol=s, side="LONG" if st["side"] == 1 else "SHORT", qty=qty,
                                       entry_ts=st["entry_ts"], exit_ts=int(r.timestamp),
                                       entry_px=st["entry_px"], exit_px=c, gross_pnl=gross,
                                       fees=st["entry_fee"] + exit_fee,
                                       net_pnl=gross - st["entry_fee"] - exit_fee, reason=reason))
                    n_fills += 1
                    if gross > 0:
                        st["consec"] = 0
                        st["breaker"] = 0
                    else:
                        st["consec"] += 1
                    st.update(in_pos=False, side=0, qty=0.0, entry_px=0.0, entry_fee=0.0, sl=0.0, tp=0.0,
                              entry_ts=None, entry_bar=None)
                    exited_this = True
            if st["pending"] is not None or st["in_pos"] or exited_this:
                continue
            if st["consec"] >= 3:
                st["breaker"] += 1
                if st["breaker"] < 48:
                    continue
                st["consec"] = 0
                st["breaker"] = 0
            sl_s, ss_s, atr = feats[s].scores(o, h, l, c, v)
            d = 0
            score = 0.0
            if sl_s >= min_score and sl_s > ss_s:
                d, score = 1, sl_s
            elif ss_s >= min_score and ss_s > sl_s:
                d, score = -1, ss_s
            if d == 0 or (direction == "short_only" and d == 1):
                continue
            n_signals += 1
            batch.append(dict(s=s, side=d, score=score, c=c, atr=atr, ts=int(r.timestamp)))
        if batch:
            n = len(batch)
            ssum = sum(b["score"] for b in batch)
            locked = 0.0
            for s in syms:
                st = state[s]
                sp = SPECS[ex][s]
                if st["in_pos"]:
                    locked += abs(st["qty"]) * sp["ct"] * last_px[s] / LEV
                if st["pending"] is not None:
                    locked += st["pending"]["qty"] * sp["ct"] * st["pending"]["limit"] / LEV
            free = cash - locked
            pool = max(0.0, free) * 0.90
            occupied = sum(1 for s in syms if state[s]["in_pos"] or state[s]["pending"] is not None)
            for b in batch:
                s = b["s"]
                if occupied >= maxpos:
                    continue
                sp = SPECS[ex][s]
                w = b["score"] / ssum if ssum > 0 else 1.0 / n
                alloc = pool * w
                rb = max(0.0, free) * RISK * (w * n)
                sl_dist = max(1.5 * b["atr"], 0.005 * b["c"])
                target = floor_step(rb / (sl_dist * sp["ct"]), sp["step"])
                qcap = floor_step(alloc * LEV / (b["c"] * sp["ct"]), sp["step"])
                qty = min(target, qcap)
                if sp["maxq"] is not None:
                    qty = min(qty, sp["maxq"])
                if qty < sp["minq"]:
                    continue
                if mode == "m1_existing":
                    raw = b["c"] - 0.2 * b["atr"] if b["side"] == 1 else b["c"] + 0.2 * b["atr"]
                elif mode == "m2_limit_close":
                    base = round(b["c"], sp["prec"])
                    raw = base - sp["tick"] if b["side"] == 1 else base + sp["tick"]
                else:
                    raw = b["c"] - 0.1 * b["atr"] if b["side"] == 1 else b["c"] + 0.1 * b["atr"]
                limit = round(raw, sp["prec"])
                state[s]["pending"] = dict(side=b["side"], qty=qty, limit=limit, sl_dist=sl_dist, atr=b["atr"])
                state[s]["age"] = 0
                occupied += 1
                n_orders += 1
        eq = cash
        for s in syms:
            st = state[s]
            if st["in_pos"]:
                eq += (last_px[s] - st["entry_px"]) * st["qty"] * SPECS[ex][s]["ct"] * st["side"]
        equity_curve.append(eq)
    final_eq = equity_curve[-1] if equity_curve else 5000.0
    net_real = sum(t["net_pnl"] for t in trades)
    fees = sum(t["fees"] for t in trades)
    for s in syms:
        st = state[s]
        if st["in_pos"]:
            fees += st["entry_fee"]
    gross = sum(t["gross_pnl"] for t in trades)
    return dict(n_signals=n_signals, n_orders=n_orders, n_fills=n_fills,
                n_trades_closed=len(trades), gross_pnl=round(gross, 6), fees=round(fees, 6),
                net_pnl_realized=round(net_real, 6), final_equity=round(final_eq, 6), trades=trades)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exchange", required=True)
    ap.add_argument("--tf", required=True)
    ap.add_argument("--slice", required=True)
    ap.add_argument("--session", required=True)
    ap.add_argument("--universe", required=True)
    ap.add_argument("--min_score", type=float, required=True)
    ap.add_argument("--direction", required=True)
    ap.add_argument("--mode", required=True)
    ap.add_argument("--compare-engine", default="vectorbt")
    a = ap.parse_args()
    r = sim(a.exchange, a.tf, a.slice, a.session, a.universe, a.min_score, a.direction, a.mode)
    print(json.dumps({k: v for k, v in r.items() if k != "trades"}, indent=2))
    p = Path(f"results/{a.compare_engine}/{a.exchange}/summary_{a.exchange}.parquet")
    if p.is_file():
        d = pd.read_parquet(p)
        m = d[(d.slice == a.slice) & (d.session == a.session) & (d.universe == a.universe) &
              (d.min_score == int(a.min_score)) & (d.timeframe == a.tf) & (d.direction == a.direction) &
              (d.entry_mode == a.mode)]
        if len(m):
            row = m.iloc[0]
            print("ENGINE:", {k: row[k] for k in ("n_trades_closed", "gross_pnl", "fees", "net_pnl_realized", "final_equity", "n_signals", "n_orders")})


if __name__ == "__main__":
    main()
