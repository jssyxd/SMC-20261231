"""Numba state machine per SPEC 1.4/1.5 + Python wrapper (drawdown/sharpe/rows).

The state machine produces the complete order/fill ledger and equity series from
which every summary metric and trade record is derived.  vbt.Portfolio is fed the
same fills for cross-checking in vbt_exec.py.
"""
import numpy as np
from numba import njit


@njit(cache=True)
def lower_bound(a, n, v):
    lo = 0
    hi = n
    while lo < hi:
        mid = (lo + hi) >> 1
        if a[mid] < v:
            lo = mid + 1
        else:
            hi = mid
    return lo


@njit(cache=True)
def floor_step(x, step):
    if step <= 0.0:
        return x
    q = int(np.floor(x / step))
    return q * step


@njit(cache=True)
def resolve_entry_ts(FTS, FL, FH, FLEN, s, t0, tf_ms, side, limit):
    """Return (found, entry_ts, examined). Fine bars in [t0, t0+tf)."""
    n = FLEN[s]
    lo = lower_bound(FTS[s], n, t0)
    hi = lower_bound(FTS[s], n, t0 + tf_ms)
    examined = 0
    if side == 1:
        for j in range(lo, hi):
            examined += 1
            if FL[s, j] <= limit:
                return 1, FTS[s, j], examined
    else:
        for j in range(lo, hi):
            examined += 1
            if FH[s, j] >= limit:
                return 1, FTS[s, j], examined
    return 0, 0, examined


