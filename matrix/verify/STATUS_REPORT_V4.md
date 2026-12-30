# v4 数据治理与独立验证状态

- governed root: W:/database/03_governed_lake/v2_parquet_lake/crypto/smc_matrix_v4/
- datasets: 36 (all PASS: True); fine_ref_v3: 6 (PASS)
- composed tfs: 10m/20m/25m/40m/45m from extended 5m (2026-07-01..2026-12-30, epoch-aligned full buckets; recompose exact; 25m drops 1 incomplete last bucket)
- session classification: America/New_York regular hours 09:30-16:00 (early close 13:00 on 2026-11-27 & 2026-12-24; NYSE holidays 2026-07-03, 09-07, 11-26, 12-25); pandas_market_calendars NYSE audit 0 mismatches (verify/session_calendar_audit.json)
- warmup audit: 420/420 entries OK, min warmup bars by tf/session: 45m us_open=468, 40m us_open=468, 25m us_open=811, 20m us_open=988, 10m us_open=2028; us_closed >=1964
- engine outputs: nautilus 26,880 & vectorbt 26,880 rows; parity compared=26,880 mismatch_rows=0 (max final_equity diff 2.73e-12); ledger sample 32/32 equal; cap violations 0; provenance 18/18 datasets sha+rows per engine/exchange; exit_px==governed close 200/200 per tf; trades-vs-summary n_mismatch=0
- independent ref simulator spot checks: vectorbt 8/8 (seed 555), nautilus 8/8 (seed 909)
- key results: OKX best us_closed 45m BTC+ETH+BNB 60 short_only m3 +2,024.45 (5/7 pos slices); Bybit best us_closed 45m BTC+ETH+BNB 70 short_only m3 +3,748.85 (5/7); positive configs 817/1920 OKX, 790/1920 Bybit; us_open mean -14.61 (OKX) / -4.53 (Bybit) vs us_closed -57.03 / -70.21; 45m & 40m positive mean, 10m/20m/25m negative; short_only positive mean (+5.26 OKX, +7.95 Bybit), long_short negative.
- artifacts: verify/FINAL_VERIFICATION_REPORT_V4.md, verify/full_audit_report.json, verify/ref_spot_*.json, compare/summary_combined.parquet, verify/session_calendar_audit.json