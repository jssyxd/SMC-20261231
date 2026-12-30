"""vbt.Portfolio reconciliation of the state-machine ledger.

Feeds each config-slice's fill sequence (signed size / fill price / fee fraction)
into a multi-asset vectorbt Portfolio with a large init_cash so the margin model
lives entirely in the strategy state machine; vbt only does order bookkeeping and
mark-to-market.  Per SPEC, final equity = 5000 + (pf.value() - init_cash) and vbt's
per-trade PnL/fees must match the ledger to <1e-6.

For speed we reduce the index to the fill positions + the final mark point; trade
PnL/fees depend only on fill prices/sizes, and the final open mark only needs the
last close, so intermediate points are irrelevant to the reconciliation.
"""
import numpy as np
import pandas as pd
import vectorbt as vbt

VBT_INIT_CASH = 1.0e9


def reconcile(fills, union_ts, marks, ns):
    """Run multi-asset vbt Portfolio on fills and return reconciliation data.

    fills: np.ndarray (nfills, 5) -> [symbol_idx, ts, signed_size, price, fee_rate]
    union_ts: strategy-bar union timestamps (int64 ms), ascending
    marks: list (per symbol) of close aligned to union_ts (len == len(union_ts))
    ns: number of symbols

    Returns dict: vbt_final_equity, vbt_gross (closed), vbt_fees (closed),
    n_vbt_trades_closed, vbt_closed_pnls, vbt_closed_fees.
    """
    U = len(union_ts)
    nfills = len(fills)
    if nfills == 0 or U == 0:
        return dict(vbt_final_equity=5000.0, vbt_gross=0.0, vbt_fees=0.0,
                    n_vbt_trades_closed=0, vbt_closed_gross=[], vbt_closed_fees=[])

    # One row per fill (chronological, stable) plus a final mark row. This avoids
    # overwriting fills that share a strategy-bar/fine-bar timestamp.
    order = np.argsort(fills[:, 1], kind="stable")
    n_red = nfills + 1
    idx_cols = pd.Index(range(ns), name="symbol")
    close_data = np.empty((n_red, ns), np.float64)
    for s in range(ns):
        close_data[:, s] = marks[s][-1]
    close_df = pd.DataFrame(close_data, index=np.arange(n_red), columns=idx_cols)

    size_arr = np.zeros((n_red, ns), np.float64)
    price_arr = np.full((n_red, ns), np.nan, np.float64)
    fees_arr = np.full((n_red, ns), np.nan, np.float64)
    for r, k in enumerate(order):
        s = int(fills[k, 0])
        size_arr[r, s] = fills[k, 2]
        price_arr[r, s] = fills[k, 3]
        fees_arr[r, s] = fills[k, 4]

    size_df = pd.DataFrame(size_arr, index=np.arange(n_red), columns=idx_cols)
    price_df = pd.DataFrame(price_arr, index=np.arange(n_red), columns=idx_cols)
    fees_df = pd.DataFrame(fees_arr, index=np.arange(n_red), columns=idx_cols)

    pf = vbt.Portfolio.from_orders(
        close_df, size_df, price=price_df, fees=fees_df,
        init_cash=VBT_INIT_CASH, freq="1min")

    fv = pf.final_value()
    total_final = float(fv.sum())
    vbt_final_equity = 5000.0 + (total_final - ns * VBT_INIT_CASH)

    rec = pf.trades.records
    closed = rec[rec["status"] == 1] if len(rec) else rec.iloc[0:0]
    pnl = closed["pnl"].to_numpy(np.float64)
    fees = (closed["entry_fees"].to_numpy(np.float64) +
            closed["exit_fees"].to_numpy(np.float64))
    gross = pnl + fees  # vbt pnl is net of fees
    return dict(vbt_final_equity=vbt_final_equity,
                vbt_gross=float(gross.sum()),
                vbt_fees=float(fees.sum()),
                n_vbt_trades_closed=int(len(closed)),
                vbt_closed_gross=gross.tolist(),
                vbt_closed_fees=fees.tolist())


def reconcile_trades(vbt_pnls, vbt_fees, ledger_gross_list, ledger_fee_list):
    """Compare per-trade PnL/fees lists (aligned by trade order); returns (max_g, max_f)."""
    n = min(len(vbt_pnls), len(ledger_gross_list))
    max_g = 0.0
    max_f = 0.0
    for i in range(n):
        dg = abs(vbt_pnls[i] - ledger_gross_list[i])
        df = abs(vbt_fees[i] - ledger_fee_list[i])
        if dg > max_g:
            max_g = dg
        if df > max_f:
            max_f = df
    if len(vbt_pnls) != len(ledger_gross_list):
        max_g = max(max_g, 1.0)
        max_f = max(max_f, 1.0)
    return max_g, max_f
