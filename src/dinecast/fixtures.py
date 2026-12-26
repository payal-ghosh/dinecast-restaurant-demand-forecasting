"""Synthetic demo data. Every number is simulated; none describes a real restaurant."""
from datetime import date, timedelta
from pathlib import Path

import numpy as np

START, DAYS, SEED = date(2026, 1, 1), 140, 42
CLOSED_HISTORY = ("OUT-B", START + timedelta(days=99))
CLOSED_FUTURE = ("OUT-A", START + timedelta(days=DAYS + 2))
BASE = {("OUT-A", "biryani"): 42, ("OUT-A", "dal-tadka"): 27, ("OUT-A", "paneer-roll"): 18,
        ("OUT-B", "biryani"): 31, ("OUT-B", "dal-tadka"): 22, ("OUT-B", "paneer-roll"): 12}
WEEKDAY = [0.85, 0.85, 0.9, 1.0, 1.2, 1.4, 1.25]


def _write(path, lines):
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def generate(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)
    orders = ["service_date,outlet_id,item_id,units,is_open"]
    for (outlet, item), base in BASE.items():
        for n in range(DAYS):
            day = START + timedelta(days=n)
            units = int(rng.poisson(base * WEEKDAY[day.weekday()]))
            closed = (outlet, day) == CLOSED_HISTORY
            orders.append(f"{day},{outlet},{item},{0 if closed else units},{'false' if closed else 'true'}")
    _write(folder / "daily_orders.csv", orders)
    calendar = ["date,outlet_id,is_open", f"{CLOSED_HISTORY[1]},{CLOSED_HISTORY[0]},false"]
    for outlet in ("OUT-A", "OUT-B"):
        for n in range(DAYS, DAYS + 7):
            day = START + timedelta(days=n)
            calendar.append(f"{day},{outlet},{'false' if (outlet, day) == CLOSED_FUTURE else 'true'}")
    _write(folder / "calendar.csv", calendar)
    _write(folder / "constant_orders.csv",
           ["service_date,outlet_id,item_id,units"]
           + [f"{START + timedelta(days=n)},OUT-C,constant,5" for n in range(84)])
