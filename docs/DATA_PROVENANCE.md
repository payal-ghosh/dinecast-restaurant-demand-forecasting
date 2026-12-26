# Data provenance

All fixture files are simulated by `src/dinecast/fixtures.py` (version 0.1.0, seed 42, NumPy 2.5.0). No real restaurant, person or external dataset is involved, so no permission or retrieval date applies.

| File | SHA-256 |
|---|---|
| `calendar.csv` | `c095e0d262d28bf4e75e98e91b96a4d8dc4bbd273c58e5f6c923bc9ccd32e31f` |
| `constant_orders.csv` | `2e7bb8ec4b4592a8f62572fb68ee13377f6c959c78cd62a5fbd4429e6aee2a3f` |
| `daily_orders.csv` | `ecb86c44abda5aa730601fdf1285e4d9a0dd9df4aad3f299ccc290ed8dd650ee` |

- `daily_orders.csv`: 2 outlets, 3 items, 140 days from 1 January 2026. Units are Poisson draws around a base level times a weekday factor.
- `calendar.csv`: OUT-B is closed on 10 April 2026 (history) and OUT-A on 23 May 2026 (forecast week).
- `constant_orders.csv`: one series of 84 days at 5 units, used in tests.

Recreate them with `python run.py fixtures`. A test compares the committed files with fresh output byte for byte.
