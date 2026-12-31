# DineCast

[Try DineCast](https://payal-dinecast.streamlit.app) or [watch the DineCast demo](https://payal-ghosh.github.io/dinecast-restaurant-demand-forecasting/)

DineCast estimates how many portions of each menu item a restaurant outlet will sell on each of the next seven days. An analyst imports order history and trains from the command line. A planner reads the result in a browser and downloads it as CSV.

**Status:** working local prototype, tested only on synthetic data. It has never been used by a restaurant and makes no claim about accuracy on real orders or inventory savings.

![Dashboard with synthetic data](docs/screenshots/dashboard-1366.png)

## Set up (Windows PowerShell, Python 3.12)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.lock
```

Installation needs the internet. Everything after it runs offline.

## Try the demo

```powershell
python run.py demo
python run.py view
```

Open http://127.0.0.1:8601. The server listens on this computer only and has no login, because it only reads.

## Use your own file

```powershell
python run.py import orders.csv --calendar calendar.csv --source "Where it came from and who allowed its use"
python run.py train
python run.py export forecast.csv --outlet OUT-A --item biryani
```

| File | Columns |
|---|---|
| Orders | `service_date`, `outlet_id`, `item_id`, `units`, optional `is_open` |
| Calendar (optional) | `date`, `outlet_id`, `is_open` |

Dates are `YYYY-MM-DD`, units are whole numbers, and each date, outlet and item may appear once. Any bad row rejects the whole file and leaves the previous data active. A missing day means unknown, not zero. A series needs 84 unbroken days ending on the last date in the file; otherwise it is listed as excluded, with the reason.

`python run.py reset` deletes the local store (`var/`) and nothing else.

## How the forecast is chosen

1. The baseline repeats the same weekday from last week.
2. A random forest learns from recent orders, weekday, item and outlet, using only values known on the forecast date.
3. Both predict three earlier weeks. The forest is used only if its average error is strictly lower.
4. The choice is then scored once on the last seven days, which played no part in choosing it.
5. The winner is refitted on all eligible history to forecast the next seven days.

On the synthetic demo the forest was chosen (validation error 5.74 portions against 6.98; final week 5.01 against 5.31). The demo data has a clean weekday pattern by design, so these figures say nothing about a real restaurant. See the [model card](docs/MODEL_CARD.md).

## Tests

```powershell
python -m unittest
python -m tests.bench
```

[docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) links each requirement to its test and lists what is unverified.

## Host a public demo

`cloud_app.py` is the entry point for Streamlit Community Cloud. It builds the made-up demo data on the first visit, then shows the same read-only page. Choose this repository, branch `work/initial-build`, file `cloud_app.py` and Python 3.12. It has been tested on this project's own computer, not yet on the service.

## Limitations

- It predicts orders, not demand. A stockout hides portions that would have sold.
- No holidays, weather, promotions, prediction intervals or supplier lead times.
- Closures count as known in advance only if they are in the calendar file.
- New items cannot be forecast until they have 84 days of history.

**Latest interface checks:** [Desktop, phone and dark mode](docs/UI_VERIFICATION.md), with updated screenshots.