@njit(cache=True)
def run_backtest(
    TS, H, L, C, ATR, SL, SS, LEN, LIMIT,
    FTS, FL, FH, FLEN,
    ns, min_score, direction_idx, mode_idx, max_positions, tf_ms,
    ct_val, qty_step, min_qty, max_qty,
    maker_fee, taker_fee, max_alloc,
):
    # --- per-symbol state ---
    pos = np.zeros(3, np.int64)
    has_pos = np.zeros(3, np.int8)
    pos_side = np.zeros(3, np.int64)
    pos_qty = np.zeros(3, np.float64)
    pos_entry = np.zeros(3, np.float64)
    pos_entry_ts = np.zeros(3, np.float64)
    pos_entry_fee = np.zeros(3, np.float64)
    pos_sl = np.zeros(3, np.float64)
    pos_tp = np.zeros(3, np.float64)
    has_pend = np.zeros(3, np.int8)
    pend_side = np.zeros(3, np.int64)
    pend_qty = np.zeros(3, np.float64)
    pend_limit = np.zeros(3, np.float64)
    pend_sl_dist = np.zeros(3, np.float64)
    pend_tp_dist = np.zeros(3, np.float64)
    pend_age = np.zeros(3, np.int64)
    consec = np.zeros(3, np.int64)
    breaker = np.zeros(3, np.int64)
    last_px = np.zeros(3, np.float64)

    cash = 5000.0

    equity = np.empty(max_alloc, np.float64)
    trades = np.empty((max_alloc, 11), np.float64)
    fills = np.empty((max_alloc, 5), np.float64)

    n_bars = 0
    n_signals = 0
    n_orders = 0
    n_fills = 0
    n_trades = 0
    gross_pnl = 0.0
    fees_total = 0.0
    net_realized = 0.0
    rows_fine = 0

    batch_s = np.zeros(3, np.int64)
    batch_side = np.zeros(3, np.int64)
    batch_score = np.zeros(3, np.float64)
    batch_n = 0

    ttl = 3 if mode_idx == 0 else 1

    while True:
        cur_ts = -1
        for s in range(ns):
            if pos[s] < LEN[s]:
                t = TS[s, pos[s]]
                if cur_ts < 0 or t < cur_ts:
                    cur_ts = t
        if cur_ts < 0:
            break

        in_axis = np.zeros(3, np.int8)
        for s in range(ns):
            if pos[s] < LEN[s] and TS[s, pos[s]] == cur_ts:
                in_axis[s] = 1

        batch_n = 0
        # ---- step 1: per symbol BTC->ETH->BNB (index order) ----
        for s in range(ns):
            if in_axis[s] == 0:
                continue
            bar = pos[s]
            c = C[s, bar]
            h = H[s, bar]
            l = L[s, bar]
            last_px[s] = c
            filled_this = False
            exited_this = False
            # b. pending?
            if has_pend[s] == 1:
                fill = 0
                ets = 0.0
                if mode_idx == 0:
                    if pend_side[s] == 1:
                        fill = 1 if l <= pend_limit[s] else 0
                    else:
                        fill = 1 if h >= pend_limit[s] else 0
                    ets = float(cur_ts)
                else:
                    found, fts_val, ex = resolve_entry_ts(
                        FTS, FL, FH, FLEN, s, float(cur_ts), tf_ms,
                        int(pend_side[s]), float(pend_limit[s]))
                    rows_fine += ex
                    fill = int(found)
                    ets = float(fts_val)
                if fill == 1:
                    entry_px = pend_limit[s]
                    qty = pend_qty[s]
                    mult = qty * ct_val[s]
                    entry_fee = maker_fee * mult * entry_px
                    cash -= entry_fee
                    fees_total += entry_fee
                    sl_dist = pend_sl_dist[s]
                    if pend_side[s] == 1:
                        pos_sl[s] = entry_px - sl_dist
                        pos_tp[s] = entry_px + 2.0 * sl_dist
                    else:
                        pos_sl[s] = entry_px + sl_dist
                        pos_tp[s] = entry_px - 2.0 * sl_dist
                    has_pos[s] = 1
                    pos_side[s] = pend_side[s]
                    pos_qty[s] = qty
                    pos_entry[s] = entry_px
                    pos_entry_fee[s] = entry_fee
                    pos_entry_ts[s] = ets
                    breaker[s] = 0
                    has_pend[s] = 0
                    filled_this = True
                    # record fill (entry)
                    if n_fills < max_alloc:
                        fills[n_fills, 0] = s
                        fills[n_fills, 1] = ets
                        fills[n_fills, 2] = mult * pend_side[s]
                        fills[n_fills, 3] = entry_px
                        fills[n_fills, 4] = maker_fee
                    n_fills += 1
                else:
                    pend_age[s] += 1
                    if pend_age[s] >= ttl:
                        has_pend[s] = 0
            # c. position?
            if has_pos[s] == 1 and not filled_this:
                if pos_side[s] == 1:
                    if l <= pos_sl[s]:
                        trig = 1
                    elif h >= pos_tp[s]:
                        trig = 2
                    else:
                        trig = 0
                else:
                    if h >= pos_sl[s]:
                        trig = 1
                    elif l <= pos_tp[s]:
                        trig = 2
                    else:
                        trig = 0
                if trig != 0:
                    exit_px = c
                    qty = pos_qty[s]
                    mult = qty * ct_val[s]
                    side = pos_side[s]
                    gross = (exit_px - pos_entry[s]) * mult * side
                    exit_fee = taker_fee * mult * exit_px
                    cash += gross - exit_fee
                    fees_total += exit_fee
                    gross_pnl += gross
                    net_realized += gross - pos_entry_fee[s] - exit_fee
                    if n_trades < max_alloc:
                        trades[n_trades, 0] = s
                        trades[n_trades, 1] = side
                        trades[n_trades, 2] = qty
                        trades[n_trades, 3] = pos_entry_ts[s]
                        trades[n_trades, 4] = float(cur_ts)
                        trades[n_trades, 5] = pos_entry[s]
                        trades[n_trades, 6] = exit_px
                        trades[n_trades, 7] = gross
                        trades[n_trades, 8] = pos_entry_fee[s] + exit_fee
                        trades[n_trades, 9] = gross - pos_entry_fee[s] - exit_fee
                        trades[n_trades, 10] = trig
                    n_trades += 1
                    if n_fills < max_alloc:
                        fills[n_fills, 0] = s
                        fills[n_fills, 1] = float(cur_ts)
                        fills[n_fills, 2] = -mult * side
                        fills[n_fills, 3] = exit_px
                        fills[n_fills, 4] = taker_fee
                    n_fills += 1
                    if gross > 0.0:
                        consec[s] = 0
                        breaker[s] = 0
                    else:
                        consec[s] += 1
                    has_pos[s] = 0
                    exited_this = True
            # d. flat & no pending -> cooldown + signal
            if has_pos[s] == 0 and has_pend[s] == 0 and not exited_this:
                skip_signal = False
                if consec[s] >= 3:
                    breaker[s] += 1
                    if breaker[s] < 48:
                        skip_signal = True
                    else:
                        consec[s] = 0
                        breaker[s] = 0
                if not skip_signal:
                    score_l = SL[s, bar]
                    score_ss = SS[s, bar]
                    is_long = score_l >= min_score and score_l > score_ss
                    is_short = score_ss >= min_score and score_ss > score_l
                    sig = 0
                    sc = 0.0
                    if direction_idx == 1:
                        if is_long:
                            sig = 1
                            sc = score_l
                        elif is_short:
                            sig = -1
                            sc = score_ss
                    else:
                        if is_short:
                            sig = -1
                            sc = score_ss
                    if sig != 0:
                        batch_s[batch_n] = s
                        batch_side[batch_n] = sig
                        batch_score[batch_n] = sc
                        batch_n += 1
                        n_signals += 1
            pos[s] = bar + 1

        # ---- step 2: batch allocation ----
        if batch_n > 0:
            sum_score = 0.0
            for k in range(batch_n):
                sum_score += batch_score[k]
            locked = 0.0
            n_in_pos = 0
            for s in range(ns):
                if has_pos[s] == 1:
                    locked += pos_qty[s] * ct_val[s] * last_px[s] / 3.0
                    n_in_pos += 1
                if has_pend[s] == 1:
                    locked += pend_qty[s] * ct_val[s] * pend_limit[s] / 3.0
                    n_in_pos += 1
            free = cash - locked
            pool = free * 0.90 if free > 0.0 else 0.0
            for k in range(batch_n):
                s = batch_s[k]
                sig = batch_side[k]
                sc = batch_score[k]
                if n_in_pos >= max_positions:
                    continue
                w = sc / sum_score
                alloc_i = pool * w
                free_pos = free if free > 0.0 else 0.0
                risk_budget = free_pos * 0.01 * (w * batch_n)
                atr = ATR[s, pos[s] - 1]
                cc = C[s, pos[s] - 1]
                sl_dist = 1.5 * atr
                sl_floor = 0.005 * cc
                if sl_floor > sl_dist:
                    sl_dist = sl_floor
                tp_dist = 2.0 * sl_dist
                target_qty = floor_step(risk_budget / (sl_dist * ct_val[s]), qty_step[s])
                max_margin_qty = floor_step(alloc_i * 3.0 / (cc * ct_val[s]), qty_step[s])
                qty = target_qty
                if max_margin_qty < qty:
                    qty = max_margin_qty
                if max_qty[s] < qty:
                    qty = max_qty[s]
                if qty < min_qty[s]:
                    continue
                limit = LIMIT[s, mode_idx * 2 + (0 if sig == 1 else 1), pos[s] - 1]
                has_pend[s] = 1
                pend_side[s] = sig
                pend_qty[s] = qty
                pend_limit[s] = limit
                pend_sl_dist[s] = sl_dist
                pend_tp_dist[s] = tp_dist
                pend_age[s] = 0
                n_in_pos += 1
                n_orders += 1

        # ---- step 3: equity ----
        eq = cash
        for s in range(ns):
            if has_pos[s] == 1:
                eq += (last_px[s] - pos_entry[s]) * pos_qty[s] * ct_val[s] * pos_side[s]
        equity[n_bars] = eq
        n_bars += 1

    n_open = 0
    for s in range(ns):
        if has_pos[s] == 1:
            n_open += 1
    final_equity = equity[n_bars - 1] if n_bars > 0 else 5000.0

    return (equity, n_bars, n_signals, n_orders, n_fills, n_trades, n_open,
            gross_pnl, fees_total, net_realized, final_equity, rows_fine,
            trades, fills)


