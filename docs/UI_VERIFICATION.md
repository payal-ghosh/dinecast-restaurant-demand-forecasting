# Interface verification

Checked on 31 December 2026 after the redesign, on a developer's computer with made-up data.

## What changed

The week is a thali, with a bowl for each day, and the kitchen is a row of pots. The table below the chart still holds the exact figures.

## Evidence

- `python -m unittest`: 31 tests passed.
- Chromium at 1366 and 360 px: no page overflow and no script errors. Wide tables and pictures scroll inside their own frames.
- The demo recording runs through the main steps and stops if one gives the wrong result.

[Desktop](screenshots/dashboard-1366.png) · [Phone](screenshots/dashboard-360.png)

## Limits

The phone check uses a narrow browser window, not a real phone. Safari, Firefox and screen readers were not checked. The fonts need an internet connection; without one, system fonts are used.
