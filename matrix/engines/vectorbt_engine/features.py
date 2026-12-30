"""Feature & scoring computation per SPEC 1.2 (numba-accelerated).

Features are recomputed per slice starting from the 200-bar warmup (fresh EMA/ATR
initialization at the first warmup bar, per SPEC 1.3).  Scoring is config-independent
so score_long/score_short are precomputed once per (symbol, tf, slice) and reused
across all 768 configs.
"""
import numpy as np
from numba import njit


@njit(cache=True)
def compute_features(o, h, l, c, v, n):
    ema20 = np.empty(n, np.float64)
    ema50 = np.empty(n, np.float64)
    ema96 = np.empty(n, np.float64)
    atr14 = np.empty(n, np.float64)
    atr50 = np.empty(n, np.float64)
    score_long = np.empty(n, np.int64)
    score_short = np.empty(n, np.int64)
    e20 = 0.0
    e50 = 0.0
    e96 = 0.0
    a14 = 0.0
    a50 = 0.0
    for i in range(n):
        ci = c[i]
        if i == 0:
            e20 = ci
            e50 = ci
            e96 = ci
            tr = h[i] - l[i]
            a14 = tr
            a50 = tr
        else:
            e20 = (2.0 / 21.0) * ci + (19.0 / 21.0) * e20
            e50 = (2.0 / 51.0) * ci + (49.0 / 51.0) * e50
            e96 = (2.0 / 97.0) * ci + (95.0 / 97.0) * e96
            tr = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
            a14 = tr / 14.0 + (13.0 / 14.0) * a14
            a50 = tr / 50.0 + (49.0 / 50.0) * a50
        ema20[i] = e20
        ema50[i] = e50
        ema96[i] = e96
        atr14[i] = a14
        atr50[i] = a50

        # volume ratio: v / mean(last 20 volumes incl current)
        s = 0.0
        cnt = 0
        j0 = i - 19
        if j0 < 0:
            j0 = 0
        for j in range(j0, i + 1):
            s += v[j]
            cnt += 1
        meanv = s / cnt if cnt > 0 else 0.0
        volr = v[i] / meanv if meanv > 0.0 else 0.0

        rng = h[i] - l[i]
        if rng < 1e-9:
            rng = 1e-9
        body = abs(c[i] - o[i])
        clv = ((c[i] - l[i]) - (h[i] - c[i])) / rng
        sl = 0
        ss = 0
        # trend +30
        if ci > e20 and e20 > e50 and ci > e96:
            sl += 30
        if ci < e20 and e20 < e50 and ci < e96:
            ss += 30
        # volume burst +25
        if volr > 1.30 and body > 0.30 * rng:
            if c[i] > o[i]:
                sl += 25
            else:
                ss += 25
        # CLV +15
        if clv > 0.35:
            sl += 15
        if clv < -0.35:
            ss += 15
        # volatility band +15 (both)
        if a50 > 0.0:
            ratio = a14 / a50
            if 0.45 <= ratio <= 2.0:
                sl += 15
                ss += 15
        # EMA pullback +15 (production: doji c==o is treated as non-bull -> short)
        if a14 > 0.0:
            if c[i] > o[i] and abs(l[i] - e20) / a14 < 0.5:
                sl += 15
            elif (not (c[i] > o[i])) and abs(h[i] - e20) / a14 < 0.5:
                ss += 15
        score_long[i] = sl
        score_short[i] = ss
    return ema20, ema50, ema96, atr14, atr50, score_long, score_short


def slice_features(sr):
    """sr: dict from data.slice_run. Compute features on run, return slice-window arrays."""
    nrun = len(sr["run_ts"])
    ema20, ema50, ema96, atr14, atr50, sl, ss = compute_features(
        sr["run_o"], sr["run_h"], sr["run_l"], sr["run_c"], sr["run_v"], nrun)
    k = len(sr["slice_idx"])
    return dict(
        ts=sr["ts"], o=sr["o"], h=sr["h"], l=sr["l"], c=sr["c"],
        atr14=atr14[-k:], score_long=sl[-k:], score_short=ss[-k:],
    )


def _py_round(x, prec):
    return round(float(x), prec)


def compute_limits(c, atr14, prec, tick):
    """Precompute the 6 possible limit prices per bar using Python's built-in round
    (banker's rounding) so the vectorbt engine matches the Nautilus engine exactly.

    Order: [m1_long, m1_short, m2_long, m2_short, m3_long, m3_short].
    """
    c = np.asarray(c, np.float64)
    a = np.asarray(atr14, np.float64)
    m1_l = np.array([_py_round(v, prec) for v in (c - 0.2 * a)])
    m1_s = np.array([_py_round(v, prec) for v in (c + 0.2 * a)])
    rc = np.array([_py_round(v, prec) for v in c])
    m2_l = np.array([_py_round(v - tick, prec) for v in rc])
    m2_s = np.array([_py_round(v + tick, prec) for v in rc])
    m3_l = np.array([_py_round(v, prec) for v in (c - 0.1 * a)])
    m3_s = np.array([_py_round(v, prec) for v in (c + 0.1 * a)])
    return [m1_l, m1_s, m2_l, m2_s, m3_l, m3_s]