def run_config(ts, h, l, c, atr, sl, ss, limits, lens,
               fts, fl, fh, flen,
               ns, min_score, direction_idx, mode_idx, max_positions, tf_ms,
               ct_val, qty_step, min_qty, max_qty,
               maker_fee=0.0002, taker_fee=0.0005):
    """Python wrapper: pad to (3, maxlen) 2D arrays and call numba; returns dict.

    `limits` is a list (per symbol) of 6 precomputed limit arrays
    [m1_l, m1_s, m2_l, m2_s, m3_l, m3_s] (Python-rounded).
    """
    maxlen = int(np.max(lens))
    maxflen = int(np.max(flen))
    TS = np.full((3, maxlen), 0, np.int64)
    H = np.zeros((3, maxlen), np.float64)
    L = np.zeros((3, maxlen), np.float64)
    C = np.zeros((3, maxlen), np.float64)
    ATR = np.zeros((3, maxlen), np.float64)
    SL = np.zeros((3, maxlen), np.int64)
    SS = np.zeros((3, maxlen), np.int64)
    LIMIT = np.zeros((3, 6, maxlen), np.float64)
    LEN = np.array(lens, np.int64)
    for s in range(ns):
        TS[s, :lens[s]] = ts[s]
        H[s, :lens[s]] = h[s]
        L[s, :lens[s]] = l[s]
        C[s, :lens[s]] = c[s]
        ATR[s, :lens[s]] = atr[s]
        SL[s, :lens[s]] = sl[s]
        SS[s, :lens[s]] = ss[s]
        for m in range(6):
            LIMIT[s, m, :lens[s]] = limits[s][m]
    FTS = np.full((3, maxflen), 0, np.int64)
    FL = np.zeros((3, maxflen), np.float64)
    FH = np.zeros((3, maxflen), np.float64)
    FLEN = np.array(flen, np.int64)
    for s in range(ns):
        FTS[s, :flen[s]] = fts[s]
        FL[s, :flen[s]] = fl[s]
        FH[s, :flen[s]] = fh[s]
    max_alloc = int(np.sum(lens)) + 16

    ct_val = np.array(ct_val, np.float64)
    qty_step = np.array(qty_step, np.float64)
    min_qty = np.array(min_qty, np.float64)
    max_qty = np.array(max_qty, np.float64)

    (equity, n_bars, n_signals, n_orders, n_fills, n_trades, n_open,
     gross_pnl, fees_total, net_realized, final_equity, rows_fine,
     trades, fills) = run_backtest(
        TS, H, L, C, ATR, SL, SS, LEN, LIMIT,
        FTS, FL, FH, FLEN,
        ns, min_score, direction_idx, mode_idx, max_positions, tf_ms,
        ct_val, qty_step, min_qty, max_qty,
        maker_fee, taker_fee, max_alloc)

    eq = equity[:n_bars]
    # drawdown & sharpe
    if n_bars > 0:
        cummax = np.maximum.accumulate(eq)
        dd = eq / cummax - 1.0
        max_dd = float(np.min(dd)) * 100.0
    else:
        max_dd = 0.0
    if n_bars >= 2:
        ret = eq[1:] / eq[:-1] - 1.0
        std = ret.std(ddof=1)
        if std > 0.0:
            ann = np.sqrt(365.0 * 86400000.0 / tf_ms)
            sharpe = float(ret.mean() / std * ann)
        else:
            sharpe = 0.0
    else:
        sharpe = 0.0

    return dict(
        n_bars=int(n_bars), n_signals=int(n_signals), n_orders=int(n_orders),
        n_fills=int(n_fills), n_trades_closed=int(n_trades),
        n_open_positions=int(n_open), gross_pnl=float(gross_pnl),
        fees=float(fees_total), net_pnl_realized=float(net_realized),
        final_equity=float(final_equity),
        total_net_pnl=float(final_equity - 5000.0),
        return_pct=float((final_equity - 5000.0) / 50.0),
        max_drawdown_pct=max_dd, sharpe_annualized=sharpe,
        rows_consumed_fine=int(rows_fine),
        equity=eq,
        trades=trades[:n_trades],
        fills=fills[:n_fills],
    )
