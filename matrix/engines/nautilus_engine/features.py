"""Feature state + scoring (SPEC 1.2). Pure Python, no Nautilus dependency.

Deterministic given the exact bar sequence; both engines must be bit-identical.
"""
from __future__ import annotations

from collections import deque


class FeatureState:
    """Per-symbol rolling feature state: EMA20/50/96, ATR14/50, vol_ratio, score."""

    __slots__ = ("ema20", "ema50", "ema96", "atr14", "atr50", "prev_close",
                 "vol_hist", "n")

    def __init__(self):
        self.ema20 = 0.0
        self.ema50 = 0.0
        self.ema96 = 0.0
        self.atr14 = 0.0
        self.atr50 = 0.0
        self.prev_close = None
        self.vol_hist = deque(maxlen=20)
        self.n = 0

    @staticmethod
    def _ema(prev, c, period):
        if prev is None:
            return c
        alpha = 2.0 / (period + 1.0)
        return alpha * c + (1.0 - alpha) * prev

    def update(self, o, h, l, c, v):
        """Update state with one bar (o,h,l,c,v already rounded per SPEC 1.1)."""
        # EMA
        self.ema20 = self._ema(self.ema20 if self.n > 0 else None, c, 20)
        self.ema50 = self._ema(self.ema50 if self.n > 0 else None, c, 50)
        self.ema96 = self._ema(self.ema96 if self.n > 0 else None, c, 96)

        # ATR (Wilder)
        if self.prev_close is None:
            tr = h - l
        else:
            tr = max(h - l, abs(h - self.prev_close), abs(l - self.prev_close))
        if self.n == 0:
            self.atr14 = tr
            self.atr50 = tr
        else:
            self.atr14 = tr / 14.0 + (13.0 / 14.0) * self.atr14
            self.atr50 = tr / 50.0 + (49.0 / 50.0) * self.atr50

        self.prev_close = c
        self.vol_hist.append(v)
        self.n += 1

    @property
    def vol_ratio(self):
        if not self.vol_hist:
            return 0.0
        m = sum(self.vol_hist) / len(self.vol_hist)
        if m == 0.0:
            return 0.0
        return self.vol_hist[-1] / m

    def score(self, o, h, l, c):
        """Return (score_long, score_short) in 0..100 for the current bar."""
        e20, e50, e96 = self.ema20, self.ema50, self.ema96
        atr14 = self.atr14
        rng = max(h - l, 1e-9)
        body = abs(c - o)
        vr = self.vol_ratio

        score_long = 0
        score_short = 0

        # trend +30
        if c > e20 > e50 and c > e96:
            score_long += 30
        if c < e20 < e50 and c < e96:
            score_short += 30

        # volume anomaly +25 (bullish candle -> long, bearish -> short)
        if vr > 1.30 and body > 0.30 * rng:
            if c > o:
                score_long += 25
            elif c < o:
                score_short += 25

        # CLV +15
        clv = ((c - l) - (h - c)) / rng
        if clv > 0.35:
            score_long += 15
        elif clv < -0.35:
            score_short += 15

        # volatility regime +15 (both sides)
        if atr14 > 0 and 0.45 <= (atr14 / max(self.atr50, 1e-12)) <= 2.0:
            score_long += 15
            score_short += 15

        # EMA retest +15 (production: doji c==o is treated as non-bull -> short)
        if atr14 > 0:
            if c > o and abs(l - e20) / atr14 < 0.5:
                score_long += 15
            elif (not (c > o)) and abs(h - e20) / atr14 < 0.5:
                score_short += 15

        return score_long, score_short


def decide_signal(score_long, score_short, min_score, direction):
    """Return 'LONG' / 'SHORT' / None per SPEC 1.2."""
    if direction == "long_short":
        if score_long >= min_score and score_long > score_short:
            return "LONG"
        if score_short >= min_score and score_short > score_long:
            return "SHORT"
    else:  # short_only
        if score_short >= min_score and score_short > score_long:
            return "SHORT"
    return None
