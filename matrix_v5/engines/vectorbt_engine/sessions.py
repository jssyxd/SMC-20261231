"""US-session bar classification per SPEC_V5 section 2.

A strategy bar belongs to `us_open` iff its LEFT-OPEN timestamp converted to
America/New_York is Mon-Fri, not a 2026 NYSE holiday, and local time lies in
[09:30, close), close = 16:00 except early-close 13:00 on 2026-11-27 and
2026-12-24.  Everything else is `us_closed`.  SPEC_V5 lists the full 2026
NYSE holiday set (supersedes the 4-date v4 list).
"""
import numpy as np
import pandas as pd

NY_TZ = "America/New_York"

NYSE_HOLIDAYS_2026 = (
    "2026-01-01", "2026-01-19", "2026-02-16", "2026-04-03", "2026-05-25",
    "2026-06-19", "2026-07-03", "2026-09-07", "2026-11-26", "2026-12-25",
)
EARLY_CLOSE_2026 = ("2026-11-27", "2026-12-24")

OPEN_SEC = 9 * 3600 + 30 * 60          # 09:30:00
CLOSE_SEC = 16 * 3600                  # 16:00:00
EARLY_CLOSE_SEC = 13 * 3600            # 13:00:00


def us_open_mask(ts_ms):
    """Boolean array: True where `ts_ms` (UTC ms, left-open) is a us_open bar."""
    ts_ms = np.asarray(ts_ms, dtype=np.int64)
    if len(ts_ms) == 0:
        return np.zeros(0, dtype=bool)
    idx = pd.DatetimeIndex(pd.to_datetime(ts_ms, unit="ms", utc=True)).tz_convert(NY_TZ)
    dow = idx.dayofweek.to_numpy()
    date_str = idx.strftime("%Y-%m-%d").to_numpy()
    sec = (idx.hour.to_numpy() * 3600 + idx.minute.to_numpy() * 60
           + idx.second.to_numpy() + idx.microsecond.to_numpy() / 1e6)
    holiday = np.isin(date_str, np.array(NYSE_HOLIDAYS_2026))
    early = np.isin(date_str, np.array(EARLY_CLOSE_2026))
    close_sec = np.where(early, EARLY_CLOSE_SEC, CLOSE_SEC)
    return (dow < 5) & (~holiday) & (sec >= OPEN_SEC) & (sec < close_sec)


def session_mask(ts_ms, session):
    m = us_open_mask(ts_ms)
    if session == "us_open":
        return m
    if session == "us_closed":
        return ~m
    raise ValueError(f"unknown session {session!r}")
