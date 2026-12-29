# Requirements and evidence

Tests are in `tests/`; the ID is part of each test name.

| ID | Behaviour | Evidence |
|---|---|---|
| F01 | Duplicates rejected with both line numbers; checksum and counts kept | `test_F01_*` |
| F02 | Gaps and short series excluded, never filled | `test_F02_*` |
| F03 | Same-weekday baseline | `test_F03_*` |
| F04 | No information from after the forecast date | `test_F04_*` |
| F05 | Validation days 113–119, 120–126, 127–133; final test 134–140 | `test_F05_*` |
| F06 | MAE, RMSE, WAPE; baseline wins ties | `test_F06_*` |
| F07 | Clipping, closures, half-up rounding | `test_F07_*` |
| F08 | Atomic publishing and a full manifest | `test_F08_*` |
| F09 | Export matches the view | `test_F09_*`, browser download |
| F10 | Stale series and failed candidates reported as such | `test_F10_*` |
| C01 | Repeatable load, scoped reset | `test_C01_*`; clean install **not verified** |
| C02 | Localhost only | `run.py view` binds to 127.0.0.1; `cloud_app.py` is the public version; no roles, since the dashboard cannot change anything |
| C03 | Strict import | `test_C03_*`. The 25 MiB limit is for browser uploads; imports here are local and streamed |
| C04 | Unicode, ISO dates, formula-safe text | `test_C04_*` |
| C05 | Empty, partial and error states; 360 and 1366 px; keyboard | `test_dashboard_states`, `docs/screenshots/`, scripted keyboard check. No screen-reader test |
| C06 | Sanitised log, previous state survives failure | `test_C06_*` |
| C07 | p95 under 2 s | See below; target hardware **not tested** |
| C08 | Synthetic data with provenance | `test_C08_*`, [DATA_PROVENANCE.md](DATA_PROVENANCE.md) |

## Read performance

AMD64 Family 25 Model 117 Stepping 2, AuthenticAMD, 16 logical cores, 30 warm reads, p95 10 ms, max 11 ms. Measured on Windows 11 with 23 GB of memory, 26 December 2026.

## Open

- Install from `requirements.lock` in a clean environment.
- Repeat the timing on a 4-core, 8 GB computer.
- Owner's manual walkthrough.
